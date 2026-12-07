"""Offline annotation release -> verified frozen evaluation integration."""

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import joblib
import pytest

from terrymok.dual_review import initialize, resolve, vote
from terrymok.holdout import run
from terrymok.model import build_pipeline
from terrymok.review import database, ingest
from terrymok.study import freeze, release


def sha(content):
    return hashlib.sha256(content).hexdigest()


@pytest.fixture
def study_inputs(tmp_path):
    labels = ['graphics', 'windows', 'mac']
    train = [('image pixels rendering', 0), ('graphics vector image', 0),
             ('windows driver system', 1), ('windows software install', 1),
             ('macintosh memory upgrade', 2), ('apple mac hardware', 2)]
    pipeline = build_pipeline().fit(*zip(*train))
    model, reference, policy, bundle = [tmp_path / name for name in
                                       ('model.joblib', 'reference.joblib', 'policy.json', 'study.zip')]
    joblib.dump({'labels': labels, 'pipeline': pipeline}, model)
    joblib.dump({'labels': labels, 'splits': {'train': train,
                'validation': [('old validation message', 1)], 'test': [('old test message', 2)]}}, reference)
    policy.write_text(json.dumps({
        'labels': labels, 'model_sha256': sha(model.read_bytes()),
        'prepared_data_sha256': sha(reference.read_bytes()), 'selected': {'threshold': 0.1},
        'score': 'largest minus second-largest decision score',
        'rule': 'gap >= threshold; null threshold means review all'}), encoding='utf-8')
    with database(tmp_path / 'queue.sqlite') as db:
        # A reordered vocabulary is valid. The sample need not contain every class.
        initialize(db, list(reversed(labels)), ['alice', 'bob'], 'carol')
        freeze(db, {'schema_version': 1, 'study_id': 'synthetic-evaluation',
                    'source': 'PRIVATE source description', 'collection_period': 'PRIVATE dates',
                    'sampling_protocol': 'PRIVATE sampling notes', 'annotation_version': 'test-v1',
                    'expected_rows': 2}, 'PRIVATE instructions\r\nUnicode: café')
        ingest(db, [{'text': 'PRIVATE rendering\u2028question café'},
                    {'text': 'PRIVATE new Macintosh memory question'}])
        vote(db, 1, 'alice', 'graphics')
        vote(db, 1, 'bob', 'graphics')
        vote(db, 2, 'alice', 'windows')
        vote(db, 2, 'bob', 'mac')
        resolve(db, 2, 'carol', 'mac', 'PRIVATE adjudication rationale')
        release(db, bundle)
    return bundle, model, reference, policy


def members(path):
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def write_bundle(path, payloads, rehash=False):
    if rehash:
        receipt = json.loads(payloads['receipt.json'])
        receipt['members'] = {name: {'bytes': len(raw), 'sha256': sha(raw)}
                              for name, raw in payloads.items() if name != 'receipt.json'}
        payloads['receipt.json'] = json.dumps(receipt).encode()
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in payloads.items():
            archive.writestr(name, raw)
    return path


def test_release_matches_jsonl_metrics_exact_provenance_and_no_extraction(study_inputs, tmp_path, monkeypatch):
    bundle, *artifacts = study_inputs
    raw_members = members(bundle)
    source = tmp_path / 'annotations.jsonl'
    source.write_bytes(raw_members['annotations.jsonl'])
    plain = run(source, *artifacts, tmp_path / 'plain.json')
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    def forbidden(*args, **kwargs):
        pytest.fail('Study evaluation must not extract files or fit an estimator')
    monkeypatch.setattr(zipfile.ZipFile, 'extract', forbidden)
    monkeypatch.setattr(zipfile.ZipFile, 'extractall', forbidden)
    # DummyClassifier must still fit on train; the selected model must remain frozen.
    from sklearn.pipeline import Pipeline
    monkeypatch.setattr(Pipeline, 'fit', forbidden)
    output = tmp_path / 'bundle-report.json'
    report = run(bundle, *artifacts, output, study_bundle=True, expected_sha256=sha(bundle.read_bytes()))
    provenance = report.pop('study_bundle')
    assert report == plain
    assert report['holdout_sha256'] == sha(raw_members['annotations.jsonl'])
    assert provenance == {
        'study_id': 'synthetic-evaluation', 'rows': 2, 'sha256': sha(bundle.read_bytes()),
        'verified_members': 4, 'study_sha256': sha(raw_members['study.json']),
        'instructions_sha256': sha(raw_members['instructions.md']),
        'receipt_sha256': sha(raw_members['receipt.json'])}
    assert 'PRIVATE' not in output.read_text(encoding='utf-8')
    after = {p.name: p.read_bytes() for p in tmp_path.iterdir() if p != output}
    assert before == after
    assert json.loads(output.read_text()) == {**report, 'study_bundle': provenance}


@pytest.mark.parametrize('bad', ['pin', 'invalid_pin', 'corruption', 'missing_label', 'extra_label', 'invalid_zip'])
def test_bad_bundle_stops_before_deserialization(study_inputs, tmp_path, monkeypatch, bad):
    bundle, *artifacts = study_inputs
    payloads = members(bundle)
    expected = None
    if bad == 'pin':
        expected = '0' * 64
    elif bad == 'invalid_pin':
        expected = 'invalid'
    elif bad == 'invalid_zip':
        bundle.write_bytes(b'PRIVATE malformed ZIP')
    elif bad == 'corruption':
        payloads['annotations.jsonl'] = payloads['annotations.jsonl'].replace(b'PRIVATE', b'Changed')
        write_bundle(bundle, payloads)
    else:
        receipt = json.loads(payloads['receipt.json'])
        if bad == 'missing_label':
            receipt['labels'].remove('windows')  # Class absent from both exported rows.
        else:
            receipt['labels'].append('unsupported')
        payloads['receipt.json'] = json.dumps(receipt).encode()
        write_bundle(bundle, payloads)
    def forbidden(*args):
        pytest.fail('Invalid bundle must not reach model deserialization')
    monkeypatch.setattr(joblib, 'load', forbidden)
    output = tmp_path / 'rejected.json'
    with pytest.raises((ValueError, zipfile.BadZipFile)):
        run(bundle, *artifacts, output, study_bundle=True, expected_sha256=expected)
    assert not output.exists()


@pytest.mark.parametrize('overlap', [' IMAGE   PIXELS rendering ', 'old validation message', 'old test message'])
def test_verified_bundle_still_rejects_all_reference_overlaps(study_inputs, tmp_path, overlap):
    bundle, *artifacts = study_inputs
    payloads = members(bundle)
    rows = [json.loads(line) for line in payloads['annotations.jsonl'].decode().split('\n') if line]
    rows[0]['text'] = overlap
    payloads['annotations.jsonl'] = ''.join(json.dumps(row) + '\n' for row in rows).encode()
    write_bundle(bundle, payloads, rehash=True)
    output = tmp_path / 'rejected.json'
    with pytest.raises(ValueError, match='overlap'):
        run(bundle, *artifacts, output, study_bundle=True)
    assert not output.exists()


def test_bundle_read_once_and_evaluated_from_the_verified_snapshot(study_inputs, tmp_path, monkeypatch):
    bundle, *artifacts = study_inputs
    original = bundle.read_bytes()
    actual_open = Path.open
    calls = []
    def open_once(path, *args, **kwargs):
        if path == bundle:
            calls.append(args)
            assert len(calls) == 1, 'The verified archive must not be reopened'
        return actual_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', open_once)
    report = run(bundle, *artifacts, tmp_path / 'report.json', study_bundle=True)
    assert len(calls) == 1
    assert report['study_bundle']['sha256'] == sha(original)
    assert report['routing']['support'] == 2


def test_bundle_report_and_inputs_are_never_overwritten(study_inputs, tmp_path):
    bundle, *artifacts = study_inputs
    output = tmp_path / 'report.json'
    output.write_bytes(b'previous report')
    with pytest.raises(FileExistsError):
        run(bundle, *artifacts, output, study_bundle=True)
    assert output.read_bytes() == b'previous report'
    for path in study_inputs:
        original = path.read_bytes()
        with pytest.raises(ValueError, match='overwrite'):
            run(bundle, *artifacts, path, study_bundle=True)
        assert path.read_bytes() == original


def test_study_cli_round_trip_usage_and_private_failure(study_inputs, tmp_path):
    bundle, model, reference, policy = study_inputs
    output = tmp_path / 'cli-report.json'
    def command(*args):
        return subprocess.run([sys.executable, '-m', 'terrymok.holdout',
                               '--model', str(model), '--reference', str(reference),
                               '--policy', str(policy), '--output', str(output), *map(str, args)],
                              capture_output=True, text=True, timeout=30, cwd=tmp_path)
    result = command('--study-bundle', bundle, '--sha256', sha(bundle.read_bytes()))
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text())
    assert json.loads(result.stdout) == report['routing']
    assert 'PRIVATE' not in result.stdout + result.stderr + output.read_text()
    assert command('--study-bundle', bundle).returncode == 1  # Exclusive report creation.
    assert command().returncode == 2
    assert command('--input', bundle, '--study-bundle', bundle).returncode == 2
    assert command('--input', bundle, '--sha256', '0' * 64).returncode == 2
    saved = output.read_bytes()
    bundle.write_bytes(b'PRIVATE corrupted archive')
    result = command('--study-bundle', bundle)
    assert result.returncode == 1
    assert not result.stdout
    assert 'Traceback' not in result.stderr and 'PRIVATE' not in result.stderr
    assert output.read_bytes() == saved


def test_expected_digest_requires_bundle_mode(study_inputs, tmp_path):
    with pytest.raises(ValueError, match='requires a study bundle'):
        run(*study_inputs, tmp_path / 'report.json', expected_sha256='0' * 64)

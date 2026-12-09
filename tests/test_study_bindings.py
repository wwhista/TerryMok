"""Preregistered artifact identities survive freeze, release and evaluation."""
import copy
import json
import subprocess
import sys

import joblib
import pytest

from test_holdout_study import study_inputs, members, write_bundle, sha
from terrymok.dual_review import initialize, vote
from terrymok.review import database, ingest
from terrymok.study import freeze, release, validate_manifest
from terrymok.verify_study import load_verified_study, verify
from terrymok.holdout import run


@pytest.fixture
def pinned_study(study_inputs, tmp_path):
    original, model, reference, policy = study_inputs
    payloads = members(original)
    plan = json.loads(payloads['study.json'])['manifest']
    plan['schema_version'] = 2
    plan['evaluation'] = {'model_sha256': sha(model.read_bytes()),
                          'prepared_data_sha256': sha(reference.read_bytes()),
                          'policy_sha256': sha(policy.read_bytes())}
    target = tmp_path / 'pinned.zip'
    with database(tmp_path / 'pinned.sqlite') as db:
        initialize(db, ['graphics', 'windows', 'mac'], ['alice', 'bob'], 'carol')
        freeze(db, plan, 'Private instructions')
        assert freeze(db, plan, 'Private instructions')
        changed = copy.deepcopy(plan)
        changed['evaluation']['policy_sha256'] = '0' * 64
        with pytest.raises(ValueError, match='immutable'):
            freeze(db, changed, 'Private instructions')
        rows = [json.loads(line) for line in payloads['annotations.jsonl'].decode().split('\n') if line]
        ingest(db, [{'text': row['text']} for row in rows])
        for index, row in enumerate(rows, 1):
            vote(db, index, 'alice', row['label'])
            vote(db, index, 'bob', row['label'])
        release(db, target)
    return (target, model, reference, policy), plan


def test_bound_release_evaluation_and_cli(pinned_study, tmp_path):
    paths, plan = pinned_study
    loaded = load_verified_study(paths[0])
    assert loaded.evaluation == plan['evaluation']
    assert set(verify(paths[0])) == {'study_id', 'rows', 'sha256', 'verified_members'}
    report = run(*paths, tmp_path / 'report.json', study_bundle=True)
    assert report['study_bundle']['evaluation'] == plan['evaluation']
    assert all(report[key] == value for key, value in plan['evaluation'].items())
    result = subprocess.run([sys.executable, '-m', 'terrymok.holdout', '--study-bundle', str(paths[0]),
                             '--model', str(paths[1]), '--reference', str(paths[2]), '--policy', str(paths[3]),
                             '--output', str(tmp_path / 'cli.json')], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == report['routing']
    assert 'Private' not in (tmp_path / 'cli.json').read_text()


@pytest.mark.parametrize('index', [1, 2, 3])
def test_artifact_change_rejected_before_deserialization(pinned_study, tmp_path, monkeypatch, index):
    paths, _ = pinned_study
    paths[index].write_bytes(paths[index].read_bytes() + b' ')
    def forbidden(*args):
        pytest.fail('A changed preregistered artifact reached deserialization')
    monkeypatch.setattr(joblib, 'load', forbidden)
    output = tmp_path / 'failed.json'
    with pytest.raises(ValueError, match='preregistered'):
        run(*paths, output, study_bundle=True)
    assert not output.exists()


@pytest.mark.parametrize('change', ['missing', 'extra', 'upper', 'short', 'bool', 'null', 'version1'])
def test_invalid_bindings_rejected_by_freeze_and_archive(pinned_study, tmp_path, change):
    paths, plan = pinned_study
    changed = copy.deepcopy(plan)
    if change == 'missing':
        del changed['evaluation']['policy_sha256']
    elif change == 'extra':
        changed['evaluation']['other'] = 'a' * 64
    elif change == 'version1':
        changed['schema_version'] = 1
    else:
        changed['evaluation']['policy_sha256'] = {'upper': 'A' * 64, 'short': 'abc', 'bool': True, 'null': None}[change]
    with pytest.raises(ValueError):
        validate_manifest(changed)
    payloads = members(paths[0])
    study = json.loads(payloads['study.json'])
    study['manifest'] = changed
    payloads['study.json'] = json.dumps(study).encode()
    bad = write_bundle(tmp_path / 'invalid.zip', payloads, rehash=True)
    with pytest.raises(ValueError):
        load_verified_study(bad)


def test_legacy_plan_cannot_be_upgraded_after_freeze(pinned_study, tmp_path):
    _, plan = pinned_study
    legacy = {key: value for key, value in plan.items() if key != 'evaluation'}
    legacy['schema_version'] = 1
    with database(tmp_path / 'legacy.sqlite') as db:
        initialize(db, ['graphics', 'windows', 'mac'], ['alice', 'bob'], 'carol')
        freeze(db, legacy, 'instructions')
        with pytest.raises(ValueError, match='immutable'):
            freeze(db, plan, 'instructions')

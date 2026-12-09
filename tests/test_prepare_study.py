import json
import subprocess
import sys

import joblib
import pytest

from test_holdout_study import study_inputs, members, sha
from terrymok.prepare_study import prepare
from terrymok.dual_review import initialize
from terrymok.review import database
from terrymok.study import freeze


@pytest.fixture
def draft_inputs(study_inputs, tmp_path):
    bundle, *artifacts = study_inputs
    draft = tmp_path / 'draft.json'
    draft.write_bytes(members(bundle)['study.json'])
    manifest = json.loads(draft.read_bytes())['manifest']
    draft.write_text(json.dumps(manifest), encoding='utf-8')
    return (draft, *artifacts)


def test_prepare_without_deserialization_then_freeze(draft_inputs, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Preparation must not deserialize artifacts')
    monkeypatch.setattr(joblib, 'load', forbidden)
    before = [path.read_bytes() for path in draft_inputs]
    output = tmp_path / 'bound.json'
    result = prepare(*draft_inputs, output)
    plan = json.loads(output.read_bytes())
    assert plan['evaluation'] == {'model_sha256': sha(before[1]),
                                 'prepared_data_sha256': sha(before[2]), 'policy_sha256': sha(before[3])}
    assert result['manifest_sha256'] == sha(output.read_bytes())
    assert 'PRIVATE' not in json.dumps(result)
    assert [path.read_bytes() for path in draft_inputs] == before
    with database(tmp_path / 'new.sqlite') as db:
        initialize(db, ['graphics', 'windows', 'mac'], ['alice', 'bob'], 'carol')
        assert freeze(db, plan, 'Instructions')['study_id'] == plan['study_id']
    with pytest.raises(FileExistsError):
        prepare(*draft_inputs, output)
    with pytest.raises(ValueError, match='bindings'):
        prepare(output, *draft_inputs[1:], tmp_path / 'repinned.json')
    for path in draft_inputs:
        with pytest.raises(ValueError, match='overwrite'):
            prepare(*draft_inputs, path)


@pytest.mark.parametrize('bad', ['model', 'reference', 'threshold', 'labels', 'rule', 'duplicate'])
def test_incompatible_policy_creates_no_draft(draft_inputs, tmp_path, bad):
    draft, model, reference, policy_path = draft_inputs
    policy = json.loads(policy_path.read_bytes())
    if bad == 'model':
        model.write_bytes(model.read_bytes() + b'changed')
    elif bad == 'reference':
        reference.write_bytes(reference.read_bytes() + b'changed')
    elif bad == 'duplicate':
        policy_path.write_text('{"labels": [], "labels": ["PRIVATE"]}')
    else:
        if bad == 'threshold':
            policy['selected']['threshold'] = True
        elif bad == 'labels':
            policy['labels'] = ['mac', 'mac', 'windows']
        else:
            policy['rule'] = 'PRIVATE invalid rule'
        policy_path.write_text(json.dumps(policy))
    output = tmp_path / 'failed.json'
    with pytest.raises(ValueError):
        prepare(*draft_inputs, output)
    assert not output.exists()


def test_cli_private_summary_and_failure(draft_inputs, tmp_path):
    draft, model, reference, policy = draft_inputs
    output = tmp_path / 'cli.json'
    command = [sys.executable, '-m', 'terrymok.prepare_study', '--manifest', str(draft),
               '--model', str(model), '--reference', str(reference), '--policy', str(policy), '--output', str(output)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['manifest_sha256'] == sha(output.read_bytes())
    assert 'PRIVATE' not in result.stdout + result.stderr
    assert not (tmp_path / 'data').exists()  # No annotation DB is created.
    original = output.read_bytes()
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert result.returncode == 1 and not result.stdout
    assert 'Traceback' not in result.stderr and 'PRIVATE' not in result.stderr
    assert output.read_bytes() == original

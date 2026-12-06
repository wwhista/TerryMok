import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from terrymok.dual_review import initialize
from terrymok.dual_review_web import create_app
from terrymok.review import database, ingest


def test_sessions_hide_answers_and_bind_identity(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with database(path) as db:
        initialize(db, ['mac', 'windows'], ['alice', 'bob'], 'carol')
        ingest(db, [{'text': '<script>not executable</script>'}])
    headers = {'X-Review-Client': 'local-ui'}
    with TestClient(create_app(path, 'alice')) as a, TestClient(create_app(path, 'bob')) as b, TestClient(create_app(path, 'carol')) as c:
        assert a.get('/').headers['cache-control'] == 'no-store'
        assert a.get('/').headers['x-frame-options'] == 'DENY'
        for route in ('/terms', '/privacy'):
            legal = a.get(route)
            assert legal.status_code == 200
            assert legal.headers['content-type'].startswith('text/html')
            assert legal.headers['cache-control'] == 'no-store'
        before = b.get('/items').json()
        assert a.post('/items/1', json={'label': 'mac'}).status_code == 403
        assert a.post('/items/1', json={'label': 'mac'}, headers={**headers, 'Origin': 'https://other.example'}).status_code == 403
        assert a.get('/items', headers={'Host': 'other.example'}).status_code == 400
        assert a.post('/items/1', json={'label': 'mac', 'reviewer': 'bob'}, headers=headers).status_code == 422
        assert a.post('/items/1', json={'label': 'mac'}, headers=headers).status_code == 200
        assert b.get('/items').json() == before
        assert a.get('/items').json()['items'] == []
        assert b.get('/items/1/history').status_code == 404
        assert b.get('/summary').status_code == 404
        assert c.get('/items').json()['items'] == []
        assert b.post('/items/1', json={'label': 'windows'}, headers=headers).status_code == 200
        assert len(c.get('/items').json()['items'][0]['votes']) == 2
        assert c.post('/items/1', json={'label': 'mac'}, headers=headers).status_code == 409
        decision = {'label': 'mac', 'reason': 'Hardware context'}
        assert c.post('/items/1', json=decision, headers=headers).status_code == 200
        assert c.post('/items/1', json=decision, headers=headers).status_code == 409
        assert c.get('/items').json()['items'] == []
    with pytest.raises(ValueError):
        create_app(path, 'stranger')


def test_cli_initialization_and_empty_export(tmp_path):
    path = tmp_path / 'queue.sqlite'
    labels = tmp_path / 'labels.json'
    labels.write_text(json.dumps(['mac', 'windows']))
    prefix = [sys.executable, '-m', 'terrymok.dual_review', '--db', str(path)]
    result = subprocess.run(prefix + ['init', '--labels', str(labels), '--reviewers', 'alice', 'bob', '--adjudicator', 'carol'], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    result = subprocess.run(prefix + ['summary'], capture_output=True, text=True)
    assert result.returncode == 0
    assert json.loads(result.stdout)['initial_agreement_fraction'] is None
    output = tmp_path / 'empty.jsonl'
    result = subprocess.run(prefix + ['export', '--output', str(output)], capture_output=True, text=True)
    assert result.returncode == 1
    assert not output.exists()

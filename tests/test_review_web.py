import pytest
from fastapi.testclient import TestClient
from terrymok.review import database, ingest, annotate
from terrymok.review_web import create_app


def test_web_workflow_and_conflict(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with database(path) as db:
        ingest(db, [{'text':'<script>untrusted</script>'}])
    with TestClient(create_app(path, ['mac','windows'])) as client:
        assert client.get('/').headers['cache-control'] == 'no-store'
        for route in ('/terms', '/privacy'):
            legal = client.get(route)
            assert legal.status_code == 200
            assert legal.headers['content-type'].startswith('text/html')
            assert legal.headers['cache-control'] == 'no-store'
        item = client.get('/items').json()['items'][0]
        assert item['revision'] == 0
        decision = {'revision':0,'label':'mac','reviewer':'a'}
        assert client.post('/items/1',json=decision).status_code == 403
        headers = {'X-Review-Client':'local-ui'}
        assert client.post('/items/1',json=decision,headers={**headers,'Origin':'https://elsewhere.test'}).status_code == 403
        assert client.post('/items/1',json=decision,headers=headers).status_code == 200
        assert client.post('/items/1',json=decision,headers=headers).status_code == 409
        assert client.get('/items').json()['items'] == []
        assert client.get('/items?completed=true').json()['items'][0]['label'] == 'mac'
        assert len(client.get('/items/1/history').json()) == 1
        decision.update(revision=1,label='windows')
        assert client.post('/items/1',json=decision,headers=headers).status_code == 200
        assert len(client.get('/items/1/history').json()) == 2
        assert client.get('/items',headers={'Host':'evil.test'}).status_code == 400
    with pytest.raises(ValueError):
        create_app(path,['other'])
    with database(path) as db:
        with pytest.raises(ValueError):
            annotate(db,1,2,'other','b',['other'])
        assert db.execute('SELECT revision FROM items').fetchone()[0] == 2


def test_pagination(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with database(path) as db:
        ingest(db,[{'text':f'message {i}'} for i in range(25)])
    with TestClient(create_app(path,['mac'])) as client:
        first = client.get('/items').json()
        assert len(first['items']) == 20
        assert len(client.get('/items?after=20').json()['items']) == 5
        assert first['counts']['pending'] == 25

import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from terrymok.review import annotate, database, export, ingest, pending


def test_persistent_workflow_corrections_and_export(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with database(path) as db:
        assert ingest(db, [{'text':'First message'}, {'text':' FIRST   MESSAGE '}, {'text':'Second message'}]) == {'inserted':2, 'duplicates':1}
        assert len(pending(db)) == 2
        annotate(db, 1, 0, 'mac', 'reviewer-a', ['mac','windows'])
    with database(path) as db:
        assert [x['id'] for x in pending(db)] == [2]
        with pytest.raises(ValueError):
            annotate(db, 1, 0, 'windows', 'reviewer-b', ['mac','windows'])
        annotate(db, 1, 1, 'windows', 'reviewer-b', ['mac','windows'])
        assert db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 2
        output = tmp_path / 'annotated.jsonl'
        assert export(db, output)['exported'] == 1
        assert json.loads(output.read_text()) == {'text':'First message','label':'windows'}
        with pytest.raises(FileExistsError):
            export(db, output)


def test_import_is_atomic_and_invalid_labels_do_not_change_queue(tmp_path):
    with database(tmp_path / 'queue.sqlite') as db:
        with pytest.raises(ValueError):
            ingest(db, [{'text':'good'}, {'text':' '}])
        assert pending(db) == []
        ingest(db, [{'text':'good'}])
        with pytest.raises(ValueError):
            annotate(db, 1, 0, 'unknown', 'reviewer', ['mac'])
        assert pending(db)[0]['revision'] == 0
        assert db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 0
        with pytest.raises(ValueError):
            export(db, tmp_path / 'empty.jsonl')
        assert not (tmp_path / 'empty.jsonl').exists()


def test_concurrent_reviewers_cannot_overwrite_each_other(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with database(path) as db:
        ingest(db, [{'text':'question'}])
    def review(name):
        with database(path) as db:
            try:
                annotate(db, 1, 0, name, name, ['mac','windows'])
                return True
            except ValueError:
                return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(review, ['mac','windows'])) == [False, True]
    with database(path) as db:
        assert db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 1


def test_cli_round_trip(tmp_path):
    import subprocess
    import sys
    db = tmp_path / 'queue.sqlite'
    source = tmp_path / 'input.jsonl'
    labels = tmp_path / 'labels.json'
    output = tmp_path / 'out.jsonl'
    source.write_text(json.dumps({'text':'Mac memory question'}))
    labels.write_text(json.dumps(['mac','windows']))
    def command(*args):
        return subprocess.run([sys.executable, '-m', 'terrymok.review', '--db', str(db), *map(str,args)], capture_output=True, text=True)
    assert command('import','--input',source).returncode == 0
    assert json.loads(command('pending').stdout)[0]['revision'] == 0
    assert command('label','--id',1,'--revision',0,'--category','mac','--reviewer','a','--labels',labels).returncode == 0
    assert command('label','--id',1,'--revision',0,'--category','windows','--reviewer','b','--labels',labels).returncode == 1
    assert command('export','--output',output).returncode == 0
    assert json.loads(output.read_text())['label'] == 'mac'

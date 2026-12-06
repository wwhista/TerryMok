import hashlib
import json
import subprocess
import sys

from terrymok.dual_review import initialize, vote
from terrymok.review import database, ingest
from terrymok.study import freeze, release


def test_verification_cli_is_read_only_and_private(tmp_path):
    db_path = tmp_path / 'queue.sqlite'
    archive_path = tmp_path / 'bundle.zip'
    with database(db_path) as db:
        initialize(db, ['mac'], ['alice', 'bob'], 'carol')
        freeze(db, {'schema_version': 1, 'study_id': 'synthetic-cli',
                    'source': 'Private synthetic source', 'collection_period': 'No real collection',
                    'sampling_protocol': 'One software-test example', 'annotation_version': 'test-v1',
                    'expected_rows': 1}, 'Private annotation instructions')
        ingest(db, [{'text': 'Private synthetic message'}])
        vote(db, 1, 'alice', 'mac')
        vote(db, 1, 'bob', 'mac')
        release(db, archive_path)
    snapshot = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    def command(*args):
        return subprocess.run([sys.executable, '-m', 'terrymok.verify_study', *map(str, args)],
                              capture_output=True, text=True, timeout=30, cwd=tmp_path)
    result = command('--input', archive_path, '--sha256', hashlib.sha256(archive_path.read_bytes()).hexdigest())
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['verified_members'] == 4
    assert json.loads(result.stdout)['rows'] == 1
    assert 'Private' not in result.stdout + result.stderr
    result = command('--input', archive_path, '--sha256', '0' * 64)
    assert result.returncode == 1
    assert not result.stdout
    assert 'Private' not in result.stderr
    assert command('--input', archive_path, '--sha256', 'invalid').returncode == 1
    assert command().returncode == 2
    assert snapshot == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    invalid = tmp_path / 'invalid.zip'
    invalid.write_bytes(b'Private malformed archive')
    result = command('--input', invalid)
    assert result.returncode == 1
    assert 'Private' not in result.stderr

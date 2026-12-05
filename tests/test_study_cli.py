import hashlib
import json
import subprocess
import sys
import zipfile

from terrymok.dual_review import initialize, vote
from terrymok.review import database, ingest


def test_study_cli_round_trip_and_private_failures(tmp_path):
    db_path = tmp_path / 'queue.sqlite'
    with database(db_path) as db:
        initialize(db, ['mac', 'windows'], ['alice', 'bob'], 'carol')
    plan = tmp_path / 'study.json'
    instructions = tmp_path / 'instructions.md'
    output = tmp_path / 'release.zip'
    manifest = {'schema_version': 1, 'study_id': 'synthetic-cli', 'source': 'Synthetic test fixture only',
                'collection_period': 'No real collection', 'sampling_protocol': 'One offline test message',
                'annotation_version': 'fixture-v1', 'expected_rows': 1}
    plan.write_text(json.dumps(manifest), encoding='utf-8')
    instructions.write_bytes('Choose the named computer family.\r\nUnicode: café\r\n'.encode('utf-8'))
    def command(*args):
        return subprocess.run([sys.executable, '-m', 'terrymok.study', '--db', str(db_path), *map(str, args)],
                              capture_output=True, text=True, timeout=30)
    result = command('freeze', '--manifest', plan, '--instructions', instructions)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['instructions_sha256'] == hashlib.sha256(instructions.read_bytes()).hexdigest()
    result = command('release', '--output', output)
    assert result.returncode == 1
    assert not output.exists()
    with database(db_path) as db:
        ingest(db, [{'text': 'Private synthetic Macintosh message'}])
        vote(db, 1, 'alice', 'mac')
        vote(db, 1, 'bob', 'mac')
    result = command('release', '--output', output)
    assert result.returncode == 0, result.stderr
    assert 'Private synthetic' not in result.stdout
    assert json.loads(result.stdout)['sha256'] == hashlib.sha256(output.read_bytes()).hexdigest()
    with zipfile.ZipFile(output) as archive:
        assert archive.read('instructions.md') == instructions.read_bytes()
        assert json.loads(archive.read('annotations.jsonl'))['label'] == 'mac'
    original = output.read_bytes()
    assert command('release', '--output', output).returncode == 1
    assert output.read_bytes() == original
    plan.write_text('{"source":"Private source","source":"ambiguous"}')
    result = command('freeze', '--manifest', plan, '--instructions', instructions)
    assert result.returncode == 1
    assert 'Private source' not in result.stderr

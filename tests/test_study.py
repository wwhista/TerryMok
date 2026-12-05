import hashlib
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from terrymok.dual_review import initialize, resolve, vote
from terrymok.review import database, ingest
from terrymok.study import freeze, release


@pytest.fixture
def manifest():
    return {'schema_version': 1, 'study_id': 'study-2026',
            'source': 'Permitted synthetic fixtures for software tests only',
            'collection_period': '2026-12-05', 'sampling_protocol': 'Two fixed examples',
            'annotation_version': 'v1', 'expected_rows': 2}


@pytest.fixture
def queue(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with database(path) as db:
        initialize(db, ['mac', 'windows'], ['alice', 'bob'], 'carol')
    return path


def test_release_bytes_provenance_and_reproducibility(queue, manifest, tmp_path):
    instructions = '# Проверка 🧪\r\nRead independently.\r\n'
    with database(queue) as db:
        frozen = freeze(db, manifest, instructions)
        assert frozen['instructions_sha256'] == hashlib.sha256(instructions.encode()).hexdigest()
        ingest(db, [{'text': 'Первый пример 🧪'}, {'text': 'Second example'}])
        vote(db, 1, 'alice', 'mac')
        vote(db, 1, 'bob', 'mac')
        vote(db, 2, 'alice', 'mac')
        vote(db, 2, 'bob', 'windows')
        resolve(db, 2, 'carol', 'windows', 'Private resolution explanation')
    output = tmp_path / 'study.zip'
    repeated = tmp_path / 'repeat.zip'
    with database(queue) as db:
        assert freeze(db, dict(reversed(list(manifest.items()))), instructions) == frozen
        result = release(db, output)
        assert release(db, repeated) == result
        before = output.read_bytes()
        with pytest.raises(FileExistsError):
            release(db, output)
        assert output.read_bytes() == before
    assert repeated.read_bytes() == before
    assert result == {'study_id': 'study-2026', 'rows': 2,
                      'sha256': hashlib.sha256(before).hexdigest()}
    with zipfile.ZipFile(output) as archive:
        assert set(archive.namelist()) == {'annotations.jsonl', 'study.json', 'instructions.md', 'receipt.json'}
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())
        assert archive.read('instructions.md') == instructions.encode('utf-8')
        plan = json.loads(archive.read('study.json'))
        assert plan['manifest'] == manifest
        assert plan['frozen_at'] == frozen['frozen_at']
        assert plan['instructions_sha256'] == frozen['instructions_sha256']
        rows = [json.loads(line) for line in archive.read('annotations.jsonl').decode().splitlines()]
        assert rows == [{'text': 'Первый пример 🧪', 'label': 'mac'},
                        {'text': 'Second example', 'label': 'windows'}]
        receipt = json.loads(archive.read('receipt.json'))
        assert receipt['row_count'] == 2
        assert receipt['agreed_rows'] == 1 and receipt['adjudicated_rows'] == 1
        assert receipt['labels'] == ['mac', 'windows']
        assert set(receipt['members']) == {'annotations.jsonl', 'study.json', 'instructions.md'}
        for name, metadata in receipt['members'].items():
            payload = archive.read(name)
            assert metadata == {'sha256': hashlib.sha256(payload).hexdigest(), 'bytes': len(payload)}
        combined = b'\n'.join(archive.read(name) for name in archive.namelist())
        for private in [b'alice', b'bob', b'carol', b'Private resolution explanation', str(queue).encode()]:
            assert private not in combined


def test_release_requires_all_planned_rows_and_resolved_disagreements(queue, manifest, tmp_path):
    output = tmp_path / 'not-ready.zip'
    with database(queue) as db:
        def rejected():
            with pytest.raises(ValueError):
                release(db, output)
            assert not output.exists()
        rejected()  # No preregistration.
        freeze(db, manifest, 'Instructions')
        rejected()  # Empty queue.
        ingest(db, [{'text': 'First'}])
        vote(db, 1, 'alice', 'mac')
        vote(db, 1, 'bob', 'mac')
        rejected()  # Finalized, but less than the planned sample.
        ingest(db, [{'text': 'Second'}])
        rejected()  # Planned sample has unreviewed content.
        vote(db, 2, 'alice', 'mac')
        rejected()  # Single vote is not final.
        vote(db, 2, 'bob', 'windows')
        rejected()  # Both votes exist but disagree.
        resolve(db, 2, 'carol', 'windows', 'Evidence supports Windows')
        assert release(db, output)['rows'] == 2


@pytest.mark.parametrize('field,value', [
    ('schema_version', True), ('schema_version', 2),
    ('expected_rows', True), ('expected_rows', 0), ('expected_rows', 100001),
    ('expected_rows', 2.0), ('expected_rows', '2'),
    ('study_id', '../study'), ('study_id', 'UPPER'), ('study_id', ''),
    ('source', '   '), ('source', 'x' * 4001),
    ('sampling_protocol', []), ('collection_period', None), ('annotation_version', ''),
])
def test_invalid_manifest_is_not_stored(queue, manifest, field, value):
    with database(queue) as db:
        with pytest.raises(ValueError):
            freeze(db, {**manifest, field: value}, 'Instructions')
        assert db.execute("SELECT 1 FROM metadata WHERE key='annotation_study'").fetchone() is None


@pytest.mark.parametrize('instructions', ['', '  ', None, 'x' * 100001])
def test_invalid_instructions_rejected(queue, manifest, instructions):
    with database(queue) as db:
        with pytest.raises(ValueError):
            freeze(db, manifest, instructions)


def test_manifest_shape_and_immutability(queue, manifest):
    with database(queue) as db:
        for malformed in [[], {**manifest, 'unexpected': 'extra'},
                          {key: value for key, value in manifest.items() if key != 'source'}]:
            with pytest.raises(ValueError):
                freeze(db, malformed, 'Instructions')
        original = freeze(db, manifest, 'Instructions')
        for changed, instructions in [({**manifest, 'source': 'Changed source'}, 'Instructions'),
                                      (manifest, 'Changed instructions')]:
            with pytest.raises(ValueError):
                freeze(db, changed, instructions)
        assert freeze(db, manifest, 'Instructions') == original


def test_fresh_initialized_queue_required(queue, manifest, tmp_path):
    with database(tmp_path / 'single.sqlite') as db:
        with pytest.raises(ValueError):
            freeze(db, manifest, 'Instructions')
    with database(queue) as db:
        ingest(db, [{'text': 'Already imported'}])
        with pytest.raises(ValueError):
            freeze(db, manifest, 'Instructions')
        assert db.execute("SELECT 1 FROM metadata WHERE key='annotation_study'").fetchone() is None


def test_import_cap_counts_unique_messages_and_rolls_back_whole_batch(queue, manifest):
    with database(queue) as db:
        freeze(db, manifest, 'Instructions')
        assert ingest(db, [{'text': 'First'}, {'text': ' FIRST '}]) == {'inserted': 1, 'duplicates': 1}
        with pytest.raises(ValueError):
            ingest(db, [{'text': 'Second'}, {'text': 'Third'}])
        assert [row[0] for row in db.execute('SELECT text FROM items')] == ['First']
        assert ingest(db, [{'text': 'Second'}])['inserted'] == 1
        assert ingest(db, [{'text': ' FIRST '}, {'text': 'SECOND'}]) == {'inserted': 0, 'duplicates': 2}
        assert db.execute('SELECT COUNT(*) FROM items').fetchone()[0] == 2


def test_concurrent_imports_cannot_exceed_frozen_count(queue, manifest):
    with database(queue) as db:
        freeze(db, {**manifest, 'expected_rows': 1}, 'Instructions')
    barrier = Barrier(2)
    def submit(text):
        with database(queue) as db:
            barrier.wait(timeout=10)
            try:
                ingest(db, [{'text': text}])
                return True
            except ValueError:
                return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, ['First', 'Second'])) == [False, True]
    with database(queue) as db:
        assert db.execute('SELECT COUNT(*) FROM items').fetchone()[0] == 1


def test_corrupt_instruction_digest_prevents_release(queue, manifest, tmp_path):
    with database(queue) as db:
        freeze(db, manifest, 'Instructions')
        with db:
            row = db.execute("SELECT value FROM metadata WHERE key='annotation_study'").fetchone()
            stored = json.loads(row[0])
            stored['instructions'] = 'Changed outside application'
            db.execute("UPDATE metadata SET value=? WHERE key='annotation_study'", (json.dumps(stored),))
        output = tmp_path / 'corrupt.zip'
        with pytest.raises(ValueError, match='checksum'):
            release(db, output)
        assert not output.exists()

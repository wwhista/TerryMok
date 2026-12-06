import hashlib
import json
import stat
import struct
import zipfile

import pytest

from terrymok import verify_study
from terrymok.dual_review import initialize, resolve, vote
from terrymok.review import database, ingest
from terrymok.study import freeze, release


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode('utf-8')


@pytest.fixture
def bundle(tmp_path):
    path = tmp_path / 'original.zip'
    manifest = {'schema_version': 1, 'study_id': 'verify-study',
                'source': 'Synthetic software fixture', 'collection_period': '2026-12-06',
                'sampling_protocol': 'Two fixtures', 'annotation_version': 'v1', 'expected_rows': 2}
    with database(tmp_path / 'queue.sqlite') as db:
        initialize(db, ['mac', 'windows'], ['alice', 'bob'], 'carol')
        freeze(db, manifest, '# Проверка 🧪\r\nIndependent labels.\r\n')
        ingest(db, [{'text': 'Первый\u2028пример 🧪'}, {'text': 'Second example'}])
        vote(db, 1, 'alice', 'mac')
        vote(db, 1, 'bob', 'mac')
        vote(db, 2, 'alice', 'mac')
        vote(db, 2, 'bob', 'windows')
        resolve(db, 2, 'carol', 'windows', 'Private rationale')
        release(db, path)
    return path


def payloads(path):
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def rehash(members):
    receipt = json.loads(members['receipt.json'])
    receipt['members'] = {
        name: {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
        for name, content in members.items() if name != 'receipt.json'
    }
    members['receipt.json'] = encoded(receipt)


def rewrite(path, members, *, compression=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(path, 'w', compression=compression) as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return path


def test_actual_release_unicode_pin_and_no_writes(bundle, monkeypatch):
    original = bundle.read_bytes()
    before = {path.name: path.read_bytes() for path in bundle.parent.iterdir()}
    def forbidden(*args, **kwargs):
        pytest.fail('Verifier must not extract files')
    monkeypatch.setattr(zipfile.ZipFile, 'extract', forbidden)
    monkeypatch.setattr(zipfile.ZipFile, 'extractall', forbidden)
    digest = hashlib.sha256(original).hexdigest()
    assert verify_study.verify(bundle, digest) == {
        'study_id': 'verify-study', 'rows': 2, 'sha256': digest, 'verified_members': 4}
    assert verify_study.verify(bundle)['rows'] == 2
    assert {path.name: path.read_bytes() for path in bundle.parent.iterdir()} == before


@pytest.mark.parametrize('pin', ['0' * 64, 'ABCDEF' * 10 + 'ABCD', '', 'bad', True])
def test_invalid_or_mismatched_pin_rejected(bundle, pin):
    with pytest.raises(ValueError):
        verify_study.verify(bundle, pin)


def test_content_change_without_rehash_rejected(bundle, tmp_path):
    members = payloads(bundle)
    members['annotations.jsonl'] = members['annotations.jsonl'].replace(b'Second', b'Changed')
    with pytest.raises(ValueError):
        verify_study.verify(rewrite(tmp_path / 'changed.zip', members))


def test_consistent_rewrite_requires_trusted_pin_to_detect(bundle, tmp_path):
    original_digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    members = payloads(bundle)
    rows = [json.loads(line) for line in members['annotations.jsonl'].decode().split('\n') if line]
    rows[0]['label'] = 'windows'
    members['annotations.jsonl'] = b'\n'.join(encoded(row) for row in rows) + b'\n'
    rehash(members)
    changed = rewrite(tmp_path / 'consistent-rewrite.zip', members)
    assert verify_study.verify(changed)['rows'] == 2
    with pytest.raises(ValueError):
        verify_study.verify(changed, original_digest)


@pytest.mark.parametrize('change', ['missing_key', 'extra_key', 'bool_bytes', 'invalid_hash', 'wrong_hash'])
def test_receipt_member_contract(bundle, tmp_path, change):
    members = payloads(bundle)
    receipt = json.loads(members['receipt.json'])
    if change == 'missing_key':
        del receipt['members']['instructions.md']
    elif change == 'extra_key':
        receipt['members']['receipt.json'] = {'bytes': 1, 'sha256': '0' * 64}
    elif change == 'bool_bytes':
        receipt['members']['instructions.md']['bytes'] = True
    elif change == 'invalid_hash':
        receipt['members']['instructions.md']['sha256'] = 'not-a-digest'
    else:
        receipt['members']['instructions.md']['sha256'] = '0' * 64
    members['receipt.json'] = encoded(receipt)
    with pytest.raises(ValueError):
        verify_study.verify(rewrite(tmp_path / 'bad-member-receipt.zip', members))


@pytest.mark.parametrize('field,value', [
    ('schema_version', True), ('row_count', True), ('agreed_rows', True),
    ('adjudicated_rows', True), ('row_count', 3), ('agreed_rows', -1),
    ('adjudicated_rows', 0), ('study_id', 'other-study'),
    ('labels', ['mac', 'mac']), ('labels', ['mac', ' ']), ('labels', ['mac', 2]),
])
def test_receipt_semantics_rejected(bundle, tmp_path, field, value):
    members = payloads(bundle)
    receipt = json.loads(members['receipt.json'])
    receipt[field] = value
    members['receipt.json'] = encoded(receipt)
    with pytest.raises(ValueError):
        verify_study.verify(rewrite(tmp_path / 'bad-receipt.zip', members))


@pytest.mark.parametrize('change', ['duplicate', 'unknown_label', 'blank_text', 'extra_field', 'blank_row'])
def test_rehashed_invalid_rows_rejected(bundle, tmp_path, change):
    members = payloads(bundle)
    rows = [json.loads(line) for line in members['annotations.jsonl'].decode().split('\n') if line]
    if change == 'duplicate':
        rows[1]['text'] = '  ПЕРВЫЙ  ПРИМЕР 🧪 '
    elif change == 'unknown_label':
        rows[1]['label'] = 'other'
    elif change == 'blank_text':
        rows[1]['text'] = '  '
    elif change == 'extra_field':
        rows[1]['reviewer'] = 'alice'
    members['annotations.jsonl'] = b'\n'.join(encoded(row) for row in rows) + b'\n'
    if change == 'blank_row':
        members['annotations.jsonl'] += b'\n'
    rehash(members)
    with pytest.raises(ValueError):
        verify_study.verify(rewrite(tmp_path / 'bad-rows.zip', members))


@pytest.mark.parametrize('change', ['naive_time', 'bad_time', 'manifest_bool', 'extra_field', 'instruction_digest'])
def test_rehashed_invalid_study_rejected(bundle, tmp_path, change):
    members = payloads(bundle)
    study = json.loads(members['study.json'])
    if change == 'naive_time':
        study['frozen_at'] = '2026-12-06T12:00:00'
    elif change == 'bad_time':
        study['frozen_at'] = 'yesterday'
    elif change == 'manifest_bool':
        study['manifest']['expected_rows'] = True
    elif change == 'extra_field':
        study['extra'] = 'unexpected'
    else:
        study['instructions_sha256'] = '0' * 64
    members['study.json'] = encoded(study)
    rehash(members)
    with pytest.raises(ValueError):
        verify_study.verify(rewrite(tmp_path / 'bad-study.zip', members))


@pytest.mark.parametrize('change', ['duplicate_json_key', 'nan', 'utf16', 'invalid_utf8'])
def test_strict_json_and_utf8(bundle, tmp_path, change):
    members = payloads(bundle)
    receipt = members['receipt.json']
    if change == 'duplicate_json_key':
        members['receipt.json'] = b'{"schema_version":1,' + receipt[1:]
    elif change == 'nan':
        parsed = json.loads(receipt)
        parsed['row_count'] = float('nan')
        members['receipt.json'] = json.dumps(parsed).encode()
    elif change == 'utf16':
        members['receipt.json'] = receipt.decode().encode('utf-16')
    else:
        members['receipt.json'] = b'\xff'
    with pytest.raises(ValueError):
        verify_study.verify(rewrite(tmp_path / 'bad-json.zip', members))


@pytest.mark.parametrize('change', ['missing', 'extra', 'duplicate', 'traversal', 'directory', 'symlink'])
def test_archive_structure_rejected(bundle, tmp_path, change):
    members = payloads(bundle)
    target = tmp_path / 'structure.zip'
    if change == 'missing':
        del members['instructions.md']
    elif change == 'extra':
        members['unexpected.txt'] = b'extra'
    elif change == 'traversal':
        members['../instructions.md'] = members.pop('instructions.md')
    elif change == 'directory':
        members['instructions.md/'] = members.pop('instructions.md')
    if change == 'symlink':
        with zipfile.ZipFile(target, 'w') as archive:
            for name, content in members.items():
                info = zipfile.ZipInfo(name)
                if name == 'instructions.md':
                    info.create_system = 3
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, content)
    else:
        rewrite(target, members)
    if change == 'duplicate':
        with pytest.warns(UserWarning, match='Duplicate name'):
            with zipfile.ZipFile(target, 'a') as archive:
                archive.writestr('receipt.json', members['receipt.json'])
    with pytest.raises(ValueError):
        verify_study.verify(target)


def test_encrypted_flag_rejected(bundle, tmp_path):
    raw = bytearray(bundle.read_bytes())
    for signature, flag_offset in [(b'PK\x03\x04', 6), (b'PK\x01\x02', 8)]:
        start = raw.index(signature)
        flags = struct.unpack_from('<H', raw, start + flag_offset)[0]
        struct.pack_into('<H', raw, start + flag_offset, flags | 1)
    target = tmp_path / 'encrypted.zip'
    target.write_bytes(raw)
    with pytest.raises(ValueError):
        verify_study.verify(target)


@pytest.mark.parametrize('limit', ['archive', 'aggregate', 'member'])
def test_small_injected_resource_limits(bundle, monkeypatch, limit):
    members = payloads(bundle)
    if limit == 'archive':
        monkeypatch.setattr(verify_study, 'MAX_ARCHIVE_BYTES', len(bundle.read_bytes()) - 1)
    elif limit == 'aggregate':
        monkeypatch.setattr(verify_study, 'MAX_UNCOMPRESSED_BYTES', sum(map(len, members.values())) - 1)
    else:
        monkeypatch.setitem(verify_study.MEMBER_LIMITS, 'instructions.md', len(members['instructions.md']) - 1)
    with pytest.raises(ValueError):
        verify_study.verify(bundle)


def test_stored_compression_supported_and_other_compression_rejected(bundle, tmp_path):
    members = payloads(bundle)
    stored = rewrite(tmp_path / 'stored.zip', members, compression=zipfile.ZIP_STORED)
    assert verify_study.verify(stored)['rows'] == 2
    unsupported = rewrite(tmp_path / 'bzip.zip', members, compression=zipfile.ZIP_BZIP2)
    with pytest.raises(ValueError):
        verify_study.verify(unsupported)


def test_truncated_zip_rejected(bundle, tmp_path):
    target = tmp_path / 'truncated.zip'
    target.write_bytes(bundle.read_bytes()[:30])
    with pytest.raises(zipfile.BadZipFile):
        verify_study.verify(target)

"""Freeze an annotation study before import and package a completed local dataset."""
import argparse
import hashlib
import io
import json
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

from terrymok.dual_review import finalized_rows, now, settings
from terrymok.holdout import strict_json
from terrymok.review import database

FIELDS = {'schema_version', 'study_id', 'source', 'collection_period',
          'sampling_protocol', 'annotation_version', 'expected_rows'}
EVALUATION_FIELDS = {'model_sha256', 'policy_sha256', 'prepared_data_sha256'}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf-8')


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError('Manifest must be an object')
    version = manifest.get('schema_version')
    if type(version) is not int or version not in (1, 2):
        raise ValueError('Unsupported study schema')
    if set(manifest) != FIELDS | ({'evaluation'} if version == 2 else set()):
        raise ValueError('Manifest must contain exactly the documented fields')
    if version == 2:
        evaluation = manifest['evaluation']
        if (not isinstance(evaluation, dict) or set(evaluation) != EVALUATION_FIELDS
                or any(not isinstance(value, str) or re.fullmatch(r'[0-9a-f]{64}', value) is None
                       for value in evaluation.values())):
            raise ValueError('Evaluation requires exact lowercase SHA-256 artifact digests')
    if (type(manifest['expected_rows']) is not int
            or not 1 <= manifest['expected_rows'] <= 100000):
        raise ValueError('Study size must be an integer from 1 to 100000')
    if (not isinstance(manifest['study_id'], str)
            or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', manifest['study_id'])):
        raise ValueError('Invalid study identifier')
    for field in ('source', 'collection_period', 'sampling_protocol', 'annotation_version'):
        value = manifest[field]
        if not isinstance(value, str) or not value.strip() or len(value) > 4000:
            raise ValueError('Study descriptions must be nonblank strings of at most 4000 characters')


def freeze(db, manifest, instructions):
    validate_manifest(manifest)
    if not isinstance(instructions, str) or not instructions.strip() or len(instructions) > 100000:
        raise ValueError('Nonblank annotation instructions of at most 100000 characters required')
    instruction_digest = digest(instructions.encode('utf-8'))
    with db:
        db.execute('BEGIN IMMEDIATE')
        settings(db)
        existing = db.execute("SELECT value FROM metadata WHERE key='annotation_study'").fetchone()
        if existing:
            stored = json.loads(existing[0])
            if stored['manifest'] != manifest or stored['instructions'] != instructions:
                raise ValueError('Study plan and instructions are immutable')
            return {'study_id': manifest['study_id'], 'frozen_at': stored['frozen_at'],
                    'instructions_sha256': stored['instructions_sha256']}
        if (db.execute('SELECT COUNT(*) FROM items').fetchone()[0]
                or db.execute('SELECT COUNT(*) FROM votes').fetchone()[0]
                or db.execute('SELECT COUNT(*) FROM resolutions').fetchone()[0]):
            raise ValueError('Freeze a study before importing or annotating messages')
        stored = {'manifest': manifest, 'instructions': instructions,
                  'instructions_sha256': instruction_digest, 'frozen_at': now()}
        db.execute('INSERT INTO metadata(key,value) VALUES (?,?)',
                   ('annotation_study', json.dumps(stored, ensure_ascii=False, allow_nan=False)))
    return {'study_id': manifest['study_id'], 'frozen_at': stored['frozen_at'],
            'instructions_sha256': instruction_digest}


def release(db, path):
    # All membership, labels and counts come from the same SQLite snapshot.
    with db:
        db.execute('BEGIN')
        config = settings(db)
        row = db.execute("SELECT value FROM metadata WHERE key='annotation_study'").fetchone()
        if row is None:
            raise ValueError('A preregistered study is required')
        study = json.loads(row[0])
        validate_manifest(study['manifest'])
        instructions = study['instructions'].encode('utf-8')
        if digest(instructions) != study['instructions_sha256']:
            raise ValueError('Stored instruction checksum mismatch')
        total = db.execute('SELECT COUNT(*) FROM items').fetchone()[0]
        rows = finalized_rows(db)
        if not total or total != study['manifest']['expected_rows'] or len(rows) != total:
            raise ValueError('Every planned row must be present and finalized')
        resolved = db.execute('SELECT COUNT(*) FROM resolutions').fetchone()[0]
    payloads = {
        'annotations.jsonl': ''.join(json.dumps(dict(r), ensure_ascii=False) + '\n' for r in rows).encode('utf-8'),
        'instructions.md': instructions,
        'study.json': json_bytes({k: v for k, v in study.items() if k != 'instructions'}),
    }
    receipt = {'schema_version': 1, 'study_id': study['manifest']['study_id'],
               'labels': config['labels'], 'row_count': total,
               'agreed_rows': total - resolved, 'adjudicated_rows': resolved,
               'members': {name: {'sha256': digest(content), 'bytes': len(content)}
                           for name, content in payloads.items()}}
    payloads['receipt.json'] = json_bytes(receipt)
    # Build fully before opening the destination. Fixed metadata gives repeatable bytes.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in payloads.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    content = buffer.getvalue()
    with Path(path).open('xb') as stream:
        stream.write(content)
    return {'study_id': receipt['study_id'], 'rows': total, 'sha256': digest(content)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('data/dual-review.sqlite'))
    commands = parser.add_subparsers(dest='command', required=True)
    plan = commands.add_parser('freeze')
    plan.add_argument('--manifest', required=True, type=Path)
    plan.add_argument('--instructions', required=True, type=Path)
    commands.add_parser('release').add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        with database(args.db) as db:
            if args.command == 'freeze':
                # Preserve the exact UTF-8 bytes (including line endings) for hashing.
                result = freeze(db, strict_json(args.manifest.read_bytes()),
                                args.instructions.read_bytes().decode('utf-8'))
            else:
                result = release(db, args.output)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        print(f'Annotation study failed ({type(error).__name__})', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

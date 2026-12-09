"""Verify a transferred annotation study without extracting or evaluating it."""
import argparse
import io
import re
import stat
import sys
import zipfile
import zlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from terrymok.audit import fingerprint
from terrymok.holdout import strict_json
from terrymok.study import digest, validate_manifest

MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
MEMBER_LIMITS = {'annotations.jsonl': MAX_UNCOMPRESSED_BYTES,
                 'instructions.md': 400 * 1024,
                 'study.json': 128 * 1024, 'receipt.json': 128 * 1024}


@dataclass(frozen=True)
class VerifiedStudy:
    """Validated records and provenance from one bounded archive read."""

    records: list[dict] = field(repr=False)
    labels: list[str]
    annotations_sha256: str
    provenance: dict
    evaluation: dict | None = None


def require(condition):
    if not condition:
        raise ValueError('Invalid study bundle')


def keys(value, expected):
    require(isinstance(value, dict) and set(value) == set(expected))


def sha256_string(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def load_members(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == len(MEMBER_LIMITS))
        require({entry.filename for entry in entries} == set(MEMBER_LIMITS))
        require(sum(entry.file_size for entry in entries) <= MAX_UNCOMPRESSED_BYTES)
        for entry in entries:
            require(entry.filename == entry.orig_filename and not entry.is_dir())
            require(stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG))
            require(not (entry.external_attr & 0x10) and not (entry.flag_bits & 1))
            require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
            require(0 <= entry.file_size <= MEMBER_LIMITS[entry.filename])
        payloads = {}
        for entry in entries:
            with archive.open(entry) as stream:
                payload = stream.read(MEMBER_LIMITS[entry.filename] + 1)
            require(len(payload) == entry.file_size and len(payload) <= MEMBER_LIMITS[entry.filename])
            payloads[entry.filename] = payload
    require(sum(map(len, payloads.values())) <= MAX_UNCOMPRESSED_BYTES)
    return payloads


def load_verified_study(path, expected_sha256=None) -> VerifiedStudy:
    """Return records from the verified bytes without extracting or reopening."""
    if expected_sha256 is not None:
        require(sha256_string(expected_sha256))
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_ARCHIVE_BYTES + 1)
    require(len(raw) <= MAX_ARCHIVE_BYTES)
    archive_digest = digest(raw)
    require(expected_sha256 is None or expected_sha256 == archive_digest)
    payloads = load_members(raw)
    study = strict_json(payloads['study.json'].decode('utf-8'))
    receipt = strict_json(payloads['receipt.json'].decode('utf-8'))
    keys(study, ('manifest', 'frozen_at', 'instructions_sha256'))
    validate_manifest(study['manifest'])
    require(isinstance(study['frozen_at'], str))
    timestamp = datetime.fromisoformat(study['frozen_at'])
    require(timestamp.utcoffset() is not None)
    instructions = payloads['instructions.md'].decode('utf-8')
    require(bool(instructions.strip()) and len(instructions) <= 100000)
    require(sha256_string(study['instructions_sha256']))
    require(study['instructions_sha256'] == digest(payloads['instructions.md']))
    keys(receipt, ('schema_version', 'study_id', 'labels', 'row_count',
                   'agreed_rows', 'adjudicated_rows', 'members'))
    require(type(receipt['schema_version']) is int and receipt['schema_version'] == 1)
    require(receipt['study_id'] == study['manifest']['study_id'])
    for field in ('row_count', 'agreed_rows', 'adjudicated_rows'):
        require(type(receipt[field]) is int and receipt[field] >= 0)
    require(receipt['row_count'] == study['manifest']['expected_rows'])
    require(receipt['agreed_rows'] + receipt['adjudicated_rows'] == receipt['row_count'])
    labels = receipt['labels']
    require(isinstance(labels, list) and bool(labels))
    require(all(isinstance(label, str) and label.strip() and len(label) <= 200 for label in labels))
    require(len(labels) == len(set(labels)))
    label_set = set(labels)
    keys(receipt['members'], set(MEMBER_LIMITS) - {'receipt.json'})
    for name, metadata in receipt['members'].items():
        keys(metadata, ('bytes', 'sha256'))
        require(type(metadata['bytes']) is int and metadata['bytes'] == len(payloads[name]))
        require(sha256_string(metadata['sha256']) and metadata['sha256'] == digest(payloads[name]))
    # Split on JSONL delimiters only: U+2028 inside an exported string is not a new row.
    lines = payloads['annotations.jsonl'].decode('utf-8').split('\n')
    if lines[-1] == '':
        lines.pop()
    require(len(lines) == receipt['row_count'])
    seen = set()
    records = []
    for line in lines:
        record = strict_json(line)
        keys(record, ('text', 'label'))
        require(isinstance(record['text'], str) and 1 <= len(record['text'].strip()) <= 10000)
        require(isinstance(record['label'], str) and record['label'] in label_set)
        key = fingerprint(record['text'])
        require(key not in seen)
        seen.add(key)
        records.append(record)
    provenance = {
        'study_id': receipt['study_id'], 'rows': len(records),
        'sha256': archive_digest, 'verified_members': len(payloads),
        'study_sha256': digest(payloads['study.json']),
        'instructions_sha256': digest(payloads['instructions.md']),
        'receipt_sha256': digest(payloads['receipt.json']),
    }
    return VerifiedStudy(records=records, labels=labels,
                         annotations_sha256=digest(payloads['annotations.jsonl']),
                         provenance=provenance, evaluation=study['manifest'].get('evaluation'))


def verify(path, expected_sha256=None):
    """Preserve the aggregate-only verification API and CLI response."""
    study = load_verified_study(path, expected_sha256)
    return {key: study.provenance[key]
            for key in ('study_id', 'rows', 'sha256', 'verified_members')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--sha256', help='Expected lowercase archive SHA-256 from a trusted source')
    args = parser.parse_args()
    try:
        result = verify(args.input, args.sha256)
    except (OSError, ValueError, EOFError, zipfile.BadZipFile, RuntimeError, NotImplementedError,
            RecursionError, zlib.error) as error:
        print(f'Study verification failed ({type(error).__name__})', file=sys.stderr)
        return 1
    import json
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

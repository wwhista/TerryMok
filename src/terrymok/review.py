"""Local human-review queue. Text persistence is explicit and opt-in."""
import argparse
import hashlib
import json
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from terrymok.audit import fingerprint
from terrymok.holdout import strict_json


@contextmanager
def database(path):
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            connection.execute('CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL, text TEXT NOT NULL, label TEXT, revision INTEGER NOT NULL DEFAULT 0)')
            connection.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL, revision INTEGER NOT NULL, label TEXT NOT NULL, reviewer TEXT NOT NULL, time TEXT NOT NULL)')
            connection.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        yield connection
    finally:
        connection.close()


def bind_labels(connection, labels):
    if (not isinstance(labels, list) or not labels or
            any(not isinstance(x, str) or not x.strip() or len(x) > 200 for x in labels) or len(set(labels)) != len(labels)):
        raise ValueError('Expected unique category names')
    encoded = json.dumps(sorted(labels))
    connection.execute('INSERT OR IGNORE INTO metadata(key,value) VALUES (?,?)', ('labels', encoded))
    stored = connection.execute("SELECT value FROM metadata WHERE key='labels'").fetchone()[0]
    if stored != encoded:
        raise ValueError('Queue category mapping is immutable')
    existing = {row[0] for row in connection.execute('SELECT label FROM events UNION SELECT label FROM items WHERE label IS NOT NULL')}
    if not existing.issubset(set(labels)):
        raise ValueError('Existing annotations conflict with category mapping')


def require_single(connection):
    if connection.execute("SELECT 1 FROM metadata WHERE key='dual_review'").fetchone():
        raise ValueError('Use the dual-review workflow for this queue')


def ingest(connection, records):
    texts = []
    for record in records:
        if (not isinstance(record, dict) or set(record) != {'text'}
                or not isinstance(record['text'], str) or not 1 <= len(record['text'].strip()) <= 10000):
            raise ValueError('Expected text-only records of 1..10000 characters')
        texts.append(record['text'].strip())
    if not texts:
        raise ValueError('No messages supplied')
    inserted = 0
    with connection:
        connection.execute('BEGIN IMMEDIATE')
        for text in texts:
            key = fingerprint(text)
            inserted += connection.execute('INSERT OR IGNORE INTO items(digest,text) VALUES (?,?)', (key, text)).rowcount
        study = connection.execute("SELECT value FROM metadata WHERE key='annotation_study'").fetchone()
        if study:
            expected = json.loads(study[0])['manifest']['expected_rows']
            total = connection.execute('SELECT COUNT(*) FROM items').fetchone()[0]
            if total > expected:
                raise ValueError('Import would exceed the frozen study sample size')
    return {'inserted': inserted, 'duplicates': len(texts) - inserted}


def pending(connection, limit=20):
    if not 1 <= limit <= 100:
        raise ValueError('Limit must be 1..100')
    with connection:
        connection.execute('BEGIN')
        require_single(connection)
        return [dict(row) for row in connection.execute('SELECT id,text,revision FROM items WHERE label IS NULL ORDER BY id LIMIT ?', (limit,))]


def annotate(connection, item_id, revision, label, reviewer, labels):
    if label not in labels or not reviewer.strip() or len(reviewer) > 100:
        raise ValueError('Valid category and reviewer identifier required')
    with connection:
        connection.execute('BEGIN IMMEDIATE')
        require_single(connection)
        bind_labels(connection, labels)
        updated = connection.execute('UPDATE items SET label=?,revision=revision+1 WHERE id=? AND revision=?', (label, item_id, revision)).rowcount
        if updated != 1:
            raise ValueError('Unknown item or stale revision; reread before updating')
        connection.execute('INSERT INTO events(item_id,revision,label,reviewer,time) VALUES (?,?,?,?,?)',
                           (item_id, revision + 1, label, reviewer, datetime.now(timezone.utc).isoformat()))
    return {'id': item_id, 'revision': revision + 1, 'label': label}


def export(connection, path):
    with connection:
        connection.execute('BEGIN')
        require_single(connection)
        rows = connection.execute('SELECT text,label FROM items WHERE label IS NOT NULL ORDER BY id').fetchall()
    if not rows:
        raise ValueError('No annotated messages to export')
    content = ''.join(json.dumps(dict(row), ensure_ascii=False) + '\n' for row in rows)
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(content)
    return {'exported': len(rows), 'sha256': hashlib.sha256(content.encode('utf-8')).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('data/review.sqlite'))
    sub = parser.add_subparsers(dest='command', required=True)
    load = sub.add_parser('import')
    load.add_argument('--input', type=Path, required=True)
    listing = sub.add_parser('pending')
    listing.add_argument('--limit', type=int, default=20)
    sub.add_parser('history').add_argument('--id', type=int, required=True)
    label = sub.add_parser('label')
    label.add_argument('--id', type=int, required=True)
    label.add_argument('--revision', type=int, required=True)
    label.add_argument('--category', required=True)
    label.add_argument('--reviewer', required=True)
    label.add_argument('--labels', type=Path, required=True, help='JSON array of allowed categories')
    sub.add_parser('export').add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        with database(args.db) as connection:
            if args.command == 'import':
                result = ingest(connection, [strict_json(line) for line in args.input.read_text(encoding='utf-8').splitlines() if line.strip()])
            elif args.command == 'pending':
                result = pending(connection, args.limit)
            elif args.command == 'history':
                with connection:
                    connection.execute('BEGIN')
                    require_single(connection)
                    result = [dict(row) for row in connection.execute('SELECT revision,label,reviewer,time FROM events WHERE item_id=? ORDER BY revision', (args.id,))]
            elif args.command == 'label':
                labels = strict_json(args.labels.read_text(encoding='utf-8'))
                if not isinstance(labels, list) or not labels or any(not isinstance(x, str) or not x.strip() for x in labels) or len(set(labels)) != len(labels):
                    raise ValueError('Expected unique category names')
                result = annotate(connection, args.id, args.revision, args.category, args.reviewer, labels)
            else:
                result = export(connection, args.output)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f'Review operation failed ({type(error).__name__})', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

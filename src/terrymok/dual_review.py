"""Two independent votes followed by explicit adjudication of disagreements."""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from terrymok.holdout import strict_json
from terrymok.review import bind_labels, database


def now():
    return datetime.now(timezone.utc).isoformat()


def settings(db):
    row = db.execute("SELECT value FROM metadata WHERE key='dual_review'").fetchone()
    if row is None:
        raise ValueError('Initialize a dual-review queue first')
    return json.loads(row[0])


def initialize(db, labels, reviewers, adjudicator):
    people = [*reviewers, adjudicator]
    if (len(reviewers) != 2 or len(set(people)) != 3
            or any(not isinstance(p, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', p) for p in people)):
        raise ValueError('Three distinct lowercase reviewer identifiers required')
    with db:
        db.execute('BEGIN IMMEDIATE')
        bind_labels(db, labels)
        config = {'labels': sorted(labels), 'reviewers': sorted(reviewers), 'adjudicator': adjudicator}
        existing = db.execute("SELECT value FROM metadata WHERE key='dual_review'").fetchone()
        if existing and json.loads(existing[0]) != config:
            raise ValueError('Dual-review roles and categories are immutable')
        if (db.execute('SELECT COUNT(*) FROM events').fetchone()[0]
                or db.execute('SELECT COUNT(*) FROM items WHERE label IS NOT NULL').fetchone()[0]):
            raise ValueError('Use a queue without previous single-review annotations')
        db.execute('INSERT OR IGNORE INTO metadata(key,value) VALUES (?,?)', ('dual_review', json.dumps(config)))
        db.execute('CREATE TABLE IF NOT EXISTS votes (item_id INTEGER NOT NULL, reviewer TEXT NOT NULL, label TEXT NOT NULL, time TEXT NOT NULL, PRIMARY KEY(item_id, reviewer))')
        db.execute('CREATE TABLE IF NOT EXISTS resolutions (item_id INTEGER PRIMARY KEY, reviewer TEXT NOT NULL, label TEXT NOT NULL, reason TEXT NOT NULL, time TEXT NOT NULL)')
    return config


def assignments(db, reviewer, after=0, limit=20):
    config = settings(db)
    if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('Invalid page')
    if reviewer in config['reviewers']:
        # Never return the other vote, its timestamp, or an agreement status.
        return [dict(row) for row in db.execute(
            'SELECT id,text FROM items WHERE id>? AND NOT EXISTS '
            '(SELECT 1 FROM votes WHERE item_id=items.id AND reviewer=?) ORDER BY id LIMIT ?',
            (after, reviewer, limit))]
    if reviewer != config['adjudicator']:
        raise ValueError('Unknown reviewer')
    rows = db.execute('SELECT id,text FROM items WHERE id>? AND id IN '
                      '(SELECT item_id FROM votes GROUP BY item_id HAVING COUNT(*)=2 AND COUNT(DISTINCT label)=2) '
                      'AND NOT EXISTS (SELECT 1 FROM resolutions WHERE item_id=items.id) ORDER BY id LIMIT ?',
                      (after, limit)).fetchall()
    return [dict(row, votes=[dict(v) for v in db.execute(
        'SELECT reviewer,label FROM votes WHERE item_id=? ORDER BY reviewer', (row['id'],))]) for row in rows]


def vote(db, item_id, reviewer, label):
    with db:
        db.execute('BEGIN IMMEDIATE')
        config = settings(db)
        if reviewer not in config['reviewers'] or label not in config['labels']:
            raise ValueError('Invalid reviewer or category')
        if db.execute('SELECT 1 FROM items WHERE id=?', (item_id,)).fetchone() is None:
            raise ValueError('Unknown message')
        if db.execute('SELECT 1 FROM votes WHERE item_id=? AND reviewer=?', (item_id, reviewer)).fetchone():
            raise ValueError('Vote already submitted; votes are immutable')
        db.execute('INSERT INTO votes VALUES (?,?,?,?)', (item_id, reviewer, label, now()))
    return {'saved': True}


def resolve(db, item_id, reviewer, label, reason):
    with db:
        db.execute('BEGIN IMMEDIATE')
        config = settings(db)
        if (reviewer != config['adjudicator'] or label not in config['labels']
                or not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 2000):
            raise ValueError('Adjudicator, category and nonblank reason required')
        votes = db.execute('SELECT label FROM votes WHERE item_id=?', (item_id,)).fetchall()
        if len(votes) != 2 or votes[0][0] == votes[1][0]:
            raise ValueError('Only disagreements can be adjudicated')
        if db.execute('SELECT 1 FROM resolutions WHERE item_id=?', (item_id,)).fetchone():
            raise ValueError('Decision already finalized')
        db.execute('INSERT INTO resolutions VALUES (?,?,?,?,?)', (item_id, reviewer, label, reason.strip(), now()))
    return {'saved': True}


def summary(db):
    with db:
        db.execute('BEGIN')
        settings(db)
        total = db.execute('SELECT COUNT(*) FROM items').fetchone()[0]
        pairs = db.execute('SELECT COUNT(DISTINCT label) AS choices FROM votes GROUP BY item_id HAVING COUNT(*)=2').fetchall()
        agreed = sum(row[0] == 1 for row in pairs)
        resolved = db.execute('SELECT COUNT(*) FROM resolutions').fetchone()[0]
        return {'total': total, 'awaiting_votes': total - len(pairs), 'agreed': agreed,
                'disagreements': len(pairs) - agreed - resolved, 'resolved': resolved,
                'initial_agreement_fraction': agreed / len(pairs) if pairs else None}


def finalized_rows(db):
    """Return finalized text/label rows inside the caller's snapshot, if any."""
    return db.execute('SELECT i.text, COALESCE(r.label,v.label) AS label FROM items i '
                      'JOIN (SELECT item_id,MIN(label) AS label,COUNT(DISTINCT label) AS choices '
                      'FROM votes GROUP BY item_id HAVING COUNT(*)=2) v ON v.item_id=i.id '
                      'LEFT JOIN resolutions r ON r.item_id=i.id WHERE v.choices=1 OR r.item_id IS NOT NULL '
                      'ORDER BY i.id').fetchall()


def export(db, path):
    settings(db)
    rows = finalized_rows(db)
    if not rows:
        raise ValueError('No finalized annotations')
    content = ''.join(json.dumps(dict(row), ensure_ascii=False) + '\n' for row in rows)
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(content)
    return {'exported': len(rows), 'sha256': hashlib.sha256(content.encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('data/dual-review.sqlite'))
    sub = parser.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init')
    init.add_argument('--labels', type=Path, required=True)
    init.add_argument('--reviewers', nargs=2, required=True)
    init.add_argument('--adjudicator', required=True)
    sub.add_parser('summary')
    sub.add_parser('export').add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        with database(args.db) as db:
            if args.command == 'init':
                result = initialize(db, strict_json(args.labels.read_text(encoding='utf-8')), args.reviewers, args.adjudicator)
            elif args.command == 'summary':
                result = summary(db)
            else:
                result = export(db, args.output)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f'Dual review failed ({type(error).__name__})', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

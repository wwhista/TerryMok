import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from terrymok import review
from terrymok.dual_review import (
    assignments, export, initialize, resolve, settings, summary, vote,
)
from terrymok.review_web import create_app as single_app


LABELS = ['graphics', 'mac', 'windows']


@pytest.fixture
def queue(tmp_path):
    path = tmp_path / 'dual.sqlite'
    with review.database(path) as db:
        review.ingest(db, [{'text': f'Private synthetic message {i}'} for i in range(5)])
        initialize(db, LABELS, ['alice', 'bob'], 'carol')
    return path


def test_blind_lifecycle_restart_and_finalized_export(queue, tmp_path):
    with review.database(queue) as db:
        assert summary(db)['initial_agreement_fraction'] is None
        before = assignments(db, 'bob')
        vote(db, 1, 'alice', 'mac')
        assert assignments(db, 'bob') == before
        assert all(set(row) == {'id', 'text'} for row in assignments(db, 'bob'))
        assert 1 not in [row['id'] for row in assignments(db, 'alice')]
        assert assignments(db, 'carol') == []
        vote(db, 1, 'bob', 'mac')
        vote(db, 2, 'alice', 'mac')
        vote(db, 2, 'bob', 'windows')
        vote(db, 3, 'alice', 'graphics')
        vote(db, 4, 'alice', 'graphics')
        vote(db, 4, 'bob', 'mac')
        assert [row['id'] for row in assignments(db, 'carol')] == [2, 4]
        assert assignments(db, 'carol')[0]['votes'] == [
            {'reviewer': 'alice', 'label': 'mac'},
            {'reviewer': 'bob', 'label': 'windows'},
        ]
        resolve(db, 2, 'carol', 'graphics', '  Content concerns rendering.  ')
    with review.database(queue) as db:
        assert settings(db)['reviewers'] == ['alice', 'bob']
        assert summary(db) == {'total': 5, 'awaiting_votes': 2, 'agreed': 1,
                               'disagreements': 1, 'resolved': 1,
                               'initial_agreement_fraction': pytest.approx(1 / 3)}
        assert [row['id'] for row in assignments(db, 'carol')] == [4]
        stored = dict(db.execute('SELECT * FROM resolutions WHERE item_id=2').fetchone())
        assert stored['reason'] == 'Content concerns rendering.'
        assert stored['reviewer'] == 'carol'
        assert stored['time']
        output = tmp_path / 'final.jsonl'
        result = export(db, output)
        raw = output.read_bytes()
        assert result == {'exported': 2, 'sha256': hashlib.sha256(raw).hexdigest()}
        assert [json.loads(line) for line in raw.decode().splitlines()] == [
            {'text': 'Private synthetic message 0', 'label': 'mac'},
            {'text': 'Private synthetic message 1', 'label': 'graphics'},
        ]
        assert b'alice' not in raw and b'carol' not in raw and b'rendering' not in raw
        with pytest.raises(FileExistsError):
            export(db, output)
        assert output.read_bytes() == raw


def test_invalid_votes_and_immutable_submissions(queue):
    with review.database(queue) as db:
        for item, person, label in [(1, 'carol', 'mac'), (1, 'stranger', 'mac'),
                                    (999, 'alice', 'mac'), (1, 'alice', 'other')]:
            with pytest.raises(ValueError):
                vote(db, item, person, label)
        assert db.execute('SELECT COUNT(*) FROM votes').fetchone()[0] == 0
        vote(db, 1, 'alice', 'mac')
        with pytest.raises(ValueError):
            vote(db, 1, 'alice', 'windows')
        assert db.execute('SELECT label FROM votes').fetchone()[0] == 'mac'
        with pytest.raises(ValueError):
            assignments(db, 'stranger')


def test_adjudication_only_for_disagreements_and_valid_role(queue, tmp_path):
    with review.database(queue) as db:
        with pytest.raises(ValueError):
            resolve(db, 1, 'carol', 'mac', 'No votes yet')
        vote(db, 1, 'alice', 'mac')
        with pytest.raises(ValueError):
            resolve(db, 1, 'carol', 'mac', 'Only one vote')
        vote(db, 1, 'bob', 'windows')
        for person, label, reason in [('alice', 'mac', 'wrong role'),
                                       ('carol', 'other', 'invalid category'),
                                       ('carol', 'mac', '  '),
                                       ('carol', 'mac', 'x' * 2001)]:
            with pytest.raises(ValueError):
                resolve(db, 1, person, label, reason)
        output = tmp_path / 'unresolved.jsonl'
        with pytest.raises(ValueError):
            export(db, output)
        assert not output.exists()
        resolve(db, 1, 'carol', 'mac', 'Final decision')
        with pytest.raises(ValueError):
            resolve(db, 1, 'carol', 'windows', 'Attempted replacement')
        vote(db, 2, 'alice', 'mac')
        vote(db, 2, 'bob', 'mac')
        with pytest.raises(ValueError):
            resolve(db, 2, 'carol', 'windows', 'Agreement is already finalized')
        assert db.execute('SELECT COUNT(*) FROM resolutions').fetchone()[0] == 1


@pytest.mark.parametrize('reviewers,adjudicator', [
    (['alice', 'alice'], 'carol'), (['alice', 'bob'], 'alice'),
    (['alice'], 'carol'), ([' alice', 'bob'], 'carol'),
    (['Alice', 'bob'], 'carol'), (['alice', 'bob'], ' '),
])
def test_invalid_roster_does_not_initialize(tmp_path, reviewers, adjudicator):
    with review.database(tmp_path / 'queue.sqlite') as db:
        with pytest.raises(ValueError):
            initialize(db, LABELS, reviewers, adjudicator)
        with pytest.raises(ValueError):
            settings(db)


def test_initialization_is_idempotent_but_roster_and_categories_are_pinned(queue):
    with review.database(queue) as db:
        original = settings(db)
        assert initialize(db, list(reversed(LABELS)), ['bob', 'alice'], 'carol') == original
        with pytest.raises(ValueError):
            initialize(db, LABELS, ['alice', 'dave'], 'carol')
        with pytest.raises(ValueError):
            initialize(db, ['mac'], ['alice', 'bob'], 'carol')
        assert settings(db) == original


def test_unsubmittable_category_is_rejected_before_freezing(tmp_path):
    with review.database(tmp_path / 'queue.sqlite') as db:
        with pytest.raises(ValueError):
            initialize(db, ['x' * 201], ['alice', 'bob'], 'carol')
        with pytest.raises(ValueError):
            settings(db)
        assert db.execute('SELECT COUNT(*) FROM metadata').fetchone()[0] == 0


def test_existing_single_annotations_cannot_be_relabelled_as_independent(tmp_path):
    with review.database(tmp_path / 'single.sqlite') as db:
        review.ingest(db, [{'text': 'Already inspected message'}])
        review.annotate(db, 1, 0, 'mac', 'alice', LABELS)
        with pytest.raises(ValueError):
            initialize(db, LABELS, ['alice', 'bob'], 'carol')
        with pytest.raises(ValueError):
            settings(db)
        assert db.execute('SELECT label FROM items').fetchone()[0] == 'mac'


@pytest.mark.parametrize('people,expected', [(['alice', 'alice'], [False, True]),
                                            (['alice', 'bob'], [True, True])])
def test_concurrent_votes_are_serialized(queue, people, expected):
    barrier = Barrier(2)
    def submit(person):
        with review.database(queue) as db:
            barrier.wait(timeout=10)
            try:
                vote(db, 1, person, 'mac')
                return True
            except ValueError:
                return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, people)) == expected
    with review.database(queue) as db:
        assert db.execute('SELECT COUNT(*) FROM votes').fetchone()[0] == sum(expected)


def test_legacy_backend_and_web_cannot_bypass_dual_mode(queue, tmp_path):
    with review.database(queue) as db:
        for action in [lambda: review.require_single(db), lambda: review.pending(db),
                       lambda: review.annotate(db, 1, 0, 'mac', 'alice', LABELS),
                       lambda: review.export(db, tmp_path / 'legacy.jsonl')]:
            with pytest.raises(ValueError):
                action()
        assert db.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 0
    with pytest.raises(ValueError):
        single_app(queue, LABELS)


def test_already_running_single_web_rechecks_mode_on_every_request(tmp_path):
    path = tmp_path / 'queue.sqlite'
    with review.database(path) as db:
        review.ingest(db, [{'text': 'Private message'}])
    with TestClient(single_app(path, LABELS)) as client:
        assert client.get('/items').status_code == 200
        with review.database(path) as db:
            initialize(db, LABELS, ['alice', 'bob'], 'carol')
        for endpoint in ['/', '/items', '/items?completed=true', '/items/1/history']:
            response = client.get(endpoint)
            assert response.status_code in (403, 409)
            assert 'Private message' not in response.text
        response = client.post('/items/1', headers={'X-Review-Client': 'local-ui'},
                               json={'revision': 0, 'label': 'mac', 'reviewer': 'alice'})
        assert response.status_code in (403, 409)


def test_initialization_and_legacy_annotation_race_cannot_mix_modes(tmp_path):
    path = tmp_path / 'race.sqlite'
    with review.database(path) as db:
        review.ingest(db, [{'text': 'Race example'}])
    barrier = Barrier(2)
    def operation(mode):
        with review.database(path) as db:
            barrier.wait(timeout=10)
            try:
                if mode == 'dual':
                    initialize(db, LABELS, ['alice', 'bob'], 'carol')
                else:
                    review.annotate(db, 1, 0, 'mac', 'alice', LABELS)
                return mode
            except ValueError:
                return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(operation, ['dual', 'single']))
    winners = [mode for mode in outcomes if mode]
    assert len(winners) == 1
    with review.database(path) as db:
        event_count = db.execute('SELECT COUNT(*) FROM events').fetchone()[0]
        if winners == ['dual']:
            assert settings(db)['adjudicator'] == 'carol'
            assert event_count == 0
        else:
            with pytest.raises(ValueError):
                settings(db)
            assert event_count == 1

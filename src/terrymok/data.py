"""Shared corpus configuration, exact-overlap audit and deterministic preparation."""

import hashlib
import json
from collections import Counter, defaultdict
from typing import Sequence

from sklearn.model_selection import train_test_split

CATEGORIES = [
    "comp.graphics", "comp.os.ms-windows.misc",
    "comp.sys.ibm.pc.hardware", "comp.sys.mac.hardware",
]
RANDOM_STATE = 42
REMOVED_PARTS = ("headers", "footers", "quotes")


def strict_json(value):
    """Reject ambiguous JSON fields/constants without exposing private input."""
    def object_pairs(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = item
        return result

    def invalid_constant(value):
        raise ValueError("Nonstandard JSON constant")

    return json.loads(value, object_pairs_hook=object_pairs, parse_constant=invalid_constant)


def load_corpus(data_home="data"):
    """Explicitly download/cache the original splits; never called at import time."""
    from sklearn.datasets import fetch_20newsgroups

    options = dict(categories=CATEGORIES, remove=REMOVED_PARTS,
                   random_state=RANDOM_STATE, data_home=data_home)
    train = fetch_20newsgroups(subset="train", **options)
    test = fetch_20newsgroups(subset="test", **options)
    if train.target_names != test.target_names:
        raise ValueError("Training and test category mappings must agree")
    return train, test


def fingerprint(text: str) -> str | None:
    """Ignore case and repeated whitespace; empty messages have no fingerprint."""
    normalized = " ".join(text.casefold().split())
    if not normalized:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def audit_splits(train: Sequence[str], test: Sequence[str]) -> dict:
    train_keys = [fingerprint(text) for text in train]
    test_keys = [fingerprint(text) for text in test]
    train_counts = Counter(key for key in train_keys if key is not None)
    test_counts = Counter(key for key in test_keys if key is not None)
    overlap = train_counts.keys() & test_counts.keys()

    def summarize(keys, counts):
        return {
            "rows": len(keys),
            "empty_rows": keys.count(None),
            "unique_nonempty_messages": len(counts),
            "duplicate_extra_rows": sum(count - 1 for count in counts.values()),
        }

    return {
        "normalization": "Unicode casefold and collapsed whitespace; SHA-256",
        "train": summarize(train_keys, train_counts),
        "test": summarize(test_keys, test_counts),
        "overlap_unique_messages": len(overlap),
        "overlap_train_rows": sum(train_counts[key] for key in overlap),
        "overlap_test_rows": sum(test_counts[key] for key in overlap),
    }


def clean_split(texts, labels):
    if len(texts) != len(labels):
        raise ValueError("Texts and labels must have equal lengths")
    groups = defaultdict(list)
    for text, label in zip(texts, labels):
        key = fingerprint(text)
        if key is not None:
            groups[key].append((text, int(label)))
    kept = []
    conflicts = duplicates = 0
    for rows in groups.values():
        if len({label for _, label in rows}) > 1:
            conflicts += len(rows)
        else:
            kept.append(rows[0])
            duplicates += len(rows) - 1
    return kept, {
        "input_rows": len(texts),
        "empty_rows_removed": len(texts) - sum(map(len, groups.values())),
        "conflicting_rows_removed": conflicts,
        "duplicate_rows_removed": duplicates,
    }


def prepare_splits(train_texts, train_labels, test_texts, test_labels, seed=RANDOM_STATE):
    # Test labels must never influence training cleanup or the validation split.
    train, train_report = clean_split(train_texts, train_labels)
    test, test_report = clean_split(test_texts, test_labels)
    train_keys = {fingerprint(text) for text in train_texts} - {None}
    independent_test = [row for row in test if fingerprint(row[0]) not in train_keys]
    test_report["overlap_rows_removed"] = len(test) - len(independent_test)
    if not train or not independent_test:
        raise ValueError("Cleaning left an empty training or test split")
    fit, validation = train_test_split(
        train, test_size=0.2, random_state=seed,
        stratify=[label for _, label in train],
    )
    splits = {"train": fit, "validation": validation, "test": independent_test}
    report = {
        "policy": "v1: remove blanks, remove all conflicting groups within each split, keep first duplicate; remove test overlap with original train; stratified 80/20 train split",
        "random_state": seed, "train_cleaning": train_report,
        "test_cleaning": test_report,
        "sizes": {name: len(rows) for name, rows in splits.items()},
        "overlap": {
            f"{left}_{right}": audit_splits(
                [text for text, _ in splits[left]], [text for text, _ in splits[right]],
            )["overlap_unique_messages"]
            for left, right in [("train", "validation"), ("train", "test"), ("validation", "test")]
        },
    }
    return splits, report

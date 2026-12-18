"""Offline contracts for the shared corpus and preparation module."""

import subprocess
import sys
from types import SimpleNamespace

import pytest

from terrymok.data import CATEGORIES, load_corpus, prepare_splits


def test_loader_uses_the_same_frozen_options_for_both_splits(monkeypatch, tmp_path):
    calls = []

    def fetch(**options):
        calls.append(options)
        return SimpleNamespace(target_names=list(CATEGORIES))

    monkeypatch.setattr("sklearn.datasets.fetch_20newsgroups", fetch)
    train, test = load_corpus(data_home=tmp_path)
    assert train.target_names == test.target_names == [
        "comp.graphics", "comp.os.ms-windows.misc",
        "comp.sys.ibm.pc.hardware", "comp.sys.mac.hardware",
    ]
    options = dict(categories=CATEGORIES, remove=("headers", "footers", "quotes"),
                   random_state=42, data_home=tmp_path)
    assert calls == [dict(subset="train", **options), dict(subset="test", **options)]
    assert not list(tmp_path.iterdir())


def test_loader_rejects_mismatched_label_order(monkeypatch):
    def fetch(subset, **options):
        names = CATEGORIES if subset == "train" else list(reversed(CATEGORIES))
        return SimpleNamespace(target_names=names)

    monkeypatch.setattr("sklearn.datasets.fetch_20newsgroups", fetch)
    with pytest.raises(ValueError, match="mappings"):
        load_corpus()


def test_test_overlap_includes_discarded_conflicting_training_rows():
    texts = [f"training message {i}" for i in range(30)] + ["ambiguous", " AMBIGUOUS "]
    labels = [i % 2 for i in range(30)] + [0, 1]
    splits, report = prepare_splits(texts, labels, ["Ambiguous", "new example"], [0, 1])
    assert splits["test"] == [("new example", 1)]
    assert report["train_cleaning"]["conflicting_rows_removed"] == 2
    assert report["test_cleaning"]["overlap_rows_removed"] == 1


def test_offline_entry_points_need_no_web_stack_or_data_download():
    # A fresh interpreter detects transitive imports hidden by pytest's module cache.
    script = '''
import importlib.abc
import sys
import sklearn.datasets

class NoWebImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'fastapi', 'pydantic', 'uvicorn', 'httpx'}:
            raise AssertionError('Offline ML imported the web stack: ' + fullname)
        if fullname in {'terrymok.api', 'terrymok.monitoring', 'terrymok.demo_page'}:
            raise AssertionError('Offline ML imported serving infrastructure: ' + fullname)

def no_download(*args, **kwargs):
    raise AssertionError('Import attempted to download the corpus')

sys.meta_path.insert(0, NoWebImports())
sklearn.datasets.fetch_20newsgroups = no_download
from terrymok import data, features, models, cv, search, ablation, audit, prepare, train, experiment, evaluate, selective, robustness, holdout
'''
    result = subprocess.run([sys.executable, "-c", script], capture_output=True,
                            text=True, timeout=30)
    assert result.returncode == 0, result.stderr

"""Bounded grids, fold isolation, retained failures and CLI privacy, all offline."""

import copy
import hashlib
import json
import subprocess
import sys

import joblib
import numpy as np
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

from terrymok import search
from terrymok.cv import training_folds
from terrymok.models import cv_candidates


def rows():
    return [(f"{topic} {term} unique{index}", target)
            for target, (topic, term) in enumerate([("graphics", "rendering"), ("hardware", "memory")])
            for index in range(6)]


def small_plan():
    return {"schema_version": 1, "seed": 42, "folds": 5, "searches": [{
        "model": "word_svm", "hypothesis": "Compare two fixed C values at matched unigram features.",
        "C": [0.5, 1.0], "ngram_range": [[1, 1]]}]}


class CaptureVectorizer(TfidfVectorizer):
    events = []

    def fit_transform(self, raw_documents, y=None):
        self.events.append(("fit", tuple(raw_documents)))
        return super().fit_transform(raw_documents, y)

    def transform(self, raw_documents):
        self.events.append(("transform", tuple(raw_documents)))
        return super().transform(raw_documents)


class SometimesFailSVC(LinearSVC):
    def fit(self, X, y, sample_weight=None):
        if self.C == 0.5:
            raise ValueError("private training detail must not be exported")
        return super().fit(X, y, sample_weight=sample_weight)


class AlwaysFailSVC(LinearSVC):
    def fit(self, X, y, sample_weight=None):
        raise ValueError("private training detail must not be exported")


def test_default_config_is_predeclared_bounded_and_not_mutated():
    from pathlib import Path
    plan = json.loads(Path("configs/linear-search.json").read_text(encoding="utf-8"))
    before = copy.deepcopy(plan)
    grids = search.validate_plan(plan)
    assert [name for name, grid in grids] == ["word_svm", "char_svm"]
    assert sum(len(list(search.ParameterGrid(grid))) for name, grid in grids) == 12
    assert plan == before


@pytest.mark.parametrize("change", [
    lambda p: p.update(schema_version=True), lambda p: p.update(seed=True),
    lambda p: p.update(seed=-1), lambda p: p.update(folds=4),
    lambda p: p.update(extra="private"), lambda p: p.update(searches=[]),
    lambda p: p["searches"].append(copy.deepcopy(p["searches"][0])),
    lambda p: p["searches"][0].update(model="word_lr"),
    lambda p: p["searches"][0].update(hypothesis=""),
    lambda p: p["searches"][0].update(C=[0]), lambda p: p["searches"][0].update(C=[True]),
    lambda p: p["searches"][0].update(C=[float("nan")]),
    lambda p: p["searches"][0].update(C=[float("inf")]),
    lambda p: p["searches"][0].update(C=[0.5, 0.5]),
    lambda p: p["searches"][0].update(ngram_range=[[0, 1]]),
    lambda p: p["searches"][0].update(ngram_range=[[2, 1]]),
    lambda p: p["searches"][0].update(ngram_range=[[1, 4]]),
    lambda p: p["searches"][0].update(ngram_range=[[1.0, 2]]),
    lambda p: p["searches"][0].update(ngram_range=[[1, 1], [1, 1]]),
    lambda p: p["searches"][0].update(C=list(range(1, 8)), ngram_range=[[1, 1], [1, 2]]),
])
def test_bad_or_unbounded_plans_are_explicit(change):
    plan = small_plan()
    change(plan)
    with pytest.raises(ValueError) as error:
        search.validate_plan(plan)
    assert "private" not in str(error.value)


def test_actual_grid_uses_identical_folds_and_never_refits_on_all_train(monkeypatch):
    models = cv_candidates()
    vectorizer = CaptureVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    models["word_svm"].named_steps["features"].set_params(tfidf=vectorizer)
    monkeypatch.setattr(search, "cv_candidates", lambda seed: models)
    CaptureVectorizer.events = []
    plan = small_plan()
    report = search.search_train(rows(), ["graphics", "hardware"], plan)
    assert "diagnostics_version" not in report
    assert "diagnostics_limitations" not in report
    assert "warning_counts" not in report  # Search warnings remain family-scoped.
    texts, targets, folds, _, digest = training_folds(rows(), ["graphics", "hardware"])
    events = CaptureVectorizer.events
    assert len(events) == 20  # Two configurations * five folds * (fit + heldout transform).
    for candidate in range(2):
        for fold, (fit, heldout) in enumerate(folds):
            offset = candidate * 10 + fold * 2
            assert events[offset] == ("fit", tuple(texts[index] for index in fit))
            assert events[offset + 1] == ("transform", tuple(texts[index] for index in heldout))
            assert set(events[offset][1]).isdisjoint(events[offset + 1][1])
    assert not hasattr(vectorizer, "vocabulary_")
    assert report["status"] == "complete" and report["automatic_refit"] is False
    assert report["fold_assignment_sha256"] == digest
    assert report["planned_fits"] == 15 and report["planned_configurations"] == 2
    assert report["validation_evaluated"] is report["test_evaluated"] is False
    assert report["serving_artifact_replaced"] is False
    assert len(report["baseline"]["folds"]) == 5
    for trial in report["searches"][0]["trials"]:
        assert trial["status"] == "complete" and len(trial["folds"]) == 5
        values = [fold["macro_f1"] for fold in trial["folds"]]
        np.testing.assert_allclose(trial["summary"]["macro_f1"]["mean"], np.mean(values))
        np.testing.assert_allclose(trial["summary"]["macro_f1"]["std"], np.std(values, ddof=0))
        assert "precision_class_0" in trial["summary"] and "f1_class_1" in trial["summary"]
        assert trial["prediction_seconds"] is trial["estimator_joblib_bytes"] is None
    assert all(text not in json.dumps(report) for text, _ in rows())
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("estimator,complete_trials", [(SometimesFailSVC, 1), (AlwaysFailSVC, 0)])
def test_failed_configurations_remain_visible_without_private_warning_text(monkeypatch, estimator, complete_trials):
    models = cv_candidates()
    models["word_svm"].set_params(classifier=estimator(C=1.0, random_state=42, max_iter=5000))
    monkeypatch.setattr(search, "cv_candidates", lambda seed: models)
    report = search.search_train(rows(), ["graphics", "hardware"], small_plan())
    assert report["status"] == "partial_or_failed"
    trials = report["searches"][0]["trials"]
    assert len(trials) == 2
    assert sum(trial["status"] == "complete" for trial in trials) == complete_trials
    assert trials[0]["summary"]["macro_f1"]["mean"] is None
    encoded = json.dumps(report, allow_nan=False)
    assert "private training detail" not in encoded
    assert report["searches"][0]["error_type"] or report["searches"][0]["warning_counts"]
    if not complete_trials:
        assert report["best_configuration"]["model"] == "majority"


def test_invalid_json_and_budget_stop_before_deserialization(tmp_path, monkeypatch):
    source, config, output = [tmp_path / name for name in ("prepared", "plan.json", "report.json")]
    source.write_bytes(b"not deserialized")
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Bad plan reached deserialization"))
    for raw in ['{"seed":42,"seed":43}', '{"seed":NaN}', '{"private":"not a plan"}']:
        config.write_text(raw, encoding="utf-8")
        with pytest.raises(ValueError):
            search.run(source, config, output)
        assert not output.exists()


def test_runner_uses_only_train_and_preserves_every_existing_path(tmp_path, monkeypatch):
    class TrainOnly(dict):
        def __getitem__(self, key):
            assert key == "train", "Search accessed a reserved split"
            return super().__getitem__(key)

    source, config, output = [tmp_path / name for name in ("prepared", "plan.json", "report.json")]
    source.write_bytes(b"trusted fixture")
    config.write_text(json.dumps(small_plan()), encoding="utf-8")
    monkeypatch.setattr(joblib, "load", lambda stream: {
        "labels": ["graphics", "hardware"], "splits": TrainOnly(train=rows())})
    report = search.run(source, config, output)
    assert report["configuration_sha256"] == hashlib.sha256(config.read_bytes()).hexdigest()
    assert report["prepared_data_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert json.loads(output.read_text()) == report
    before = {path: path.read_bytes() for path in (source, config, output)}
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Existing output reached loading"))
    for destination in before:
        with pytest.raises(ValueError):
            search.run(source, config, destination)
    assert all(path.read_bytes() == raw for path, raw in before.items())


def test_cli_runs_bounded_grid_and_keeps_stdout_machine_readable(tmp_path):
    source, config, output = [tmp_path / name for name in ("prepared", "plan.json", "report.json")]
    training = rows()
    training[0] = ("private-marker graphics rendering first", 0)
    joblib.dump({"labels": ["graphics", "hardware"], "splits": {"train": training}}, source)
    config.write_text(json.dumps(small_plan()), encoding="utf-8")
    command = [sys.executable, "-m", "terrymok.search", "--input", str(source),
               "--config", str(config), "--output", str(output)]
    result = subprocess.run(command, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "complete"
    report = json.loads(output.read_bytes())
    assert len(report["searches"][0]["trials"]) == 2
    assert b"private-marker" not in result.stdout + result.stderr + output.read_bytes()
    saved = output.read_bytes()
    result = subprocess.run(command, capture_output=True, timeout=30)
    assert result.returncode == 1 and output.read_bytes() == saved
    assert b"private-marker" not in result.stdout + result.stderr

"""Five-fold train-only contracts on small, explicitly synthetic offline fixtures."""

import json
import subprocess
import sys
import warnings
from itertools import count

import joblib
import numpy as np
import pytest
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning

from terrymok import cv
from terrymok.models import cv_candidates


def training_rows():
    return [(f"{topic} {term} unique{index}", target)
            for target, (topic, term) in enumerate([("graphics", "rendering"), ("hardware", "memory")])
            for index in range(6)]


class RecordingClassifier(ClassifierMixin, BaseEstimator):
    events = []

    def __init__(self, tag):
        self.tag = tag

    def fit(self, texts, targets):
        self.classes_ = np.unique(targets)
        self.events.append((self.tag, "fit", tuple(texts)))
        return self

    def predict(self, texts):
        self.events.append((self.tag, "predict", tuple(texts)))
        return np.asarray([int(text.startswith("hardware")) for text in texts])


def test_identical_five_folds_disjoint_fit_and_predict_and_train_once_per_fold():
    RecordingClassifier.events = []
    models = {"left": RecordingClassifier("left"), "right": RecordingClassifier("right")}
    rows = training_rows()
    report = cv.compare_cv(rows, ["graphics", "hardware"], models)
    assert report["n_splits"] == 5
    assert len(report["folds"]) == 5
    assert report["validation_evaluated"] is report["test_evaluated"] is False
    assert report["serving_artifact_replaced"] is False
    events = RecordingClassifier.events
    assert len(events) == 20  # Two candidates, five fits and five predictions each.
    for offset in range(0, 10, 2):
        assert events[offset][2] == events[offset + 10][2]
        assert events[offset + 1][2] == events[offset + 11][2]
        assert set(events[offset][2]).isdisjoint(events[offset + 1][2])
    heldout = [text for _, action, texts in events[:10] if action == "predict" for text in texts]
    assert sorted(heldout) == sorted(text for text, _ in rows)
    assert not hasattr(models["left"], "classes_")
    assert report["best_candidate_by_cv"] == "left"
    assert all(text not in json.dumps(report) for text, _ in rows)


def test_default_models_report_actual_fold_metrics_settings_versions_and_sizes():
    report = cv.compare_cv(training_rows(), ["graphics", "hardware"])
    assert [row["name"] for row in report["candidates"]] == [
        "majority", "word_nb", "word_lr", "word_svm", "char_svm"]
    for candidate in report["candidates"]:
        assert len(candidate["folds"]) == 5
        values = [fold["macro_f1"] for fold in candidate["folds"]]
        np.testing.assert_allclose(candidate["summary"]["macro_f1"]["mean"], np.mean(values))
        np.testing.assert_allclose(candidate["summary"]["macro_f1"]["std"], np.std(values, ddof=0))
        assert set(candidate["per_class"]) == {"graphics", "hardware"}
        for fold, sizes in zip(candidate["folds"], report["folds"]):
            assert 0 <= fold["accuracy"] <= 1
            assert 0 <= fold["macro_f1"] <= 1
            assert sum(map(sum, fold["confusion_matrix_rows_true_columns_predicted"])) == sizes["validation_size"]
            assert fold["fit_seconds"] >= 0 and fold["batch_predict_seconds"] >= 0
            assert fold["fold_estimator_joblib_bytes"] > 0
        assert candidate["parameters"]
    assert set(report["versions"]) == {"python", "sklearn", "numpy", "scipy", "joblib", "threadpoolctl"}
    json.dumps(report, allow_nan=False)


def test_naive_bayes_gets_only_nonnegative_sparse_tfidf():
    estimator = cv_candidates()["word_nb"]
    rows = training_rows()
    features = estimator.named_steps["features"].fit_transform([text for text, _ in rows])
    assert features.min() >= 0
    assert set(estimator.named_steps["features"].named_steps) == {"tfidf"}
    estimator.fit([text for text, _ in rows], [target for _, target in rows])
    assert len(estimator.predict(["graphics rendering", "hardware memory"])) == 2


def test_fold_identity_and_candidate_order_ties_are_stable():
    models = {"first": DummyClassifier(strategy="most_frequent"),
              "second": DummyClassifier(strategy="most_frequent")}
    first = cv.compare_cv(training_rows(), ["graphics", "hardware"], models)
    second = cv.compare_cv(training_rows(), ["graphics", "hardware"], models)
    assert first["fold_assignment_sha256"] == second["fold_assignment_sha256"]
    assert first["folds"] == second["folds"]
    assert first["best_candidate_by_cv"] == second["best_candidate_by_cv"] == "first"


@pytest.mark.parametrize("rows,labels", [
    ([], ["a", "b"]), (training_rows(), []), (training_rows(), ["a", "a"]),
    (training_rows()[:6], ["a", "b"]), (training_rows()[:4] + training_rows()[6:], ["a", "b"]),
    (training_rows() + [(" GRAPHICS   RENDERING unique0 ", 0)], ["a", "b"]),
    (training_rows() + [(" ", 0)], ["a", "b"]),
    (training_rows() + [("new row", 2)], ["a", "b"]),
    (training_rows() + [("new row", True)], ["a", "b"]),
])
def test_bad_training_inputs_fail_before_fitting(rows, labels):
    RecordingClassifier.events = []
    with pytest.raises(ValueError):
        cv.compare_cv(rows, labels, {"probe": RecordingClassifier("probe")})
    assert not RecordingClassifier.events


def test_empty_candidates_are_not_silently_replaced():
    with pytest.raises(ValueError, match="candidate"):
        cv.compare_cv(training_rows(), ["graphics", "hardware"], {})


def test_runner_never_reads_reserved_validation_or_test_and_never_overwrites(tmp_path, monkeypatch):
    class TrainOnly(dict):
        def __getitem__(self, key):
            assert key == "train", "CV accessed reserved data"
            return super().__getitem__(key)

    source, output = tmp_path / "trusted.joblib", tmp_path / "cv.json"
    source.write_bytes(b"trusted fixture")
    prepared = {"labels": ["graphics", "hardware"], "splits": TrainOnly(train=training_rows())}
    monkeypatch.setattr(joblib, "load", lambda stream: prepared)
    report = cv.run(source, output, ["majority"])
    assert json.loads(output.read_text()) == report
    saved = output.read_bytes()
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Existing output reached deserialization"))
    for destination in [source, output]:
        with pytest.raises(ValueError, match="overwrite"):
            cv.run(source, destination)
    assert output.read_bytes() == saved
    assert source.read_bytes() == b"trusted fixture"


def test_cli_runs_real_five_fold_fixture_and_has_private_failures(tmp_path):
    source, output = tmp_path / "prepared.joblib", tmp_path / "cv.json"
    rows = training_rows()
    rows[0] = ("private-marker graphics rendering first", 0)
    joblib.dump({"labels": ["graphics", "hardware"], "splits": {"train": rows}}, source)
    command = [sys.executable, "-m", "terrymok.cv", "--input", str(source), "--output", str(output),
               "--models", "majority", "word_nb"]
    result = subprocess.run(command, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_bytes())
    assert len(report["candidates"]) == 2 and report["n_splits"] == 5
    assert "mean_cv_macro_f1" in json.loads(result.stdout)
    assert b"private-marker" not in output.read_bytes() + result.stdout + result.stderr
    saved = output.read_bytes()
    result = subprocess.run(command, capture_output=True, timeout=30)
    assert result.returncode == 1
    assert output.read_bytes() == saved
    assert b"private-marker" not in result.stdout + result.stderr


class DiagnosticClassifier(RecordingClassifier):
    def __init__(self, tag="diagnostic", max_iter=5):
        super().__init__(tag)
        self.max_iter = max_iter

    def fit(self, texts, targets):
        super().fit(texts, targets)
        self.n_iter_ = np.array([2, self.max_iter])
        if "graphics rendering unique0" not in texts:
            warnings.warn("private-fit-message", ConvergenceWarning)
        return self

    def predict(self, texts):
        warnings.warn("private-predict-message", UserWarning)
        return super().predict(texts)


def test_warnings_are_attributed_to_candidate_fold_and_phase_without_messages():
    with warnings.catch_warnings(record=True) as escaped:
        warnings.simplefilter("always")
        report = cv.compare_cv(training_rows(), ["graphics", "hardware"], {
            "diagnostic": DiagnosticClassifier(), "clean": RecordingClassifier("clean")})
    assert not escaped
    noisy, clean = report["candidates"]
    assert report["status"] == "complete_with_warnings"
    assert report["warning_counts"] == noisy["warning_counts"] == {"ConvergenceWarning": 1, "UserWarning": 5}
    assert clean["warning_counts"] == {}
    expected_fold = next(i for i, (_, heldout) in enumerate(cv.training_folds(
        training_rows(), ["graphics", "hardware"])[2]) if 0 in heldout)
    for row in noisy["folds"]:
        assert row["fit_convergence_warning"] == (row["fold"] == expected_fold)
        assert row["fit_warning_counts"] == ({"ConvergenceWarning": 1} if row["fold"] == expected_fold else {})
        assert row["predict_warning_counts"] == {"UserWarning": 1}
        assert row["classifier_n_iter"] == [2, 5]
        assert row["classifier_iteration_limit_reached"] is True
    assert all(row["classifier_n_iter"] is None for row in clean["folds"])
    serialized = json.dumps(report, allow_nan=False)
    assert "private-fit-message" not in serialized and "private-predict-message" not in serialized


def test_wall_clock_pause_is_not_counted_as_process_cpu_time(monkeypatch):
    wall, cpu = count(0, 10000), count(0, .25)
    monkeypatch.setattr(cv, "perf_counter", lambda: next(wall))
    monkeypatch.setattr(cv, "process_time", lambda: next(cpu))
    report = cv.compare_cv(training_rows(), ["graphics", "hardware"], {
        "majority": DummyClassifier(strategy="most_frequent")})
    assert report["status"] == "complete" and report["warning_counts"] == {}
    for row in report["candidates"][0]["folds"]:
        assert row["fit_seconds"] == row["batch_predict_seconds"] == 10000
        assert row["fit_cpu_seconds"] == row["batch_predict_cpu_seconds"] == .25
        assert row["classifier_n_iter"] is row["classifier_max_iter"] is None
        assert row["classifier_iteration_limit_reached"] is None

"""Offline development-validation comparison, train-only fitting and report privacy."""

import json
import subprocess
import sys
import warnings

import joblib
import numpy as np
import pytest
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer

from terrymok import finalists


def splits():
    train = [(f"{topic} training sample{index}", target)
             for target, topic in enumerate(("graphics rendering", "hardware memory"))
             for index in range(6)]
    validation = [("graphics rendering validation sentinel", 0), ("hardware memory validation sentinel", 1)]
    return train, validation, ["graphics", "hardware"]


@pytest.mark.parametrize("error_slices", [False, True])
def test_real_finalists_fit_features_only_on_train(monkeypatch, error_slices):
    train, validation, labels = splits()
    fitted_batches, fitted_features = [], []
    original = TfidfVectorizer.fit_transform

    def record(self, documents, y=None):
        fitted_batches.append(list(documents))
        result = original(self, documents, y)
        fitted_features.append(self)
        return result

    monkeypatch.setattr(TfidfVectorizer, "fit_transform", record)
    messages = []
    report = finalists.compare_finalists(train, validation, labels, messages.append, error_slices=error_slices)
    assert len(fitted_batches) == 3  # One char reference, two union branches; no refit.
    assert all(batch == [text for text, _ in train] for batch in fitted_batches)
    assert all("sentinel" not in feature.vocabulary_ for feature in fitted_features)
    assert len(messages) == 3
    assert [row["name"] for row in report["candidates"]] == list(finalists.FINALISTS)
    assert report["best_candidate_by_validation"] == "char"  # Exact tie with union.
    assert report["candidates"][1]["macro_f1"] == report["candidates"][2]["macro_f1"] == 1
    assert report["candidates"][0]["macro_f1"] == pytest.approx(1 / 3)
    assert report["validation_role"] == "reused_development"
    assert report["test_evaluated"] is report["model_exported"] is report["serving_artifact_replaced"] is False
    assert report["warning_counts"] == {} and report["status"] == "complete"
    for row in report["candidates"]:
        matrix = np.asarray(row["confusion_matrix_rows_true_columns_predicted"])
        assert matrix.sum() == len(validation)
        assert row["accuracy"] == matrix.trace() / matrix.sum()
        assert set(labels).issubset(row["classification_report"])
        assert row["estimator_joblib_bytes"] > 0
        assert all(row[field] >= 0 for field in ("fit_seconds", "fit_cpu_seconds",
                                                "batch_predict_seconds", "batch_predict_cpu_seconds"))
    serialized = json.dumps(report, allow_nan=False)
    assert all(text not in serialized for text, _ in train + validation)
    assert "vocabulary_" not in serialized
    assert ("error_analysis" in report) is error_slices
    if error_slices:
        analysis = report["error_analysis"]
        assert analysis["overall"]["paired_outcomes"]["both_correct"] == 2
        assert analysis["overall"]["paired_outcomes"]["net_correct_gain"] == 0
        assert analysis["by_length"][1]["reference"]["accuracy"] is None


@pytest.mark.parametrize("bad", ["blank", "overlap", "duplicate", "float", "bool", "range", "class", "labels"])
def test_invalid_splits_fail_before_fit(monkeypatch, bad):
    train, validation, labels = splits()
    if bad == "blank":
        validation[0] = (" \t", 0)
    elif bad == "overlap":
        validation[0] = ("  " + train[0][0].upper() + "  ", 0)
    elif bad == "duplicate":
        validation.append(validation[0])
    elif bad in ("float", "bool", "range"):
        validation[0] = (validation[0][0], {"float": 0.0, "bool": False, "range": 2}[bad])
    elif bad == "class":
        train = [(text, 0) for text, _ in train]
    else:
        labels = ["same", "same"]
    monkeypatch.setattr(DummyClassifier, "fit", lambda *a, **k: pytest.fail("Invalid data reached fit"))
    with pytest.raises(ValueError):
        finalists.compare_finalists(train, validation, labels)


@pytest.mark.parametrize("error_slices", [False, True])
def test_reserved_test_not_accessed_and_outputs_not_overwritten(tmp_path, monkeypatch, error_slices):
    train, validation, labels = splits()

    class DevelopmentOnly(dict):
        def __getitem__(self, key):
            assert key in ("train", "validation"), "Test split accessed"
            return super().__getitem__(key)

    source, output = tmp_path / "trusted.joblib", tmp_path / "out.json"
    source.write_bytes(b"trusted-fixture")
    monkeypatch.setattr(joblib, "load", lambda stream: {
        "labels": labels, "splits": DevelopmentOnly(train=train, validation=validation)})
    report = finalists.run(source, output, error_slices=error_slices)
    assert json.loads(output.read_text()) == report
    saved = output.read_bytes()
    monkeypatch.setattr(joblib, "load", lambda *a: pytest.fail("Preflight reached deserialization"))
    for destination in (source, output, tmp_path / "absent" / "new.json"):
        with pytest.raises(ValueError):
            finalists.run(source, destination, error_slices=error_slices)
    assert output.read_bytes() == saved and source.read_bytes() == b"trusted-fixture"


def test_invalid_slice_option_fails_before_load_or_fit(tmp_path, monkeypatch):
    monkeypatch.setattr(joblib, "load", lambda *a: pytest.fail("Bad option reached load"))
    monkeypatch.setattr(DummyClassifier, "fit", lambda *a: pytest.fail("Bad option reached fit"))
    with pytest.raises(ValueError, match="boolean"):
        finalists.run(tmp_path / "absent.joblib", tmp_path / "out.json", error_slices="yes")
    with pytest.raises(ValueError, match="boolean"):
        finalists.compare_finalists(*splits(), error_slices=1)


def test_warnings_attributed_and_messages_private(monkeypatch):
    original_fit, original_predict = DummyClassifier.fit, DummyClassifier.predict

    def fit(self, *args, **kwargs):
        warnings.warn("private fit text", ConvergenceWarning)
        return original_fit(self, *args, **kwargs)

    def predict(self, *args, **kwargs):
        warnings.warn("private prediction text", UserWarning)
        return original_predict(self, *args, **kwargs)

    monkeypatch.setattr(DummyClassifier, "fit", fit)
    monkeypatch.setattr(DummyClassifier, "predict", predict)
    report = finalists.compare_finalists(*splits())
    assert report["status"] == "complete_with_warnings"
    assert report["warning_counts"] == {"ConvergenceWarning": 1, "UserWarning": 1}
    assert report["candidates"][0]["fit_warning_counts"] == {"ConvergenceWarning": 1}
    assert report["candidates"][0]["predict_warning_counts"] == {"UserWarning": 1}
    assert "private" not in json.dumps(report)


@pytest.mark.parametrize("predictions", [[0], [0.0, 1.0], [True, False], [0, 2]])
def test_invalid_model_predictions_rejected(monkeypatch, predictions):
    monkeypatch.setattr(DummyClassifier, "predict", lambda *a: np.asarray(predictions))
    with pytest.raises(ValueError, match="prediction"):
        finalists.compare_finalists(*splits())


def test_cli_round_trip_and_private_failure(tmp_path):
    train, validation, labels = splits()
    source, output = tmp_path / "prepared.joblib", tmp_path / "report.json"
    joblib.dump({"labels": labels, "splits": {"train": train, "validation": validation}}, source)
    command = [sys.executable, "-m", "terrymok.finalists", "--input", str(source), "--output", str(output),
               "--error-slices"]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["status"] == "complete"
    assert json.loads(output.read_text())["validation_size"] == 2
    assert json.loads(output.read_text())["error_analysis"]["overall"]["support"] == 2
    previous = output.read_bytes()
    repeated = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert repeated.returncode == 1 and output.read_bytes() == previous
    assert str(tmp_path) not in repeated.stderr and "Traceback" not in repeated.stderr
    assert all(text not in result.stdout + result.stderr for text, _ in train + validation)

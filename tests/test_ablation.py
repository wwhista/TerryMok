"""Offline ablation integration, reserved-split isolation and private CLI failures."""

import json
import subprocess
import sys
import warnings

import joblib
import numpy as np
import pytest
from sklearn.exceptions import ConvergenceWarning
from sklearn.pipeline import Pipeline

from terrymok import ablation


def rows():
    return [(f"{topic} {term} unique{index}", target)
            for target, (topic, term) in enumerate([("graphics", "rendering"), ("hardware", "memory")])
            for index in range(6)]


def test_real_pipelines_share_training_folds_and_report_paired_differences(monkeypatch):
    events = []
    original = Pipeline.fit

    def record(self, texts, targets, **kwargs):
        if "classifier" in self.named_steps:
            events.append(tuple(texts))
        return original(self, texts, targets, **kwargs)

    monkeypatch.setattr(Pipeline, "fit", record)
    progress = []
    report = ablation.compare_ablation(rows(), ["graphics", "hardware"], svd_components=2,
                                      progress=progress.append)
    assert len(progress) == 9
    assert progress[0] == "Fitting candidate 1/9: majority"
    assert progress[-1] == "Fitting candidate 9/9: word_char_svd_stats"
    assert all(text not in " ".join(progress) for text, _ in rows())
    assert len(events) == 40  # Eight SVMs, five folds each; no full-data refit.
    for offset in range(0, 40, 5):
        assert events[offset:offset + 5] == events[:5]
    assert all(len(batch) < len(rows()) for batch in events)
    assert report["planned_fits"] == 45
    assert report["validation_evaluated"] is report["test_evaluated"] is False
    assert report["serving_artifact_replaced"] is False
    assert len(report["candidates"]) == 9 and len(report["contrasts"]) == 8
    candidates = {row["name"]: row for row in report["candidates"]}
    for contrast in report["contrasts"]:
        a = candidates[contrast["candidate"]]["folds"]
        b = candidates[contrast["reference"]]["folds"]
        for metric in ("accuracy", "macro_f1"):
            expected = np.array([x[metric] - y[metric] for x, y in zip(a, b)])
            np.testing.assert_allclose([row[metric] for row in contrast["fold_differences"]], expected)
            assert contrast["summary"][metric]["mean"] == pytest.approx(expected.mean())
            assert contrast["summary"][metric]["std"] == pytest.approx(expected.std(ddof=0))
    assert all(text not in json.dumps(report, allow_nan=False) for text, _ in rows())
    candidates["word"]["folds"].reverse()
    with pytest.raises(ValueError, match="matching"):
        ablation.paired_contrasts(report["candidates"])


@pytest.mark.parametrize("rank,seed", [(True, 42), (0, 42), (-1, 42), (257, 42),
    (2.5, 42), (2, True), (2, -1), (2, 2**32)])
def test_bad_configuration_fails_before_loading_data(tmp_path, monkeypatch, rank, seed):
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Invalid settings reached loading"))
    with pytest.raises(ValueError):
        ablation.run(tmp_path / "absent.joblib", tmp_path / "out.json", rank, seed)
    assert not (tmp_path / "out.json").exists()


def test_runner_only_reads_train_and_protects_existing_files(tmp_path, monkeypatch):
    class TrainOnly(dict):
        def __getitem__(self, key):
            assert key == "train", "Reserved split accessed"
            return super().__getitem__(key)

    source, output = tmp_path / "trusted.joblib", tmp_path / "out.json"
    source.write_bytes(b"trusted-fixture")
    monkeypatch.setattr(joblib, "load", lambda stream: {
        "labels": ["graphics", "hardware"], "splits": TrainOnly(train=rows())})
    report = ablation.run(source, output, svd_components=2)
    assert json.loads(output.read_text()) == report
    saved = output.read_bytes()
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Preflight reached loading"))
    for destination in (source, output, tmp_path / "missing" / "new.json"):
        with pytest.raises(ValueError):
            ablation.run(source, destination, svd_components=2)
    assert output.read_bytes() == saved and source.read_bytes() == b"trusted-fixture"


def test_warning_messages_are_private_and_not_reported_as_clean(monkeypatch):
    original = ablation.compare_cv

    def warning_cv(*args, **kwargs):
        warnings.warn("private-message-marker", ConvergenceWarning)
        return original(*args, **kwargs)

    monkeypatch.setattr(ablation, "compare_cv", warning_cv)
    report = ablation.compare_ablation(rows(), ["graphics", "hardware"], svd_components=2)
    assert report["status"] == "complete_with_warnings"
    assert report["warning_counts"]["ConvergenceWarning"] >= 1
    assert report["unattributed_warning_counts"] == {"ConvergenceWarning": 1}
    assert "private-message-marker" not in json.dumps(report)


def test_cli_success_and_bad_rank_failure_preserve_private_input(tmp_path):
    source, output = tmp_path / "prepared.joblib", tmp_path / "out.json"
    training = rows()
    training[0] = ("private-marker graphics rendering first", 0)
    joblib.dump({"labels": ["graphics", "hardware"], "splits": {"train": training}}, source)
    command = [sys.executable, "-m", "terrymok.ablation", "--input", str(source), "--output", str(output)]
    failure = subprocess.run(command + ["--svd-components", "128"], capture_output=True, timeout=30)
    assert failure.returncode == 1 and not output.exists()
    assert b"private-marker" not in failure.stdout + failure.stderr
    success = subprocess.run(command + ["--svd-components", "2", "--max-iter", "37"], capture_output=True, timeout=30)
    assert success.returncode == 0, success.stderr
    assert b"Fitting candidate 9/9" in success.stderr
    assert len(json.loads(success.stdout)["mean_cv_macro_f1"]) == 9
    report = json.loads(output.read_bytes())
    assert report["max_iter"] == 37
    for candidate in report["candidates"][1:]:
        assert candidate["parameters"]["classifier__max_iter"] == 37
        assert all(fold["classifier_max_iter"] == 37 for fold in candidate["folds"])
    assert b"private-marker" not in success.stdout + success.stderr + output.read_bytes()


@pytest.mark.parametrize("names", [[], ["char", "char"], ["unknown"]])
def test_invalid_subset_is_rejected_before_loading(tmp_path, monkeypatch, names):
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Invalid subset reached loading"))
    with pytest.raises(ValueError, match="candidates"):
        ablation.run(tmp_path / "absent", tmp_path / "out.json", names=names)


def test_subset_has_only_available_contrasts_and_preserves_warning_totals(monkeypatch):
    from sklearn.pipeline import Pipeline
    original = Pipeline.fit

    def warn_fit(self, *args, **kwargs):
        if "classifier" in self.named_steps:
            warnings.warn("private-inside-fit", ConvergenceWarning)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Pipeline, "fit", warn_fit)
    report = ablation.compare_ablation(rows(), ["graphics", "hardware"],
                                      names=["majority", "char", "word_char"])
    assert report["planned_fits"] == 15 and report["full_ablation"] is False
    assert report["evaluated_candidates"] == ["majority", "char", "word_char"]
    assert len(report["contrasts"]) == 1
    assert report["contrasts"][0]["reference"] == "char"
    assert report["warning_counts"] == {"ConvergenceWarning": 10}
    assert report["unattributed_warning_counts"] == {}
    assert report["status"] == "complete_with_warnings"
    for candidate in report["candidates"][1:]:
        assert all(row["classifier_n_iter"] and row["classifier_max_iter"] == 5000 for row in candidate["folds"])
    assert "private-inside-fit" not in json.dumps(report)


@pytest.mark.parametrize("budget", [True, 0, -1, 1.5, 100001, "20000"])
def test_invalid_iteration_budget_rejected_before_loading(tmp_path, monkeypatch, budget):
    monkeypatch.setattr(joblib, "load", lambda stream: pytest.fail("Invalid budget reached loading"))
    with pytest.raises(ValueError, match="Iteration budget"):
        ablation.run(tmp_path / "absent", tmp_path / "out.json", max_iter=budget)
    assert not (tmp_path / "out.json").exists()


def test_iteration_budget_changes_only_the_solver_limit():
    from terrymok.cv import parameter_value
    default = ablation.ablation_candidates()
    explicit = ablation.ablation_candidates(max_iter=5000)
    extended = ablation.ablation_candidates(max_iter=20000)
    for name in default:
        before = {k: parameter_value(v) for k, v in default[name].get_params(deep=True).items()}
        same = {k: parameter_value(v) for k, v in explicit[name].get_params(deep=True).items()}
        after = {k: parameter_value(v) for k, v in extended[name].get_params(deep=True).items()}
        assert before == same
        if name != "majority":
            assert after.pop("classifier__max_iter") == 20000
            assert before.pop("classifier__max_iter") == 5000
        assert before == after

"""Explicit five-fold train-only comparison; never replace the serving artifact."""

import argparse
import hashlib
import io
import json
import platform
from numbers import Integral
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import scipy
import sklearn
import threadpoolctl
from sklearn.base import BaseEstimator, clone
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold

from terrymok.data import RANDOM_STATE, fingerprint
from terrymok.models import cv_candidates

FOLDS = 5


def parameter_value(value):
    """Record constructor parameters without unstable object memory addresses."""
    if value is None or type(value) in (str, bool, int):
        return value
    if isinstance(value, (float, np.floating)) and np.isfinite(value):
        return float(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (list, tuple)):
        return [parameter_value(item) for item in value]
    if isinstance(value, dict):
        return {key: parameter_value(item) for key, item in value.items()}
    if isinstance(value, BaseEstimator):
        return {"estimator": type(value).__module__ + "." + type(value).__qualname__}
    if callable(value) and hasattr(value, "__module__") and hasattr(value, "__qualname__"):
        return {"callable": value.__module__ + "." + value.__qualname__}
    raise ValueError("Unsupported constructor parameter; use explicit reproducible settings")


def mean_std(values):
    return {"mean": float(np.mean(values)), "std": float(np.std(values, ddof=0))}


def training_folds(train, labels, seed=RANDOM_STATE):
    """Validate the train pool and define the common five-fold protocol."""
    if (not train or not labels or any(not isinstance(label, str) or not label.strip() for label in labels)
            or len(set(labels)) != len(labels) or type(seed) is not int):
        raise ValueError("Nonempty training rows, unique labels and an integer seed required")
    texts, targets, seen = [], [], set()
    for text, target in train:
        if (not isinstance(text, str) or isinstance(target, bool) or not isinstance(target, Integral)
                or not 0 <= target < len(labels)):
            raise ValueError("Invalid training text or target")
        key = fingerprint(text)
        if key is None or key in seen:
            raise ValueError("Blank or normalized duplicate training rows are not allowed")
        seen.add(key)
        texts.append(text)
        targets.append(int(target))
    targets = np.asarray(targets)
    counts = np.bincount(targets, minlength=len(labels))
    if len(labels) < 2 or (counts < FOLDS).any():
        raise ValueError("Every declared class needs at least five distinct training rows")
    folds = list(StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=seed).split(texts, targets))
    assignment = np.empty(len(texts), dtype=int)
    fold_info = []
    for fold, (fit, heldout) in enumerate(folds):
        assignment[heldout] = fold
        fold_info.append({"fold": fold, "train_size": len(fit), "validation_size": len(heldout),
            "validation_class_counts": {label: int((targets[heldout] == index).sum())
                                        for index, label in enumerate(labels)}})
    assignment_bytes = json.dumps(assignment.tolist(), separators=(",", ":")).encode("utf-8")
    return texts, targets, folds, fold_info, hashlib.sha256(assignment_bytes).hexdigest()


def compare_cv(train, labels, models=None, seed=RANDOM_STATE, progress=None):
    """Receive training rows only; every candidate uses the same fixed five folds."""
    texts, targets, folds, fold_info, fold_digest = training_folds(train, labels, seed)
    models = cv_candidates(seed) if models is None else models
    if not models or any(not isinstance(name, str) or not name.strip() for name in models):
        raise ValueError("At least one named candidate is required")
    class_ids = list(range(len(labels)))
    results = []
    for candidate_index, (name, prototype) in enumerate(models.items(), start=1):
        if progress is not None:
            progress(f"Fitting candidate {candidate_index}/{len(models)}: {name}")
        parameters = {key: parameter_value(value) for key, value in prototype.get_params(deep=True).items()}
        scores = []
        # Bound native math threads too; no nested process/thread pools are created.
        with threadpoolctl.threadpool_limits(limits=1):
            for fold, (fit, heldout) in enumerate(folds):
                fitted = clone(prototype)
                started = perf_counter()
                fitted.fit([texts[index] for index in fit], targets[fit])
                fit_seconds = perf_counter() - started
                query = [texts[index] for index in heldout]
                started = perf_counter()
                predictions = np.asarray(fitted.predict(query))
                predict_seconds = perf_counter() - started
                if (predictions.shape != (len(heldout),) or predictions.dtype.kind not in "iu"
                        or not np.isin(predictions, class_ids).all()):
                    raise ValueError("Invalid candidate prediction count or class IDs")
                with io.BytesIO() as buffer:
                    joblib.dump(fitted, buffer, compress=0)
                    estimator_bytes = buffer.tell()
                scores.append({"fold": fold,
                    "macro_f1": float(f1_score(targets[heldout], predictions, labels=class_ids,
                                               average="macro", zero_division=0)),
                    "accuracy": float(accuracy_score(targets[heldout], predictions)),
                    "classification_report": classification_report(targets[heldout], predictions,
                        labels=class_ids, target_names=labels, output_dict=True, zero_division=0),
                    "confusion_matrix_rows_true_columns_predicted": confusion_matrix(
                        targets[heldout], predictions, labels=class_ids).tolist(),
                    "fit_seconds": fit_seconds, "batch_predict_seconds": predict_seconds,
                    "fold_estimator_joblib_bytes": estimator_bytes})
                del fitted
        metrics = ("macro_f1", "accuracy", "fit_seconds", "batch_predict_seconds", "fold_estimator_joblib_bytes")
        results.append({"name": name, "parameters": parameters, "folds": scores,
            "summary": {metric: mean_std([row[metric] for row in scores]) for metric in metrics},
            "per_class": {label: {metric: mean_std([row["classification_report"][label][metric]
                for row in scores]) for metric in ("precision", "recall", "f1-score")} for label in labels}})
    best = max(results, key=lambda row: row["summary"]["macro_f1"]["mean"])
    return {"protocol": "Five identical stratified folds within train only; no validation/test access or final refit",
        "random_state": seed, "n_splits": FOLDS, "native_thread_limit": 1,
        "train_size": len(texts), "labels": list(labels), "folds": fold_info,
        "fold_assignment_sha256": fold_digest,
        "selection_metric": "mean_cv_macro_f1", "best_candidate_by_cv": best["name"],
        "validation_evaluated": False, "test_evaluated": False, "serving_artifact_replaced": False,
        "candidates": results,
        "versions": {"python": platform.python_version(), "sklearn": sklearn.__version__,
            "numpy": np.__version__, "scipy": scipy.__version__, "joblib": joblib.__version__,
            "threadpoolctl": threadpoolctl.__version__},
        "platform": {"system": platform.system(), "machine": platform.machine()},
        "limitations": "CV means are unweighted across five folds; std uses ddof=0 and is not a confidence interval. "
            "Near-duplicates/threads are not detected. Timings are one local in-process batch per fold, not HTTP latency. "
            "Uncompressed fold estimator bytes are not final-model size or RAM. No independent quality claim."}


def run(input_path, output_path, names=None, seed=RANDOM_STATE):
    source, destination = Path(input_path), Path(output_path)
    if source.resolve() == destination.resolve() or destination.exists():
        raise ValueError("Output must be new and must not overwrite an input")
    if not destination.parent.is_dir():
        raise ValueError("Create the report directory before starting CV")
    models = cv_candidates(seed)
    if names is not None:
        if not names or len(set(names)) != len(names) or not set(names).issubset(models):
            raise ValueError("Choose distinct known candidates")
        models = {name: models[name] for name in names}
    raw = source.read_bytes()
    # Trusted local preparation output only. Never load a third-party joblib file.
    prepared = joblib.load(io.BytesIO(raw))
    report = compare_cv(prepared["splits"]["train"], prepared["labels"], models, seed)
    report["prepared_data_sha256"] = hashlib.sha256(raw).hexdigest()
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/prepared.joblib"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", nargs="+", choices=list(cv_candidates()))
    parser.add_argument("--seed", type=int, default=RANDOM_STATE)
    args = parser.parse_args()
    try:
        report = run(args.input, args.output, args.models, args.seed)
    except (OSError, ValueError, TypeError, KeyError, EOFError) as error:
        parser.exit(1, f"CV comparison failed ({type(error).__name__}); no successful report produced.\n")
    print(json.dumps({"best_candidate_by_cv": report["best_candidate_by_cv"],
        "mean_cv_macro_f1": {row["name"]: row["summary"]["macro_f1"]["mean"]
                             for row in report["candidates"]}}, indent=2))


if __name__ == "__main__":
    main()

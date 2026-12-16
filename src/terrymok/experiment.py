"""Compare fixed candidates on validation only; never score the test set."""

import json
import io
import platform
from statistics import median
from pathlib import Path
from time import perf_counter

import joblib
import sklearn
from sklearn.base import clone
from sklearn.metrics import accuracy_score, classification_report, f1_score

from terrymok.data import RANDOM_STATE
from terrymok.models import candidates


def select_model(train, validation, models=None):
    """Ties retain candidate insertion order, independent of noisy timings."""
    if not train or not validation:
        raise ValueError("Training and validation must be nonempty")
    models = candidates() if models is None else models
    if not models:
        raise ValueError("At least one candidate is required")
    train_text, train_y = zip(*train)
    val_text, val_y = zip(*validation)
    rows = []
    winner = None
    best_score = -1.0
    for name, estimator in models.items():
        fitted = clone(estimator)
        start = perf_counter()
        fitted.fit(list(train_text), train_y)
        fit_seconds = perf_counter() - start
        start = perf_counter()
        predictions = fitted.predict(list(val_text))
        predict_seconds = perf_counter() - start
        repeats = []
        for _ in range(5):
            start = perf_counter()
            repeated = fitted.predict(list(val_text))
            repeats.append(perf_counter() - start)
            if list(repeated) != list(predictions):
                raise ValueError('Repeated predictions changed during benchmarking')
        with io.BytesIO() as buffer:
            joblib.dump(fitted, buffer, compress=0)
            serialized_bytes = buffer.tell()
        score = float(f1_score(val_y, predictions, average="macro", zero_division=0))
        rows.append({"name": name, "macro_f1": score,
                     "accuracy": float(accuracy_score(val_y, predictions)),
                     "fit_seconds": fit_seconds, "validation_batch_predict_seconds": predict_seconds,
                     "estimator_joblib_bytes": serialized_bytes,
                     "warm_batch_predict_seconds": repeats,
                     "warm_batch_predict_seconds_median": median(repeats),
                     "classification_report": classification_report(val_y, predictions, output_dict=True, zero_division=0)})
        if score > best_score:
            best_score, winner = score, (name, fitted)
    return winner, {"selection_metric": "validation_macro_f1", "winner": winner[0],
                    "train_size": len(train), "validation_size": len(validation),
                    "candidates": rows, "test_evaluated": False}


def main():
    # Only load this project's locally generated, trusted artifact.
    prepared = joblib.load("data/prepared.joblib")
    (name, model), report = select_model(prepared["splits"]["train"], prepared["splits"]["validation"])
    report.update(python_version=platform.python_version(), sklearn_version=sklearn.__version__,
                  random_state=RANDOM_STATE, labels=prepared["labels"])
    Path("artifacts").mkdir(exist_ok=True)
    Path("reports").mkdir(exist_ok=True)
    joblib.dump({"pipeline": model, "labels": prepared["labels"], "candidate": name}, "artifacts/selected-model.joblib")
    report["selected_artifact_bytes"] = Path("artifacts/selected-model.joblib").stat().st_size
    Path("reports/experiments.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"winner": name, "scores": {row["name"]: row["macro_f1"] for row in report["candidates"]}}, indent=2))


if __name__ == "__main__":
    main()

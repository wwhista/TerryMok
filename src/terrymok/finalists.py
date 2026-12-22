"""Fixed train-CV finalists on reused development validation; report only."""

import argparse
import hashlib
import io
import json
import platform
import sys
import warnings
from collections import Counter
from numbers import Integral
from pathlib import Path
from time import perf_counter, process_time

import joblib
import numpy as np
import scipy
import sklearn
import threadpoolctl
from sklearn.base import clone
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from terrymok.ablation import selected_candidates
from terrymok.cv import iteration_diagnostics, parameter_value
from terrymok.data import RANDOM_STATE, fingerprint
from terrymok.error_slices import compare_errors

FINALISTS = ("majority", "char", "word_char")


def validated_splits(train, validation, labels):
    """Reject invalid labels, missing classes, blanks and normalized overlap before fit."""
    if (len(labels) < 2 or any(not isinstance(label, str) or not label.strip() for label in labels)
            or len(set(labels)) != len(labels)):
        raise ValueError("At least two unique nonempty class names required")
    seen, splits = set(), []
    for rows in (train, validation):
        texts, targets = [], []
        for text, target in rows:
            if (not isinstance(text, str) or isinstance(target, bool) or not isinstance(target, Integral)
                    or not 0 <= target < len(labels)):
                raise ValueError("Invalid text or target")
            key = fingerprint(text)
            if key is None or key in seen:
                raise ValueError("Blank, duplicate or overlapping train/validation text")
            seen.add(key)
            texts.append(text)
            targets.append(int(target))
        if set(targets) != set(range(len(labels))):
            raise ValueError("Every declared class must occur in both splits")
        splits.append((texts, np.asarray(targets)))
    return splits


def compare_finalists(train, validation, labels, progress=None, *, error_slices=False):
    """Exactly three fits, fixed order/settings, no validation refit or artifact export."""
    if type(error_slices) is not bool:
        raise ValueError("Error slices must be enabled with a boolean")
    (texts, targets), (queries, truth) = validated_splits(train, validation, labels)
    models = selected_candidates(128, RANDOM_STATE, FINALISTS)
    class_ids = list(range(len(labels)))
    results, counts = [], Counter()
    paired_predictions = {}
    with threadpoolctl.threadpool_limits(limits=1):
        for index, (name, prototype) in enumerate(models.items(), 1):
            if progress is not None:
                progress(f"Fitting finalist {index}/{len(models)}: {name}")
            fitted = clone(prototype)
            with warnings.catch_warnings(record=True) as fit_warnings:
                warnings.simplefilter("always")
                start, cpu = perf_counter(), process_time()
                fitted.fit(texts, targets)
                fit_cpu, fit_wall = process_time() - cpu, perf_counter() - start
            with warnings.catch_warnings(record=True) as predict_warnings:
                warnings.simplefilter("always")
                start, cpu = perf_counter(), process_time()
                predictions = np.asarray(fitted.predict(queries))
                predict_cpu, predict_wall = process_time() - cpu, perf_counter() - start
            if (predictions.shape != truth.shape or predictions.dtype.kind not in "iu"
                    or not np.isin(predictions, class_ids).all()):
                raise ValueError("Invalid prediction count or class IDs")
            if error_slices and name in ("char", "word_char"):
                paired_predictions[name] = predictions.copy()
            fit_counts = Counter(item.category.__name__ for item in fit_warnings)
            predict_counts = Counter(item.category.__name__ for item in predict_warnings)
            counts.update(fit_counts)
            counts.update(predict_counts)
            with io.BytesIO() as buffer:
                joblib.dump(fitted, buffer, compress=0)
                estimator_bytes = buffer.tell()
            results.append({"name": name,
                "parameters": {key: parameter_value(value) for key, value in prototype.get_params(deep=True).items()},
                "macro_f1": float(f1_score(truth, predictions, labels=class_ids, average="macro", zero_division=0)),
                "accuracy": float(accuracy_score(truth, predictions)),
                "classification_report": classification_report(truth, predictions, labels=class_ids,
                    target_names=labels, output_dict=True, zero_division=0),
                "confusion_matrix_rows_true_columns_predicted": confusion_matrix(truth, predictions, labels=class_ids).tolist(),
                "fit_seconds": fit_wall, "fit_cpu_seconds": fit_cpu,
                "batch_predict_seconds": predict_wall, "batch_predict_cpu_seconds": predict_cpu,
                "estimator_joblib_bytes": estimator_bytes,
                "fit_warning_counts": dict(fit_counts), "predict_warning_counts": dict(predict_counts),
                **iteration_diagnostics(fitted)})
            del fitted
    best = max(results, key=lambda row: row["macro_f1"])
    report = {"protocol_version": 1,
        "protocol": "Three fixed train-CV finalists fitted on train only; reused development validation comparison",
        "selection_metric": "validation_macro_f1", "tie_break_order": list(FINALISTS),
        "best_candidate_by_validation": best["name"],
        "status": "complete_with_warnings" if counts else "complete", "warning_counts": dict(counts),
        "random_state": RANDOM_STATE, "native_thread_limit": 1, "planned_fits": 3,
        "labels": list(labels), "train_size": len(texts), "validation_size": len(queries),
        "class_counts": {split: {label: int((values == i).sum()) for i, label in enumerate(labels)}
                         for split, values in (("train", targets), ("validation", truth))},
        "validation_evaluated": True, "validation_role": "reused_development",
        "test_evaluated": False, "serving_artifact_replaced": False, "model_exported": False,
        "candidates": results,
        "versions": {"python": platform.python_version(), "sklearn": sklearn.__version__,
            "numpy": np.__version__, "scipy": scipy.__version__, "joblib": joblib.__version__,
            "threadpoolctl": threadpoolctl.__version__},
        "platform": {"system": platform.system(), "machine": platform.machine()},
        "limitations": "Validation was previously used for development and selection; this is not an independent holdout. "
            "The highest score is descriptive, not deployment approval or a significance test. "
            "No test scoring, tuning, retries, validation refit or model/policy replacement. "
            "Normalized exact duplicates are rejected; near-duplicates and thread overlap are not detected. "
            "Warnings record categories only; no warning is not proof of convergence. "
            "Timings are one local in-process fit/batch, not HTTP latency; CPU excludes waiting. "
            "Serialized estimator bytes are uncompressed and are not RAM usage. "
            "20 Newsgroups contains historical English posts, not support tickets."}
    if error_slices:
        report["error_analysis"] = compare_errors(queries, truth, paired_predictions["char"],
                                                  paired_predictions["word_char"], labels)
    return report


def run(input_path, output_path, progress=None, *, error_slices=False):
    source, destination = Path(input_path), Path(output_path)
    if (destination.exists() or source.resolve() == destination.resolve()
            or not destination.parent.is_dir()):
        raise ValueError("Output must be new, separate from input and in an existing directory")
    if type(error_slices) is not bool:
        raise ValueError("Error slices must be enabled with a boolean")
    raw = source.read_bytes()
    # Only the owner's locally generated trusted preparation output, never third-party joblib.
    prepared = joblib.load(io.BytesIO(raw))
    report = compare_finalists(prepared["splits"]["train"], prepared["splits"]["validation"],
                               prepared["labels"], progress, error_slices=error_slices)
    report["prepared_data_sha256"] = hashlib.sha256(raw).hexdigest()
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/prepared.joblib"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--error-slices", action="store_true",
                        help="Add aggregate paired errors by fixed message length and true class")
    args = parser.parse_args()
    try:
        report = run(args.input, args.output, lambda message: print(message, file=sys.stderr, flush=True),
                     error_slices=args.error_slices)
    except (OSError, ValueError, TypeError, KeyError, EOFError) as error:
        parser.exit(1, f"Finalist comparison failed ({type(error).__name__}); no successful report produced.\n")
    print(json.dumps({"status": report["status"],
        "best_candidate_by_validation": report["best_candidate_by_validation"],
        "validation_macro_f1": {row["name"]: row["macro_f1"] for row in report["candidates"]}}, indent=2))


if __name__ == "__main__":
    main()

"""Bounded training-only GridSearchCV; retain every configuration without refitting."""

import argparse
import hashlib
import io
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import threadpoolctl
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, ParameterGrid

from terrymok.cv import FOLDS, compare_cv, parameter_value, training_folds
from terrymok.data import strict_json
from terrymok.models import cv_candidates

MAX_CONFIGURATIONS = 12


def validate_plan(plan):
    """Constrain both settings and fit budget before reading corpus artifacts."""
    if (not isinstance(plan, dict) or set(plan) != {"schema_version", "seed", "folds", "searches"}
            or type(plan["schema_version"]) is not int or plan["schema_version"] != 1
            or type(plan["seed"]) is not int or not 0 <= plan["seed"] < 2**32
            or type(plan["folds"]) is not int or plan["folds"] != FOLDS
            or not isinstance(plan["searches"], list) or not plan["searches"]):
        raise ValueError("Invalid search plan schema, seed or fold count")
    searches, seen, configurations = [], set(), 0
    for spec in plan["searches"]:
        if (not isinstance(spec, dict) or set(spec) != {"model", "hypothesis", "C", "ngram_range"}
                or not isinstance(spec["model"], str) or spec["model"] not in {"word_svm", "char_svm"}
                or spec["model"] in seen or not isinstance(spec["hypothesis"], str)
                or not spec["hypothesis"].strip() or len(spec["hypothesis"]) > 2000):
            raise ValueError("Invalid search family, hypothesis or duplicate family")
        seen.add(spec["model"])
        strengths, ranges = spec["C"], spec["ngram_range"]
        if (not isinstance(strengths, list) or not strengths
                or any(type(value) not in (int, float) or not np.isfinite(value) or value <= 0
                       for value in strengths) or len(set(strengths)) != len(strengths)):
            raise ValueError("C values must be distinct positive finite numbers")
        if not isinstance(ranges, list) or not ranges:
            raise ValueError("Nonempty ngram ranges required")
        limit = 3 if spec["model"] == "word_svm" else 6
        for value in ranges:
            if (not isinstance(value, list) or len(value) != 2 or any(type(n) is not int for n in value)
                    or not 1 <= value[0] <= value[1] <= limit):
                raise ValueError("Invalid or unbounded ngram range")
        if len(set(map(tuple, ranges))) != len(ranges):
            raise ValueError("Duplicate ngram ranges")
        grid = {"classifier__C": strengths, "features__tfidf__ngram_range": list(map(tuple, ranges))}
        configurations += len(ParameterGrid(grid))
        searches.append((spec["model"], grid))
    if configurations > MAX_CONFIGURATIONS:
        raise ValueError("Search plan exceeds the twelve-configuration budget")
    return searches


def finite_value(value):
    return float(value) if np.isfinite(value) else None


def search_train(train, labels, plan, progress=None):
    searches = validate_plan(plan)
    seed = plan["seed"]
    texts, targets, folds, _, fold_digest = training_folds(train, labels, seed)
    models = cv_candidates(seed)
    baseline = compare_cv(train, labels, {"majority": models["majority"]}, seed)
    assert baseline["fold_assignment_sha256"] == fold_digest
    class_ids = list(range(len(labels)))
    metric_names = ["macro_f1", "accuracy"] + [
        f"{metric}_class_{index}" for index in class_ids for metric in ("precision", "recall", "f1")]

    def score(estimator, query, actual):
        predicted = np.asarray(estimator.predict(query))
        if (predicted.shape != (len(actual),) or predicted.dtype.kind not in "iu"
                or not np.isin(predicted, class_ids).all()):
            raise ValueError("Invalid candidate predictions")
        precision, recall, f1, _ = precision_recall_fscore_support(
            actual, predicted, labels=class_ids, zero_division=0)
        result = {"macro_f1": float(f1_score(actual, predicted, labels=class_ids,
                    average="macro", zero_division=0)), "accuracy": float(accuracy_score(actual, predicted))}
        for index in class_ids:
            result.update({f"precision_class_{index}": float(precision[index]),
                           f"recall_class_{index}": float(recall[index]), f"f1_class_{index}": float(f1[index])})
        return result

    results = []
    for name, grid in searches:
        combinations = list(ParameterGrid(grid))
        if progress:
            progress(f"Searching {name}: {len(combinations)} configurations, {len(combinations) * FOLDS} fold fits")
        search = GridSearchCV(models[name], grid, scoring=score, cv=folds, refit=False,
                              n_jobs=1, return_train_score=False, error_score=np.nan)
        error_type = None
        with warnings.catch_warnings(record=True) as captured, threadpoolctl.threadpool_limits(limits=1):
            warnings.simplefilter("always")
            try:
                search.fit(texts, targets)
            except ValueError as error:
                # All-failed searches can include source text in sklearn's warning/error text.
                error_type = type(error).__name__
        warning_counts = dict(Counter(warning.category.__name__ for warning in captured))
        values = None if error_type else search.cv_results_
        trials = []
        for index, parameters in enumerate(combinations):
            fold_scores = [{"fold": fold, **{metric: None if values is None else finite_value(
                values[f"split{fold}_test_{metric}"][index]) for metric in metric_names}}
                for fold in range(FOLDS)]
            complete = all(row[metric] is not None for row in fold_scores for metric in metric_names)
            summary = {metric: {stat: None if values is None else finite_value(values[
                f"{stat}_test_{metric}"][index]) for stat in ("mean", "std")} for metric in metric_names}
            trials.append({"index": index, "parameters": parameter_value(parameters),
                "status": "complete" if complete else "failed_or_incomplete", "folds": fold_scores,
                "summary": summary,
                "fit_seconds": {stat: None if values is None else finite_value(values[f"{stat}_fit_time"][index])
                                for stat in ("mean", "std")},
                "score_seconds": {stat: None if values is None else finite_value(values[f"{stat}_score_time"][index])
                                  for stat in ("mean", "std")},
                "prediction_seconds": None, "estimator_joblib_bytes": None})
        results.append({"model": name, "prototype_parameters": {
            key: parameter_value(value) for key, value in models[name].get_params(deep=True).items()},
            "warning_counts": warning_counts, "error_type": error_type, "trials": trials})
        if progress:
            progress(f"Finished {name}: {sum(row['status'] == 'complete' for row in trials)}/{len(trials)} complete")

    baseline_candidate = baseline["candidates"][0]
    best = {"model": "majority", "index": None, "parameters": baseline_candidate["parameters"],
            "mean_cv_macro_f1": baseline_candidate["summary"]["macro_f1"]["mean"]}
    for result in results:
        for trial in result["trials"]:
            value = trial["summary"]["macro_f1"]["mean"]
            if trial["status"] == "complete" and value > best["mean_cv_macro_f1"]:
                best = {"model": result["model"], "index": trial["index"], "parameters": trial["parameters"],
                        "mean_cv_macro_f1": value}
    complete = all(trial["status"] == "complete" for result in results for trial in result["trials"])
    warnings_present = any(result["warning_counts"] for result in results)
    report = {key: value for key, value in baseline.items() if key not in {
        "candidates", "best_candidate_by_cv", "protocol", "selection_metric",
        "diagnostics_version", "diagnostics_limitations", "warning_counts", "status"}}
    report.update(protocol="Bounded GridSearchCV on five common train folds only; refit=False; no validation/test access",
        selection_metric="mean_train_cv_macro_f1", status="partial_or_failed" if not complete else
        "complete_with_warnings" if warnings_present else "complete",
        plan=plan, baseline=baseline_candidate, searches=results, best_configuration=best,
        planned_configurations=sum(len(list(ParameterGrid(grid))) for _, grid in searches),
        planned_fits=FOLDS * (1 + sum(len(list(ParameterGrid(grid))) for _, grid in searches)),
        automatic_refit=False,
        search_limitations="Selecting among configurations biases the winning CV score. No significance claim. "
            "Failed/incomplete scores are null and ineligible; warnings are recorded by category without private messages. "
            "Grid score time includes prediction plus metrics, not isolated prediction latency. "
            "Tuned model bytes/pure prediction time are unmeasured because no winner is refitted.")
    return report


def run(input_path, config_path, output_path, progress=None):
    source, config, destination = map(Path, (input_path, config_path, output_path))
    if (destination.exists() or destination.resolve() in {source.resolve(), config.resolve()}
            or not destination.parent.is_dir()):
        raise ValueError("Output must be new, separate from inputs and in an existing directory")
    plan_bytes = config.read_bytes()
    plan = strict_json(plan_bytes)
    validate_plan(plan)
    raw = source.read_bytes()
    # Trusted local preparation output only; no downloading or third-party models.
    prepared = joblib.load(io.BytesIO(raw))
    report = search_train(prepared["splits"]["train"], prepared["labels"], plan, progress)
    report.update(prepared_data_sha256=hashlib.sha256(raw).hexdigest(),
                  configuration_sha256=hashlib.sha256(plan_bytes).hexdigest())
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/prepared.joblib"))
    parser.add_argument("--config", type=Path, default=Path("configs/linear-search.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = run(args.input, args.config, args.output, lambda value: print(value, file=sys.stderr, flush=True))
    except (OSError, ValueError, TypeError, KeyError, EOFError) as error:
        parser.exit(1, f"Training search failed ({type(error).__name__}); no successful report produced.\n")
    print(json.dumps({"status": report["status"], "best_configuration": report["best_configuration"]}, indent=2))
    if report["status"] == "partial_or_failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()

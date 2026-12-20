"""Fixed feature ablations on five common training folds; no final refit."""

import argparse
import hashlib
import io
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import joblib
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from terrymok.cv import FOLDS, compare_cv, mean_std
from terrymok.data import RANDOM_STATE
from terrymok.features import build_features


def ablation_candidates(svd_components=128, seed=RANDOM_STATE, max_iter=5000):
    """Nine predeclared candidates, with equal C and unweighted feature branches."""
    if type(svd_components) is not int or not 1 <= svd_components <= 256:
        raise ValueError("SVD components must be an integer between 1 and 256")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Seed must be an unsigned 32-bit integer")
    if type(max_iter) is not int or not 1 <= max_iter <= 100000:
        raise ValueError("Iteration budget must be an integer between 1 and 100000")
    models = {"majority": DummyClassifier(strategy="most_frequent")}
    variants = [(kind, None) for kind in ("word", "char", "word_char")]
    variants.append(("word_char", svd_components))
    for kind, rank in variants:
        for statistics in (False, True):
            name = kind + ("_svd" if rank else "") + ("_stats" if statistics else "")
            models[name] = Pipeline([
                ("features", build_features(kind, include_statistics=statistics,
                    svd_components=rank, random_state=seed)),
                ("classifier", LinearSVC(C=1.0, max_iter=max_iter, random_state=seed)),
            ])
    return models


def paired_contrasts(candidates):
    """Descriptive candidate-minus-reference differences on matching fold IDs."""
    by_name = {row["name"]: row for row in candidates}
    pairs = [(kind + "_stats", kind) for kind in ("word", "char", "word_char", "word_char_svd")]
    pairs += [("word_char", "word"), ("word_char", "char"),
              ("word_char_svd", "word_char"), ("word_char_svd_stats", "word_char_stats")]
    contrasts = []
    for candidate, reference in pairs:
        if candidate not in by_name or reference not in by_name:
            continue
        left, right = by_name[candidate]["folds"], by_name[reference]["folds"]
        if [row["fold"] for row in left] != list(range(FOLDS)) or [row["fold"] for row in right] != list(range(FOLDS)):
            raise ValueError("Contrasts require five matching ordered folds")
        differences = [{"fold": a["fold"], **{metric: a[metric] - b[metric]
            for metric in ("macro_f1", "accuracy")}} for a, b in zip(left, right)]
        contrasts.append({"candidate": candidate, "reference": reference,
            "fold_differences": differences,
            "summary": {metric: mean_std([row[metric] for row in differences])
                        for metric in ("macro_f1", "accuracy")},
            "macro_f1_wins": sum(row["macro_f1"] > 0 for row in differences)})
    return contrasts


def selected_candidates(svd_components, seed, names, max_iter=5000):
    models = ablation_candidates(svd_components, seed, max_iter)
    if names is not None:
        if not names or len(set(names)) != len(names) or not set(names).issubset(models):
            raise ValueError("Choose distinct known ablation candidates")
        models = {name: models[name] for name in names}
    return models


def compare_ablation(train, labels, svd_components=128, seed=RANDOM_STATE, progress=None, names=None, max_iter=5000):
    models = selected_candidates(svd_components, seed, names, max_iter)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        report = compare_cv(train, labels, models, seed, progress=progress)
    unattributed = Counter(warning.category.__name__ for warning in caught)
    counts = Counter(report["warning_counts"])
    counts.update(unattributed)
    report.update(
        ablation_protocol_version=1,
        status="complete_with_warnings" if counts else "complete",
        warning_counts=dict(counts), unattributed_warning_counts=dict(unattributed),
        evaluated_candidates=list(models), full_ablation=len(models) == 9,
        planned_fits=FOLDS * len(models), svd_components=svd_components, max_iter=max_iter,
        contrasts=paired_contrasts(report["candidates"]),
        ablation_limitations="Fixed C=1 and equal branch weights; feature scaling changes effective regularization. "
            "SVD is tested only on the combined branch at one rank. Warnings are counted without private messages. "
            "Paired differences are descriptive, not independent samples or significance tests. "
            "Choosing the maximum CV score induces selection bias; no final refit, validation or test evaluation.",
    )
    return report


def run(input_path, output_path, svd_components=128, seed=RANDOM_STATE, progress=None, names=None, max_iter=5000):
    source, destination = Path(input_path), Path(output_path)
    if (destination.exists() or source.resolve() == destination.resolve()
            or not destination.parent.is_dir()):
        raise ValueError("Output must be new, separate from input and in an existing directory")
    selected_candidates(svd_components, seed, names, max_iter)  # Validate settings before deserialization.
    raw = source.read_bytes()
    # Only the owner's trusted local preparation output; never third-party joblib.
    prepared = joblib.load(io.BytesIO(raw))
    report = compare_ablation(prepared["splits"]["train"], prepared["labels"], svd_components, seed, progress, names, max_iter)
    report["prepared_data_sha256"] = hashlib.sha256(raw).hexdigest()
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/prepared.joblib"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--svd-components", type=int, default=128)
    parser.add_argument("--seed", type=int, default=RANDOM_STATE)
    parser.add_argument("--max-iter", type=int, default=5000,
                        help="Explicit SVM iteration budget (1..100000); no automatic retries")
    parser.add_argument("--models", nargs="+", choices=list(ablation_candidates()),
                        help="Optional diagnostic subset; omitted means all nine variants")
    args = parser.parse_args()
    try:
        report = run(args.input, args.output, args.svd_components, args.seed,
                     lambda message: print(message, file=sys.stderr, flush=True), args.models, args.max_iter)
    except (OSError, ValueError, TypeError, KeyError, EOFError) as error:
        parser.exit(1, f"Feature ablation failed ({type(error).__name__}); no successful report produced.\n")
    print(json.dumps({"status": report["status"], "best_candidate_by_cv": report["best_candidate_by_cv"],
        "mean_cv_macro_f1": {row["name"]: row["summary"]["macro_f1"]["mean"]
                             for row in report["candidates"]}}, indent=2))


if __name__ == "__main__":
    main()

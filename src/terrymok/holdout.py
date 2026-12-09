"""Evaluate a frozen review policy on local JSONL or a verified annotation study."""

import argparse
import hashlib
import io
import json
import math
import platform
import zipfile
import zlib
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier

from terrymok.api import routing_scores
from terrymok.audit import fingerprint
from terrymok.evaluate import evaluate_model


def strict_json(value):
    """Reject ambiguous keys and nonstandard numeric constants without echoing input."""
    def object_pairs(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = item
        return result

    def invalid_constant(value):
        raise ValueError("Nonstandard JSON constant")

    return json.loads(value, object_pairs_hook=object_pairs, parse_constant=invalid_constant)


def wilson(successes, total):
    """Two-sided 95% Wilson interval; undefined for an empty denominator."""
    if total == 0:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total**2)) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def validate_rows(records, labels, splits):
    """Reject duplicates and exact normalized overlap before inference."""
    if not records:
        raise ValueError("Holdout is empty")
    prior = {fingerprint(text) for rows in splits.values() for text, _ in rows}
    seen = set()
    rows = []
    for index, record in enumerate(records, 1):
        if (not isinstance(record, dict) or set(record) != {"text", "label"}
                or not isinstance(record["text"], str)
                or not 1 <= len(record["text"].strip()) <= 10000
                or not isinstance(record["label"], str) or record["label"] not in labels):
            raise ValueError(f"Invalid holdout row {index}")
        key = fingerprint(record["text"])
        if key in seen or key in prior:
            raise ValueError(f"Duplicate or prior-split overlap at row {index}")
        seen.add(key)
        rows.append((record["text"].strip(), labels.index(record["label"])))
    return rows


def evaluate_holdout(artifact, prepared, policy, records, model_digest, data_digest):
    labels = artifact["labels"]
    model = artifact["pipeline"]
    threshold = policy["selected"]["threshold"]
    if (len(labels) < 3 or any(not isinstance(label, str) for label in labels)
            or len(set(labels)) != len(labels) or prepared["labels"] != labels
            or policy["labels"] != labels
            or list(model.classes_) != list(range(len(labels)))
            or policy["model_sha256"] != model_digest
            or policy["prepared_data_sha256"] != data_digest
            or policy["score"] != "largest minus second-largest decision score"
            or policy["rule"] != "gap >= threshold; null threshold means review all"
            or (threshold is not None and (type(threshold) not in (int, float)
                or not math.isfinite(threshold) or threshold < 0))):
        raise ValueError("Model, reference data and policy must match the frozen contract")
    if set(prepared["splits"]) != {"train", "validation", "test"}:
        raise ValueError("All three reference splits are required")
    rows = validate_rows(records, labels, prepared["splits"])
    texts, targets = zip(*rows)
    predictions, gaps = routing_scores(model, list(texts), len(labels))
    accepted = np.zeros(len(rows), dtype=bool) if threshold is None else gaps >= threshold
    correct = predictions == np.asarray(targets)

    def summary(mask):
        support = int(mask.sum())
        kept = mask & accepted
        count = int(kept.sum())
        successes = int((kept & correct).sum())
        return {"support": support, "accepted": count, "review": support - count,
                "coverage": count / support if support else None,
                "coverage_wilson_95": wilson(count, support),
                "accepted_errors": count - successes,
                "accepted_accuracy": successes / count if count else None,
                "accepted_accuracy_wilson_95": wilson(successes, count)}

    baseline = DummyClassifier(strategy="most_frequent")
    train = prepared["splits"]["train"]
    baseline.fit([text for text, _ in train], [target for _, target in train])
    return {
        "protocol": "Frozen model and threshold; no fitting or selection on holdout",
        "labels": labels, "threshold": threshold,
        "model": evaluate_model(model, rows, labels),
        "train_majority_baseline": evaluate_model(baseline, rows, labels),
        "routing": summary(np.ones(len(rows), dtype=bool)),
        "routing_by_true_class": {label: summary(np.asarray(targets) == i)
                                  for i, label in enumerate(labels)},
        "limitation": "Exact overlap check covers prepared splits only, not removed rows or near-duplicates. "
                      "Independence, annotation quality and representativeness require external review. "
                      "Wilson intervals assume independent observations and are not simultaneous guarantees.",
    }


def run(input_path, model_path, data_path, policy_path, output_path, *,
        study_bundle=False, expected_sha256=None):
    if expected_sha256 is not None and not study_bundle:
        raise ValueError("An expected archive digest requires a study bundle")
    paths = [Path(p) for p in (input_path, model_path, data_path, policy_path)]
    if Path(output_path).resolve() in [p.resolve() for p in paths]:
        raise ValueError("Output must not overwrite an input")
    digest = lambda data: hashlib.sha256(data).hexdigest()
    verified = None
    if study_bundle:
        # Local import avoids a cycle through study's shared strict JSON parser.
        from terrymok.verify_study import load_verified_study
        verified = load_verified_study(paths[0], expected_sha256)
        records = verified.records
        holdout_digest = verified.annotations_sha256
    else:
        raw = paths[0].read_bytes()
        # U+2028 inside a JSON string is content, not a JSONL row delimiter.
        records = [strict_json(line) for line in raw.decode("utf-8").split('\n') if line.strip()]
        holdout_digest = digest(raw)
    model_bytes, data_bytes, policy_bytes = [p.read_bytes() for p in paths[1:]]
    if verified is not None and verified.evaluation is not None:
        actual = {'model_sha256': digest(model_bytes), 'prepared_data_sha256': digest(data_bytes),
                  'policy_sha256': digest(policy_bytes)}
        if verified.evaluation != actual:
            raise ValueError("Artifacts do not match the preregistered evaluation")
    policy = strict_json(policy_bytes)
    if verified is not None and set(verified.labels) != set(policy['labels']):
        raise ValueError("Study labels must match the frozen policy vocabulary")
    # Only this project's trusted, locally generated joblib files may be loaded.
    artifact = joblib.load(io.BytesIO(model_bytes))
    report = evaluate_holdout(artifact, joblib.load(io.BytesIO(data_bytes)), policy,
                              records, digest(model_bytes), digest(data_bytes))
    report.update(model_sha256=digest(model_bytes), prepared_data_sha256=digest(data_bytes),
                  policy_sha256=digest(policy_bytes), holdout_sha256=holdout_digest,
                  python_version=platform.python_version(), sklearn_version=sklearn.__version__)
    if verified is not None:
        report['study_bundle'] = verified.provenance
        if verified.evaluation is not None:
            report['study_bundle']['evaluation'] = verified.evaluation
    # Exclusive creation keeps earlier evaluations intact and prevents accidental replacement.
    with Path(output_path).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="UTF-8 annotation JSONL")
    source.add_argument("--study-bundle", type=Path, help="Verify and evaluate a study ZIP without extraction")
    parser.add_argument("--sha256", help="Expected study archive SHA-256 from a trusted source")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", type=Path, default=Path("artifacts/selected-model.joblib"))
    parser.add_argument("--reference", type=Path, default=Path("data/prepared.joblib"))
    parser.add_argument("--policy", type=Path, default=Path("reports/selective-validation.json"))
    args = parser.parse_args()
    if args.sha256 is not None and args.study_bundle is None:
        parser.error("--sha256 requires --study-bundle")
    try:
        report = run(args.study_bundle or args.input, args.model, args.reference, args.policy, args.output,
                     study_bundle=args.study_bundle is not None, expected_sha256=args.sha256)
    except (OSError, ValueError, KeyError, TypeError, EOFError, zipfile.BadZipFile,
            RuntimeError, NotImplementedError, RecursionError, zlib.error) as error:
        parser.exit(1, f"Holdout evaluation failed ({type(error).__name__}); no successful report produced.\n")
    print(json.dumps(report["routing"], indent=2))


if __name__ == "__main__":
    main()

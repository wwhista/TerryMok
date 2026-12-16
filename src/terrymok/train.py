"""Explicit network-enabled training entry point; never run by unit tests."""

import json
import platform
from pathlib import Path

import joblib
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score

from terrymok.data import CATEGORIES, RANDOM_STATE, REMOVED_PARTS, load_corpus, prepare_splits
from terrymok.models import build_pipeline


def main() -> None:
    train, test = load_corpus()
    splits, preparation = prepare_splits(train.data, train.target, test.data, test.target)
    train.data, train.target = map(list, zip(*splits["train"]))
    test.data, test.target = map(list, zip(*splits["test"]))
    model = build_pipeline()
    model.fit(train.data, train.target)
    predictions = model.predict(test.data)
    baseline = DummyClassifier(strategy="most_frequent")
    baseline.fit([[0]] * len(train.data), train.target)
    baseline_predictions = baseline.predict([[0]] * len(test.data))
    report = {
        "dataset": "20newsgroups", "categories": train.target_names,
        "preparation": preparation,
        "remove": list(REMOVED_PARTS), "random_state": RANDOM_STATE,
        "python_version": platform.python_version(),
        "sklearn_version": sklearn.__version__,
        "train_size": len(train.data), "test_size": len(test.data),
        "accuracy": accuracy_score(test.target, predictions),
        "macro_f1": f1_score(test.target, predictions, average="macro"),
        "baseline_macro_f1": f1_score(test.target, baseline_predictions, average="macro"),
        "classification_report": classification_report(
            test.target, predictions, target_names=test.target_names,
            output_dict=True, zero_division=0,
        ),
    }
    Path("artifacts").mkdir(exist_ok=True)
    Path("reports").mkdir(exist_ok=True)
    joblib.dump({"pipeline": model, "labels": train.target_names}, "artifacts/model.joblib")
    Path("reports/metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

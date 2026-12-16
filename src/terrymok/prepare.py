"""Deterministic cleaning and validation separation before model fitting."""

import json
from pathlib import Path

import joblib

from terrymok.data import clean_split, load_corpus, prepare_splits


def main():
    import platform
    import sklearn

    train, test = load_corpus()
    splits, report = prepare_splits(train.data, train.target, test.data, test.target)
    report.update(python_version=platform.python_version(), sklearn_version=sklearn.__version__,
                  categories=train.target_names)
    Path("data").mkdir(exist_ok=True)
    Path("reports").mkdir(exist_ok=True)
    joblib.dump({"splits": splits, "labels": train.target_names}, "data/prepared.joblib")
    Path("reports/preparation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

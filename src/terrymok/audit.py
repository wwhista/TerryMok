"""Count empty messages and normalized exact duplicates without exporting text."""

import json
from pathlib import Path

from terrymok.data import REMOVED_PARTS, audit_splits, fingerprint, load_corpus


def main() -> None:
    train, test = load_corpus()
    report = {
        "dataset": "20newsgroups", "categories": train.target_names,
        "remove": list(REMOVED_PARTS),
        "audit": audit_splits(train.data, test.data),
    }
    Path("reports").mkdir(exist_ok=True)
    Path("reports/data_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

# Local human-review workflow

The `terrymok.review` CLI provides an explicit, persistent SQLite annotation queue. The prediction API does not automatically retain messages. Import only messages you are permitted to store; the database contains raw text, labels and reviewer identifiers. Keep it under ignored `data/`, never publish it, and use pseudonymous reviewer IDs.

Create `data/inbox.jsonl` with text-only objects, and `data/labels.json` with an array of the four category names from `/health`. No model artifact is deserialized by the queue workflow itself. Run from the repository root in the project environment:

```bash
python -m terrymok.review import --input data/inbox.jsonl
python -m terrymok.review pending --limit 20
python -m terrymok.review label --id 1 --revision 0 --category comp.sys.mac.hardware --reviewer annotator-a --labels data/labels.json
python -m terrymok.review history --id 1
python -m terrymok.review export --output data/annotated-v1.jsonl
```

The `data/` directory must exist. `--db data/another.sqlite` before the subcommand selects another queue. Import validates the complete batch before writing and deduplicates normalized text regardless of case/whitespace. Pending lists are bounded to 100 messages and omit model predictions. Each label operation checks the expected revision and atomically appends a timestamped history record. To correct a completed item, inspect its history and pass its latest revision; stale revisions fail without changing labels or history. Keep one stable category file for the study; category files are supplied by the operator and are not bound to a model automatically.

Export includes only completed items as `text`/`label` JSONL, suitable for `terrymok.holdout`. Existing output files are never replaced. Repeated exports are snapshots, not additional independent samples. Export prints row count and SHA-256; pending/history deliberately print local text or reviewer metadata, so avoid shared terminal logs. Failed operations return exit code 1 without echoing input. SQLite transactions protect concurrent writers; this is a local CLI workflow, not an authenticated multi-user web service.

For an independent benchmark, follow [the collection protocol](holdout.md): collect independently of predictions, annotate blind, resolve disagreements and check overlap. Selecting only low-confidence messages creates a biased sample and cannot establish general accuracy. This feature does not collect a new corpus, adjudicate labels, retrain models or claim new quality metrics.

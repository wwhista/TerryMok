> Historical v1 workflow. These commands are retired from the active package. Source is preserved at [8d410d0](https://github.com/wwhista/TerryMok/tree/8d410d0b3ca0be3e07614a2ea42af67679f9f049); aggregate results remain unchanged. See the [current README](../README.md) for the active workflow.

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

The `data/` directory must exist. `--db data/another.sqlite` before the subcommand selects another queue. Import validates the complete batch before writing and deduplicates normalized text regardless of case/whitespace. Pending lists are bounded to 100 messages and omit model predictions. Each label operation checks the expected revision and atomically appends a timestamped history record. To correct a completed item, inspect its history and pass its latest revision; stale revisions fail without changing labels or history. The first successful annotation or web startup binds the category set to the database. Later attempts to change it fail. Existing annotation history must also fit the set. This binding does not identify a model.

Export includes only completed items as `text`/`label` JSONL, suitable for `terrymok.holdout`. Existing output files are never replaced. Repeated exports are snapshots, not additional independent samples. Export prints row count and SHA-256; pending/history deliberately print local text or reviewer metadata, so avoid shared terminal logs. Failed operations return exit code 1 without echoing input. SQLite transactions protect concurrent writers; this is a local CLI workflow, not an authenticated multi-user web service.

For an independent benchmark, follow [the collection protocol](holdout.md): collect independently of predictions, annotate blind, resolve disagreements and check overlap. Selecting only low-confidence messages creates a biased sample and cannot establish general accuracy. This single-review mode does not adjudicate labels. Use the separate [two-reviewer and adjudication workflow](dual-review.md) for independent votes; neither mode collects a new corpus, retrains models or claims new quality metrics.


## Browser workflow

```bash
python -m terrymok.review_web --labels data/labels.json
```

Open `http://127.0.0.1:8001/`. Enter a pseudonymous reviewer ID, choose a category, and save. Switch to **Completed / corrections** to revise decisions or view their history. Refresh after saving to update counts and membership; **Next page** loads another 20 items. A conflict requires refreshing and inspecting the latest decision before retrying. Text is rendered as text, never HTML. Reviewer ID is not authentication.

The supported launcher binds only to 127.0.0.1, with no access logs. The application rejects unexpected hosts and cross-origin writes, requires a custom write header, prevents framing and disables response caching. This is a local single-machine tool, not an internet deployment or multi-user authorization system. Do not expose it through a public proxy. The page uses no external assets or browser storage. Imports and exports remain explicit CLI operations. No model predictions are shown during annotation.

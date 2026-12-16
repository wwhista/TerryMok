> Historical v1 workflow. These commands are retired from the active package. Source is preserved at [8d410d0](https://github.com/wwhista/TerryMok/tree/8d410d0b3ca0be3e07614a2ea42af67679f9f049); aggregate results remain unchanged. See the [current README](../README.md) for the active workflow.

# Independent annotation and adjudication

Two fixed reviewers label each message without seeing each other's answers or model predictions. Matching votes finalize a label automatically. Different votes go to a third, fixed adjudicator, who records a final category and a reason. Votes and resolutions are immutable for this annotation round; timestamps and original votes remain in SQLite.

This is a local, trusted-operator workflow. Reviewer identifiers are not authenticated accounts. Anyone with local machine/database access or access to another role's server can bypass the intended workflow. Arrange independent human sessions operationally; distinct identifiers do not prove distinct people. Do not expose these servers publicly. This implementation supplies annotation infrastructure, not an independently annotated dataset or new model-quality results.

## Initialize a study queue

Use the project Python environment. Create the ignored `data/` directory, a `data/labels.json` array of category names matching your model, and a text-only `data/inbox.jsonl` file as described in [the review guide](review.md). Fix collection, inclusion and annotation rules before reviewing data; follow [the evaluation protocol](holdout.md).

For a versioned collection plan and a complete-sample release, follow [the annotation study guide](annotation-study.md): initialize the queue, freeze the study, then import. Study registration must precede all imports.

```bash
python -m terrymok.dual_review --db data/dual-review.sqlite init --labels data/labels.json --reviewers alice bob --adjudicator carol
python -m terrymok.review --db data/dual-review.sqlite import --input data/inbox.jsonl
```

All three identifiers must be different and use lowercase ASCII letters, digits, hyphens or underscores (1–64 characters, first character alphanumeric). Category names must be unique, nonblank and at most 200 characters. The roster and category set are pinned. Initialization is idempotent with the same configuration. Existing single-review annotations cannot be migrated into independent votes; use a new queue. The original CLI still imports deduplicated text into a dual queue, but its label/history/pending/export operations and single-review web application reject that queue. An already-running single-review web server also rechecks the mode.

## Review in separate sessions

Start the first reviewer's session and open `http://127.0.0.1:8002/`:

```bash
python -m terrymok.dual_review_web --db data/dual-review.sqlite --reviewer alice --port 8002
```

Stop it with Ctrl+C before handing the machine to the next reviewer, then launch the same command with `--reviewer bob`. The second reviewer sees the same text without the first label, status or history. After both reviews, launch with `--reviewer carol`; this session shows only unresolved disagreements, both original votes and a required reason field. The adjudicator may choose any allowed category, including a third category. Each view is paginated in batches of 20; refresh from the start to pick up newly available work.

The role is bound when the server starts, not supplied by browser requests. Submissions cannot overwrite earlier votes, including simultaneous double submissions. Both votes may be submitted concurrently through separately launched local sessions. A repeated submission is rejected; refresh after a timeout to check whether the first request succeeded. All web sessions disable caching and access logs and reject unexpected hosts/cross-origin writes. Annotation text is rendered as text rather than HTML.

## Inspect progress and export

The operator can inspect aggregate progress without publishing message text:

```bash
python -m terrymok.dual_review --db data/dual-review.sqlite summary
python -m terrymok.dual_review --db data/dual-review.sqlite export --output data/final-annotations-v1.jsonl
```

The summary reports messages awaiting two votes, initial agreements, remaining disagreements and adjudicated messages. `initial_agreement_fraction` divides matching initial votes by all messages with two votes, including later adjudications; it is null before any pair exists. This descriptive fraction is neither model accuracy nor chance-adjusted agreement, and may be biased while annotation is incomplete.

Export includes only initial agreements and resolved disagreements, ordered by message ID. Each row has exactly `text` and `label`, compatible with the holdout evaluator. Unfinished and disputed rows are excluded; their exclusion can bias evaluation, so complete the planned sample before final benchmarking. An empty finalized set fails without creating a file; existing files are never replaced. The command reports count and SHA-256 of exported bytes. Raw text, reviewer IDs, votes and reasons remain local; do not commit the database or export. Back up the database to retain provenance alongside the aggregate evaluation report.

This round does not support editing submitted votes, reopening finalized decisions, unsupported-topic exclusions or reviewer reassignment. If the protocol must change, preserve the old database and establish a new documented round. Agreement does not establish correctness or independence from training data; the holdout overlap checks and independent collection protocol still apply.

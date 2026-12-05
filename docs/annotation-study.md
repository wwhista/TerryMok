# Freeze an annotation study and release its completed sample

`terrymok.study` records the collection plan and annotation instructions before messages enter a dual-review queue. It releases a local ZIP only after the planned number of messages has been imported and every message has a final label. This makes an incomplete sample or a changed protocol visible; it does not establish that the source is independent or that annotations are correct.

The feature uses the existing project environment and dependencies. It performs no network requests, loads no model artifacts and does not run evaluation automatically. No real study or new quality result is claimed by this guide.

## Prepare the plan before importing messages

Use the ignored `data/` directory for the study files and database. Create `data/labels.json` with the category names for your study, then initialize the two reviewers and adjudicator as described in [the dual-review workflow](dual-review.md):

```bash
python -m terrymok.dual_review --db data/dual-review.sqlite init --labels data/labels.json --reviewers alice bob --adjudicator carol
```

Do not import messages yet. Create `data/study.json` using exactly these fields. **This is a placeholder template, not a description of a collected dataset. Replace every `REPLACE` value, the study ID and the example row count with the actual plan before freezing it.**

```json
{
  "schema_version": 1,
  "study_id": "replace-me",
  "source": "REPLACE: actual source, access or reuse permission, and target population",
  "collection_period": "REPLACE: actual collection dates or the predefined collection window",
  "sampling_protocol": "REPLACE: sampling method, inclusion and exclusion rules, duplicate handling, and separation from previous datasets",
  "annotation_version": "REPLACE: identifier for the instructions used by every reviewer",
  "expected_rows": 100
}
```

`schema_version` must be the integer `1`. `study_id` must match `[a-z0-9][a-z0-9_-]{0,63}`. The four descriptive fields must be nonblank strings of at most 4,000 characters each. `expected_rows` must be an integer from 1 to 100,000, not a string or boolean. The example value `100` is not a sample-size recommendation. Plan the final number of unique imported messages, accounting for the queue's normalized-text deduplication.

Write `data/instructions.md` as nonblank UTF-8 text of at most 100,000 characters. Include category definitions, borderline cases, permitted evidence, how reviewers should work independently, and how the adjudicator resolves disagreements. Resolve how unsupported topics are handled in the sampling plan before import; the queue does not provide an exclusion label or a mechanism to discard difficult cases after seeing votes. Record the frozen model/policy identities separately when the study is intended for their evaluation, following [the holdout protocol](holdout.md).

Freeze both files:

```bash
python -m terrymok.study --db data/dual-review.sqlite freeze --manifest data/study.json --instructions data/instructions.md
```

The freeze pins the plan and the instructions digest. Repeating the same freeze is idempotent; changing the plan or instructions fails. A queue that already contains imported messages cannot retroactively register a study. Preserve that queue and use a new one if you need a study registered before import. Establish a new documented round if the frozen plan must change.

## Annotate the full planned sample

After freezing, import the permitted messages and use the independent reviewer sessions:

```bash
python -m terrymok.review --db data/dual-review.sqlite import --input data/inbox.jsonl
python -m terrymok.dual_review --db data/dual-review.sqlite summary
```

Follow [the dual-review instructions](dual-review.md) to collect both votes for every message. Agreements finalize automatically; the adjudicator must resolve each disagreement with a final category and a reason. Do not select only the easy or agreed messages for a benchmark. The ordinary dual-review export can produce a partial snapshot, whereas a study release requires the complete planned sample.

Imports cannot exceed the frozen number of unique messages: an overfilling batch is rolled back completely, including during concurrent imports. Duplicate text does not consume another slot. A frozen study cannot be resized; use a new documented round if the sampling plan changes.

## Release a local bundle

Create the ignored `reports/` directory if needed, then run:

```bash
python -m terrymok.study --db data/dual-review.sqlite release --output reports/study-v1.zip
```

Release succeeds only when the queue is nonempty, its total message count equals `expected_rows`, and every message is finalized by agreement or adjudication. An existing output file is never overwritten. The ZIP contains:

| File | Contents |
| --- | --- |
| `annotations.jsonl` | Final `text` and `label` pairs for the completed sample. |
| `study.json` | The frozen manifest, registration timestamp and instructions checksum. |
| `instructions.md` | The frozen annotation instructions. |
| `receipt.json` | Checksums, the configured labels and annotation counts for the release. |

Receipt hashes cover the exact bytes of the other three members; the receipt does not hash itself. The command also prints the ZIP checksum. Fixed ZIP metadata makes repeated releases of the same snapshot identical within the same runtime/compression environment. The bundle is built in memory; the row-count ceiling is validation, not a promise that a maximum-size study will fit available RAM.

Keep the ZIP, extracted messages and SQLite database local. The bundle contains raw message text and is not suitable for automatic publication. Retain the database as the source of the original votes, timestamps and adjudication reasons; the exported label pairs do not replace that history.

To evaluate, extract your generated bundle into a **new local directory**, then invoke the existing evaluator explicitly:

```bash
python -m zipfile -e reports/study-v1.zip data/study-v1
python -m terrymok.holdout --input data/study-v1/annotations.jsonl --output reports/study-v1-evaluation.json
```

Keep the original bundle unchanged. Check the receipt checksums when transferring or extracting it. The holdout command still requires the trusted local frozen model, reference data and review policy, and still checks exact normalized overlap. Release itself does not test independence or model quality, and it does not guarantee that the holdout command will accept the sample.

## What this provenance can and cannot show

The source description, dates and sampling method are operator self-reports. Local checksums detect changes relative to the receipt; they are not signatures or proof of independence, truthful collection dates, distinct human reviewers, or correct labels. Someone with local database or filesystem access can alter the records. The workflow does not audit source licensing, detect near-duplicates or verify that sampling avoided model predictions. Apply the collection and annotation controls in the holdout protocol independently, and report these limitations alongside any eventual result.

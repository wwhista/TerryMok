# Independent review-policy evaluation

The `terrymok.holdout` command evaluates the already selected model and review threshold without refitting either. No independently collected holdout result is published yet. Synthetic test fixtures establish software behavior only.

## Collection protocol

Before collecting or inspecting model outputs, record the model and policy SHA-256, collection dates, source and permitted use, inclusion/exclusion rules, target population, sample size and annotation instructions in a local study manifest. Freeze these decisions. Choose messages independently of predictions and score gaps. Annotators should assign one of the four documented categories without seeing model outputs; resolve ambiguous labels with a second reviewer and record disagreement. Track unsupported topics separately rather than forcing them into known classes. Do not silently remove hard cases after evaluation.

Use a new source or time window, respect data permissions, and keep raw messages and annotation records local. Do not call generated examples or relabelled validation messages an independent benchmark. The historical 20 Newsgroups categories do not cover arbitrary modern support tickets.

## Input and command

Store UTF-8 JSONL in the ignored `data/` directory, one object per line with exactly `text` and `label`. Labels must exactly match model category names. Text must be nonblank and at most 10,000 characters after trimming. For example, this format-only synthetic row is **not evaluation evidence**:

Both input rows and policy JSON reject repeated fields (including escaped equivalent keys) and nonstandard `NaN`/`Infinity` constants before model deserialization. Ambiguous annotations must be corrected explicitly rather than silently accepting the last field value.

```json
{"text": "Synthetic Macintosh memory question", "label": "comp.sys.mac.hardware"}
```

Using the project environment and trusted locally generated model/reference artifacts:

```bash
python -m terrymok.holdout --input data/new-holdout.jsonl --output reports/new-holdout-evaluation.json
```

Alternatively, evaluate a completed [annotation-study bundle](annotation-study.md) directly:

```bash
python -m terrymok.holdout --study-bundle reports/study-v1.zip --output reports/study-v1-evaluation.json
```

The command verifies the ZIP once in memory, then evaluates records from the same verified bytes without extracting files or reopening the archive. It inherits the standalone verifier's member, metadata, checksum and size checks, including the 64 MiB archive and total uncompressed limits. Add `--sha256 EXPECTED_DIGEST` to compare against an archive digest received through an independent trusted channel. `--input` and `--study-bundle` are mutually exclusive; `--sha256` is only accepted with `--study-bundle`.

The bundle receipt must declare the same complete label set as the frozen model and policy. Ordering may differ, and individual categories may have no actual rows in the sample. A receipt that omits an unused model category or adds another category is rejected. This does not change model/reference identity checks, overlap rejection or the frozen-model evaluation protocol. No refitting or threshold selection occurs.

The command rejects normalized duplicates within the new set and exact overlap with prepared train, validation or test data. It checks model/policy/reference identities and class mapping before inference. The check does not cover discarded corpus rows, near-duplicates, source provenance or annotation independence; review those separately. A matching checksum is an identity check, not proof of independence. Only load trusted project-generated joblib artifacts.

The aggregate report contains model and train-majority baseline accuracy, macro-F1, confusion matrix and per-class metrics; fixed-policy coverage, accepted errors and accepted accuracy overall and by true class; 95% Wilson intervals for proportions; and artifact/input hashes and software versions. It contains no message text or per-message hashes. Missing denominators are null. Intervals assume independent observations; correlated threads or sources violate that assumption. Per-class intervals are not simultaneous confidence bounds. Review rate is not accuracy, and accepted accuracy excludes rejected messages.

For a study bundle, `holdout_sha256` hashes the raw `annotations.jsonl` member. The additional `study_bundle` object records `study_id`, `rows`, archive `sha256`, `verified_members`, and exact-member `study_sha256`, `instructions_sha256` and `receipt_sha256`. Raw manifest and instruction content is not copied into the report. These hashes link the evaluation to the verified input; they do not prove authenticity, independence, truthful provenance or correct labels. Data, bundles and model artifacts remain local.

Output is created exclusively: an existing report is never replaced. Input paths cannot be used as output. Keep reports local until their aggregate contents have been reviewed for publication. Do not tune using the resulting evaluation; any subsequent policy selection requires a separate future evaluation set.

Version 2 study plans can preregister the exact model, policy and reference-file SHA-256 values before collection. Direct bundle evaluation rejects a mismatch before deserializing artifacts and records successful bindings in `study_bundle.evaluation`. Legacy version 1 and plain JSONL inputs remain supported but do not establish this preregistration. See [artifact-bound studies](annotation-study.md#bind-the-evaluation-before-collection-schema-version-2).

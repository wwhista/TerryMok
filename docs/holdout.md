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

The command rejects normalized duplicates within the new set and exact overlap with prepared train, validation or test data. It checks model/policy/reference identities and class mapping before inference. The check does not cover discarded corpus rows, near-duplicates, source provenance or annotation independence; review those separately. A matching checksum is an identity check, not proof of independence. Only load trusted project-generated joblib artifacts.

The aggregate report contains model and train-majority baseline accuracy, macro-F1, confusion matrix and per-class metrics; fixed-policy coverage, accepted errors and accepted accuracy overall and by true class; 95% Wilson intervals for proportions; and artifact/input hashes and software versions. It contains no message text or per-message hashes. Missing denominators are null. Intervals assume independent observations; correlated threads or sources violate that assumption. Per-class intervals are not simultaneous confidence bounds. Review rate is not accuracy, and accepted accuracy excludes rejected messages.

Output is created exclusively: an existing report is never replaced. Input paths cannot be used as output. Keep reports local until their aggregate contents have been reviewed for publication. Do not tune using the resulting evaluation; any subsequent policy selection requires a separate future evaluation set.

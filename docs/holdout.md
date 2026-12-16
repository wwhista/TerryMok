# Independent frozen-policy evaluation

`python -m terrymok.holdout` evaluates new local UTF-8 JSONL without fitting the
model or selecting a threshold. No independently collected result is published;
synthetic test fixtures establish software behavior only.

## Collect before inspecting model outputs

Record the source and permitted use, collection period, sampling/inclusion rules,
planned sample size, annotation instructions, model/policy/reference SHA-256 and
label vocabulary before collection. Choose messages independently of predictions
and score gaps. Annotate without model outputs; arrange a second reviewer for
ambiguous labels and preserve disagreements outside this tool. Complete the planned
sample rather than selecting only easy messages. Track unsupported topics separately.

Use a new source/time window, respect permissions and keep raw text local. A
written plan and checksums identify declared choices; they do not prove source
independence, authenticity, correct annotations or distinct reviewers. There is
no annotation server, database, study registration or ZIP verifier in the active
package. Existing local v1 databases/bundles are left untouched; v1 tools remain
in [Git history](https://github.com/wwhista/TerryMok/tree/8d410d0b3ca0be3e07614a2ea42af67679f9f049).

## JSONL and command

Each line must contain exactly a nonblank `text` of at most 10,000 trimmed
characters and one allowed `label`. Labels match the model's category names.
This is a **format-only synthetic example**, not evaluation evidence:

```json
{"text":"Synthetic Macintosh memory question","label":"comp.sys.mac.hardware"}
```

Using the project environment and trusted local artifacts:

```bash
python -m terrymok.holdout --input data/new-holdout.jsonl --output reports/new-holdout-evaluation.json
```

Optional `--model`, `--reference` and `--policy` paths default to
`artifacts/selected-model.joblib`, `data/prepared.joblib` and
`reports/selective-validation.json`. Only trusted project-generated joblib
artifacts may be loaded. The old `--study-bundle` and `--sha256` options are retired.

The command rejects duplicate JSON fields and NaN/Infinity constants, invalid
labels, duplicate messages and normalized exact overlap with prepared train,
validation or test. Model class order and model/data/policy identities must match.
Exact matching covers prepared splits, not discarded rows or near-duplicates;
correlated threads and misleading source declarations need separate review.

## Output and interpretation

Reports contain model and train-majority baseline accuracy, macro-F1, per-class
precision/recall/F1 and confusion matrix; fixed-policy coverage, accepted accuracy
and accepted errors overall/by true class; Wilson 95% intervals; input/artifact
SHA-256 and Python/scikit-learn versions. No raw texts or per-message hashes are
exported. Empty denominators are null. Accepted accuracy excludes rejected rows;
Wilson intervals assume independent observations and are not simultaneous bounds.

Output is created exclusively and cannot overwrite inputs or earlier reports.
Errors return exit 1 without echoing private input; invalid arguments return 2.
Freeze decisions before evaluation and do not tune on its outcomes. A matching
checksum is an identity check, not a trust or independence guarantee. Historical
20 Newsgroups test reuse remains exploratory, even with frozen inference.

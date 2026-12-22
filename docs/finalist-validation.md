# Fixed finalist development-validation comparison

## Protocol recorded before the run (2026-12-21)

Train-CV feature ablation favors unweighted word + character TF-IDF over the
character reference (mean macro-F1 0.802915 vs 0.788602). Compare exactly three
fixed candidates: majority DummyClassifier, character SVM, word + character SVM.
The two SVMs retain C=1, max_iter=5000, seed=42 and the feature-ablation settings.
No statistics, SVD, tuning, retries or new hyperparameters are included.

Fit each pipeline once on the existing 1,812 prepared training rows. Score the
same 453 development-validation rows for all candidates. Rank by macro-F1 over
all four declared classes; exact ties retain majority, char, word_char order.
Accuracy, per-class precision/recall/F1 and confusion matrices are secondary
descriptive results. Record constructor parameters, dependency versions, data
identity, fit/predict warning categories, classifier iterations, wall/CPU times
and uncompressed serialized estimator size. Publish aggregates only.

The existing validation set has already been used for development and selection.
This comparison is **not an independent holdout**, a significance test or an
unbiased estimate of generalization. Test is never scored or used for selection.
Near-duplicates and thread overlap remain limitations of the historical corpus.

The command produces a report only. The best observed candidate is not exported,
refitted on validation or automatically deployed. Existing serving artifacts and
policy remain unchanged. A future export requires an explicit protocol and its
own policy; the old confidence threshold cannot be transferred to a new model.
This research comparison complements the preserved historical experiment path;
it does not introduce another serving/export workflow.

## Reproduce

Use only this project's locally prepared, trusted joblib file. Loading joblib can
execute code. Create `reports` first and choose an unused output path:

```powershell
.venv\Scripts\python -m terrymok.finalists --input data/prepared.joblib --output reports/finalist-validation-001.json
```

All declared classes must occur in both splits. Blank messages, normalized
duplicates and train/validation overlap fail before any fit. The report never
contains raw text, fitted vocabularies, coefficients or individual predictions.
Existing output files are not overwritten. Tests use tiny offline fixtures.

Wall/CPU times describe one local process, not service latency. Warning-free fits
do not establish convergence in general. Serialized bytes are not peak RAM.

## Results

The explicit three-fit run completed on December 21, 2026. The
[complete aggregate report](finalist-validation-2026-12-21.json) records the
measured settings, versions, diagnostics and per-class/confusion metrics.

| Candidate | Validation macro-F1 | Accuracy | Correct / 453 | Estimator MiB |
| --- | ---: | ---: | ---: | ---: |
| Majority | 0.101933 | 0.256071 | 116 | 0.0006 |
| Character SVM | 0.804797 | 0.805740 | 365 | 44.40 |
| Word + character SVM | **0.818692** | **0.818985** | **371** | 56.96 |

The union wins the predeclared ranking: +0.013894 macro-F1 and six more correct
predictions in aggregate than character-only. This is a net count, not a claim
that the union corrects exactly six individual errors without new mistakes.
The character reference reproduces the previously published validation macro-F1.

| Class | Character F1 | Union F1 |
| --- | ---: | ---: |
| Graphics | 0.827004 | 0.825532 |
| Windows | 0.822511 | 0.829694 |
| IBM PC hardware | 0.798246 | 0.813853 |
| Mac hardware | 0.771429 | 0.805687 |

The improvement is uneven: Mac hardware has the largest F1 increase; graphics
decreases slightly. Serialized estimator size grows by about 28.3%. Local fit CPU
time was 9.56 seconds for character and 12.38 for union. These single measurements
are descriptive; they are not a production performance benchmark.

No fit/predict warnings occurred. Character used 35 iterations and union 44, both
below the fixed 5000 limit. The prepared-data identity and candidate parameters
match the original train-CV ablation. All 19 pre-existing input/artifact/public
JSON hashes stayed unchanged. Test was not evaluated and no fitted model or
policy was saved. The published report is a byte-for-byte copy of the local run.

The subsequent [paired development error analysis](development-errors.md) reproduced
these metrics and found 14 corrected errors and 8 new errors. Fixed length/class
slices describe where the changes occur; feature contributions remain the next
step. Deployment additionally requires a separately defined model/policy protocol.

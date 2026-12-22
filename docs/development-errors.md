# Paired development errors

## Plan recorded before execution, December 22, 2026

Repeat the fixed three-fit finalist command: majority Dummy, character SVM and
word + character SVM, C=1, max_iter=5000, seed=42. Fit on the existing train only,
then predict the existing development validation once per model. Compare with
the December 21 report before interpreting new aggregates. No tuning or export.

The optional `--error-slices` flag adds a paired comparison between character
reference and union candidate using those same predictions; it adds no fits or
prediction passes. The unflagged report keeps its existing schema and behavior.
All three candidates retain their overall macro-F1, accuracy, per-class report,
confusion matrix, constructor parameters and training diagnostics.

Define the slices before seeing their error counts:

- Whitespace word counts `len(text.split())`: 1–20, 21–100, 101–300 and 301+.
  These fixed, exhaustive bins do not learn boundaries from validation.
- Each of the four true classes, with its sample count.
- Overall paired outcomes: both correct, reference only correct, candidate only
  correct, both wrong. Net gain is candidate-only minus reference-only correct.
  Also count prediction disagreements, including disagreements when both are wrong.

Length slices report support, accuracy and macro-F1 across all four declared
classes. Missing classes receive zero F1; use support and accuracy alongside
macro-F1. Empty bins have null metrics, not invented zeros. For each class, paired
outcomes refer to its true rows, while one-vs-rest TP/FP/FN, precision, recall and
F1 use the whole validation set. Undefined denominators produce null values.

This analysis describes where errors change. It cannot explain the learned
feature mechanism or establish causality. Validation has been used repeatedly;
these slices are development evidence, not an independent holdout or significance
test. No threshold, model settings or feature choices will be changed in this run.
The corpus is historical English 20 Newsgroups, not real support tickets.

## Reproduce

After preparing the trusted local corpus, choose a new output file:

```powershell
.venv\Scripts\python -m terrymok.finalists --input data/prepared.joblib --output reports/development-errors-001.json --error-slices
```

Only aggregate counts and metrics are saved. Texts, individual predictions,
lengths, row identifiers, coefficients and vocabulary stay out of the report.
The test split is not evaluated. Existing reports, serving model and policy remain
unchanged. Joblib input must be generated locally by trusted code.

## Results

The December 22 run completed all three fits without fit/predict warnings.
All overall metrics, per-class reports, confusion matrices, parameters and
classifier iterations exactly match the December 21 comparison. Prepared-data
identity and dependency versions match too. The
[complete aggregate report](development-errors-2026-12-22.json) is a byte-for-byte
copy of the local run; 20 pre-existing input/artifact/public JSON hashes remained
unchanged. No test scoring or model/policy replacement occurred.

Of 453 validation messages, both models were correct on 357. The union corrected
14 character-model mistakes but introduced 8 new ones, producing the previously
reported net gain of 6. Both were wrong on 74 messages. Their predicted classes
differed on 26 messages: 22 changed correctness and 4 remained wrong for both.

### Length slices

"Corrected" means character wrong / union correct; "new errors" means character
correct / union wrong. Word count uses whitespace splitting, not TF-IDF tokens.

| Words | Messages | Character accuracy | Union accuracy | Corrected | New errors | Net correct gain |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1–20 | 41 | 0.5122 | 0.6098 | 5 | 1 | +4 |
| 21–100 | 262 | 0.7939 | 0.7901 | 6 | 7 | -1 |
| 101–300 | 127 | 0.8976 | 0.9213 | 3 | 0 | +3 |
| 301+ | 23 | 0.9565 | 0.9565 | 0 | 0 | 0 |

Short messages remain difficult: the union gets only 25/41 correct despite its
gain. The largest slice slightly regresses. The 301+ slice is small, so its high
accuracy should not be generalized to long messages. Different class/content
mixes can affect these comparisons; length itself is not established as a cause.
This is also different from the earlier truncation stress test: these are the
original message lengths, with no text shortening.

### Class slices

| True class | Messages | Corrected | New errors | Net correct gain | Character F1 | Union F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Graphics | 114 | 2 | 3 | -1 | 0.8270 | 0.8255 |
| Windows | 112 | 2 | 2 | 0 | 0.8225 | 0.8297 |
| IBM PC hardware | 116 | 5 | 2 | +3 | 0.7982 | 0.8139 |
| Mac hardware | 111 | 5 | 1 | +4 | 0.7714 | 0.8057 |

Mac hardware's F1 increase combines four more true positives (81 to 85) and
three fewer false positives (18 to 15). Graphics loses one true positive (98 to
97); its false positives also fall (25 to 24), but F1 still decreases slightly.
Windows illustrates why correct counts alone do not explain F1: true positives
stay at 95, while false positives fall from 24 to 22 and F1 rises.

These counts explain the metric changes, not why a model learned a particular
decision. A separate feature-contribution analysis is the next step. It should
use a predeclared method and keep private message content out of public reports.

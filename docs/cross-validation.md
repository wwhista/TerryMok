# Five-fold training comparison

`terrymok.cv` compares the fixed available baselines on five identical stratified
folds inside the 1,812-row training split. It does not read reserved validation or
test rows, export a replacement model, or select a review threshold. The existing
`experiment` command remains the historical validation-selection path while the
new CV research workflow is developed.

## Fixed candidates and rationale

| Name | Model/features/settings | Why include it / limitations |
| --- | --- | --- |
| majority | DummyClassifier, most frequent train class | Minimum comparison floor; accuracy can hide weak minority-class recall |
| word_nb | Word 1–2 gram TF-IDF + MultinomialNB, alpha=1 | Fast smoothed generative baseline; conditional feature independence is a strong approximation |
| word_lr | Word 1–2 gram TF-IDF + logistic regression, C=1, max_iter=1000 | Regularized linear baseline; no nonlinear feature interactions |
| word_svm | Word 1–2 gram TF-IDF + LinearSVC, C=1, max_iter=5000 | Large-margin linear comparison; raw scores are not probabilities |
| char_svm | char_wb 3–5 gram TF-IDF + LinearSVC, C=1, max_iter=5000 | Character representation comparison; may cost more vocabulary/storage/time |

Both TF-IDF variants use sublinear TF. Seed 42 is used for splits and stochastic
estimators. NB receives only nonnegative TF-IDF, never SVD or centered statistics.
The numeric/SVD/union compositions remain separate hypotheses awaiting ablation.
CatBoost is not part of this first available-baseline run; its dependency and
SVD/statistical experiment remain pending. No tree family is added just for count.

## Run explicitly

Install the existing locked project environment and prepare the trusted local
corpus with `python -m terrymok.prepare` if it is not already available. From the
repository root, create a new report path:

```powershell
.venv\Scripts\python -m terrymok.cv --input data/prepared.joblib --output reports/cv-run-001.json
```

This explicit command performs 25 fits by default; it is not part of the test
suite and does not download the corpus. `--models majority word_nb` restricts the
run, preserving the requested candidate order. `--seed` defaults to 42. Every
class must have at least five distinct training messages; folds are never silently
reduced. Blank/normalized duplicate rows and invalid targets fail before fitting.
Only load trusted preparation artifacts. Output paths must be new; existing
reports/inputs are not overwritten and their parent directory must exist.

## Reading a report

Each candidate uses clones of the same unfitted prototype and the exact same
fold indices. TF-IDF/IDF and any learned pipeline transformations fit inside the
training fold. Reports contain each fold's macro-F1, accuracy, per-class
precision/recall/F1 and confusion matrix; mean/std summaries; constructor
parameters, seed, versions, platform, prepared-file SHA and fold-assignment SHA.
The assignment digest covers integer fold IDs, not message content. No source
texts, per-text hashes or message examples are exported.

Macro-F1/accuracy means are unweighted across five folds; std uses ddof=0. Fold
training sets overlap, so this std is descriptive variability, not a confidence
interval, significance test or independent holdout estimate. The best mean
macro-F1 candidate is reported with stable insertion-order ties; it is not
automatically promoted to serving. Model selection on these CV results can overfit
train; retain the separate validation/policy step and a future independent holdout.

Fit/predict times are single local observations per fold, with native math
threads limited to one and no worker pools. Prediction timing covers one heldout
batch, not HTTP or one-message latency. Uncompressed fold-estimator joblib bytes
are not a final refitted artifact or RAM estimate. Only one fitted fold estimator
is kept at a time. Compare timings within the run and record system conditions;
they do not establish production capacity. Exact duplicate checks miss related
threads and near-duplicates. Metadata shortcuts remain an EDA question.

## Offline checks

`python -m pytest tests/test_cv.py -q` uses tiny synthetic fixtures to check
identical five folds, disjoint fit/predict membership, cloned estimators, fixed
class metrics, nonnegative NB inputs, stable ties/configuration, no reserved-split
access, private failures and a real subprocess JSON report. Tests are software
checks, not corpus-quality evidence. EDA notebooks, CatBoost, bounded parameter
searches, statistical ablations and independent evaluation remain separate stages.

## First real training comparison (2026-12-11)

[The complete aggregate report](cv-baselines-2026-12-11.json) records 25 actual
fits on the prepared 1,812-row train split. Each fold fits 1,449 or 1,450 rows
and predicts 363 or 362 heldout rows. Neither reserved split was evaluated.
This run used Windows/Python 3.12.0 and scikit-learn 1.9.1; other versions and the
prepared-data/fold identities are in the report. The serving artifact and policy
SHA-256 values were checked before/after and are unchanged.

| Candidate | Mean CV macro-F1 ± std | Mean CV accuracy ± std |
| --- | ---: | ---: |
| majority | 0.1016 ± 0.0003 | 0.2550 ± 0.0010 |
| word_nb | 0.7274 ± 0.0330 | 0.7218 ± 0.0346 |
| word_lr | 0.7794 ± 0.0127 | 0.7792 ± 0.0129 |
| word_svm | 0.7799 ± 0.0112 | 0.7803 ± 0.0112 |
| char_svm | 0.7886 ± 0.0192 | 0.7892 ± 0.0196 |

Character SVM has the highest observed mean macro-F1, about 0.0087 above word SVM.
It nevertheless loses to word SVM on two of the five matched folds.
Word LR and word SVM differ by only about 0.0005. These comparisons do not prove
statistical significance; fold std is not a confidence interval. The fixed NB
baseline is retained despite its lower score. Its PC-hardware recall is 0.8702
and precision 0.5443 on average, showing a route-specific tradeoff rather than
uniform quality. All per-class results and fold confusion matrices remain in the
report. For character SVM, PC hardware has the lowest mean class F1 (0.7451).

These are five-fold **training** measurements, not historical validation/test
scores or an independent estimate after model selection. No new threshold, feature
ablation, final validation evaluation or serving-model replacement was performed.
The run does not resolve residual metadata, near-duplicate/thread correlation or
modern-ticket applicability. CatBoost/EDA/dependency constraints remain open.

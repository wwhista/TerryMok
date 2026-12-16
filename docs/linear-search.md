# Bounded linear-model search

This experiment tests only regularization and TF-IDF n-gram ranges on the
prepared training pool. The [JSON plan](../configs/linear-search.json), including
hypotheses, is written before fitting and hashed in the report. It declares seed
42, five folds, six word-SVM configurations and six character-SVM configurations.
It is not a full feature ablation, EDA notebook or CatBoost experiment.

## Questions and controls

| Hypothesis | Controlled comparison | Planned settings |
| --- | --- | --- |
| Word bigrams may help local context | Compare word ranges at each matched C | (1,1) versus (1,2) |
| Removing short character patterns may trade coverage for specificity | Compare char_wb ranges at each matched C | (3,5) versus (4,5) |
| Regularization strength may change error tradeoffs | Compare C at each fixed family/range | C=0.5, 1, 2 |

Every configuration uses the same five train-only splits as the first fixed
[CV comparison](cross-validation.md). Vocabulary/IDF fit inside each cloned
Pipeline. Reserved validation and historical test are never scored or used for
selection. A matched-fold Dummy baseline remains eligible to win. Exact
normalized duplicates and invalid/undersupported labels fail before fitting;
near-duplicates and thread dependence remain limitations.

The grid is capped at twelve configurations, producing at most 60 search fits
plus five Dummy fits. `GridSearchCV` uses `n_jobs=1`, native math threads=1,
`return_train_score=False` and **`refit=False`**. There is no trained winner export,
policy retuning, serving change or new independent-generalization claim.

## Run explicitly

Use the existing hash-locked project environment and trusted local prepared data:

```powershell
.venv\Scripts\python -m terrymok.search --input data/prepared.joblib --config configs/linear-search.json --output reports/linear-search-run-001.json
```

Output must be a new path in an existing directory. The command performs real
training and is separate from tests; it downloads nothing. Progress goes to
stderr, while stdout remains one JSON summary. Do not load third-party joblib
files. The configuration is checked before artifact deserialization; duplicate
JSON fields, NaN/Infinity, duplicate grid settings, unknown keys and oversized
budgets fail explicitly. No old report or input is overwritten.

## Read all outcomes

The report stores the declared plan/configuration hash, data and fold identities,
versions, full prototype settings, all configurations, each fold's macro-F1 and
accuracy and class precision/recall/F1, plus mean/std. A class suffix such as
`precision_class_0` uses the declared label order. Only complete finite five-fold
results can win; stable ties retain the declared order, with Dummy first.

Failed/incomplete configurations are retained with null metrics and warning
category counts. Warnings/errors are not silently discarded, and their potentially
private message bodies are not published. All-failed searches still produce a
failure report with the baseline, rather than inventing model scores. A partial
run exits 1; complete runs with warnings are marked explicitly for review.

Grid score time includes **prediction and metric computation**, so it is not
isolated prediction latency. Tuned-estimator bytes are not measured because no
winner is refitted; these fields are null. The first fixed CV report has separate
batch timing and fold-estimator sizes. Neither report supplies HTTP latency,
production capacity or a final deployment artifact-size measurement.

Mean scores average five folds equally and std uses ddof=0. The overlapping
training sets make fold std an inappropriate confidence interval. Selecting the
maximum among twelve configurations biases that maximum upward; it is not an
independent result. Treat small score differences descriptively, retain losing
trials, and do not claim significance or causal feature effects. Validation can
check a frozen finalist later; a new independently labelled holdout is still
required for a fresh final-quality claim.

## Software verification and remaining experiments

`python -m pytest tests/test_search.py tests/test_cv.py -q` uses small offline
fixtures. It checks bounds and strict configuration parsing, exact fold membership
inside the actual grid, no full-train refit, private and retained failures,
reserved-split isolation, output preservation and real CLI JSON behavior.

Word+character unions, adding numeric statistics, SVD dimensions, LR/NB tuning,
CatBoost depth/learning-rate search, executed EDA notebooks and plots are separate
remaining work. This limited grid does not substitute for those experiments.

## First real run: 2026-12-11

[The full aggregate report](linear-search-2026-12-11.json) contains 60 completed
search-fold fits and five Dummy fits on the same 1,812 training messages. All
12 configurations returned complete scores, with no captured warnings or family
errors. Data SHA and fold-assignment SHA match the first fixed CV run; both C=1
control configurations reproduce its five individual macro-F1 values within
1e-12. Existing serving model, review policy, prepared data and old reports were
checked unchanged. No validation/test rows were evaluated.

| Family | C | N-grams | Mean CV macro-F1 ± std | Mean CV accuracy |
| --- | ---: | --- | ---: | ---: |
| word_svm | 0.5 | 1-1 | 0.7836 ± 0.0183 | 0.7842 |
| word_svm | 0.5 | 1-2 | 0.7849 ± 0.0106 | 0.7853 |
| word_svm | 1 | 1-1 | 0.7790 ± 0.0173 | 0.7798 |
| word_svm | 1 | 1-2 | 0.7799 ± 0.0112 | 0.7803 |
| word_svm | 2 | 1-1 | 0.7737 ± 0.0192 | 0.7743 |
| word_svm | 2 | 1-2 | 0.7793 ± 0.0120 | 0.7798 |
| char_svm | 0.5 | 3-5 | 0.7883 ± 0.0188 | 0.7892 |
| char_svm | 0.5 | 4-5 | 0.7835 ± 0.0206 | 0.7842 |
| char_svm | 1 | 3-5 | 0.7886 ± 0.0192 | 0.7892 |
| char_svm | 1 | 4-5 | 0.7755 ± 0.0224 | 0.7759 |
| char_svm | 2 | 3-5 | 0.7843 ± 0.0222 | 0.7848 |
| char_svm | 2 | 4-5 | 0.7721 ± 0.0256 | 0.7726 |

Results and conclusions for the predeclared questions:

- **Word range:** bigrams have a higher mean macro-F1 than unigrams at each
  matched C in this grid. This is consistent with the local-context hypothesis
  here, but changing TF-IDF also changes normalization/weights; it is not a causal
  explanation or a guarantee on another population.
- **Character range:** dropping 3-grams fails to improve mean macro-F1 at every
  matched C. The proposed specificity tradeoff did not yield a gain here; retain
  this negative result rather than hiding the (4,5) configurations.
- **Regularization:** C=0.5 is best within the word grid (0.7849 versus its original
  C=1 score 0.7799). Larger C is not consistently better. Within char (3,5), C=0.5
  and C=1 are almost tied (0.7883 versus 0.7886); no meaningful superiority is
  established from that small difference.
- **Overall:** the search does **not** improve on the original character SVM
  setting C=1, (3,5): mean macro-F1 remains 0.7886, std 0.0192. The selected setting
  is descriptive CV selection among this limited grid, not a global optimum or
  an independent quality estimate. The API artifact was not replaced.

This completes only the bounded C/ngram search. Full word/character/statistical/
SVD ablations, final frozen validation checks, calibrated refusal/OOD work, EDA
notebooks/plots and CatBoost are still separate tasks. Do not compare the winning
training-CV score directly with the old validation/test table as an improvement.

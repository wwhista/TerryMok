# Iteration-budget sensitivity

## Plan recorded before execution

Repeat Dummy and char_stats on the same five training folds: 10 fits, seed 42,
C=1 and the existing features, scaling, tolerance and solver settings. Change only
LinearSVC max_iter from 5000 to 20000. Compare with the December 19 report using
identical data/fold hashes. No other budgets will be tried in this stage.
The aim is to examine optimizer stopping and numerical sensitivity, not select
hyperparameters using validation/test. Retain both reports even if quality falls.

```powershell
.venv\Scripts\python -m terrymok.ablation --input data/prepared.joblib --models majority char_stats --max-iter 20000 --output reports/iteration-budget-2026-12-21.json
```

The CLI keeps 5000 as its default. An explicit integer budget from 1 to 100000 applies
to the selected SVM variants and is recorded at run, parameter and fold levels.
Invalid values fail before loading trusted local data. There are no hidden retries,
final refits, model exports or changes to serving defaults. An increased ceiling
is not proof of convergence; inspect warnings, iteration counts and limit flags.
Compare per-fold accuracy, macro-F1 and confusion matrices. Historical English
20 Newsgroups training CV is not an independent modern-ticket quality estimate.


## Measured result: December 21, 2026

The [aggregate report](iteration-budget-2026-12-21.json) contains 10 completed fits
on 1,812 training messages, with no attributed or unattributed warnings. All SVM
iteration-limit flags are false. Data/fold hashes and library versions match the
December 19 run; estimator parameters differ only in classifier max_iter. All 18
previously hashed input/artifact/public-report files remained byte-identical.

| Zero-based fold | Iterations at limit 5000 | Iterations at limit 20000 | New fit warnings |
| --- | --- | --- | --- |
| 0 | 2852 | 2852 | None |
| 1 | 5000 | 5496 | None |
| 2 | 4279 | 4279 | None |
| 3 | 1164 | 1164 | None |
| 4 | 4959 | 4959 | None |

The previously warned fold completes 496 additional iterations and terminates
before the new ceiling. This resolves the observed iteration-limit warning for
this candidate on these folds. It does not prove general convergence for every
dataset or establish that other feature variants have been checked.

Every fold accuracy, macro-F1, class report and confusion matrix is identical
to the earlier report. Mean macro-F1 remains **0.788950** for char_stats and
**0.101582** for Dummy. Aggregate equality does not prove identical coefficients
or every individual prediction. Increasing the optimizer budget removed the
warning without improving the measured classification metrics.

Keep both reports: the original 5000-budget experiment remains valid evidence of
the budget limitation, and the explicit 20000-budget run documents its resolution.
The default budget remains 5000 for reproducibility. The sparse word/character
union still has the higher observed training-CV mean (0.802915), with a separate
warning-free replay. No serving promotion or independent-quality claim follows.

Next, predeclare a small finalist validation comparison using the clean union and
character reference. The existing validation split is development data, not a
new independent holdout; the historical test must not be used for selection.

# Statistics-branch convergence replay

## Plan recorded before execution

Replay majority, word_stats and char_stats on the existing five training folds:
15 fits, seed 42, C=1, max_iter=5000. Keep all features and scaling unchanged.
The aim is to attribute warnings, not to improve scores or tune on reserved data.
This bounded stage covers the two individual TF-IDF branches with statistics;
combined/statistical and SVD variants are outside this run.

```powershell
.venv\Scripts\python -m terrymok.ablation --input data/prepared.joblib --models majority word_stats char_stats --output reports/statistics-diagnostics-2026-12-19.json
```

Compare every fold confusion matrix and metric with the original ablation, record
classifier iterations and warning phase/fold, and verify input/artifact/report
hashes. Do not silently increase max_iter or hide an unconverged result. CPU and
elapsed timings are local observations, not controlled throughput benchmarks.
No validation/test evaluation, final refit, export or serving replacement occurs.


## Measured result: December 19, 2026

The [complete aggregate report](statistics-diagnostics-2026-12-19.json) records
15 fits on 1,812 training messages. Prepared-data/fold identities match the original
ablation. All 15 confusion matrices exactly reproduce it, with macro-F1 differences
below 1e-12. All 17 previously hashed data/artifact/public-report files are unchanged.

| Candidate | Mean macro-F1 | Iterations on folds 0–4 | Fit warnings |
| --- | --- | --- | --- |
| majority | 0.1016 | Not reported | None |
| word_stats | 0.7819 | 2363, 2691, 2812, 3463, 4075 | None |
| char_stats | 0.7889 | 2852, 5000, 4279, 1164, 4959 | ConvergenceWarning on fold 1 |

The reproducible warning belongs to **char_stats, zero-based fold 1, during fit**.
The classifier reaches max_iter=5000 there and the iteration-limit flag is true.
There are no prediction warnings or unattributed warnings. Run status remains
`complete_with_warnings`; successful execution does not imply full convergence.

This replay localizes one warning with the same count and numerical results as
the original ablation. The original run-wide record itself remains unattributed;
we do not rewrite it or assert that untested combined/SVD branches are warning-free.
The warning does not invalidate the earlier clean character/union replay, which
used different feature compositions and reproduced its own scores without warnings.

The small mean difference between char_stats (0.78895) and plain char (0.78860)
is not evidence for promoting the statistics branch, especially while one fold
has not met the solver's stopping criterion within the budget. The next bounded
check should change only the iteration budget, compare the same folds and preserve
both results; it must not select settings using validation/test scores. No budget
increase, hidden retry, new artifact or production-model replacement occurred here.

These are training-CV observations on historical English 20 Newsgroups, not
independent support-ticket quality estimates or significance claims. Warning
messages and source texts are excluded. Per-class metrics and accuracy are retained
in the JSON. Timings are local measurements, not controlled latency benchmarks.


## Follow-up

The [iteration-budget experiment](iteration-budget.md) repeats char_stats with
max_iter=20000. The affected fold terminates at 5496 iterations without a warning;
all fold metrics and confusion matrices match this original report. The original
report above is preserved.

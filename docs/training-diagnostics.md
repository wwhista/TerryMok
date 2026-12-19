# Training diagnostics

The CV engine now records warnings per candidate, fold and phase (fit or predict).
Only category names and counts are retained; messages, file paths and source text
are omitted. Candidate/run totals include both phases. Ablation also keeps an
explicit unattributed warning counter for warnings outside those phase scopes.
`complete_with_warnings` means the computation completed with diagnostics to inspect.
It is not a declaration that all estimators converged.

Each fold includes the final classifier's `n_iter_` as a list, its positive
`max_iter` if available, and an iteration-limit flag. Missing metadata stays null.
These fields do not describe every transformer or SVD step. Reaching the limit
is a diagnostic signal, and absence of a warning is not a mathematical convergence
proof. Warning details do not change candidate selection or trigger hidden retries.

`fit_seconds` and `batch_predict_seconds` remain elapsed wall-clock intervals.
New `fit_cpu_seconds` and `batch_predict_cpu_seconds` use process CPU time, including
all threads in the process and excluding sleep/wait and child processes. Native
math threads remain limited to one. CPU time does not measure HTTP latency or
establish a performance guarantee. Very short operations are dominated by timer
resolution; CPU and wall values need not have a meaningful ratio at that scale. A difference between the two clocks alone
cannot distinguish sleep, I/O, scheduling or resource contention.

## Bounded replay plan

Before running the diagnostic replay, choose Dummy, character TF-IDF and the
word/character union: 15 fits on the same five training folds, seed42, C1 and
max_iter5000. This verifies the promising union and its reference without repeating
the entire 45-fit ablation. There is no hyperparameter search, validation/test
assessment, refit or artifact export. Existing artifact/data/report hashes are
checked around the run. The old run-wide warning cannot be attributed retroactively.

```powershell
.venv\Scripts\python -m terrymok.ablation --input data/prepared.joblib --models majority char word_char --output reports/training-diagnostics-2026-12-18.json
```

Omit `--models` to run all nine original ablation variants. A subset report explicitly
records its evaluated candidates, actual planned fit count and `full_ablation=false`;
only contrasts with both endpoints present are calculated. Duplicate, unknown or
empty selections are rejected before deserializing local data. Outputs must be new.
Existing historical reports remain unchanged; new diagnostics cannot be inferred
from their missing fields. GridSearchCV search-trial diagnostics are unchanged.


## Measured bounded replay: December 18, 2026

The [aggregate report](training-diagnostics-2026-12-18.json) contains 15 completed
fits on the same 1,812 training messages. No fit/predict warnings or unattributed
warnings were observed. Every classifier iteration-limit flag for the two SVMs
was false; Dummy exposes no iteration metadata and remains null.

| Candidate | Mean macro-F1 | Classifier iterations, folds 0–4 | Maximum allowed |
| --- | --- | --- | --- |
| majority | 0.1016 | Not reported | Not applicable |
| char | 0.7886 | 34, 36, 32, 34, 36 | 5000 |
| word_char | 0.8029 | 42, 42, 36, 41, 45 | 5000 |

All 15 confusion matrices exactly match the earlier ablation, and macro-F1 values
match within 1e-12. Prepared-data/fold identities and all 16 previously hashed
input/artifact/public-report files are unchanged. The union's descriptive paired
advantage remains 0.0143 macro-F1 with four fold wins; this replay is a numerical
and software diagnostic, not new independent evidence about generalization.

This supports continuing development with the union and character reference
without an observed iteration-limit problem in this replay. It **does not locate
or resolve the old full-ablation warning**: statistics/SVD and word-only variants
were not replayed here. Investigate those separately with attributed diagnostics
before describing the entire comparison as convergence-checked. No serving model
was replaced, no reserved validation/test data was evaluated, and no new training
hyperparameters were selected. Native CPU/elapsed measurements are one local run,
not HTTP capacity or controlled performance benchmarks.


## Follow-up: individual statistics branches

The [December 19 replay](statistics-diagnostics.md) reproduces a ConvergenceWarning
in char_stats on zero-based fold 1, where the solver reaches 5000 iterations.
Word_stats is warning-free in this replay. The remaining combined/SVD variants
are outside that follow-up; the original report is preserved.

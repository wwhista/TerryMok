# Fixed feature ablation

## Plan recorded before the corpus run

Compare nine candidates on the existing five stratified training folds, seed 42:
majority Dummy; word, character and combined TF-IDF, each without/with the seven
scaled statistics; combined TF-IDF reduced to 128 SVD components, without/with
statistics. This is a fixed budget of 45 fits. All eight SVMs use C=1 and
max_iter=5000. No parameter tuning, final refit or model export occurs.

Hypotheses: the combined vocabulary may complement the character baseline;
length/style statistics may help distinguish categories; SVD may reduce estimator
size at a quality cost. Negative outcomes remain in the report. Statistics use
fold-local StandardScaler. SVD compresses only TF-IDF, then statistics are appended.
All learned transformations are fitted inside each training-fold Pipeline.

Word uses 1вЂ“2 grams, character uses `char_wb` 3вЂ“5 grams, with sublinear TF.
Combined branches are concatenated with equal weights and no additional joint
normalization. Fixed C does not equalize effective regularization across differently
scaled feature sets. This tests these declared compositions, not the best possible
weighting of each representation. SVD is tested at one rank on the union only.

```powershell
.venv\Scripts\python -m terrymok.ablation --input data/prepared.joblib --output reports/feature-ablation-2026-12-17.json
```

Use only a trusted locally prepared joblib file. The output must be new. The
command accesses only training rows and records data/fold hashes, versions,
parameters, every fold/class metric, accuracy, macro-F1, timing and serialized
estimator size. Warnings are counted by category without exposing message text.
Candidate progress is printed to stderr; stdout remains a JSON summary.
Failed runs do not write a successful report. No corpus download is implicit.
Timings describe wall-clock intervals on a shared workstation. Parts of the run
overlapped the offline test suite; the machine/session interruption also inflated
one fitting interval. These timings must not be used to compare computational
speed. They are preserved as measured, not corrected or presented as CPU time.
Serialized size includes the fitted vectorizers and any SVD projection matrix;
it is neither peak memory nor the size of a refitted final model.

Eight paired contrasts measure candidate-minus-reference accuracy/macro-F1 on
the same folds: adding statistics to each representation, combining versus each
individual branch, and SVD versus the full union with/without statistics. Their
mean/std and fold wins are descriptive. Overlapping training folds are not
independent experiments; these are not confidence intervals or significance tests.
The winning CV score is subject to selection bias. Validation and historical test
are reserved; neither is used in this experiment.


## Measured result: run started December 17, completed December 18, 2026

The [complete aggregate report](feature-ablation-2026-12-17.json) contains 45 fits
on 1,812 training messages. Prepared-data and fold hashes match the earlier
[baseline run](cross-validation.md). Dummy, word and character controls reproduced
all five earlier macro-F1 values within 1e-12. Existing data, serving artifacts
and previous published reports remained byte-identical.

| Representation | Macro-F1 mean ± std | Accuracy mean | Fold estimator MiB, mean |
| --- | --- | --- | --- |
| majority | 0.1016 ± 0.0003 | 0.2550 | 0.001 |
| word | 0.7799 ± 0.0112 | 0.7803 | 10.385 |
| word_stats | 0.7819 ± 0.0075 | 0.7826 | 10.386 |
| char | 0.7886 ± 0.0192 | 0.7892 | 37.288 |
| char_stats | 0.7889 ± 0.0163 | 0.7897 | 37.289 |
| word_char | 0.8029 ± 0.0117 | 0.8035 | 47.672 |
| word_char_stats | 0.8005 ± 0.0061 | 0.8013 | 47.673 |
| word_char_svd | 0.7506 ± 0.0142 | 0.7522 | 940.440 |
| word_char_svd_stats | 0.7553 ± 0.0138 | 0.7566 | 940.441 |

The full word/character union has the highest observed macro-F1, **0.8029**.
Its paired gain over character TF-IDF is **0.0143** (1.43 percentage points),
with wins on four of five folds. Against word TF-IDF the gain is 0.0230, also
four wins. These are selection scores on training CV, not an independently
confirmed quality improvement or a significance test. Serving is not replaced.

Statistics slightly increase the word/character individual means, but decrease
the union mean by 0.0025, winning only two folds there. This does not support
adding this equally weighted statistics branch to the union by default.

SVD128 reduces the union macro-F1 by 0.0523, with no fold wins. Its roughly
940 MiB fitted estimator is much larger than the sparse union's 47.7 MiB because
the dense projection matrix must be retained. Compressing each document's feature
vector therefore did not make this saved estimator smaller. Adding statistics
helps this SVD variant slightly but does not close the gap. These conclusions
apply to the declared rank, scaling, C and corpus; other settings were not tested.

**Run status is `complete_with_warnings`: one ConvergenceWarning was recorded.**
The warning counter is run-wide and cannot attribute it to a particular candidate
or fold; all candidates must be interpreted with that limitation. No warning
message or source text is published. A follow-up should record warnings per fold
and establish convergence before selecting a finalist. The interrupted session's
inflated fit time remains in the raw report; no runtime superiority is claimed.
The independently labelled holdout is still absent. The historical English
20 Newsgroups corpus does not establish modern support-ticket performance.

## Diagnostic replays

New runs provide [per-fold warning and iteration diagnostics](training-diagnostics.md)
and process CPU timings. Use `--models` for a named subset; its report marks
`full_ablation=false` and includes only available paired comparisons. The original
report above remains unchanged. New metadata cannot retroactively identify which
fit produced its run-wide warning.

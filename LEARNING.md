# Learning notes: the current ML core

This document describes implemented decisions. Feature compositions are available;
the fixed Dummy/NB/LR/SVM baselines now have a real five-fold train comparison.
The bounded C/ngram search is also complete. A fixed [feature ablation](docs/feature-ablation.md)
compares statistical/SVD/union compositions. EDA, CatBoost, remaining parameter
searches, OOD and SQL remain.

## Why these boundaries?

- **Data versus fitting:** `data.py` makes labels, cleanup and splits consistent
  across audit, training and evaluation. Train cleanup never reads test labels.
  Normalized exact matching is useful but does not detect near-duplicates or
  guarantee independence between messages from related threads.
- **Pipeline versus precomputed vocabulary:** TF-IDF must fit only on training
  rows. Fitting it before splitting leaks vocabulary/IDF information. The existing
  model factories return unfitted pipelines; inference cannot update vocabulary.
- **Baseline versus a selected model:** a majority DummyClassifier establishes a
  comparison floor. The current character SVM was chosen on one validation split;
  its historical test has already been reviewed and cannot become untouched again.
- **CV variability versus certainty:** the new `cv` command reuses five identical
  train folds for every candidate, leaving validation/test separate. Mean and std
  describe this run; overlapping fold training sets prevent treating fold std as
  an independent confidence interval. Picking the highest CV score can overfit
  train. A small difference does not prove a meaningful improvement.
- **Naive Bayes versus linear discriminative models:** MultinomialNB combines
  smoothed class-specific feature evidence under a conditional-independence
  approximation. Its nonnegative TF-IDF input meets that representation's numeric
  contract; this does not guarantee calibrated probabilities or strong accuracy.
  The measured baseline is kept even when it loses to LR/SVM.
- **A search maximum versus new evidence:** GridSearchCV refits transformations
  inside train folds and here uses refit=False. All twelve tested C/ngram settings
  are saved, including failures/losers. The real search did not improve the old
  character setting. Choosing among more configurations can inflate the winning
  CV estimate; neither a high score nor small fold std replaces a new holdout.
- **Scoring time versus prediction latency:** grid score time includes both
  prediction and metric calculation. A separate timing protocol is required to
  claim pure inference latency; unavailable measurements stay null.
- **Sparse versus compact dense features:** word/character TF-IDF stays sparse.
  TruncatedSVD projects it to a declared number of dense columns; only that compact
  output and seven numeric statistics become dense. Scaling and SVD learn from
  training folds. Centered statistics and SVD may be negative, so they are not
  suitable MultinomialNB inputs. A feature union does not guarantee improvement.
- **A gap versus a probability:** LinearSVC scores have no calibrated probability
  interpretation. A large top-two gap can still accompany an incorrect prediction.
  Selecting an empirical accepted-accuracy threshold does not guarantee future
  accuracy. Coverage and accepted accuracy describe different denominators.
- **Frozen evaluation versus tuning:** holdout inference and the selected policy
  are fixed; only its majority comparator is fitted on original training labels.
  New reports cannot overwrite earlier ones and contain no message text.
- **A small service versus ML evidence:** health checks, input validation and a
  Docker smoke test verify software behavior. They do not establish generalization,
  real-ticket quality or production capacity. Removing operational tooling makes
  the research questions easier to see without removing data/identity checks.

## Interview questions

Feature ablations use the same classifier settings and folds so changes can be
inspected pair by pair. Equal C still does not imply equal effective regularization
when adding differently scaled features. A compact SVD output also does not
guarantee a smaller saved model: the fitted projection matrix must be stored.
The measured SVD128 union is about 940 MiB versus 47.7 MiB for the full sparse
union, while its macro-F1 falls from 0.8029 to 0.7506. Keep this negative result.
The original ablation's unattributed warning remains part of its evidence.
Subsequent bounded replays checked the finalist branches without warnings and
localized a warning in the character-statistics branch. Increasing its iteration
budget removed that warning without improving the measured scores.

The fixed development-validation comparison also favors the word + character
union: macro-F1 0.8187 vs 0.8048, six more correct predictions out of 453, and
about 28.3% more serialized storage. Graphics F1 falls slightly, so the average
gain does not imply every class improves. Validation was already used in earlier
selection; repeating it does not create independent evidence. These results do
not automatically approve a new serving model or transfer an old refusal policy.

The [paired error report](docs/development-errors.md) makes that net gain concrete:
14 earlier mistakes are corrected and 8 new errors appear. The largest length
slice (21–100 words, 262 messages) loses one correct answer despite the overall
gain. A model can also improve class F1 without more correct answers for that
true class: Windows keeps 95 true positives but reduces false positives from
24 to 22. Inspect both denominators and slice support before explaining a score.
These are descriptive development findings, not feature attribution or causality.

New [diagnostic replays](docs/training-diagnostics.md) keep warning counts per
candidate/fold and phase, classifier iteration counts, and process CPU timings.
Missing iteration metadata stays null. No warning alone is not a proof of
convergence; an iteration-limit flag is a signal to investigate. CPU time excludes
sleep and waiting, whereas elapsed time describes the full wait seen by a user.

1. Why can accuracy hide poor performance on a smaller class? What does macro-F1 average?
2. How can fitting IDF or SVD before CV leak information even without labels?
3. What differs between training, cross-validation, validation-policy selection and a new holdout?
4. Why must a new serving model receive its own review policy?
5. What can normalized duplicate rejection establish, and what can it miss?
6. Why can increasing the review rate fail to preserve accepted accuracy?
7. Why is an independently collected sample different from synthetic examples or a reused test split?
8. Which invariants should health/predict and saved model class mappings preserve?

Use the [actual historical reports](docs/selected-test-metrics.json) and
[error review](docs/error-review.md) to support answers. Do not invent experiment
results or claim that feature importance proves a causal explanation.

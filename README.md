# TerryMok

A reproducible classical-ML project for classifying English technical messages
into graphics, Windows, IBM PC hardware and Mac hardware. It is a learning
prototype for topic routing, not a deployed support-ticket product.

**ML-focused v2 is in progress.** The active package now contains shared data/model
code, word/character/statistical/SVD feature compositions, frozen evaluation, a
small FastAPI service, one local demo, five-fold train CV, bounded linear search
and fixed feature-ablation/finalist-comparison commands. EDA, CatBoost, remaining searches, OOD and
analytical SQL remain. See [refactoring status](docs/refactoring.md).

## Data and method

The four-category [20 Newsgroups corpus](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.fetch_20newsgroups.html)
provides the original train/test split. Headers, footers and quotes are removed.
Cleanup drops blank messages and conflicting-label groups, keeps the first
normalized duplicate, and removes test overlap with **original** train. Train
cleanup never uses test labels. The cleaned train pool is split 80/20 with
stratification and seed 42: 1,812 train, 453 validation and 1,516 historical-test
messages. See the [preparation report](docs/preparation.json).

The existing six candidates are a majority DummyClassifier, word TF-IDF + logistic
regression at C=0.5/1/2, word TF-IDF + LinearSVC and character-within-word TF-IDF +
LinearSVC at C=1. TF-IDF fits with the estimator in a train-only Pipeline. Current
historical serving selection uses validation macro-F1 with stable candidate-order
ties and no refit on validation. A separate `cv` command now compares fixed
Dummy/NB/LR/SVM baselines on identical five-fold train splits. It does not evaluate
validation/test or replace the serving model. The bounded `search` command also
uses these same training folds, with no automatic refit or artifact export.

`features.build_features` now provides word/character/combined sparse TF-IDF,
seven text statistics with fold-local scaling, and optional bounded dense SVD.
Put it inside the classifier Pipeline before cross-validation. Existing model
selection/serving is unchanged. Word/character branches are used in the fixed CV
run; the [feature-ablation protocol](docs/feature-ablation.md) compares their union,
scaled statistics and SVD on the same training folds. See [feature definitions
and usage](docs/features.md).

## First training CV comparison

The [real five-fold run](docs/cross-validation.md) used 1,812 prepared training
messages and seed 42. Mean macro-F1: Dummy **0.1016**, word NB **0.7274**, word LR
**0.7794**, word SVM **0.7799**, character SVM **0.7886**. Character SVM's fold std
was **0.0192**; std is descriptive, not a confidence interval or significance test.
Per-fold/class metrics, accuracy, timings, sizes and settings are in the
[complete report](docs/cv-baselines-2026-12-11.json). These are training CV scores,
separate from the historical validation/test measurements below.

Run the explicit 25-fit command with a fresh report path:

```powershell
.venv\Scripts\python -m terrymok.cv --input data/prepared.joblib --output reports/cv-run-001.json
```

The report includes all candidates, including weaker baselines; no raw messages
or models are exported. The preserved API model/policy are unchanged.

## Feature ablation

The subsequent [fixed feature ablation](docs/feature-ablation.md) compared nine
variants in 45 training-fold fits. Word + character TF-IDF achieved mean macro-F1
**0.8029**, versus **0.7886** for character-only, winning four of five paired folds.
Statistics did not improve the union; SVD128 reduced quality and increased saved
estimator size. The original run-wide warning remains unattributed in that report;
bounded diagnostic replays below investigated the relevant branches. No serving replacement or independent
quality claim follows from these CV scores; interrupted timings are not benchmarks.

[Training diagnostics](docs/training-diagnostics.md) now attribute warnings to
candidate/fold/fit or predict, record classifier iterations, and separate process
CPU time from elapsed time. The ablation command supports explicit diagnostic
subsets; the original full report retains its original limitations.
The 15-fit diagnostic replay reproduced Dummy/character/union scores and confusion
matrices with no warnings. Character SVM used 32–36 iterations and the union 36–45
out of 5000. A [statistics-branch replay](docs/statistics-diagnostics.md) then
reproduced one ConvergenceWarning in `char_stats` on fold 1 (zero-based), reaching
5000 iterations. An [explicit 20000-iteration replay](docs/iteration-budget.md)
removed that warning: the affected fold stopped at 5496 iterations, with unchanged
metrics and confusion matrices. Combined/SVD variants were outside these replays.

The [fixed finalist comparison](docs/finalist-validation.md) then fitted Dummy,
character and union models on train and evaluated the existing development
validation: macro-F1 **0.1019 / 0.8048 / 0.8187**, respectively. Union produced
six more correct predictions out of 453 than character-only, with about 28.3%
more serialized storage. Graphics F1 decreased slightly. Both SVM fits were
warning-free. This reused validation is not independent evaluation; no test
scoring, model export or serving-policy replacement occurred.

## Bounded parameter search

The [predeclared C/ngram search](docs/linear-search.md) completed 12 configurations
on five common train folds, plus Dummy: 65 actual fits. It found **no improvement**
over character SVM C=1, char_wb (3,5), mean macro-F1 **0.7886**. Word SVM C=0.5,
(1,2) reached **0.7849**. Losing configurations and per-class/fold scores are
preserved in the [full report](docs/linear-search-2026-12-11.json); neither these
selection scores nor their fold std establish independent quality/significance.

```powershell
.venv\Scripts\python -m terrymok.search --config configs/linear-search.json --output reports/search-run-001.json
```

The report path must be new. No model is refitted/promoted, and validation/test
remain separate in this search. The subsequent feature ablation and fixed
development-validation finalist comparison are documented above.

## Historical results

These are previously published v1 results, preserved during refactoring. The test
set has already been evaluated and reviewed for errors; future results on it are
exploratory comparisons, not a new independent final benchmark. A dash means the
corresponding value is not provided in these published summaries.

| Model | Validation macro-F1 | Historical-test macro-F1 | Historical-test accuracy |
| --- | ---: | ---: | ---: |
| Majority | 0.1019 | 0.1011 | — |
| Word logistic regression C=1 | 0.7697 | 0.7238 | 0.7243 |
| Word LinearSVC C=1 | 0.7893 | — | — |
| Character LinearSVC C=1 | 0.8048 | 0.7567 | 0.7579 |

Full [validation metrics](docs/validation-experiments.json),
[baseline metrics](docs/baseline-metrics.json) and
[selected metrics, per-class precision/recall/F1 and confusion matrix](docs/selected-test-metrics.json)
are retained. The character model performed best on the selection split but
used more serialized storage and batch prediction time than word SVM in the
[measured tradeoff run](docs/tradeoffs.json). These are single-run observations,
not statistical proof or production latency estimates.

The old validation-selected gap policy accepted 351/453 messages with 0.9003
accepted accuracy **on its own selection set**. Accepted accuracy fell to 0.8222
when only the first 20 words were retained with the frozen threshold. Preserve
these limitations and negative results: [policy](docs/selective-validation.json),
[stress report](docs/robustness.json), [model card](docs/model-card.md),
[qualitative error review](docs/error-review.md).

## Reproduce locally

Use Python 3.11 or 3.12 (3.12 recommended). In PowerShell from the repository root:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes --only-binary=:all: -r requirements-dev.lock
.venv\Scripts\python -m pip install --no-deps -e ".[dev,api]"
.venv\Scripts\python -m pytest
.venv\Scripts\python -m terrymok.audit
.venv\Scripts\python -m terrymok.prepare
.venv\Scripts\python -m terrymok.experiment
.venv\Scripts\python -m terrymok.selective
```

On Linux/macOS, create the environment with `python3.12 -m venv .venv` and use
`.venv/bin/python` in the same commands. Installation and explicit audit/preparation
commands need internet for dependencies/corpus download. Tests use tiny offline
fixtures. Importing the package does not download data or train a model.

Commands write fixed local paths under ignored `data/`, `artifacts/` and `reports/`;
preserve earlier local outputs before rerunning. The existing `train` command
reproduces the fixed LR/historical-test baseline, while `evaluate` scores the
frozen selected artifact. Neither is a tuning loop or fresh independent evidence.
Only load trusted, project-generated joblib artifacts: deserialization executes
code. Match the training Python/library versions when serving serialized models.

## API and one local demo

After preparing the selected artifact, start the project interpreter:

```powershell
$env:TERRYMOK_POLICY_PATH = 'reports/selective-validation.json'
.venv\Scripts\python -m uvicorn terrymok.api:create_app --factory --host 127.0.0.1 --port 8000
```

The policy is optional; omit its environment variable to use plain classification.
`TERRYMOK_MODEL_PATH` overrides `artifacts/selected-model.joblib` with another
trusted local artifact. Open [the demo](http://127.0.0.1:8000/) or
[OpenAPI docs](http://127.0.0.1:8000/docs).

`GET /health` reports readiness, labels and model SHA-256. `POST /predict` accepts:

```json
{"texts": ["My Windows display driver crashes", "Macintosh memory upgrade"]}
```

It returns ordered `label_id`/`label` predictions and the model digest. With a
matching frozen policy it also returns `score_gap`, `review_required` and policy
SHA-256. Gaps are **not probabilities**; a review flag creates no stored queue.
The API loads once at startup, rejects invalid mappings/policies, and accepts
1–32 nonblank strings of at most 10,000 characters each. Texts are not persisted.
This is an unauthenticated local demo. See [the demo guide](docs/demo.md).

For Docker, `docker build -t terrymok:local .`, then mount the trusted model read-only:

```powershell
$modelDir = (Resolve-Path artifacts).Path
docker run --rm -p 127.0.0.1:8000:8000 --mount "type=bind,source=$modelDir,target=/models,readonly" terrymok:local
```

The image runs as UID 10001, uses hash-locked runtime dependencies and a health
check. The base image/build tools are not pinned by digest, so full image
reproducibility is not claimed. Basic CI retains offline Python 3.11/3.12 tests
and a synthetic non-root container smoke check; no training corpus is fetched by CI.

## Independent evaluation and limits

Use [strict local JSONL holdout evaluation](docs/holdout.md) with a frozen model
and policy, independently chosen messages and blind labels. No new independently
labelled holdout is currently available. Exact overlap checks miss near-duplicates
and correlated threads; stripped messages can retain metadata or little useful
content. Historical English forum results do not establish quality on modern
support tickets, other languages or arbitrary unknown topics.

Source code lives in `src/terrymok/`; tests are in `tests/`. Core modules are
`data`, `features`, `models`, `cv`, `search`, `ablation`, `experiment`, `evaluate`, `selective`, `robustness`, `holdout`
and `api`. The [`LEARNING.md`](LEARNING.md) explains the current decisions.
Old monitoring, alerting, annotation applications and study ZIP releases are
retired from the active package. Their instructions and measured evidence remain
available in the [historical v1 guide](docs/history/README-v1.md) and Git history.

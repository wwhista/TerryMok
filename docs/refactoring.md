# ML-focused v2 refactoring

## Implemented boundaries

`data.py` owns corpus settings, strict JSON parsing, normalized exact-overlap
checking, cleaning and deterministic preparation. `audit` and `prepare` remain
explicit CLIs and preserve their old public function imports. Imports never
fetch data. `models.py` owns the original LR baseline and all six v1 candidate
factories with unchanged order, parameters and seed 42. The compatibility imports
`model.build_pipeline` and `experiment.candidates` remain usable.

Shared scoring is in `selective.py`. Offline holdout and robustness no longer
import serving. The API now has health/predict endpoints, OpenAPI and one small
local demo, with no telemetry middleware or annotation servers. Startup identity,
input limits, finite scores, policy matching and prediction order are preserved;
policy JSON is strict and invalid prediction counts/class IDs fail closed.

The active package no longer contains alerts, the metrics collector, interval/
load monitoring, annotation queues/web workspaces, dual-review roles, study ZIP
release/verification or the real-model load/release workflow. Plain strict JSONL
frozen evaluation and a synthetic non-root Docker smoke check remain. Local data,
models, review databases and old bundles were not removed. Published JSON reports
are unchanged; old workflow instructions are explicitly historical.

| Files or groups | Decision |
| --- | --- |
| `data.py`, `models.py`, `audit.py`, `prepare.py`, `train.py`, `experiment.py`, `model.py` | Reuse existing data/model behavior through shared factories |
| `cv.py`, `tests/test_cv.py`, `models.cv_candidates` | Fixed available baselines, identical five-fold train CV and a private/exclusive aggregate report |
| `search.py`, `configs/linear-search.json`, `tests/test_search.py` | Bounded GridSearchCV on shared training folds; all trials retained and no automatic refit |
| `api.py`, `demo_page.py`, `selective.py`, `holdout.py`, `robustness.py` | Minimal serving and independent frozen evaluation |
| `alerts`, `benchmark`, `collector`, `interval`, `monitoring` modules and tests | Retire operational scope |
| `review*`, `dual_review*`, `study`, `prepare_study`, `verify_study` modules and tests | Retire annotation/release scope |
| `site_pages.py`, `web_style.py`, related tests | Replace multi-workspace pages with the one demo's local notice/style |
| `scripts/demo.py`, `scripts/container_smoke.py`, `.github/workflows/tests.yml`, `Dockerfile` | Keep small demo and basic offline/container checks; simplify scripts |
| `scripts/train_release.py`, `.github/workflows/release-validation.yml` | Retire complex release/load validation |
| `tests/test_data.py`, `test_models.py`, `test_selective.py`, `test_holdout.py`, `test_holdout_cli.py`, `test_api.py`, `test_routing_api.py`, `test_predict.py` | Preserve meaningful offline/CLI/API correctness and privacy checks |
| README, demo/holdout guides, LEARNING.md | Document current behavior and limitations |
| `docs/*.json`, model card/error review, historical workflow guides | Preserve measured v1 evidence; historical test is not a new holdout |

The [archived README](history/README-v1.md) and
[v1 source snapshot](https://github.com/wwhista/TerryMok/tree/8d410d0b3ca0be3e07614a2ea42af67679f9f049)
retain the previous architecture. No existing results are converted to v2 CV
results. The new [five-fold train comparison](cross-validation.md) is a separate
real result: five fixed available baselines, with no validation/test evaluation,
threshold retuning, independent-quality claim or serving artifact replacement.
The [bounded C/ngram search](linear-search.md) is now complete too: 12 configurations
and no improvement over the original character SVM. All settings/results remain visible.

## Next research stages

The [feature compositions](features.md) are now implemented and checked on offline
fixtures: word/character/combined TF-IDF, seven scaled statistics and bounded SVD.
They are not yet used by the serving model. The fixed CV run uses word/character
branches; the [fixed feature ablation](feature-ablation.md) now measures the
statistical/SVD/union compositions. The union leads this training CV comparison;
the subsequent diagnostic replays checked the finalist branches without warnings.
The [fixed finalist development-validation comparison](finalist-validation.md)
also favors the union (macro-F1 0.8187 vs 0.8048). This reused validation is not a
new independent holdout; no serving model or policy was replaced.

1. Train-focused EDA with pandas/matplotlib and an executed research notebook.
2. Extend the implemented NB/LR/SVM five-fold CV with CatBoost once dependencies
   are available; keep validation separate. The first fixed-baseline run is complete.
3. Use the implemented [per-fold diagnostics](training-diagnostics.md) for remaining
   searches. The first bounded C/ngram search, fixed feature ablation and fixed
   finalist development-validation comparison are complete, including losers.
   A new serving artifact still requires an explicit export and policy protocol.
4. Refusal/OOD development/evaluation separation and error/feature interpretation.
5. Actual experiment SQLite/analytical SQL and complete reproduction documentation.

Run `python -m pytest` in the project environment. Tests use tiny offline fixtures;
full corpus work is explicit. High-dimensional TF-IDF must remain sparse and all
learned transformations belong inside training-fold pipelines. A new independently
labelled holdout is still absent. Synthetic checks are not research results.

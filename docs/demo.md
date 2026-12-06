# Five-minute TerryMok demonstration

## Prepare once

Use Python 3.12, install the hash-checked development dependencies from the README, then run `python -m terrymok.prepare` and `python -m terrymok.experiment`. These commands download the corpus and produce a trusted local model. Reuse the existing generated artifact when available. Do not load models obtained from strangers.

## Live browser workbench with review flags

After preparation and model selection, generate the validation-selected review policy:

```bash
python -m terrymok.selective
```

Activate the project environment. On PowerShell, start the service with:

```powershell
$env:TERRYMOK_POLICY_PATH = 'reports/selective-validation.json'
python -m uvicorn terrymok.api:create_app --factory --host 127.0.0.1 --port 8000
```

On Linux/macOS:

```bash
TERRYMOK_POLICY_PATH=reports/selective-validation.json python -m uvicorn terrymok.api:create_app --factory --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. The workbench places message input beside the model result, followed by live service counters and a method section. Its typography, colors and footer are shared with the annotation workspaces and information pages.

1. Choose **Windows** or **Mac** under **Synthetic examples**, or enter an English technical message. The character counter tracks the input limit. These examples demonstrate the interface; they are not evaluation samples.
2. Click **Classify message**. The submit button and examples pause while a loading placeholder occupies the result panel. A successful response names and highlights the suggested category, states the review-policy decision and displays the score gap when available. The gap is not a probability.
3. Try **Unclear text** to inspect how the loaded model and policy handle a short ambiguous input. The output depends on those artifacts; a review flag suggests checking the prediction and does not create an annotation assignment.
4. Edit the message after a prediction. The old result is cleared so it cannot be mistaken for an answer to the new text. A failed request keeps the input and offers **Try again**; restore the local service before retrying. Empty or whitespace-only input prompts a correction.
5. Use **Refresh metrics** to reload service status and counters. Counts also refresh after a prediction attempt, reset with the server and do not measure accuracy. When the service cannot be reached, the workbench marks these values unavailable.

Under **Inspect the running model**, check the artifact SHA-256 and whether the review policy is enabled. The method section and model-card link explain the corpus and the existing published benchmark. The table contains fixed historical results, separate from the model currently loaded by the server; the redesigned workbench does not establish a new benchmark.

The page uses the existing local API, without external assets or browser storage. It does not save a review queue or send notifications. A review flag only suggests checking the prediction; a category remains visible even when review is required. Without the policy environment variable, the page explicitly reports that the review policy is disabled. The policy was selected on validation; these examples are not an independent evaluation. Stop the local service with Ctrl+C after the demonstration.

## Demo terms and data handling

Footer links open **Offer & terms** at `/terms` and **Data policy** at `/privacy`. The same pages are available on the inference service, the [single-review workspace](review.md) and the [independent-review workspace](dual-review.md), using each application's own host and port.

These pages describe the free local prototype. Inference text goes to the API on the current host and is not persisted by the prediction application. Explicit annotation imports store text and review records in SQLite; exports create additional local copies. The application has no automatic deletion schedule. A public or commercial deployment must supply its own operator details and applicable service/data terms; the demo pages do not invent them or certify legal compliance.

## Command-line demonstration

```bash
python -m uvicorn terrymok.api:create_app --factory --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
python scripts/demo.py
python -m terrymok.benchmark --duration 60 --concurrency 4 --batch-size 8 --text-repeat 10
```

The demo prints the model digest, three synthetic messages with their predicted classes, and operational counters. Open `http://127.0.0.1:8000/docs` to try a request interactively. Send `{"texts": [" "]}` to demonstrate HTTP 422 and check `/metrics` for a 4xx increment. For Docker, use the README's read-only model mount instructions instead of the local Uvicorn command.

## What to explain in an interview

1. The original forum data contains duplicates, empty content and ambiguous labels. Explain the preparation policy and remaining near-duplicate/metadata limitations.
2. Six fixed candidates were compared on validation; the chosen character SVM achieved test macro-F1 0.7567 versus 0.7238 for the fixed word logistic regression. Test was not used to tune parameters. Error review happened after evaluation.
3. Inference loads the model once, validates batch input, identifies the artifact by SHA-256, and fails startup on an invalid mapping. The API can run as a non-root container with a read-only model mount.
4. Monitoring counts requests, status classes and cumulative latency buckets without recording text. Explain why these per-process aggregates reset on restart and do not measure model drift or accuracy.
5. Show the real-model Linux validation run and measured workload profiles. Describe the benchmark's workload and machine before quoting latency. Localhost load generation and serving share the runner; this does not establish internet latency or a production SLA.

## Resume wording supported by the project

“Built a technical-message classification service with TF-IDF/LinearSVC, leakage-aware data preparation and validation-based model selection; achieved macro-F1 0.757 on a documented cleaned test split. Implemented a validated FastAPI batch API, per-process operational metrics, non-root Docker deployment and CI tests with hash-locked dependencies.”

Add load-test numbers only together with the exact profile and its published report. Do not claim public production deployment, calibrated confidence, independent human error annotation, drift monitoring, or byte-for-byte Windows-to-Linux artifact transfer. The Linux check retrains the already selected configuration on the real corpus using locked ML dependencies; it does not upload the private local model.

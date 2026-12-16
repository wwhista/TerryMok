# Local prediction demonstration

Use the README's hash-checked installation. Run `python -m terrymok.prepare`,
`python -m terrymok.experiment`, and optionally `python -m terrymok.selective`.
Corpus download/training are explicit; the tests do neither. Reuse trusted local
artifacts when available rather than downloading someone else's serialized model.

In PowerShell with the project environment active:

```powershell
$env:TERRYMOK_POLICY_PATH = 'reports/selective-validation.json'
python -m uvicorn terrymok.api:create_app --factory --host 127.0.0.1 --port 8000
```

On Linux/macOS, prefix the server command with
`TERRYMOK_POLICY_PATH=reports/selective-validation.json`. Omit the variable for
plain classification. Open `http://127.0.0.1:8000/`.

1. Enter an English technical question or select a clearly marked synthetic
   example. These examples demonstrate behavior, not independent quality.
2. Click **Classify**. Read the category and optional review decision/score gap.
   The gap is not a calibrated probability. Editing the message clears the result;
   a response for an older revision cannot replace the edited message's result.
3. Expand **Running artifact** to inspect model/policy identity. Compare outputs
   only with the intended trusted artifact and frozen policy. Without a policy,
   the page explicitly reports that review is disabled.
4. On a failed request, the text is retained. Restore the service and click
   **Classify** again. The page has a loading state and handles blank input.

The page uses no external assets, browser storage or telemetry. Text is processed
by the current host without application persistence. Review flags do not create
an annotation assignment. There are no metrics, annotation or separate terms/data
pages; a factual local data notice is included in the demo itself. The API is
unauthenticated and is documented for loopback use.

For a command-line demonstration, run `python scripts/demo.py --port 8000`, or
send one JSON request through the CLI:

```powershell
'{"texts":["Windows driver crashes","Macintosh memory upgrade"]}' | python -m terrymok.predict
```

`GET /health` and `POST /predict` remain available; OpenAPI is at `/docs`. The
Docker smoke test checks synthetic container wiring, not real-corpus quality.
Stop the server after the demonstration. No public deployment or production SLA
is claimed. Historical model/latency figures remain in the dated v1 reports and
must not be presented as measurements of this refactored interface.

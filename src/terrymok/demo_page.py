"""One local prediction form; no telemetry, browser storage or external assets."""

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TerryMok | Message classification</title>
<style>
:root { color-scheme: light; font-family: system-ui, sans-serif; color: #202923; background: #f5f6f2; }
* { box-sizing: border-box; }
body { max-width: 780px; margin: auto; padding: 32px 20px; line-height: 1.6; }
h1 { margin-bottom: 4px; font-size: 2rem; }
a { color: #7d3321; } .note, #service { color: #556159; }
textarea { display: block; width: 100%; min-height: 160px; padding: 12px; font: inherit; margin: 8px 0; }
button { font: inherit; padding: 8px 16px; cursor: pointer; margin: 6px 6px 6px 0; }
button:disabled { cursor: wait; }
:focus-visible { outline: 2px solid #ad482f; outline-offset: 3px; }
output { display: block; padding: 20px 0; border-top: 1px solid #adb4ab; margin-top: 20px; }
#category { font-weight: 600; font-size: 1.3rem; }
#error { color: #9c261d; } code { overflow-wrap: anywhere; }
footer { border-top: 1px solid #adb4ab; margin-top: 32px; padding-top: 16px; font-size: .9rem; }
</style>
</head>
<body>
<main>
<h1>TerryMok</h1>
<p>Classify an English technical message.</p>
<p class="note">A learning prototype on historical 20 Newsgroups discussions, not a validated support-ticket service.</p>
<p id="service" role="status">Checking the local model…</p>
<form id="form">
<label for="text">Message (up to 10,000 characters)</label>
<textarea id="text" maxlength="10000" required placeholder="Describe a graphics, Windows, PC hardware or Mac hardware question."></textarea>
<button id="submit" type="submit">Classify</button>
<span id="busy" role="status" hidden>Classifying…</span>
</form>
<div aria-label="Synthetic examples">
<span>Try a synthetic example:</span>
<button type="button" data-example="My Windows display driver crashes">Windows</button>
<button type="button" data-example="How do I upgrade memory on a Macintosh?">Mac</button>
<button type="button" data-example="How can I render a three dimensional image?">Graphics</button>
</div>
<p id="error" role="alert" hidden></p>
<output id="result" aria-live="polite" hidden>
<div id="category"></div>
<p id="review"></p>
<p id="gap"></p>
</output>
<p class="note">A score gap is not a calibrated probability. A review flag suggests checking the prediction; it does not save a message or create a review assignment.</p>
<details><summary>Running artifact</summary><p>Model SHA-256: <code id="model">Unavailable</code></p><p>Policy SHA-256: <code id="policy">Unavailable</code></p></details>
</main>
<footer>
<p>Text is sent to the API on this host and is not stored by the application. This page uses no browser storage or external assets. The local demo has no authentication; use material you are permitted to process.</p>
<a href="/docs">API documentation</a> · <a href="https://github.com/wwhista/TerryMok">Source and evaluation limitations</a>
</footer>
<script>
const $ = id => document.getElementById(id);
let revision = 0;
function clearResult() { revision++; $('result').hidden = true; $('error').hidden = true; }
$('text').addEventListener('input', clearResult);
for (const button of document.querySelectorAll('[data-example]')) {
  button.onclick = () => { $('text').value = button.dataset.example; clearResult(); $('text').focus(); };
}
async function request(path, options = {}) {
  const response = await fetch(path, {...options, signal: AbortSignal.timeout(10000)});
  if (!response.ok) throw new Error('HTTP ' + response.status);
  return response.json();
}
function identity(data) { $('model').textContent = data.model_sha256; $('policy').textContent = data.policy_sha256 || 'Disabled'; }
request('/health').then(data => {
  identity(data); $('service').textContent = 'Ready. Categories: ' + data.labels.join(', ');
}).catch(() => { $('service').textContent = 'Service unavailable. Check the local API and try classifying again.'; });
$('form').onsubmit = async event => {
  event.preventDefault();
  const text = $('text').value.trim();
  clearResult();
  if (!text) { $('error').textContent = 'Enter a nonblank message.'; $('error').hidden = false; return; }
  const submitted = revision;
  $('submit').disabled = true; $('busy').hidden = false;
  try {
    const data = await request('/predict', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({texts: [text]})});
    if (submitted !== revision) return;
    identity(data); $('service').textContent = 'Local model responded.';
    const prediction = data.predictions[0];
    $('category').textContent = prediction.label;
    $('review').textContent = prediction.review_required === undefined ? 'Review policy disabled.' : prediction.review_required ? 'Manual review suggested.' : 'Accepted by the configured policy; correctness is not guaranteed.';
    $('gap').textContent = prediction.score_gap === undefined ? '' : 'Decision score gap: ' + prediction.score_gap.toFixed(5);
    $('result').hidden = false;
  } catch (error) {
    if (submitted !== revision) return;
    $('error').textContent = 'Request failed. Your message is retained; check the local service and click Classify to retry.';
    $('error').hidden = false;
  } finally { $('submit').disabled = false; $('busy').hidden = true; }
};
</script>
</body>
</html>"""

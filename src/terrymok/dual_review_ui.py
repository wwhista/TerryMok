"""Self-contained UI: blind reviewer votes and a separate adjudication view."""

HTML = r'''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TerryMok · Independent review</title>
<style>
* { box-sizing: border-box; }
body { margin: 0; background: #f1f5f3; color: #19352b; font: 16px system-ui, sans-serif; }
main { max-width: 900px; margin: 36px auto; padding: 24px; }
header { border-bottom: 1px solid #bbcfc3; padding-bottom: 18px; }
h1 { font-size: clamp(30px, 5vw, 44px); margin-bottom: 12px; }
p { line-height: 1.6; }
.muted { color: #52675d; }
.toolbar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin: 24px 0 12px; }
button, select, textarea { font: inherit; border: 1px solid #91ad9e; border-radius: 8px; padding: 12px; }
button { cursor: pointer; background: white; color: #19352b; }
button.primary { background: #145c47; color: white; }
button:disabled { opacity: .55; cursor: default; }
button:focus-visible, select:focus-visible, textarea:focus-visible { outline: 3px solid #c68b24; }
article { background: white; border: 1px solid #cbd9d0; border-radius: 14px; padding: 24px; margin: 20px 0; }
pre { font: inherit; line-height: 1.65; white-space: pre-wrap; overflow-wrap: anywhere; }
label { display: block; margin: 18px 0 8px; font-weight: 600; }
select, textarea { display: block; width: 100%; background: white; color: #19352b; }
textarea { min-height: 110px; resize: vertical; }
article button { margin-top: 20px; }
.votes { border-left: 3px solid #bca266; padding-left: 16px; }
#status { min-height: 26px; }
footer { margin-top: 32px; font-size: 13px; }
@media (max-width: 600px) { main { margin-top: 8px; padding: 16px; } article { padding: 18px; } }
</style>
<main>
  <header><strong>TerryMok / Dataset review</strong><h1>Independent review</h1>
  <p id="description" class="muted">Loading your assigned review session…</p></header>
  <div class="toolbar"><button id="refresh">Refresh from start</button><span id="role" class="muted"></span></div>
  <p id="status" role="status" aria-live="polite"></p>
  <section id="items" aria-label="Assigned messages"></section>
  <button id="next" disabled>Next page</button>
  <footer class="muted">Decisions are final for this annotation round. Import and export use the local CLI.
    Reviewer identity is configured when this local server starts; it is not an authenticated account.
    Independent annotations do not by themselves establish dataset quality.</footer>
</main>
<script>
const $ = id => document.getElementById(id);
let cursor = 0;
let busy = false;

function setBusy(value) {
  busy = value;
  $('refresh').disabled = value;
  document.querySelectorAll('article button, article select, article textarea').forEach(el => { el.disabled = value; });
}

async function request(path, options = {}) {
  const response = await fetch(path, { ...options, signal: AbortSignal.timeout(15000) });
  if (!response.ok) {
    if (response.status === 409) throw Error('This decision cannot be saved. Refresh your assignments and check the category and reason.');
    throw Error('Request failed (' + response.status + '). Refresh before retrying.');
  }
  return response.json();
}

function renderItem(item, labels, role) {
  const card = document.createElement('article');
  const heading = document.createElement('h2');
  heading.textContent = 'Message ' + item.id;
  const text = document.createElement('pre');
  text.textContent = item.text;
  card.append(heading, text);

  if (role === 'adjudicator') {
    const votes = document.createElement('div');
    votes.className = 'votes';
    const title = document.createElement('strong');
    title.textContent = 'Independent reviewers disagreed';
    votes.append(title);
    for (const vote of item.votes) {
      const row = document.createElement('p');
      row.textContent = vote.reviewer + ': ' + vote.label;
      votes.append(row);
    }
    card.append(votes);
  }

  const categoryLabel = document.createElement('label');
  categoryLabel.htmlFor = 'category-' + item.id;
  categoryLabel.textContent = role === 'adjudicator' ? 'Final category' : 'Your category';
  const select = document.createElement('select');
  select.id = categoryLabel.htmlFor;
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = 'Choose a category';
  select.append(placeholder);
  for (const label of labels) {
    const option = document.createElement('option');
    option.value = label;
    option.textContent = label;
    select.append(option);
  }
  card.append(categoryLabel, select);

  let reason;
  if (role === 'adjudicator') {
    const reasonLabel = document.createElement('label');
    reasonLabel.htmlFor = 'reason-' + item.id;
    reasonLabel.textContent = 'Reason for this decision';
    reason = document.createElement('textarea');
    reason.id = reasonLabel.htmlFor;
    reason.maxLength = 2000;
    reason.placeholder = 'Explain which evidence resolves the disagreement.';
    card.append(reasonLabel, reason);
  }

  const save = document.createElement('button');
  save.className = 'primary';
  save.textContent = role === 'adjudicator' ? 'Finalize resolution' : 'Submit independent vote';
  save.onclick = async () => {
    if (busy) return;
    if (!select.value || (reason && !reason.value.trim())) {
      $('status').textContent = reason ? 'Choose a category and provide a resolution reason.' : 'Choose a category first.';
      return;
    }
    setBusy(true);
    const payload = { label: select.value };
    if (reason) payload.reason = reason.value.trim();
    try {
      await request('/items/' + item.id, {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Review-Client': 'local-ui' },
        body: JSON.stringify(payload)
      });
      card.remove();
      $('status').textContent = role === 'adjudicator' ? 'Resolution saved.' : 'Your vote is saved. The other reviewer’s answer remains hidden.';
      if (!$('items').children.length) $('status').textContent += ' Refresh to check for more assignments.';
    } catch (error) {
      $('status').textContent = error.message;
    } finally {
      setBusy(false);
    }
  };
  card.append(save);
  return card;
}

async function load(reset = false) {
  if (busy) return;
  setBusy(true);
  $('next').disabled = true;
  $('status').textContent = 'Loading assignments…';
  const after = reset ? 0 : cursor;
  try {
    const data = await request('/items?after=' + after);
    const cards = data.items.map(item => renderItem(item, data.labels, data.role));
    $('items').replaceChildren(...cards);
    $('role').textContent = data.role === 'adjudicator' ? 'Disagreement resolution' : 'Blind annotation';
    $('description').textContent = data.role === 'adjudicator'
      ? 'Resolve disagreements after both reviewers have independently voted. Record a reason for every final decision.'
      : 'Read each message and assign a category. No model predictions or other reviewer answers are shown.';
    cursor = data.items.length ? data.items[data.items.length - 1].id : after;
    $('next').disabled = data.items.length < 20;
    $('status').textContent = data.items.length ? 'Ready. Submitted decisions cannot be edited.' : 'No assignments in this view. Refresh later to check again.';
  } catch (error) {
    $('status').textContent = error.message;
  } finally {
    setBusy(false);
  }
}

$('refresh').onclick = () => load(true);
$('next').onclick = () => load();
load(true);
</script>
</html>'''

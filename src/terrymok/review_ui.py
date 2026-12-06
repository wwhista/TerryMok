"""Local annotation desk with persistent decisions and revision history."""

from terrymok.web_style import BASE_CSS, FOOTER

HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>TerryMok / Human review</title><style>''' + BASE_CSS + r'''
.review-shell{max-width:1120px;margin:0 auto;padding:32px 28px 72px}
.review-shell button{padding:11px 18px;border:1px solid #58635a;background:#e3e5df;color:#202923;border-radius:0}
.review-shell button:disabled{opacity:.5}
.review-shell button:hover:not(:disabled){text-decoration:underline;text-underline-offset:.2em}
.review-masthead{display:flex;justify-content:space-between;gap:20px;align-items:center;padding-bottom:24px;border-bottom:1px solid #879287}
.review-wordmark{font-family:Georgia,serif;font-size:28px;letter-spacing:-.7px}
.review-meta{font-family:Consolas,monospace;font-size:14px;color:#58635a}
.review-intro{display:grid;grid-template-columns:1.6fr 1fr;gap:64px;align-items:end;padding:42px 0 36px}
.review-intro h1{font-family:Georgia,serif;font-size:clamp(38px,5vw,62px);font-weight:400;line-height:1.05;margin:10px 0 0}
.review-intro p{font-size:17px;line-height:1.7;margin:0;color:#58635a}
.review-kicker{font-size:14px;text-transform:uppercase;letter-spacing:1.4px;color:#ad482f}
.review-controls{display:flex;align-items:end;gap:20px;flex-wrap:wrap;background:#202923;color:#e3e5df;padding:24px}
.review-field{display:flex;flex-direction:column;gap:8px;min-width:190px;flex:1}
.review-controls label{font-size:14px;font-weight:600}
.review-controls input,.review-controls select{width:100%;font-size:16px;background:#e3e5df;color:#202923;border:1px solid #aeb8ac;padding:12px;border-radius:0}
.review-controls button{min-height:47px;background:#ad482f;color:#f1eee8;border:1px solid #ad482f;white-space:nowrap}
.review-queue-head{display:flex;align-items:baseline;justify-content:space-between;gap:20px;margin-top:40px;padding-bottom:14px;border-bottom:2px solid #202923}
.review-queue-head h2{font-family:Georgia,serif;font-weight:400;font-size:29px;margin:0}
.review-status{display:flex;gap:16px;align-items:center;min-height:58px;font-size:15px;color:#58635a}
.review-status p{margin:0;line-height:1.6}.review-status button{font-size:14px}
.review-message{padding:30px 0;border-bottom:1px solid #879287;background:transparent}
.review-message-heading{display:flex;align-items:baseline;justify-content:space-between;gap:16px;margin-bottom:20px}
.review-message h3{font-family:Georgia,serif;font-weight:400;font-size:26px;margin:0}
.review-message-text{font-family:Georgia,serif;font-size:21px;line-height:1.65;white-space:pre-wrap;overflow-wrap:anywhere;max-width:850px;margin:0 0 28px}
.review-decision{display:flex;gap:16px;align-items:end;flex-wrap:wrap}
.review-decision label{display:block;font-size:14px;font-weight:600;margin-bottom:8px}
.review-decision select{min-width:260px;max-width:100%;padding:12px;background:#e3e5df;border:1px solid #58635a;border-radius:0;font-size:16px}
.review-decision button{min-height:47px}.review-save{background:#202923!important;color:#e3e5df!important;border-color:#202923!important}
.review-history{margin-top:24px}.review-history-entry{padding:14px 0;border-top:1px solid #b5bdb1;display:grid;grid-template-columns:140px 1fr;gap:16px;font-size:15px}.review-history-entry p{margin:0;overflow-wrap:anywhere}
.review-empty{padding:42px 0 50px;border-bottom:1px solid #879287}.review-empty h3{font:400 30px Georgia,serif;margin:0 0 12px}.review-empty p{max-width:600px;color:#58635a;line-height:1.7}
.review-pagination{display:flex;justify-content:space-between;gap:20px;align-items:center;padding:24px 0}
.review-note{font-size:14px;line-height:1.7;color:#58635a;max-width:740px;margin-top:28px}
.review-skeleton{padding:26px 0;border-bottom:1px solid #879287}.review-skeleton span{display:block;height:18px;background:#bbc4b7;margin:14px 0;animation:review-pulse 1.4s ease-in-out infinite}.review-skeleton .short{width:26%}.review-skeleton .long{width:88%}.review-skeleton .medium{width:62%}.review-skeleton .control{height:44px;width:40%;margin-top:26px}
@keyframes review-pulse{50%{opacity:.42}}
@media(prefers-reduced-motion:reduce){.review-skeleton span{animation:none}}
@media(max-width:700px){.review-shell{padding:22px 18px 48px}.review-intro{grid-template-columns:1fr;gap:22px;padding:32px 0}.review-controls{padding:20px;gap:18px}.review-field{min-width:100%}.review-controls button{width:100%}.review-queue-head{align-items:start;flex-direction:column;gap:8px}.review-decision{align-items:stretch}.review-decision>div{width:100%}.review-decision select{width:100%;min-width:0}.review-history-entry{grid-template-columns:1fr;gap:6px}.review-masthead{align-items:start}.review-message-text{font-size:19px}}
.review-shell select{padding-right:40px}
[hidden]{display:none!important}
</style></head><body>
<main class="review-shell">
  <header class="review-masthead"><span class="review-wordmark">TerryMok</span><span class="review-meta">LOCAL ANNOTATION DESK</span></header>
  <section class="review-intro"><div><span class="review-kicker">Dataset preparation</span><h1>Human review</h1></div><p>Read the message. Assign its category. Every saved decision stays in the local queue with a revision history.</p></section>
  <section class="review-controls" aria-label="Review session">
    <div class="review-field"><label for="reviewer">Reviewer ID</label><input id="reviewer" maxlength="100" placeholder="annotator-a" autocomplete="off"></div>
    <div class="review-field"><label for="mode">Queue</label><select id="mode"><option value="false">Pending</option><option value="true">Completed / corrections</option></select></div>
    <button id="refresh">Refresh from start</button>
  </section>
  <div class="review-queue-head"><h2 id="queue-title">Messages awaiting a decision</h2><span id="counts" class="review-meta">Reading queue</span></div>
  <div class="review-status"><p id="status" role="status" aria-live="polite">Loading messages…</p><button id="retry" hidden>Try again</button></div>
  <div id="loading" aria-hidden="true"><div class="review-skeleton"><span class="short"></span><span class="long"></span><span class="medium"></span><span class="control"></span></div></div>
  <section id="items" aria-label="Review messages" aria-busy="true"></section>
  <div class="review-pagination"><span class="review-meta">20 messages per page</span><button id="next" disabled>Next page</button></div>
  <p class="review-note">Import and export use the local CLI. Reviewer IDs identify decisions in this queue. They are entered locally and do not authenticate an account. Follow the collection protocol before using these labels in an evaluation.</p>
''' + FOOTER + r'''
</main>
<script>
const $ = id => document.getElementById(id);
let cursor = 0, busy = false, hasNext = false;
function status(message, error=false){$('status').textContent=message;$('retry').hidden=!error;}
function setBusy(value){busy=value;$('refresh').disabled=value;$('mode').disabled=value;$('next').disabled=value||!hasNext;document.querySelectorAll('.review-message button,.review-message select').forEach(el=>el.disabled=value);}
async function request(path,options={}){const response=await fetch(path,{...options,signal:AbortSignal.timeout(15000)});if(!response.ok)throw Error(response.status===409?'Conflict: refresh and inspect the latest revision.':'Request failed ('+response.status+'). Refresh before retrying.');return response.json();}
function emptyView(){const box=document.createElement('div');box.className='review-empty';const title=document.createElement('h3');title.textContent='This view is clear.';const copy=document.createElement('p');copy.textContent=$('mode').value==='true'?'Completed decisions will appear here after a message is labelled.':'There are no pending messages on this page. Refresh from the start to check for new imports.';box.append(title,copy);$('items').append(box);}
function renderItem(item,labels){
  const row=document.createElement('article');row.className='review-message';
  const top=document.createElement('div');top.className='review-message-heading';
  const heading=document.createElement('h3');heading.textContent='Message '+item.id;
  const revision=document.createElement('span');revision.className='review-meta';revision.textContent='Revision '+item.revision;top.append(heading,revision);
  const text=document.createElement('p');text.className='review-message-text';text.textContent=item.text;
  const controls=document.createElement('div');controls.className='review-decision';
  const field=document.createElement('div');const label=document.createElement('label');label.htmlFor='category-'+item.id;label.textContent='Category';
  const select=document.createElement('select');select.id=label.htmlFor;select.setAttribute('aria-label','Category for message '+item.id);
  const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Choose category';select.append(placeholder);
  for(const name of labels){const option=document.createElement('option');option.value=name;option.textContent=name;select.append(option);}select.value=item.label||'';field.append(label,select);
  const save=document.createElement('button');save.className='review-save';save.textContent='Save label';
  const history=document.createElement('button');history.textContent='Show history';
  const log=document.createElement('div');log.className='review-history';log.hidden=true;
  save.onclick=async()=>{if(busy)return;const reviewer=$('reviewer').value.trim();if(!reviewer||!select.value){status('Enter reviewer ID and select a category.');return;}setBusy(true);status('Saving decision…');try{const result=await request('/items/'+item.id,{method:'POST',headers:{'Content-Type':'application/json','X-Review-Client':'local-ui'},body:JSON.stringify({revision:item.revision,label:select.value,reviewer})});item.revision=result.revision;revision.textContent='Revision '+item.revision;log.hidden=true;history.textContent='Show history';status('Decision saved. Refresh to update queue counts.');}catch(error){status(error.message,true);}finally{setBusy(false);}};
  history.onclick=async()=>{if(busy)return;if(!log.hidden){log.hidden=true;history.textContent='Show history';return;}setBusy(true);status('Loading decision history…');try{const entries=await request('/items/'+item.id+'/history');log.replaceChildren();if(!entries.length){const p=document.createElement('p');p.textContent='No decisions recorded for this message.';log.append(p);}for(const entry of entries){const line=document.createElement('div');line.className='review-history-entry';const meta=document.createElement('p');meta.className='review-meta';meta.textContent='Revision '+entry.revision;const detail=document.createElement('p');detail.textContent=entry.label+' · '+entry.reviewer+' · '+entry.time;line.append(meta,detail);log.append(line);}log.hidden=false;history.textContent='Hide history';status('Decision history loaded.');}catch(error){status(error.message,true);}finally{setBusy(false);}};
  controls.append(field,save,history);row.append(top,text,controls,log);return row;
}
async function load(reset=false){if(busy)return;setBusy(true);$('loading').hidden=false;$('items').hidden=true;$('items').setAttribute('aria-busy','true');status('Loading messages…');const after=reset?0:cursor;try{const data=await request('/items?completed='+$('mode').value+'&after='+after);$('items').replaceChildren(...data.items.map(item=>renderItem(item,data.labels)));$('counts').textContent=(data.counts.pending||0)+' pending · '+(data.counts.completed||0)+' completed';$('queue-title').textContent=$('mode').value==='true'?'Completed decisions':'Messages awaiting a decision';cursor=data.items.length?data.items.at(-1).id:after;hasNext=data.items.length===20;if(!data.items.length)emptyView();status(data.items.length?'Queue ready.':'No messages in this view.');}catch(error){hasNext=false;$('items').replaceChildren();status(error.message,true);}finally{$('loading').hidden=true;$('items').hidden=false;$('items').setAttribute('aria-busy','false');setBusy(false);}}
$('refresh').onclick=()=>load(true);$('retry').onclick=()=>load(true);$('mode').onchange=()=>load(true);$('next').onclick=()=>load();load(true);
</script></body></html>'''

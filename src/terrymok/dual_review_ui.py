"""Independent annotation desk with separate blind and adjudication views."""

from terrymok.web_style import BASE_CSS, FOOTER

HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>TerryMok / Independent review</title><style>''' + BASE_CSS + r'''
.review-shell{max-width:1120px;margin:0 auto;padding:32px 28px 72px}
.review-shell button{padding:11px 18px;border:1px solid #58635a;background:#e3e5df;color:#202923;border-radius:0}
.review-shell button:disabled{opacity:.5}
.review-shell button:hover:not(:disabled){text-decoration:underline;text-underline-offset:.2em}
.review-masthead{display:flex;justify-content:space-between;align-items:center;gap:20px;padding-bottom:24px;border-bottom:1px solid #879287}
.review-wordmark{font-family:Georgia,serif;font-size:28px;letter-spacing:-.7px}
.review-meta{font-family:Consolas,monospace;font-size:14px;color:#58635a}
.review-intro{display:grid;grid-template-columns:1.55fr 1fr;gap:64px;align-items:end;padding:42px 0 36px}
.review-intro h1{font-family:Georgia,serif;font-size:clamp(38px,5vw,62px);font-weight:400;line-height:1.05;margin:10px 0 0}
.review-intro p{font-size:17px;line-height:1.7;margin:0;color:#58635a}
.review-kicker{font-size:14px;text-transform:uppercase;letter-spacing:1.4px;color:#ad482f}
.review-session{background:#202923;color:#e3e5df;display:flex;justify-content:space-between;gap:24px;align-items:center;padding:24px}
.review-session strong{display:block;font:400 27px Georgia,serif;margin:4px 0 8px}
.review-session p{font-size:15px;line-height:1.6;margin:0;color:#bdc7ba;max-width:630px}
.review-session .review-meta{color:#bdc7ba}.review-session button{background:#ad482f;color:#f1eee8;border:1px solid #ad482f;white-space:nowrap;min-height:47px}
.review-queue-head{display:flex;justify-content:space-between;align-items:baseline;gap:20px;margin-top:40px;padding-bottom:14px;border-bottom:2px solid #202923}
.review-queue-head h2{font-family:Georgia,serif;font-size:29px;font-weight:400;margin:0}
.review-status{display:flex;align-items:center;gap:16px;min-height:58px;font-size:15px;color:#58635a}.review-status p{margin:0;line-height:1.6}.review-status button{font-size:14px}
.review-message{padding:30px 0;border-bottom:1px solid #879287;background:transparent}
.review-message h3{font-family:Georgia,serif;font-size:26px;font-weight:400;margin:0 0 20px}
.review-message-text{font-family:Georgia,serif;font-size:21px;line-height:1.65;white-space:pre-wrap;overflow-wrap:anywhere;max-width:850px;margin:0 0 28px}
.review-message label{font-size:14px;font-weight:600;display:block;margin:20px 0 8px}
.review-message select,.review-message textarea{display:block;width:100%;max-width:680px;background:#e3e5df;color:#202923;border:1px solid #58635a;border-radius:0;padding:12px;font-size:16px}
.review-message textarea{min-height:120px;resize:vertical}
.review-message button{margin-top:20px;min-height:47px;background:#202923;color:#e3e5df;border:1px solid #202923}
.review-votes{padding:18px 22px;background:#d4d9cf;border-top:1px solid #879287;border-bottom:1px solid #879287;max-width:680px;margin:26px 0}
.review-votes strong{font:400 23px Georgia,serif}.review-votes p{font-size:16px;margin:10px 0;overflow-wrap:anywhere}
.review-empty{padding:42px 0 50px;border-bottom:1px solid #879287}.review-empty h3{font:400 30px Georgia,serif;margin:0 0 12px}.review-empty p{max-width:600px;color:#58635a;line-height:1.7}
.review-pagination{display:flex;justify-content:space-between;gap:20px;align-items:center;padding:24px 0}
.review-note{font-size:14px;line-height:1.7;color:#58635a;max-width:770px;margin-top:28px}
.review-skeleton{padding:26px 0;border-bottom:1px solid #879287}.review-skeleton span{display:block;height:18px;background:#bbc4b7;margin:14px 0;animation:review-pulse 1.4s ease-in-out infinite}.review-skeleton .short{width:26%}.review-skeleton .long{width:88%}.review-skeleton .medium{width:62%}.review-skeleton .control{height:44px;width:40%;margin-top:26px}
@keyframes review-pulse{50%{opacity:.42}}
@media(prefers-reduced-motion:reduce){.review-skeleton span{animation:none}}
@media(max-width:700px){.review-shell{padding:22px 18px 48px}.review-intro{grid-template-columns:1fr;gap:22px;padding:32px 0}.review-session{flex-direction:column;align-items:stretch;padding:20px}.review-queue-head{align-items:start;flex-direction:column;gap:8px}.review-message-text{font-size:19px}.review-masthead{align-items:start}}
.review-shell select{padding-right:40px}
[hidden]{display:none!important}
</style></head><body>
<main class="review-shell">
  <header class="review-masthead"><span class="review-wordmark">TerryMok</span><span class="review-meta">LOCAL ANNOTATION DESK</span></header>
  <section class="review-intro"><div><span class="review-kicker">Dataset preparation</span><h1>Independent review</h1></div><p id="description">Each message receives two independent votes. A third reviewer resolves disagreements with a recorded reason.</p></section>
  <section class="review-session" aria-label="Assigned session"><div><span class="review-meta">CURRENT SESSION</span><strong id="role">Loading your role</strong><p id="session-note">The server assigns this session to a configured reviewer.</p></div><button id="refresh">Refresh from start</button></section>
  <div class="review-queue-head"><h2 id="queue-title">Your assigned messages</h2><span class="review-meta">20 messages per page</span></div>
  <div class="review-status"><p id="status" role="status" aria-live="polite">Loading assignments…</p><button id="retry" hidden>Try again</button></div>
  <div id="loading" aria-hidden="true"><div class="review-skeleton"><span class="short"></span><span class="long"></span><span class="medium"></span><span class="control"></span></div></div>
  <section id="items" aria-label="Assigned messages" aria-busy="true"></section>
  <div class="review-pagination"><span class="review-meta">Decisions stay in this annotation round</span><button id="next" disabled>Next page</button></div>
  <p class="review-note">Reviewer identity is configured when this local server starts. Accounts are unauthenticated, so independent sessions require the operator's supervision. Import and export use the local CLI. Follow the collection protocol before using these labels in an evaluation.</p>
''' + FOOTER + r'''
</main>
<script>
const $=id=>document.getElementById(id);
let cursor=0,busy=false,hasNext=false,currentRole='reviewer';
function status(message,error=false){$('status').textContent=message;$('retry').hidden=!error;}
function setBusy(value){busy=value;$('refresh').disabled=value;$('next').disabled=value||!hasNext;document.querySelectorAll('.review-message button,.review-message select,.review-message textarea').forEach(el=>el.disabled=value);}
async function request(path,options={}){const response=await fetch(path,{...options,signal:AbortSignal.timeout(15000)});if(!response.ok){if(response.status===409)throw Error('This decision cannot be saved. Refresh your assignments and check the category and reason.');throw Error('Request failed ('+response.status+'). Refresh before retrying.');}return response.json();}
function emptyView(){const box=document.createElement('div');box.className='review-empty';const title=document.createElement('h3');title.textContent='Your assignment list is clear.';const copy=document.createElement('p');copy.textContent=currentRole==='adjudicator'?'Unresolved disagreements will appear here after both reviewers have voted. Refresh to check for new work.':'There are no messages awaiting your vote on this page. Refresh from the start to check for new imports.';box.append(title,copy);$('items').append(box);}
function renderItem(item,labels,role){
  const row=document.createElement('article');row.className='review-message';
  const heading=document.createElement('h3');heading.textContent='Message '+item.id;
  const text=document.createElement('p');text.className='review-message-text';text.textContent=item.text;row.append(heading,text);
  if(role==='adjudicator'){const votes=document.createElement('div');votes.className='review-votes';const title=document.createElement('strong');title.textContent='Independent reviewers disagreed';votes.append(title);for(const vote of item.votes){const line=document.createElement('p');line.textContent=vote.reviewer+': '+vote.label;votes.append(line);}row.append(votes);}
  const label=document.createElement('label');label.htmlFor='category-'+item.id;label.textContent=role==='adjudicator'?'Final category':'Your category';
  const select=document.createElement('select');select.id=label.htmlFor;const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Choose a category';select.append(placeholder);for(const name of labels){const option=document.createElement('option');option.value=name;option.textContent=name;select.append(option);}row.append(label,select);
  let reason;
  if(role==='adjudicator'){const reasonLabel=document.createElement('label');reasonLabel.htmlFor='reason-'+item.id;reasonLabel.textContent='Reason for this decision';reason=document.createElement('textarea');reason.id=reasonLabel.htmlFor;reason.maxLength=2000;reason.placeholder='Explain which evidence resolves the disagreement.';row.append(reasonLabel,reason);}
  const save=document.createElement('button');save.textContent=role==='adjudicator'?'Finalize resolution':'Submit independent vote';
  save.onclick=async()=>{if(busy)return;if(!select.value||(reason&&!reason.value.trim())){status(reason?'Choose a category and provide a resolution reason.':'Choose a category first.');return;}setBusy(true);status('Saving your decision…');const payload={label:select.value};if(reason)payload.reason=reason.value.trim();try{await request('/items/'+item.id,{method:'POST',headers:{'Content-Type':'application/json','X-Review-Client':'local-ui'},body:JSON.stringify(payload)});row.remove();status(role==='adjudicator'?'Resolution saved.':'Your vote is saved. The other reviewer’s answer remains hidden.');if(!$('items').children.length)emptyView();}catch(error){status(error.message,true);}finally{setBusy(false);}};
  row.append(save);return row;
}
async function load(reset=false){if(busy)return;setBusy(true);$('loading').hidden=false;$('items').hidden=true;$('items').setAttribute('aria-busy','true');status('Loading assignments…');const after=reset?0:cursor;try{const data=await request('/items?after='+after);currentRole=data.role;$('items').replaceChildren(...data.items.map(item=>renderItem(item,data.labels,data.role)));$('role').textContent=data.role==='adjudicator'?'Disagreement resolution':'Blind annotation';$('session-note').textContent=data.role==='adjudicator'?'Read both original votes and record a reason for the final category.':'Read each message and submit your own category. Other votes stay hidden.';$('queue-title').textContent=data.role==='adjudicator'?'Disagreements awaiting a decision':'Your assigned messages';cursor=data.items.length?data.items.at(-1).id:after;hasNext=data.items.length===20;if(!data.items.length)emptyView();status(data.items.length?'Ready. Submitted decisions are final for this round.':'No assignments in this view.');}catch(error){hasNext=false;$('items').replaceChildren();status(error.message,true);}finally{$('loading').hidden=true;$('items').hidden=false;$('items').setAttribute('aria-busy','false');setBusy(false);}}
$('refresh').onclick=()=>load(true);$('retry').onclick=()=>load(true);$('next').onclick=()=>load();load(true);
</script></body></html>'''

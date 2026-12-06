"""Live model workbench with local assets and no browser persistence."""

from terrymok.web_style import BASE_CSS, FOOTER

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Explore technical message classification with a live model, transparent evaluation and human review signals.">
<title>TerryMok | Technical text, classified.</title>
<style>''' + BASE_CSS + r'''
.page{max-width:1440px;margin:0 auto;padding:0 56px 28px}
.masthead{min-height:100px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--ink);gap:24px}
.brand{font-family:Georgia,"Times New Roman",serif;font-size:33px;letter-spacing:-1.6px;text-decoration:none}
.brand span{color:var(--accent)}
.masthead nav{display:flex;gap:34px;font-size:14px}
.masthead nav a{text-decoration:none}.masthead nav a:hover{color:var(--accent)}
.masthead .edition{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.1em}
.intro{display:grid;grid-template-columns:1.45fr 1fr;align-items:end;gap:64px;padding:66px 0 58px}
.eyebrow{font-size:12px;letter-spacing:.14em;text-transform:uppercase;margin:0 0 20px;font-weight:600}
.intro .eyebrow{color:var(--accent)}
h1{font-family:Georgia,"Times New Roman",serif;font-size:clamp(54px,5.5vw,82px);font-weight:400;line-height:1.05;letter-spacing:-3.2px;margin:0;max-width:770px}
h1 em{font-weight:400;color:var(--accent)}
.intro-copy{max-width:390px;padding-bottom:5px}.intro-copy p{font-size:18px;line-height:1.65;margin:0 0 22px}
.intro-copy .scope{color:var(--muted);font-size:13px;margin:0;max-width:350px}
.workspace-heading{display:flex;justify-content:space-between;align-items:center;gap:20px;padding:0 0 15px}
.workspace-heading h2{margin:0;font-size:14px;font-weight:600}
.service-status{font-size:12px;color:var(--muted);display:flex;align-items:center;gap:10px}
.service-mark{width:7px;height:7px;background:var(--muted);flex-shrink:0}.service-mark.ready{background:var(--ink)}.service-mark.error{background:var(--accent)}
.workspace{display:grid;grid-template-columns:1.12fr 1fr;border:1px solid var(--ink)}
.composer{padding:30px 32px 26px;background:var(--surface)}
.input-heading{display:flex;justify-content:space-between;align-items:baseline;gap:15px;margin-bottom:16px}
.input-heading label{font-size:15px;font-weight:600}.counter{font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap}
textarea{display:block;width:100%;height:166px;min-height:120px;max-height:600px;background:transparent;border:0;border-bottom:1px solid var(--line);padding:3px 0 20px;color:var(--ink);font-size:20px;line-height:1.6}
textarea::placeholder{color:var(--muted);opacity:.85}textarea:focus{outline-offset:6px}
.sample-row{margin:17px 0 25px;display:flex;align-items:center;gap:10px 17px;flex-wrap:wrap}
.sample-row span{font-size:12px;color:var(--muted)}
.sample-row button{border:0;border-bottom:1px solid var(--line);padding:2px 0;background:transparent;font-size:14px;color:var(--ink)}
.sample-row button:hover:not(:disabled){border-color:var(--accent);color:var(--accent)}
.submit-row{display:flex;align-items:center;gap:20px}
.submit-button{border:1px solid var(--accent);background:var(--accent);color:var(--light);padding:13px 22px;min-width:178px;font-size:14px;font-weight:600}
.submit-button:hover:not(:disabled){background:#913b27;border-color:#913b27}
.submit-note{font-size:12px;line-height:1.55;max-width:190px;color:var(--muted);margin:0}
.input-error{color:#8f341f;font-size:14px;margin:10px 0 0}
.output{background:var(--ink);color:var(--light);padding:30px 32px 26px;min-width:0;display:flex;flex-direction:column}
.output .eyebrow{color:#b4beb2;margin:0 0 20px;font-size:12px}
.output-body{min-height:148px}
.result-heading{font-family:Georgia,"Times New Roman",serif;font-size:38px;line-height:1.1;letter-spacing:-1px;font-weight:400;margin:0 0 14px;max-width:350px}
.result-note{font-size:14px;line-height:1.65;color:#c0c8bd;max-width:370px;margin:0 0 12px}
.result-label{color:#b4beb2;font-size:12px;display:block;margin-bottom:14px}
.route-list{margin:24px 0 0;padding:0;list-style:none;border-top:1px solid #49554b}
.route-list li{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:14px;color:#aab5a8;padding:7px 0;border-bottom:1px solid #49554b;min-height:34px}
.route-list li.active{color:var(--light)}.route-list .route-indicator{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#e3bc9c}
.score-row{display:flex;justify-content:space-between;gap:16px;font-size:12px;color:#b4beb2;margin-top:auto;padding-top:20px}
.score-row strong{font-weight:400;color:var(--light);font-variant-numeric:tabular-nums}
.output-skeleton .skeleton{height:15px;width:78%;margin:16px 0}.output-skeleton .skeleton.title{height:40px;width:65%;margin-top:0}.output-skeleton .skeleton.short{width:45%}
.result-retry{background:transparent;color:var(--light);border:1px solid #788675;padding:8px 16px;font-size:14px}.result-retry:hover{background:#374339}
.workbench-note{display:flex;justify-content:space-between;gap:24px;font-size:12px;color:var(--muted);margin:15px 0 0}.workbench-note p{margin:0;max-width:620px}
.telemetry{display:flex;justify-content:space-between;gap:24px;align-items:center;border-bottom:1px solid var(--line);padding:25px 0}
.telemetry-values{display:flex;flex-wrap:wrap;gap:16px 38px;align-items:baseline}
.metric{font-size:12px;color:var(--muted);display:flex;align-items:baseline;gap:10px}
.metric strong{font-size:19px;color:var(--ink);font-weight:500;font-variant-numeric:tabular-nums}
.metric .skeleton{height:20px;width:36px;align-self:center}
.telemetry-action{background:none;border:0;border-bottom:1px solid var(--line);color:var(--ink);padding:3px 0;font-size:14px;white-space:nowrap}
.telemetry-action:hover:not(:disabled){color:var(--accent);border-color:var(--accent)}
.metrics-context{margin:12px 0 0;font-size:12px;color:var(--muted)}
.method{display:grid;grid-template-columns:1fr 1.12fr;gap:85px;margin-top:84px}
.method h2{font-family:Georgia,"Times New Roman",serif;font-size:44px;line-height:1.15;letter-spacing:-1.3px;font-weight:400;margin:0 0 24px}
.method-copy p{font-size:16px;line-height:1.75;color:var(--muted);max-width:460px;margin:0 0 20px}.method-copy a{font-size:14px}
.benchmark{border-collapse:collapse;width:100%;font-size:14px}
.benchmark caption{text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:.1em;padding:0 0 17px}
.benchmark th{text-align:left;font-size:12px;color:var(--muted);font-weight:400;padding:13px 0;border-top:1px solid var(--ink);border-bottom:1px solid var(--line)}
.benchmark th:last-child,.benchmark td:last-child{text-align:right;font-variant-numeric:tabular-nums}
.benchmark td{padding:19px 0;border-bottom:1px solid var(--line)}.benchmark .selected td{font-weight:600}.benchmark .selected td:last-child{color:var(--accent);font-size:23px}
.benchmark-note{font-size:12px;line-height:1.65;color:var(--muted);margin:17px 0}
.identity{border-top:1px solid var(--line);padding-top:16px;margin-top:20px;font-size:12px}.identity summary{color:var(--muted);padding:3px 0;font-size:14px}
.identity code{display:block;margin-top:12px;max-width:450px;color:var(--muted)}.identity p{font-size:12px;color:var(--muted)}
@media(min-width:1500px){.intro{padding-top:82px;padding-bottom:66px}}
@media(max-width:1000px){.page{padding:0 32px 24px}.intro{gap:32px;grid-template-columns:1.35fr 1fr}h1{font-size:62px}.intro-copy p{font-size:16px}.masthead .edition{display:none}.method{gap:45px}.composer,.output{padding:26px}.submit-row{flex-wrap:wrap;gap:12px}.submit-note{max-width:none}}
@media(max-width:730px){.page{padding:0 20px 20px}.masthead{min-height:80px}.brand{font-size:29px}.masthead nav{gap:20px;font-size:14px}.masthead nav .api-link{display:none}.intro{grid-template-columns:1fr;gap:26px;padding:40px 0 38px}h1{font-size:clamp(48px,10vw,66px);letter-spacing:-2px}.intro-copy{max-width:500px}.intro-copy p{margin-bottom:14px}.intro-copy .scope{max-width:none}.workspace{grid-template-columns:1fr}.workspace-heading{align-items:flex-start}.workspace-heading h2{font-size:14px}.service-status{font-size:12px;text-align:right;max-width:180px}.composer,.output{padding:25px 22px}textarea{height:160px;font-size:18px}.output-body{min-height:110px}.result-heading{font-size:36px;max-width:none}.route-list{margin-top:20px}.submit-row{flex-wrap:nowrap;gap:14px}.submit-button{min-width:165px;padding:13px 15px}.submit-note{font-size:12px}.workbench-note{flex-direction:column;gap:8px}.telemetry{align-items:flex-start}.telemetry-values{gap:8px 22px}.metric{gap:7px}.metric strong{font-size:17px}.method{grid-template-columns:1fr;gap:36px;margin-top:56px}.method h2{font-size:38px}.method-copy p{max-width:none}.site-footer{margin-top:42px}}
@media(max-width:380px){.page{padding-left:16px;padding-right:16px}.composer,.output{padding:22px 18px}.submit-row{flex-wrap:wrap}.masthead nav{gap:14px}.input-heading{gap:8px}}
</style>
</head>
<body>
<a class="skip-link" href="#workbench">Skip to live workbench</a>
<div class="page">
<header class="masthead">
  <a class="brand" href="/" aria-label="TerryMok home">terrymok<span>.</span></a>
  <span class="edition">Applied machine learning</span>
  <nav aria-label="Main navigation"><a href="#workbench">Workbench</a><a href="#method">Method</a><a class="api-link" href="/docs">API reference</a></nav>
</header>
<main>
<section class="intro" aria-labelledby="page-title">
  <div><p class="eyebrow">Technical text, classified.</p><h1 id="page-title">A little clarity<br>in the <em>message.</em></h1></div>
  <div class="intro-copy"><p>Give the model a technical message.<br>Explore its category, inspect the decision,<br>and see when a person should review it.</p>
    <p class="scope">Four computing topics. A reproducible model.<br>A working experiment you can inspect.</p></div>
</section>
<section id="workbench" aria-labelledby="workbench-title">
  <div class="workspace-heading"><h2 id="workbench-title">Live workbench</h2>
    <div class="service-status" role="status"><span class="service-mark" id="service-mark" aria-hidden="true"></span><span id="status">Connecting to the model</span></div></div>
  <div class="workspace">
    <div class="composer">
      <form id="form">
        <div class="input-heading"><label for="text">Your message</label><span class="counter"><span id="count">0</span> / 10,000</span></div>
        <textarea id="text" maxlength="10000" required placeholder="Describe a graphics, Windows, PC or Mac question in English." aria-describedby="input-help input-error" spellcheck="false"></textarea>
        <div class="sample-row"><span>Synthetic examples</span><button type="button" data-example="My Windows display driver crashes when I start the application.">Windows</button><button type="button" data-example="How do I upgrade the memory in my Macintosh computer?">Mac</button><button type="button" data-example="xyz">Unclear text</button></div>
        <div class="submit-row"><button class="submit-button" id="submit" type="submit">Classify message</button><p class="submit-note" id="input-help">English text. No account needed.<br>Results come from the live model.</p></div>
        <p class="input-error" id="input-error" role="alert" hidden></p>
      </form>
    </div>
    <section class="output" aria-label="Model result" aria-busy="false" id="output">
      <p class="eyebrow">Model interpretation</p>
      <div class="output-body" id="result" aria-live="polite" aria-atomic="true">
        <h3 class="result-heading">Where does<br>your message belong?</h3>
        <p class="result-note">Write a message or try an example.<br>The model will suggest one of these four topics.</p>
      </div>
      <div class="output-body output-skeleton" id="loading" aria-hidden="true" hidden><span class="skeleton title"></span><span class="skeleton"></span><span class="skeleton short"></span></div>
      <ol class="route-list" aria-label="Available categories">
        <li data-route="comp.graphics"><span>Computer graphics</span><span class="route-indicator"></span></li>
        <li data-route="comp.os.ms-windows.misc"><span>Windows</span><span class="route-indicator"></span></li>
        <li data-route="comp.sys.ibm.pc.hardware"><span>PC hardware</span><span class="route-indicator"></span></li>
        <li data-route="comp.sys.mac.hardware"><span>Mac hardware</span><span class="route-indicator"></span></li>
      </ol>
      <div class="score-row"><span>Decision gap <strong id="gap">Not calculated</strong></span><span>Not a probability</span></div>
    </section>
  </div>
  <div class="workbench-note"><p>Text is processed by this host. The prediction API does not save it or send it to a review queue.</p><a href="/privacy">How data is handled</a></div>
  <div class="telemetry" aria-label="Live service metrics">
    <div class="telemetry-values"><div class="metric"><strong id="messages"><span class="skeleton"></span></strong><span>messages processed</span></div><div class="metric"><strong id="review"><span class="skeleton"></span></strong><span>flagged for review</span></div></div>
    <button class="telemetry-action" id="refresh" type="button">Refresh metrics</button>
  </div>
  <p class="metrics-context">Live counters reset on server restart. Review rate describes routing, not accuracy.</p>
</section>
<section class="method" id="method" aria-labelledby="method-title">
  <div class="method-copy"><p class="eyebrow">Behind the prediction</p><h2 id="method-title">Small model.<br>Visible evidence.</h2>
    <p>Character patterns become TF-IDF features. A linear classifier turns those features into a category. A separate review policy can flag close decisions for a person to inspect.</p>
    <p>Trained on historical English 20 Newsgroups discussions. These results describe that corpus; they do not establish performance on modern support tickets.</p>
    <a href="https://github.com/wwhista/TerryMok/blob/main/docs/model-card.md">Read the model card</a>
  </div>
  <div>
    <table class="benchmark"><caption>Published test benchmark</caption><thead><tr><th scope="col">Model</th><th scope="col">Macro-F1</th></tr></thead><tbody>
      <tr class="selected"><td>Character TF-IDF + LinearSVC</td><td>0.7567</td></tr>
      <tr><td>Word TF-IDF + logistic regression</td><td>0.7238</td></tr>
      <tr><td>Majority-class baseline</td><td>0.1011</td></tr>
    </tbody></table>
    <p class="benchmark-note">1,516 test messages, four categories. Selected model accuracy: 0.7579. Model selection used validation data only. Benchmark values are fixed published results, separate from the model currently served.</p>
    <details class="identity"><summary>Inspect the running model</summary><p>SHA-256 of the artifact loaded by this server:</p><code id="digest">Connecting</code><p id="policy-detail">Checking review policy.</p><a href="/docs">Explore the API contract</a></details>
  </div>
</section>
</main>
''' + FOOTER + r'''
</div>
<script>
const $=id=>document.getElementById(id);
const names={'comp.graphics':'Computer graphics','comp.os.ms-windows.misc':'Windows','comp.sys.ibm.pc.hardware':'PC hardware','comp.sys.mac.hardware':'Mac hardware'};
let busy=false,refreshPromise=null,hasResult=false;
async function request(path,options={}){
  const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),15000);
  try{const response=await fetch(path,{...options,signal:controller.signal,cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);return await response.json();
  }finally{clearTimeout(timeout);}
}
function clearRoutes(){document.querySelectorAll('[data-route]').forEach(row=>{row.classList.remove('active');row.querySelector('.route-indicator').textContent='';});$('gap').textContent='Not calculated';}
function showMessage(heading,note){const title=document.createElement('h3');title.className='result-heading';title.textContent=heading;const p=document.createElement('p');p.className='result-note';p.textContent=note;$('result').replaceChildren(title,p);}
function inputChanged(){
  $('count').textContent=$('text').value.length.toLocaleString('en-US');$('input-error').hidden=true;$('text').removeAttribute('aria-invalid');
  if(hasResult){clearRoutes();showMessage('Message updated.','Classify again to see a result for this text.');hasResult=false;}
}
function setBusy(value){busy=value;$('submit').disabled=value;$('text').readOnly=value;
  document.querySelectorAll('[data-example]').forEach(button=>button.disabled=value);
  $('submit').textContent=value?'Classifying...':'Classify message';$('output').setAttribute('aria-busy',String(value));
  $('loading').hidden=!value;$('result').hidden=value;
}
function refresh(){
  if(refreshPromise)return refreshPromise;
  $('refresh').disabled=true;$('refresh').textContent='Refreshing...';
  refreshPromise=(async()=>{
    try{const [health,metrics]=await Promise.all([request('/health'),request('/metrics')]);
      const predictions=metrics.predictions;if(!predictions||typeof predictions.messages!=='number'||typeof health.model_sha256!=='string')throw Error('Invalid response');
      $('status').textContent='Model ready';$('service-mark').className='service-mark ready';
      $('digest').textContent=health.model_sha256;
      $('policy-detail').textContent=health.policy_sha256?'Review policy enabled. Close decisions may be flagged.':'Review policy disabled. This server returns a category only.';
      $('messages').textContent=predictions.messages.toLocaleString('en-US');
      $('review').textContent=predictions.review_fraction===null?'No policy samples':(100*predictions.review_fraction).toFixed(1)+'%';
    }catch(error){$('status').textContent='Service unavailable';$('service-mark').className='service-mark error';
      $('messages').textContent='Unavailable';$('review').textContent='Unavailable';$('digest').textContent='Unavailable';
      $('policy-detail').textContent='Could not read the running model. Check the server and refresh metrics.';
    }finally{$('refresh').disabled=false;$('refresh').textContent='Refresh metrics';refreshPromise=null;}
  })();return refreshPromise;
}
$('form').addEventListener('submit',async event=>{
  event.preventDefault();if(busy)return;const text=$('text').value.trim();
  if(!text){$('input-error').textContent='Enter a message with at least one non-space character.';$('input-error').hidden=false;$('text').setAttribute('aria-invalid','true');$('text').focus();return;}
  $('input-error').hidden=true;clearRoutes();setBusy(true);
  try{const response=await request('/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({texts:[text]})});
    const prediction=response.predictions?.[0];if(!prediction||typeof prediction.label!=='string')throw Error('Invalid response');
    const note=prediction.review_required===true?'Human review suggested. The model found this decision too close for the configured policy.':prediction.review_required===false?'Accepted by the review policy. This is a category suggestion, not a guarantee of correctness.':'Category suggested. A review policy is not enabled on this server.';
    showMessage(names[prediction.label]||prediction.label,note);
    const label=document.createElement('code');label.className='result-label';label.textContent=prediction.label;$('result').append(label);
    document.querySelectorAll('[data-route]').forEach(row=>{if(row.dataset.route===prediction.label){row.classList.add('active');row.querySelector('.route-indicator').textContent='Suggested';}});
    $('gap').textContent=Number.isFinite(prediction.score_gap)?prediction.score_gap.toFixed(3):'Policy disabled';hasResult=true;
  }catch(error){showMessage('No result this time.','The server could not return a prediction. Your message is still here. Check the connection and try again.');
    const retry=document.createElement('button');retry.type='button';retry.className='result-retry';retry.textContent='Try again';retry.onclick=()=>$('form').requestSubmit();$('result').append(retry);hasResult=true;
  }finally{setBusy(false);await refresh();}
});
$('text').addEventListener('input',inputChanged);
document.querySelectorAll('[data-example]').forEach(button=>button.addEventListener('click',()=>{if(busy)return;$('text').value=button.dataset.example;inputChanged();$('text').focus();}));
$('refresh').addEventListener('click',refresh);
refresh();
</script>
</body>
</html>'''

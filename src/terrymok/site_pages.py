"""Practical demo terms and data handling information for local workspaces."""

from fastapi.responses import HTMLResponse

from terrymok.web_style import BASE_CSS, FOOTER


ARTICLE_CSS = """
.information-page { max-width: 900px; margin: 0 auto; padding: 28px 28px 64px; }
.information-header { display: flex; justify-content: space-between; gap: 24px;
  align-items: baseline; padding-bottom: 24px; border-bottom: 1px solid #202923; }
.information-header a { color: #202923; }
.information-header .project-name { font-family: Georgia, serif; font-size: 24px; }
.information-intro { padding: 60px 0 42px; }
.information-intro .section-label { color: #ad482f; font-size: 12px;
  letter-spacing: .12em; text-transform: uppercase; margin: 0 0 18px; }
.information-intro h1 { font-family: Georgia, serif; font-weight: normal;
  font-size: clamp(44px, 7vw, 72px); line-height: 1.05; margin: 0 0 24px; }
.information-intro .lead { max-width: 660px; font-size: 19px; line-height: 1.65; }
.information-section { padding: 30px 0; border-top: 1px solid #899185; }
.information-section h2 { font-family: Georgia, serif; font-weight: normal;
  font-size: 30px; margin: 0 0 22px; }
.information-section dl { margin: 0; }
.information-section .definition-row { display: grid; grid-template-columns: 175px 1fr;
  gap: 30px; padding: 14px 0; }
.information-section dt { font-weight: 600; }
.information-section dd { margin: 0; line-height: 1.7; }
.information-section p { line-height: 1.7; max-width: 720px; margin: 0 0 16px; }
.information-section a { color: #ad482f; text-decoration: underline; }
@media (max-width: 600px) {
  .information-page { padding: 22px 18px 40px; }
  .information-header { flex-direction: column; gap: 12px; }
  .information-intro { padding: 42px 0 28px; }
  .information-section .definition-row { grid-template-columns: 1fr; gap: 8px; }
}
"""


def document(title, section_label, introduction, content):
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} | TerryMok</title>
  <style>{BASE_CSS}\n{ARTICLE_CSS}</style>
</head>
<body>
<main class="information-page">
  <header class="information-header">
    <a class="project-name" href="/">TerryMok</a>
    <nav aria-label="Workspace"><a href="/">Back to workspace</a></nav>
  </header>
  <article>
    <div class="information-intro">
      <p class="section-label">{section_label}</p>
      <h1>{title}</h1>
      <p class="lead">{introduction}</p>
    </div>
    {content}
  </article>
  {FOOTER}
</main>
</body>
</html>"""


TERMS = document(
    "Demo terms",
    "Offer &amp; terms",
    "A free local workspace for exploring technical message classification and human annotation.",
    """
    <section class="information-section" aria-labelledby="scope">
      <h2 id="scope">What this demo provides</h2>
      <dl>
        <div class="definition-row"><dt>Use</dt><dd>The demo is available for local learning,
          experimentation and portfolio demonstrations. It has no payment flow or subscription.</dd></div>
        <div class="definition-row"><dt>Classification</dt><dd>The model suggests one of four categories:
          computer graphics, Windows, IBM PC hardware or Mac hardware. Its training corpus is
          historical English 20 Newsgroups discussions, not modern support tickets.</dd></div>
        <div class="definition-row"><dt>Human review</dt><dd>Separate local tools support explicit
          message import, annotation, independent votes and disagreement resolution. A model review
          flag does not automatically create a human review assignment.</dd></div>
      </dl>
    </section>
    <section class="information-section" aria-labelledby="interpretation">
      <h2 id="interpretation">How to interpret results</h2>
      <p>A category is a model suggestion. A decision score gap is not a calibrated probability.
        Review flags depend on the configured policy and do not guarantee that an accepted
        prediction is correct. Published benchmark results describe the documented corpus and
        evaluation setup.</p>
      <p>The prototype does not provide a production service commitment or guarantee suitability
        for another dataset. Check the message, label definitions and evaluation limitations before
        relying on an output.</p>
    </section>
    <section class="information-section" aria-labelledby="operation">
      <h2 id="operation">Operating the workspace</h2>
      <dl>
        <div class="definition-row"><dt>Your material</dt><dd>Use messages you are permitted to
          process and store. Manual annotation imports and exports create local files containing
          message text. See the <a href="/privacy">Data policy</a> for the distinction between
          inference and annotation storage.</dd></div>
        <div class="definition-row"><dt>Commercial use</dt><dd>This page describes the free local
          demo. Before offering a commercial service, its operator must supply their identity,
          contact details, service scope and commercial terms. No operator identity, price or
          commercial contract is supplied here.</dd></div>
      </dl>
    </section>
    """,
)


PRIVACY = document(
    "Data policy",
    "Workspace information",
    "What the application receives, what it keeps, and which local files the operator controls.",
    """
    <section class="information-section" aria-labelledby="inference">
      <h2 id="inference">Prediction requests</h2>
      <dl>
        <div class="definition-row"><dt>Destination</dt><dd>When you classify a message, the browser
          sends its text to the API on the current host. In the documented local setup, that host
          is the server running on your machine.</dd></div>
        <div class="definition-row"><dt>Text handling</dt><dd>The application processes inference
          text to return a prediction and does not persist that text. Prediction requests do not
          automatically enter an annotation queue.</dd></div>
        <div class="definition-row"><dt>Operational counters</dt><dd>Aggregate request counts,
          timings, input lengths and review counts are kept in the running process. These counters
          reset when the process restarts and do not contain message text.</dd></div>
      </dl>
    </section>
    <section class="information-section" aria-labelledby="annotation">
      <h2 id="annotation">Explicit annotation storage</h2>
      <p>Manual imports into the annotation tools persist message text in a local SQLite database.
        Depending on the workflow, that database also contains labels, reviewer identifiers,
        votes, timestamps and reasons for resolving disagreements. Reviewer identifiers are
        operator supplied names, not authenticated accounts.</p>
      <p>Explicit exports and study packages create additional local files containing message
        text and labels. Study packages also include the declared study plan and annotation
        instructions. They should be handled as copies of the underlying data.</p>
    </section>
    <section class="information-section" aria-labelledby="browser">
      <h2 id="browser">Browser and retention</h2>
      <dl>
        <div class="definition-row"><dt>Browser features</dt><dd>The application uses no browser
          storage, cookies, external trackers or remotely loaded fonts. Text remains visible in
          the current page while you work.</dd></div>
        <div class="definition-row"><dt>Local files</dt><dd>The application has no automatic
          deletion schedule or fixed retention deadline. The local operator controls the database,
          exports and any backups, including their access, storage duration and deletion.</dd></div>
      </dl>
    </section>
    <section class="information-section" aria-labelledby="hosting">
      <h2 id="hosting">If this workspace is hosted elsewhere</h2>
      <p>A public deployment needs its own operator identity, contact details and data policy
        describing that deployment. Hosting infrastructure, proxies or operator configured logs
        can introduce additional handling outside this application. Ask that operator about their
        practices before submitting messages.</p>
      <p>This page describes the project implementation. It does not establish a legal compliance
        certification or replace a deployment specific policy. Read the
        <a href="/terms">Offer &amp; terms</a> for the scope of the local demo.</p>
    </section>
    """,
)


def install_information_pages(app):
    """Install static information routes without touching inference or annotation data."""
    @app.get("/terms", response_class=HTMLResponse, include_in_schema=False)
    def terms():
        return HTMLResponse(TERMS, headers={"Cache-Control": "no-store"})

    @app.get("/privacy", response_class=HTMLResponse, include_in_schema=False)
    def privacy():
        return HTMLResponse(PRIVACY, headers={"Cache-Control": "no-store"})

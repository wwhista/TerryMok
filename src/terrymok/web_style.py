"""Shared visual foundations and navigation for TerryMok web workspaces."""

BASE_CSS = r"""
:root {
  --paper: #e3e5df;
  --surface: #eceee8;
  --ink: #202923;
  --muted: #58635a;
  --line: #b3b9ae;
  --accent: #ad482f;
  --light: #eff0e9;
}
*, *::before, *::after { box-sizing: border-box; }
html { color-scheme: light; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 16px/1.55 "Segoe UI", Arial, sans-serif;
}
h1, h2, h3 { font-family: Georgia, "Times New Roman", serif; font-weight: 400; }
button, input, select, textarea { font: inherit; color: inherit; border-radius: 0; }
button { cursor: pointer; }
button:disabled { cursor: default; }
a { color: inherit; text-underline-offset: .2em; }
code { overflow-wrap: anywhere; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 4px; }
[hidden] { display: none !important; }
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
.skip-link {
  position: absolute;
  left: 16px;
  top: -100px;
  z-index: 100;
  padding: 10px 16px;
  background: var(--ink);
  color: var(--light);
}
.skip-link:focus { top: 16px; }
.skeleton { display: block; background: var(--line); animation: skeleton-pulse 1.5s ease-in-out infinite; }
@keyframes skeleton-pulse { 0%, 100% { opacity: .35; } 50% { opacity: .75; } }
@media (prefers-reduced-motion: reduce) {
  .skeleton { animation: none; opacity: .55; }
}
.site-footer {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 32px;
  margin-top: 56px;
  padding: 28px 0 8px;
  border-top: 1px solid var(--line);
}
.footer-brand { font: 26px/1.2 Georgia, "Times New Roman", serif; text-decoration: none; }
.footer-note { max-width: 360px; margin: 12px 0 0; color: var(--muted); font-size: 13px; }
.footer-links { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 12px 24px; font-size: 13px; }
.footer-links a { text-decoration: none; border-bottom: 1px solid transparent; }
.footer-links a:hover { border-bottom-color: var(--accent); color: var(--accent); }
@media (max-width: 640px) {
  .site-footer { flex-direction: column; gap: 24px; margin-top: 40px; }
  .footer-links { justify-content: flex-start; }
}
"""

FOOTER = """
<footer class="site-footer">
  <div>
    <a class="footer-brand" href="/">terrymok</a>
    <p class="footer-note">Technical message classification. An open ML portfolio project.</p>
  </div>
  <nav class="footer-links" aria-label="Project information">
    <a href="/terms">Offer &amp; terms</a>
    <a href="/privacy">Data policy</a>
    <a href="https://github.com/wwhista/TerryMok">Source on GitHub</a>
  </nav>
</footer>
"""

// sheet.js — the printable calculation sheet.
//
// Printing a module tab (the Print sheet button, the palette, or Ctrl+P)
// swaps the interactive page for a sheet (one page, two for the big machine-design tabs) laid out like an
// engineering calculation: a title block, the inputs, the diagram, the
// results with their verdicts, the method and source, and the exact
// Python and terminal commands that reproduce it. The print stylesheet
// shows only #sheet, always in the light theme.

import { esc } from "./viz.js";

/**
 * Build the sheet's HTML.
 * d: { num, total, title, tagline, py, inputs: [[label, value]], results: [{label, value, unit, status, tone, sub}],
 *      reading, diagram, approach: [html], source, python, terminal, url, toolkit, commit, pythonVersion }
 */
export function sheetHTML(d) {
  const date = new Date().toLocaleDateString("en-CA"); // ISO-style yyyy-mm-dd
  const rows = d.results.map((c) =>
    `<tr class="${c.tone ?? ""}"><th scope="row">${esc(c.label)}</th><td class="num">${esc(c.value)}</td><td class="unit">${esc(c.unit ?? "")}</td>` +
    `<td class="note">${c.status ? `<b>${esc(c.status)}</b>` : esc(c.sub ?? "")}</td></tr>`).join("");
  return `
    <header class="sh-title">
      <div class="sh-name">
        <p class="sh-kicker">Mech Lab · calculation sheet</p>
        <h1>${esc(d.title)}</h1>
        <p class="sh-tag">${esc(d.tagline)}</p>
      </div>
      <dl class="sh-block">
        <div><dt>Sheet</dt><dd>${esc(d.num)} / ${esc(d.total)}</dd></div>
        <div><dt>Date</dt><dd>${esc(date)}</dd></div>
        <div><dt>Module</dt><dd>mech_toolkit.${esc(d.py)}</dd></div>
        <div><dt>Package</dt><dd>${esc(d.toolkit || "")}${d.commit ? ` · ${esc(d.commit)}` : ""}</dd></div>
      </dl>
    </header>

    <section class="sh-row">
      <div class="sh-inputs">
        <h2><span>1</span>Inputs</h2>
        <table>${d.inputs.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${esc(v)}</td></tr>`).join("")}</table>
      </div>
      <figure class="sh-fig">
        <h2><span>2</span>Diagram</h2>
        ${d.diagram}
      </figure>
    </section>

    <section class="sh-results">
      <h2><span>3</span>Results</h2>
      <table>${rows}</table>
      <p class="sh-reading">${d.reading}</p>
    </section>

    <section class="sh-method">
      <h2><span>4</span>Method</h2>
      <ol>${d.approach.map((a) => `<li>${a}</li>`).join("")}</ol>
      ${d.source ? `<p class="sh-source">Source: ${esc(d.source)}</p>` : ""}
    </section>

    <section class="sh-code">
      <h2><span>5</span>Reproduce</h2>
      <div class="sh-code-cols">
        <pre><code>${esc(d.python)}</code></pre>
        ${d.terminal ? `<pre><code>${esc(d.terminal)}</code></pre>` : ""}
      </div>
    </section>

    <footer class="sh-foot">
      <div><span>Calculated by</span><i></i></div>
      <div><span>Checked by</span><i></i></div>
      <div class="sh-url"><span>Live calculation</span>${esc(d.url)}</div>
    </footer>`;
}

// home.js — the landing view: a live beam you can drag, the module
// register, and how the package is checked.
//
// The hero beam is drawn at the figure's real pixel width (so its text is
// the same size on a phone as on a desktop) and redrawn on every animation
// frame while the load moves. The numbers come from mech_toolkit running in
// Pyodide, a few times a second; until Python is ready the same closed-form
// equations in JavaScript stand in, and the caption says so.

import { esc, fmt, fixed, dim, pin, roller, groundH } from "./viz.js";

// The example beam: 3 m simply supported A36 bar, 60 x 120 mm, 12 kN.
const L = 3, P = 12e3, B = 0.06, H = 0.12, E = 200e9, SY = 250e6;
const I = (B * H ** 3) / 12, C = H / 2;
const MAT = "structural steel a36";
const DELTA_MID = (P * L ** 3) / (48 * E * I); // largest possible deflection, load at midspan

/** Closed-form simply supported point load (the same equations as beam_calculator). */
export function beamAt(a) {
  const b = L - a, s = Math.min(a, b);
  const M = (P * a * b) / L;
  const d = (P * s * (L * L - s * s) ** 1.5) / (9 * Math.sqrt(3) * L * E * I);
  const xPeak = a >= b ? Math.sqrt((L * L - b * b) / 3) : L - Math.sqrt((L * L - a * a) / 3);
  return { R1: (P * b) / L, R2: (P * a) / L, M, d, xPeak, stress: (M * C) / I, fos: SY / ((M * C) / I) };
}

const yAt = (x, a) => {
  const b = L - a;
  if (x <= a) return (P * b * x * (L * L - b * b - x * x)) / (6 * E * I * L);
  const xp = L - x;
  return (P * a * xp * (L * L - a * a - xp * xp)) / (6 * E * I * L);
};

// ---------------------------------------------------------------- module glyphs

// 24-unit line drawings, one per module, drawn for the register.
const GLYPH = {
  beams: '<path d="M3 11h18"/><path d="M5 11l-2 4h4z"/><path d="M19 11l-2 4h4z"/><path d="M13 3v6"/><path d="M11.2 7.2 13 9l1.8-1.8"/>',
  stress: '<rect x="7" y="7" width="10" height="10" transform="rotate(20 12 12)"/><path d="M2 12h3M19 12h3M12 2v3M12 19v3"/>',
  buckling: '<path d="M8 3h8M8 21h8"/><path d="M12 3c-4 6-4 12 0 18"/><path d="M12 3v18" stroke-dasharray="2 2" opacity=".5"/>',
  thermal: '<rect x="3" y="9" width="12" height="6"/><path d="M15 12h6M18.5 10l2.5 2-2.5 2"/><path d="M6 5c1-1 2 1 3 0s2 1 3 0"/>',
  gears: '<circle cx="8.5" cy="12" r="5"/><circle cx="17" cy="12" r="3.5"/><circle cx="8.5" cy="12" r="1"/><circle cx="17" cy="12" r="0.8"/>',
  bearings: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="5.5" r="1.4"/><circle cx="12" cy="18.5" r="1.4"/><circle cx="5.5" cy="12" r="1.4"/><circle cx="18.5" cy="12" r="1.4"/>',
  fatigue: '<path d="M2 12c2.5-7 5-7 7.5 0s5 7 7.5 0 3.5-4 5-4"/><path d="M2 20h20" opacity=".5"/>',
  shafts: '<path d="M2 10h5v-2h10v2h5v4h-5v2H7v-2H2z"/><path d="M12 4v16" stroke-dasharray="2 2" opacity=".5"/>',
  springs: '<path d="M12 2v3l-6 2 12 3-12 3 12 3-12 3 6 2v1"/>',
  joints: '<path d="M4 7h16M4 17h16M4 7v10M20 7v10"/><path d="M9 3h6v4M10 7v10M14 7v10M9 17h6v3H9z"/>',
  materials: '<path d="M3 21V3M3 21h18"/><circle cx="8" cy="15" r="1.3"/><circle cx="12" cy="10" r="1.3"/><circle cx="16" cy="12" r="1.3"/><circle cx="18" cy="6" r="1.3"/>',
  units: '<path d="M4 8h14l-3-3M20 16H6l3 3"/>',
};
export const glyph = (id) => `<svg class="glyph" viewBox="0 0 24 24" aria-hidden="true">${GLYPH[id] ?? ""}</svg>`;

// What the same calculation prints from a terminal (real `mech` output).
const TERMINAL = `$ mech beam --case simple-point --span 3m --at 1m --load 12kN \\
      --width 60mm --height 120mm

  Simply supported, point load 1 m from the left support
  ─────────────────────────────────────────────────────
  Results
    Max bending moment           8,000  N·m
    Max bending stress           55.56  MPa
    Max deflection               3.360  mm
    Safety factor (yield)         4.50

  PASS  safety factor 4.50, governed by yield`;

// ---------------------------------------------------------------- view

/**
 * Render the landing view into `main` and start the hero.
 * ctx: { engine, info, groups, byId, keyOf, motionOK, copy }
 * Returns a cleanup function (stops animation and listeners).
 */
export function renderHome(main, ctx) {
  const { groups, byId, keyOf, info } = ctx;
  const nMods = Object.keys(byId).length;
  main.innerHTML = `
    <section class="home-hero" aria-labelledby="hero-title">
      <div class="hero-copy">
        <p class="hero-kicker"><span class="mod-num">00</span><span class="sep">/</span>mech_toolkit <span id="hero-ver">${esc(info?.toolkit ?? "")}</span></p>
        <h1 class="hero-title" id="hero-title">Hand calculations<br>you can <em>drag</em>.</h1>
        <div class="hero-side">
          <p class="hero-lede">Mechanics of materials and machine design, from beams to bolted joints, running as the real <code>mech_toolkit</code> Python package in your browser. Every formula is tested against a textbook worked example.</p>
          <div class="hero-cta">
            <a class="btn primary" id="hero-open" href="#beams">Open this beam <span aria-hidden="true">→</span></a>
            <a class="btn ghost" href="#about" data-route="about">How it works</a>
          </div>
        </div>
      </div>

      <figure class="hero-fig">
        <figcaption class="hero-cap">
          <span>Simply supported · 3 m · 60 × 120 mm A36 · P = 12 kN</span>
          <span class="hero-engine" id="hero-engine"><i></i><span>JavaScript preview while Python starts</span></span>
        </figcaption>
        <div class="hero-canvas" id="hero-canvas">
          <svg id="hero-svg" role="img" aria-label="Simply supported beam with a movable point load, its deflected shape, support reactions and bending moment diagram"></svg>
          <input class="hero-range" id="hero-range" type="range" min="4" max="96" step="0.5" value="50" aria-label="Load position along the beam, percent of span" aria-describedby="hero-hint">
          <p class="hero-hint" id="hero-hint" aria-hidden="true">Drag the load</p>
        </div>
        <dl class="hero-read" id="hero-read">
          ${["R₁ left", "R₂ right", "Max moment", "Max deflection", "Max stress", "Safety factor"].map((k, j) =>
            `<div${j === 5 ? ' class="fos"' : ""}><dt>${k}</dt><dd><span class="n">—</span><span class="u"></span></dd></div>`).join("")}
        </dl>
      </figure>
    </section>

    <section class="home-sec" aria-labelledby="reg-title">
      <header class="home-sec-head">
        <h2 id="reg-title">Register of modules</h2>
        <p>${nMods} calculators. Each one is a tested module in the package, a tab here, and a <code>mech</code> command.</p>
      </header>
      ${groups.map(([name, ids]) => `
        <div class="reg-group">
          <h3>${esc(name)}</h3>
          <ol class="register">
            ${ids.map((id) => byId[id]).map((m) => `
              <li><a class="reg-row" href="#${m.id}" data-route="${m.id}">
                <span class="reg-num">${m.num}</span>${glyph(m.id)}
                <span class="reg-title">${esc(m.title)}</span>
                <span class="reg-tag">${esc(m.tagline)}</span>
                <kbd class="reg-key">${keyOf(m)}</kbd><span class="reg-go" aria-hidden="true">→</span>
              </a></li>`).join("")}
          </ol>
        </div>`).join("")}
    </section>

    <section class="home-sec home-proof" aria-labelledby="proof-title">
      <header class="home-sec-head">
        <h2 id="proof-title">Checked, then shipped</h2>
        <p>The page runs the same code that the test suite checks on every push.</p>
      </header>
      <div class="proof-grid">
        <dl class="proof-stats">
          <div><dt>Automated tests</dt><dd id="proof-tests">${info?.tests ?? "—"}</dd></div>
          <div><dt>Modules</dt><dd>${nMods}</dd></div>
          <div><dt>Python in the page</dt><dd id="proof-py">${esc(info?.python ?? "…")}</dd></div>
          <div><dt>Server calls</dt><dd>0</dd></div>
        </dl>
        <ul class="proof-list">
          <li><b>Textbook cases.</b> Results are compared with worked examples from Shigley, Hibbeler and ISO 281, not just run for errors. <a href="https://github.com/Haneet10/Mech-Lab/blob/main/docs/validation.md" target="_blank" rel="noopener">Validation table ↗</a></li>
          <li><b>Reproducible.</b> Every tab shows the Python call and the terminal command that give the same numbers.</li>
          <li><b>Printable.</b> Any tab prints as a calculation sheet: title block, inputs, diagram, results, method, source and code.</li>
        </ul>
        <pre class="proof-term" aria-label="The same beam from the mech command line"><code>${esc(TERMINAL)}</code></pre>
      </div>
    </section>`;

  return startHero(main, ctx);
}

// ---------------------------------------------------------------- hero

function startHero(main, ctx) {
  const svgEl = main.querySelector("#hero-svg");
  const canvas = main.querySelector("#hero-canvas");
  const range = main.querySelector("#hero-range");
  const hint = main.querySelector("#hero-hint");
  const open = main.querySelector("#hero-open");
  const engineCap = main.querySelector("#hero-engine span");
  const cells = [...main.querySelectorAll("#hero-read dd")];

  let pos = 50, target = 50;          // percent of span
  let raf = 0, last = 0, tau = 0.09;  // easing time constant (s)
  let dragging = false, touched = false, alive = true;
  let width = 0;
  let pyResult = null, pyBusy = false, pyWanted = null, lastText = 0;

  // ------------------------------------------------ drawing

  function draw() {
    width = Math.max(300, canvas.clientWidth);
    const compact = width < 560;
    const h = compact ? 312 : 346;
    const x0 = compact ? 30 : 64, x1 = width - (compact ? 30 : 64);
    const by = compact ? 118 : 128;
    const sx = (x) => x0 + (x / L) * (x1 - x0);
    const a = (pos / 100) * L;
    const amp = compact ? 22 : 30; // px at the largest (midspan) deflection
    const sy = (y) => by + (y / DELTA_MID) * amp;
    const r = beamAt(a);
    const n = 96;
    let curve = "";
    for (let k = 0; k <= n; k++) { const x = (L * k) / n; curve += `${k ? "L" : "M"}${sx(x).toFixed(1)} ${sy(yAt(x, a)).toFixed(1)}`; }
    const lx = sx(a), ly = sy(yAt(a, a));

    let g = "";
    g += `<path class="phantom" d="M${x0 - 14} ${by}H${x1 + 14}"/>`;
    g += `<path class="beam" d="${curve}"/><path class="neutral" d="${curve}"/>`;
    g += pin(x0, by + 5) + roller(x1, by + 5) + groundH(x0 - 16, x0 + 16, by + 20) + groundH(x1 - 16, x1 + 16, by + 25);

    // reactions: arrow length proportional to force
    const rMax = compact ? 36 : 44;
    const react = (x, R, label, anchor) => {
      const len = 10 + (R / P) * rMax, yb = by + 34 + len;
      return `<g class="res"><line x1="${x}" y1="${yb}" x2="${x}" y2="${by + 41}"/><path class="fill" d="M${x - 4} ${by + 42}L${x} ${by + 34}L${x + 4} ${by + 42}Z"/></g>` +
        `<text class="lbl res-t" x="${x + (anchor === "start" ? 9 : -9)}" y="${yb - 2}" text-anchor="${anchor}">${label} ${fixed(R / 1e3, 2)} kN</text>`;
    };
    g += react(x0, r.R1, "R₁", "start") + react(x1, r.R2, "R₂", "end");

    // load with its grip
    const top = ly - 74;
    g += `<g class="hero-load${dragging ? " grabbed" : ""}">` +
      `<line class="hit" x1="${lx}" y1="${top - 18}" x2="${lx}" y2="${ly}"/>` +
      `<g class="load"><line x1="${lx}" y1="${top}" x2="${lx}" y2="${ly - 16}"/><path class="fill" d="M${lx - 6} ${ly - 17}L${lx} ${ly - 5}L${lx + 6} ${ly - 17}Z"/></g>` +
      `<circle class="grip" cx="${lx}" cy="${top}" r="9"/><path class="grip-lines" d="M${lx - 3} ${top - 3}v6M${lx} ${top - 3}v6M${lx + 3} ${top - 3}v6"/>` +
      `</g>`;
    const right = lx < (x0 + x1) / 2;
    g += `<text class="lbl load-t" x="${lx + (right ? 16 : -16)}" y="${top + 4}" text-anchor="${right ? "start" : "end"}">P = 12 kN</text>`;

    // peak deflection marker (where the beam sags most, not under the load)
    const px = sx(r.xPeak), py = sy(yAt(r.xPeak, a));
    g += `<circle class="dot m" cx="${px}" cy="${py}" r="3"/>`;

    // dimension a from the left support
    if (lx - x0 > 52) g += dim(x0, lx, by + 104 + (compact ? -6 : 0), `a = ${fixed(a, 2)} m`);
    else g += `<text class="lbl" x="${x0}" y="${by + 108}">a = ${fixed(a, 2)} m</text>`;

    // bending moment diagram: a triangle peaking under the load
    const mTop = by + 136, mH = compact ? 44 : 52;
    const mMax = (P * L) / 4;
    const my = (m) => mTop + (m / mMax) * mH;
    g += `<text class="cap" x="${x0}" y="${mTop - 10}">BENDING MOMENT</text>`;
    g += `<line class="zero" x1="${x0}" x2="${x1}" y1="${mTop}" y2="${mTop}"/>`;
    g += `<path class="area m" d="M${x0} ${mTop}L${lx} ${my(r.M)}L${x1} ${mTop}Z"/><path class="curve m" d="M${x0} ${mTop}L${lx} ${my(r.M)}L${x1} ${mTop}"/>`;
    g += `<circle class="dot m" cx="${lx}" cy="${my(r.M)}" r="3"/>`;
    g += `<text class="lbl res-t" x="${lx + (right ? 10 : -10)}" y="${my(r.M) + 18}" text-anchor="${right ? "start" : "end"}">${fixed(r.M / 1e3, 2)} kN·m</text>`;

    svgEl.setAttribute("viewBox", `0 0 ${width} ${h}`);
    svgEl.setAttribute("height", h);
    svgEl.innerHTML = g;
    range.value = String(Math.round(pos * 2) / 2);
    range.setAttribute("aria-valuetext", `${fixed(a, 2)} metres from the left support`);
    hint.style.left = `${lx}px`;
    hint.style.top = `${top - 40}px`;
    return { x0, x1 };
  }

  // ------------------------------------------------ numbers (a few times a second)

  function paintNumbers(force = false) {
    const now = performance.now();
    if (!force && now - lastText < 160) return;
    lastText = now;
    const r = pyResult ?? (() => { const j = beamAt((target / 100) * L); return { R1: j.R1, R2: j.R2, M: j.M, d: j.d, stress: j.stress, fos: j.fos }; })();
    const vals = [[fixed(r.R1 / 1e3, 2), "kN"], [fixed(r.R2 / 1e3, 2), "kN"], [fixed(r.M / 1e3, 2), "kN·m"], [fixed(r.d * 1e3, 2), "mm"], [fixed(r.stress / 1e6, 1), "MPa"], [fixed(r.fos, 2), ""]];
    vals.forEach(([v, u], k) => {
      const n = cells[k].firstChild, uu = cells[k].lastChild;
      if (n.textContent !== v) n.textContent = v;
      if (uu.textContent !== u) uu.textContent = u;
    });
    const q = new URLSearchParams({ support: "simple", L: String(L), P: String(P), b: "60", h: "120", pos: String(Math.round(target)) });
    open.href = `#beams?${q}`;
  }

  async function askPython() {
    if (pyBusy) return;
    const want = target;
    if (pyWanted !== null && Math.abs(pyWanted - want) < 1e-9) return;
    pyBusy = true;
    pyWanted = want;
    const res = await ctx.engine.call("beam", {
      support: "simple", load_type: "point", L, P, material: MAT, section: "rect", b: B, h: H, d: 0.03, do: 0.06, di: 0.05, a: (want / 100) * L,
    });
    pyBusy = false;
    if (!alive || !res.ok) return;
    const o = res.result;
    pyResult = { R1: o.reactions.R1, R2: o.reactions.R2, M: o.max_moment, d: o.max_deflection, stress: o.max_stress, fos: o.fos };
    engineCap.textContent = `Computed by mech_toolkit · Python ${ctx.info?.python ?? ""} · ${res.ms < 1 ? "<1" : fmt(res.ms, 2)} ms`;
    engineCap.parentElement.classList.add("live");
    paintNumbers(true);
    if (target !== want) askPython();
  }

  // ------------------------------------------------ animation loop

  function frame(t) {
    raf = 0;
    const dt = last ? Math.min(0.05, (t - last) / 1000) : 0.016;
    last = t;
    const k = ctx.motionOK ? 1 - Math.exp(-dt / tau) : 1;
    pos += (target - pos) * k;
    if (Math.abs(target - pos) < 0.02) pos = target;
    draw();
    paintNumbers();
    if (ctx.ready()) askPython();
    if (pos !== target || dragging) raf = requestAnimationFrame(frame);
    else { last = 0; paintNumbers(true); }
  }
  const kick = () => { if (!raf && alive) raf = requestAnimationFrame(frame); };
  const setTarget = (p, t = 0.09) => { target = Math.min(96, Math.max(4, p)); tau = t; kick(); };

  // ------------------------------------------------ input

  const toPct = (clientX) => {
    const box = svgEl.getBoundingClientRect();
    const { x0, x1 } = geom;
    return (((clientX - box.left) * (width / box.width) - x0) / (x1 - x0)) * 100;
  };
  let geom = draw();
  const firstTouch = () => { if (!touched) { touched = true; hint.classList.add("gone"); } };

  svgEl.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    dragging = true;
    firstTouch();
    svgEl.setPointerCapture(e.pointerId);
    canvas.classList.add("dragging");
    setTarget(toPct(e.clientX), 0.06);
    e.preventDefault();
  });
  svgEl.addEventListener("pointermove", (e) => { if (dragging) setTarget(toPct(e.clientX), 0.05); });
  const end = () => { if (!dragging) return; dragging = false; canvas.classList.remove("dragging"); kick(); };
  svgEl.addEventListener("pointerup", end);
  svgEl.addEventListener("pointercancel", end);
  range.addEventListener("input", () => { firstTouch(); setTarget(parseFloat(range.value), 0.08); });
  const onResize = () => { geom = draw(); };
  window.addEventListener("resize", onResize);

  // a calm one-time introduction: the load glides to a third of the span
  if (ctx.motionOK) setTimeout(() => { if (alive && !touched) setTarget(100 / 3, 0.42); }, 650);
  else { pos = target = 100 / 3; geom = draw(); }
  paintNumbers(true);

  return {
    stop() { alive = false; cancelAnimationFrame(raf); window.removeEventListener("resize", onResize); },
    pythonReady() { pyWanted = null; askPython(); },
  };
}

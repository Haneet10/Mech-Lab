// modules.js — one entry per mech_toolkit module.
//
// Each module declares:
//   fields   the inputs, in the units a person would type (mm, kN, MPa ...)
//   request  turns those inputs into an SI call to py/bridge.py
//   results  the headline numbers
//   reading  a plain-language sentence on what the numbers mean
//   viz      the drawing / chart, as an SVG (or HTML) string
//   code     the equivalent Python, so anyone can reproduce the result
//
// To add a module: add an entry here, a handler in py/bridge.py, and notes
// in content.js. The rest of the app picks it up automatically.

import { springsMod, jointsMod } from "./machine.js";
import { esc, fmt, fixed, linear, log, niceDomain, path, area, frame, svg, arrowDown, dim, wall, pin, roller, groundH, gearPath, COMPACT_W } from "./viz.js";

const MM = 1e-3, KN = 1e3, MPA = 1e6;

const materialField = (def) => ({ key: "material", label: "Material", type: "select", options: "materials", def });

const sectionFields = [
  { key: "section", label: "Cross section", type: "seg", def: "rect", options: [["rect", "Rectangle"], ["circle", "Round"], ["tube", "Tube"]] },
  { key: "b", label: "Width b", type: "number", unit: "mm", def: 25, min: 2, max: 300, step: 1, when: (i) => i.section === "rect" },
  { key: "h", label: "Height h", type: "number", unit: "mm", def: 60, min: 2, max: 300, step: 1, when: (i) => i.section === "rect" },
  { key: "d", label: "Diameter d", type: "number", unit: "mm", def: 30, min: 2, max: 300, step: 1, when: (i) => i.section === "circle" },
  { key: "do", label: "Outer diameter", type: "number", unit: "mm", def: 60, min: 4, max: 300, step: 1, when: (i) => i.section === "tube" },
  { key: "di", label: "Inner diameter", type: "number", unit: "mm", def: 50, min: 0, max: 296, step: 1, when: (i) => i.section === "tube" },
];

const sectionArgs = (i) => ({ section: i.section, b: i.b * MM, h: i.h * MM, d: i.d * MM, do: i.do * MM, di: i.di * MM });

const sectionCode = (i, fnName = "I, c") => {
  if (i.section === "rect") return `${fnName} = beam_calculator.rectangular_section(width=${i.b * MM}, height=${i.h * MM})`;
  if (i.section === "circle") return `${fnName} = beam_calculator.circular_section(diameter=${i.d * MM})`;
  return `${fnName} = beam_calculator.hollow_circular_section(outer_diameter=${i.do * MM}, inner_diameter=${i.di * MM})`;
};

const sectionLabel = (i) =>
  i.section === "rect" ? `${i.b} × ${i.h} mm bar` : i.section === "circle" ? `Ø${i.d} mm rod` : `Ø${i.do} × ${(i.do - i.di) / 2} mm tube`;

const statusCell = (safe, fos, okWord = "Safe", badWord = "Fails") => ({
  label: "Safety factor",
  value: fos === null ? "∞" : fixed(fos, 2),
  status: safe ? okWord : badWord,
  tone: safe ? "ok" : "bad",
});

// ===================================================================== 01 BEAMS

/** A simply supported point load away from midspan uses the general case. */
export const offsetLoad = (i) => i.support === "simple" && i.load_type === "point" && i.pos !== 50;

const beams = {
  id: "beams",
  title: "Beams",
  py: "beam_calculator",
  tagline: "How far a beam bends under load, how hard it is stressed, and whether it holds.",
  fields: [
    { key: "support", label: "Supports", type: "seg", def: "cantilever", options: [["cantilever", "Cantilever"], ["simple", "Simply supported"]] },
    { key: "load_type", label: "Load", type: "seg", def: "point", options: [["point", "Point load"], ["udl", "Spread evenly"]] },
    { key: "L", label: "Span L", type: "number", unit: "m", def: 2, min: 0.2, max: 10, step: 0.05 },
    { key: "P", label: (i) => (i.load_type === "udl" ? "Total load" : "Load P"), type: "number", unit: "N", def: 400, min: 0, max: 20000, step: 10 },
    { key: "pos", label: "Load position a", type: "number", unit: "% of L", def: 50, min: 2, max: 98, step: 1, hint: "distance from the left support", when: (i) => i.support === "simple" && i.load_type === "point" },
    ...sectionFields,
    materialField("structural steel a36"),
  ],
  request: (i) => ({ name: "beam", args: { support: i.support, load_type: i.load_type, L: i.L, P: i.P, material: i.material, ...sectionArgs(i), ...(offsetLoad(i) ? { a: (i.pos / 100) * i.L } : {}) } }),
  results: (r) => [
    { label: "Max stress", value: fmt(r.max_stress / MPA), unit: "MPa", tone: "result" },
    { label: "Max deflection", value: fmt(r.max_deflection / MM), unit: "mm", tone: "result" },
    { label: "Max moment", value: fmt(Math.abs(r.max_moment)), unit: "N·m" },
    statusCell(r.safe, r.fos),
  ],
  reading: (r, i) => {
    const ratio = r.max_deflection > 0 ? i.L / r.max_deflection : Infinity;
    const where = i.support === "cantilever" ? "The free end drops" : offsetLoad(i) ? `It sags most ${fmt(r.x_peak)} m from the left support, by` : "The middle sags";
    const service = !Number.isFinite(ratio) ? "" : ratio >= 360
      ? ` That is span/${fmt(ratio, 3)}, stiffer than the common span/360 limit for floors.`
      : ` That is span/${fmt(ratio, 3)}, more flexible than the span/360 limit often used for floors, so it may feel bouncy even though it is strong enough.`;
    const verdict = r.safe
      ? `It carries the load with a safety factor of <b>${fixed(r.fos, 1)}</b>: the ${esc(r.material.name)} would only start to permanently bend at about ${fixed(r.fos, 1)}× this load.`
      : `It <b>fails</b>: the bending stress of ${fmt(r.max_stress / MPA)} MPa is above the ${fmt(r.material.Sy / MPA)} MPa yield strength of ${esc(r.material.name)}. Make the section deeper, shorten the span, or pick a stronger material.`;
    return `${verdict} ${where} <b>${fmt(r.max_deflection / MM)} mm</b>.${service} The beam weighs about ${fmt(r.mass)} kg.`;
  },
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = 520, x0 = cp ? 46 : 96, x1 = cp ? W - (i.support === "cantilever" ? 104 : 30) : 636;
    const sx = linear(0, i.L, x0, x1);
    const by = 112, amp = cp ? 32 : 42;
    const ymax = Math.max(...r.y.map(Math.abs)) || 1;
    const sy = (v) => by + (v / ymax) * amp;
    const ys = r.y;
    let s = "";
    // schematic
    s += `<text class="cap" x="${x0}" y="28">${cp ? "ELEVATION · δ EXAGGERATED" : "ELEVATION · DEFLECTION EXAGGERATED"}</text>`;
    s += `<path class="phantom" d="M${x0} ${by}H${x1}"/>`;
    s += `<path class="beam" d="${path(r.x, ys, sx, sy)}"/>`;
    s += `<path class="neutral" d="${path(r.x, ys, sx, sy)}"/>`;
    if (i.support === "cantilever") s += wall(x0, by - 34, by + 34);
    else s += pin(x0, by + 5) + roller(x1, by + 5) + groundH(x0 - 18, x0 + 18, by + 20) + groundH(x1 - 18, x1 + 18, by + 25);
    const near = (xv) => r.x.reduce((best, v, j) => (Math.abs(v - xv) < Math.abs(r.x[best] - xv) ? j : best), 0);
    const tipX = i.support === "cantilever" ? x1 : sx(r.a ?? i.L / 2);
    const tipIdx = i.support === "cantilever" ? r.x.length - 1 : near(r.a ?? i.L / 2);
    const peakIdx = near(r.x_peak ?? (i.support === "cantilever" ? i.L : i.L / 2));
    if (i.load_type === "point") {
      s += arrowDown(tipX, sy(ys[tipIdx]) - 6, 54, "load", 9);
      s += `<text class="lbl load-t" x="${tipX + (i.support === "cantilever" ? -12 : 12)}" y="${sy(ys[tipIdx]) - 46}" text-anchor="${i.support === "cantilever" ? "end" : "start"}">P = ${fmt(i.P)} N</text>`;
    } else {
      const n = cp ? 9 : 13;
      let top = "";
      for (let k = 0; k < n; k++) {
        const xv = (i.L * (k + 0.5)) / n;
        const j = Math.round((xv / i.L) * (r.x.length - 1));
        const yy = sy(ys[j]) - 6;
        s += arrowDown(sx(xv), yy, 26, "load thin", 6);
        top += `${k ? "L" : "M"}${sx(xv).toFixed(1)} ${(yy - 26).toFixed(1)}`;
      }
      s += `<path class="load-line" d="${top}"/>`;
      s += `<text class="lbl load-t" x="${x1}" y="${by - 52}" text-anchor="end">w = ${fmt(i.P / i.L)} N/m</text>`;
    }
    // delta marker
    const pk = sx(r.x[peakIdx]);
    const dx = i.support === "cantilever" ? x1 + 22 : pk + (pk < tipX - 4 ? -26 : 26);
    const dyv = sy(ys[peakIdx]);
    s += `<g class="res"><line x1="${dx}" y1="${by}" x2="${dx}" y2="${dyv}"/><path class="fill" d="M${dx} ${by}l-3 7h6Z M${dx} ${dyv}l-3 -7h6Z"/>` +
      `<text class="lbl" x="${dx + (dx < tipX ? -8 : 8)}" y="${(by + dyv) / 2 + 4}" text-anchor="${dx < tipX ? "end" : "start"}">δ ${fmt(r.max_deflection / MM)} mm</text></g>`;
    s += dim(x0, x1, by + 64, `L = ${fmt(i.L)} m`);

    // shear and moment strips
    const strip = (vals, top, h, label, unit, cls) => {
      const m = Math.max(...vals.map(Math.abs)) || 1;
      const yy = linear(-m, m, top + h, top);
      let g = `<text class="cap" x="${x0}" y="${top - 26}">${label}</text>`;
      g += `<line class="zero" x1="${x0}" x2="${x1}" y1="${yy(0)}" y2="${yy(0)}"/>`;
      g += `<path class="area ${cls}" d="${area(r.x, vals, sx, yy)}"/>`;
      g += `<path class="curve ${cls}" d="${path(r.x, vals, sx, yy)}"/>`;
      // annotate the extreme
      let k = 0;
      vals.forEach((v, j) => { if (Math.abs(v) > Math.abs(vals[k])) k = j; });
      const tx = sx(r.x[k]), ty = yy(vals[k]);
      const anchor = tx > x1 - (cp ? 50 : 80) ? "end" : tx < x0 + (cp ? 50 : 80) ? "start" : "middle";
      g += `<circle class="dot ${cls}" cx="${tx}" cy="${ty}" r="3"/>`;
      g += `<text class="lbl ${cls}-t" x="${tx + (anchor === "start" ? 8 : anchor === "end" ? -8 : 0)}" y="${vals[k] >= 0 ? ty - 9 : ty + 17}" text-anchor="${anchor}">${fmt(vals[k])} ${unit}</text>`;
      g += `<text class="tick" x="${x0 - 10}" y="${yy(0) + 4}" text-anchor="end">0</text>`;
      return g;
    };
    s += strip(r.V, 268, 70, cp ? "SHEAR V(x)" : "SHEAR FORCE  V(x)", "N", "v");
    s += strip(r.M, 408, 70, cp ? "MOMENT M(x)" : "BENDING MOMENT  M(x)", "N·m", "m");
    for (const t of sx.ticks(cp ? 4 : 5)) s += `<text class="tick" x="${sx(t)}" y="${H - 14}" text-anchor="middle">${fmt(t)} m</text>`;
    return svg(W, H, s, "Beam elevation with deflected shape, shear force and bending moment diagrams", cp);
  },
  code: (i, m) => {
    const fn = offsetLoad(i) ? "simply_supported_point_load" : { "cantilever.point": "cantilever_point_load", "cantilever.udl": "cantilever_udl", "simple.point": "simply_supported_center_load", "simple.udl": "simply_supported_udl" }[`${i.support}.${i.load_type}`];
    const loadKw = i.load_type === "udl" ? "total_load" : "load";
    const at = offsetLoad(i) ? `, position=${Number(((i.pos / 100) * i.L).toPrecision(6))}` : "";
    return `from mech_toolkit import beam_calculator

${sectionCode(i)}

beam = beam_calculator.${fn}(
    length=${i.L}, ${loadKw}=${i.P}${at},
    moment_of_inertia=I, section_modulus_c=c,
    material="${m(i.material)}",
)
print(beam.report())`;
  },
};

// ===================================================================== 02 STRESS

const stress = {
  id: "stress",
  title: "Stress",
  py: "stress_analysis",
  tagline: "Combine the stresses at one point and see if the material can take them.",
  fields: [
    { key: "sx", label: "Normal stress σx", type: "number", unit: "MPa", def: 80, min: -400, max: 400, step: 1 },
    { key: "sy", label: "Normal stress σy", type: "number", unit: "MPa", def: -20, min: -400, max: 400, step: 1 },
    { key: "txy", label: "Shear stress τxy", type: "number", unit: "MPa", def: 30, min: -300, max: 300, step: 1 },
    materialField("structural steel a36"),
  ],
  request: (i) => ({ name: "stress", args: { sx: i.sx * MPA, sy: i.sy * MPA, txy: i.txy * MPA, material: i.material } }),
  results: (r) => [
    { label: "Principal σ₁", value: fmt(r.sigma_1 / MPA), unit: "MPa", tone: "result" },
    { label: "Principal σ₂", value: fmt(r.sigma_2 / MPA), unit: "MPa", tone: "result" },
    { label: "Von Mises", value: fmt(r.von_mises / MPA), unit: "MPa" },
    statusCell(r.safe, r.fos, "Holds", "Yields"),
  ],
  reading: (r) => {
    const verdict = r.safe
      ? `The material holds with a safety factor of <b>${fixed(r.fos, 2)}</b>.`
      : `The material <b>yields</b>: ${fmt(r.von_mises / MPA)} MPa is above its ${fmt(r.material.Sy / MPA)} MPa yield strength.`;
    return `Rotate the element by <b>${fixed(r.theta_p, 1)}°</b> and the shear disappears, leaving pure pull of ${fmt(r.sigma_1 / MPA)} MPa and ${r.sigma_2 < 0 ? "push" : "pull"} of ${fmt(Math.abs(r.sigma_2) / MPA)} MPa. Von Mises rolls everything into one number, <b>${fmt(r.von_mises / MPA)} MPa</b>, to compare against the yield strength of ${esc(r.material.name)}. ${verdict} The more cautious Tresca check gives ${fmt(r.tresca / MPA)} MPa.`;
  },
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = cp ? 660 : 440;
    const s1 = r.sigma_1 / MPA, s2 = r.sigma_2 / MPA, c = r.center / MPA, R = r.tau_max / MPA;
    const lo = Math.min(s2, 0), hi = Math.max(s1, 0);
    const spanS = Math.max(hi - lo, 1), spanT = Math.max(2 * R, 1);
    const box = cp ? { x0: 34, y0: 50, x1: W - 34, y1: 370 } : { x0: 70, y0: 50, x1: 450, y1: 400 };
    const k = Math.min((box.x1 - box.x0) / (spanS * 1.25), (box.y1 - box.y0) / (spanT * 1.25));
    const midS = (lo + hi) / 2, cxp = (box.x0 + box.x1) / 2, cyp = (box.y0 + box.y1) / 2;
    const X = (v) => cxp + (v - midS) * k;
    const Y = (t) => cyp + t * k; // τ plotted positive downward (clockwise convention)
    let g = `<text class="cap" x="${box.x0}" y="26">MOHR'S CIRCLE · MPa</text>`;
    g += `<line class="axis" x1="${box.x0 - 10}" x2="${box.x1 + 10}" y1="${Y(0)}" y2="${Y(0)}"/>`;
    if (X(0) > box.x0 - 10 && X(0) < box.x1 + 10) g += `<line class="axis" x1="${X(0)}" x2="${X(0)}" y1="${box.y0 - 10}" y2="${box.y1 + 10}"/>`;
    g += `<text class="axis-label" x="${box.x1 + 14}" y="${Y(0) + 4}">σ</text><text class="axis-label" x="${X(0) + 8}" y="${box.y1 + 6}">τ</text>`;
    g += `<circle class="mohr" cx="${X(c)}" cy="${Y(0)}" r="${R * k}"/>`;
    // 2θp arc from X point to σ1
    const ax = X(i.sx), ay = Y(i.txy), bx = X(i.sy), byy = Y(-i.txy);
    const a0 = Math.atan2(ay - Y(0), ax - X(c));
    const ar = Math.min(28, R * k * 0.5);
    if (Math.abs(a0) > 0.02 && R * k > 20) {
      const sweep = a0 > 0 ? 0 : 1;
      g += `<path class="arc" d="M${X(c) + ar * Math.cos(a0)} ${Y(0) + ar * Math.sin(a0)}A${ar} ${ar} 0 0 ${sweep} ${X(c) + ar} ${Y(0)}"/>`;
      g += `<text class="lbl" x="${X(c) + ar + 6}" y="${Y(0) + (a0 > 0 ? 16 : -8)}">2θp</text>`;
    }
    g += `<line class="diam" x1="${ax}" y1="${ay}" x2="${bx}" y2="${byy}"/>`;
    g += `<circle class="pt load" cx="${ax}" cy="${ay}" r="4.5"/><circle class="pt load" cx="${bx}" cy="${byy}" r="4.5"/>`;
    g += `<text class="lbl load-t" x="${ax + 8}" y="${ay + (i.txy >= 0 ? 16 : -8)}">x (${fmt(i.sx)}, ${fmt(i.txy)})</text>`;
    g += `<text class="lbl load-t" x="${bx + 8}" y="${byy + (i.txy >= 0 ? -8 : 16)}">y (${fmt(i.sy)}, ${fmt(-i.txy)})</text>`;
    g += `<circle class="pt res" cx="${X(s1)}" cy="${Y(0)}" r="4"/><circle class="pt res" cx="${X(s2)}" cy="${Y(0)}" r="4"/>`;
    g += `<text class="lbl res-t" x="${X(s1) + 6}" y="${Y(0) + 18}">σ₁ ${fmt(s1)}</text><text class="lbl res-t" x="${X(s2) - 6}" y="${Y(0) + 18}" text-anchor="end">σ₂ ${fmt(s2)}</text>`;
    g += `<circle class="dot muted" cx="${X(c)}" cy="${Y(0)}" r="2"/>`;
    g += `<line class="dashed" x1="${X(c)}" y1="${Y(0)}" x2="${X(c)}" y2="${Y(-R)}"/><text class="lbl" x="${X(c) + 6}" y="${Y(-R) - 6}">τmax ${fmt(R)}</text>`;

    // principal element
    const ex = cp ? W / 2 : 585, ey = cp ? 520 : 215, half = 36;
    const th = -r.theta_p;
    const arrow = (len, compress, cls) => {
      const L = Math.min(48, 14 + Math.abs(len) * 0.12);
      return compress
        ? `<g class="${cls}"><line x1="${half + L + 6}" y1="0" x2="${half + 10}" y2="0"/><path class="fill" d="M${half + 3} 0l8 -4v8Z"/></g>`
        : `<g class="${cls}"><line x1="${half + 4}" y1="0" x2="${half + L}" y2="0"/><path class="fill" d="M${half + L + 7} 0l-8 -4v8Z"/></g>`;
    };
    g += cp ? `<text class="cap" x="${box.x0}" y="${ey - 104}">PRINCIPAL ELEMENT</text>` : `<text class="cap" x="${ex - 110}" y="26">PRINCIPAL ELEMENT</text>`;
    g += `<g transform="translate(${ex} ${ey})"><rect class="ghost" x="${-half}" y="${-half}" width="${half * 2}" height="${half * 2}"/>`;
    g += `<g transform="rotate(${th})"><rect class="element" x="${-half}" y="${-half}" width="${half * 2}" height="${half * 2}"/>`;
    for (const rot of [0, 180]) g += `<g transform="rotate(${rot})">${arrow(s1, s1 < 0, "res")}</g>`;
    for (const rot of [90, 270]) g += `<g transform="rotate(${rot})">${arrow(s2, s2 < 0, "res")}</g>`;
    g += `</g><text class="lbl" x="0" y="${half + 92}" text-anchor="middle">rotated ${fixed(r.theta_p, 1)}°</text></g>`;
    g += `<text class="lbl" x="${ex}" y="${ey + half + 112}" text-anchor="middle" class="muted">→ pull  ← push</text>`;
    return svg(W, H, g, "Mohr's circle and the principal stress element", cp);
  },
  code: (i, m) => `from mech_toolkit import stress_analysis, materials_database

sx, sy, txy = ${i.sx}e6, ${i.sy}e6, ${i.txy}e6        # Pa

p = stress_analysis.principal_stresses(sx, sy, txy)
vm = stress_analysis.von_mises_stress(sx, sy, txy)

steel = materials_database.get_material("${m(i.material)}")
fos = stress_analysis.factor_of_safety(steel.yield_strength, vm)

print(p.sigma_1 / 1e6, p.sigma_2 / 1e6, p.angle_principal_deg)
print(f"von Mises {vm/1e6:.1f} MPa, factor of safety {fos:.2f}")`,
};

// ===================================================================== 03 GEARS

const gears = {
  id: "gears",
  title: "Gears",
  py: "gear_ratio",
  tagline: "Trade speed for torque through a chain of gears, stage by stage.",
  fields: [
    { key: "stages", label: "Stages", type: "stages", def: [[18, 54], [16, 48]] },
    { key: "rpm", label: "Input speed", type: "number", unit: "rpm", def: 1750, min: 10, max: 10000, step: 10 },
    { key: "torque", label: "Input torque", type: "number", unit: "N·m", def: 4.5, min: 0.1, max: 500, step: 0.1 },
    { key: "eff", label: "Efficiency per mesh", type: "number", unit: "%", def: 97, min: 50, max: 100, step: 0.5 },
    { key: "module", label: "Gear module", type: "number", unit: "mm", def: 2, min: 0.5, max: 10, step: 0.25 },
  ],
  request: (i) => ({ name: "gears", args: { stages: i.stages, rpm: i.rpm, torque: i.torque, efficiency: i.eff / 100, module: i.module } }),
  results: (r) => [
    { label: "Overall ratio", value: fixed(r.overall_ratio, 2), unit: ": 1", tone: "result" },
    { label: "Output speed", value: fmt(r.output_rpm), unit: "rpm", tone: "result" },
    { label: "Output torque", value: fmt(r.output_torque), unit: "N·m", tone: "result" },
    { label: "Power lost", value: fmt(r.power_in - r.power_out), unit: "W", sub: `${fixed(r.overall_efficiency * 100, 1)}% efficient` },
  ],
  reading: (r, i) =>
    `The motor's ${fmt(i.rpm)} rpm comes out at <b>${fmt(r.output_rpm)} rpm</b>, ${fixed(r.overall_ratio, 1)}× slower, and in exchange the torque grows from ${fmt(i.torque)} to <b>${fmt(r.output_torque)} N·m</b>. ` +
    `It would be a clean ${fixed(r.overall_ratio, 1)}× if gears were perfect, but each mesh loses ${fixed(100 - i.eff, 1)}%, so ${i.stages.length} stage${i.stages.length > 1 ? "s" : ""} turn ${fmt(r.power_in - r.power_out)} W into heat. ` +
    `With a ${fmt(i.module)} mm module, the first pair sits ${fmt(r.stages[0].center_distance)} mm apart.`,
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const st = i.stages;
    // Phones: stage ratios stacked above the gears, shaft speeds in a table
    // below, so nothing has to share a 400-unit width with its neighbours.
    const topPad = cp ? 44 + st.length * 18 : 0;
    const gearH = cp ? 210 : 250;
    const tableTop = topPad + gearH + 34;
    const W = cp ? COMPACT_W : 720, H = cp ? tableTop + 30 + (st.length + 1) * 22 : 380;
    // layout in "module units": shaft k at x_k
    const xs = [0];
    st.forEach(([a, b]) => xs.push(xs[xs.length - 1] + (a + b) / 2));
    const radii = xs.map((_, k) => Math.max(k > 0 ? st[k - 1][1] / 2 : 0, k < st.length ? st[k][0] / 2 : 0) + 1);
    const left = -radii[0], right = xs[xs.length - 1] + radii[radii.length - 1];
    const maxR = Math.max(...radii);
    const m = cp
      ? Math.min((W - 24) / (right - left), (gearH - 40) / (2 * maxR))
      : Math.min((W - 80) / (right - left), (H - 130) / (2 * maxR));
    const ox = (W - (right - left) * m) / 2 - left * m, oy = cp ? topPad + gearH / 2 : 170;
    const period0 = 6; // seconds per input-shaft revolution, for display
    let g = "";
    const anim = ctx.motion;
    const shaftGear = (cx, z, phase, dir, period, cls) => {
      const rot = anim
        ? `<animateTransform attributeName="transform" type="rotate" from="0 ${cx} ${oy}" to="${dir * 360} ${cx} ${oy}" dur="${period.toFixed(3)}s" repeatCount="indefinite"/>`
        : "";
      const rp = (m * z) / 2;
      return `<g>${rot}<g transform="rotate(${phase} ${cx} ${oy})"><path class="gear ${cls}" d="${gearPath(cx, oy, z, m)}"/>` +
        `<circle class="pitch" cx="${cx}" cy="${oy}" r="${rp}"/></g></g>`;
    };
    const periodOf = (k) => period0 * (r.shafts[k].rpm ? i.rpm / r.shafts[k].rpm : 1);
    const dirOf = (k) => (k % 2 === 0 ? 1 : -1);
    // one plane per stage; later stages are drawn in front, as in a real compound reducer
    st.forEach(([a, b], s) => {
      const plane = s % 2 ? "p1" : "p0";
      g += `<g class="plane ${plane}">`;
      g += shaftGear(ox + xs[s] * m, a, 0, dirOf(s), periodOf(s), `driver ${plane}`);
      g += shaftGear(ox + xs[s + 1] * m, b, 180 - 180 / b, dirOf(s + 1), periodOf(s + 1), `driven ${plane}`);
      g += `</g>`;
    });
    const shaftName = (k) => (k === 0 ? "IN" : k === st.length ? "OUT" : cp ? `S${k}` : `SHAFT ${k}`);
    for (let k = 0; k < xs.length; k++) {
      const cx = ox + xs[k] * m;
      const rs = Math.max(3, m * 1.6);
      g += `<circle class="shaft" cx="${cx}" cy="${oy}" r="${rs}"/>`;
      if (cp) {
        // a short tag under each shaft; the numbers live in the table
        g += `<line class="leader" x1="${cx}" x2="${cx}" y1="${oy + rs + 4}" y2="${topPad + gearH - 16}"/>` +
          `<text class="cap" x="${cx}" y="${topPad + gearH - 2}" text-anchor="middle">${shaftName(k)}</text>`;
        continue;
      }
      g += `<g class="shaft-label"><text class="cap" x="${cx}" y="${H - 64}" text-anchor="middle">${shaftName(k)}</text>` +
        `<text class="val" x="${cx}" y="${H - 42}" text-anchor="middle">${fmt(r.shafts[k].rpm)} rpm</text>` +
        `<text class="val sub" x="${cx}" y="${H - 22}" text-anchor="middle">${fmt(r.shafts[k].torque)} N·m</text></g>`;
      g += `<line class="leader" x1="${cx}" x2="${cx}" y1="${oy + rs + 4}" y2="${H - 84}"/>`;
    }
    if (cp) {
      g += `<text class="cap" x="12" y="22">${anim ? "SPEEDS TO SCALE · " : ""}${st.length} STAGE${st.length > 1 ? "S" : ""}</text>`;
      st.forEach(([a, b], k) => {
        g += `<text class="lbl" x="12" y="${46 + k * 18}">${k + 1}  ${a}T → ${b}T</text>` +
          `<text class="lbl" x="${W - 12}" y="${46 + k * 18}" text-anchor="end">${fixed(b / a, 2)} : 1</text>`;
      });
      const cols = [12, 96, W - 12];
      g += `<line class="grid" x1="12" x2="${W - 12}" y1="${tableTop + 8}" y2="${tableTop + 8}"/>`;
      g += `<text class="cap" x="${cols[0]}" y="${tableTop}">SHAFT</text><text class="cap" x="${cols[1]}" y="${tableTop}">SPEED</text>` +
        `<text class="cap" x="${cols[2]}" y="${tableTop}" text-anchor="end">TORQUE</text>`;
      r.shafts.forEach((sh, k) => {
        const y = tableTop + 30 + k * 22;
        g += `<text class="cap" x="${cols[0]}" y="${y}">${shaftName(k)}</text>` +
          `<text class="val" x="${cols[1]}" y="${y}">${fmt(sh.rpm)} rpm</text>` +
          `<text class="val sub" x="${cols[2]}" y="${y}" text-anchor="end">${fmt(sh.torque)} N·m</text>`;
      });
      return svg(W, H, g, "Gear train with the speed and torque of each shaft", true);
    }
    st.forEach(([a, b], k) => {
      const cx = ox + ((xs[k] + xs[k + 1]) / 2) * m;
      g += `<text class="lbl" x="${cx}" y="34" text-anchor="middle">${a}T → ${b}T · ${fixed(b / a, 2)}:1</text>`;
    });
    g += `<text class="cap" x="20" y="34">${anim ? "SPEEDS TO SCALE" : ""}</text>`;
    return svg(W, H, g, "Gear train, each shaft labelled with speed and torque");
  },
  code: (i) => `from mech_toolkit.gear_ratio import GearStage, GearTrain

train = GearTrain([
${i.stages.map(([a, b]) => `    GearStage(driver_teeth=${a}, driven_teeth=${b}),`).join("\n")}
])

print(train.report(
    input_speed_rpm=${i.rpm},
    input_torque=${i.torque},
    efficiency_per_stage=${i.eff / 100},
))`,
};

// ===================================================================== 04 THERMAL

const thermal = {
  id: "thermal",
  title: "Thermal",
  py: "thermodynamics",
  tagline: "What heat does to parts: they grow, they push, and heat leaks through walls.",
  fields: [
    { key: "mode", label: "Problem", type: "seg", def: "expansion", options: [["expansion", "Expansion"], ["heat", "Heat loss"]] },
    { ...materialField("aluminum 6061-t6"), when: (i) => i.mode === "expansion" },
    { key: "L", label: "Bar length", type: "number", unit: "m", def: 1, min: 0.05, max: 50, step: 0.05, when: (i) => i.mode === "expansion" },
    { key: "dT", label: "Temperature change", type: "number", unit: "°C", def: 60, min: -150, max: 400, step: 1, when: (i) => i.mode === "expansion" },
    { key: "k", label: "Conductivity k", type: "number", unit: "W/m·K", def: 0.8, min: 0.02, max: 400, step: 0.01, when: (i) => i.mode === "heat", hint: "brick ≈ 0.8, concrete ≈ 1.4, fibreglass ≈ 0.04, steel ≈ 50" },
    { key: "t", label: "Wall thickness", type: "number", unit: "mm", def: 200, min: 1, max: 1000, step: 1, when: (i) => i.mode === "heat" },
    { key: "A", label: "Wall area", type: "number", unit: "m²", def: 10, min: 0.1, max: 500, step: 0.1, when: (i) => i.mode === "heat" },
    { key: "dTw", label: "Inside − outside", type: "number", unit: "°C", def: 20, min: 1, max: 200, step: 1, when: (i) => i.mode === "heat" },
    { key: "h", label: "Outside air h", type: "number", unit: "W/m²·K", def: 10, min: 0, max: 200, step: 1, when: (i) => i.mode === "heat", hint: "still air ≈ 5–10, windy ≈ 25+" },
  ],
  request: (i) => i.mode === "heat"
    ? { name: "thermal", args: { mode: "heat", k: i.k, A: i.A, t: i.t * MM, dT: i.dTw, h: i.h } }
    : { name: "thermal", args: { mode: "expansion", material: i.material, L: i.L, dT: i.dT } },
  results: (r, i) => r.mode === "heat"
    ? [
      { label: "Heat loss", value: fmt(r.q), unit: "W", tone: "result" },
      { label: "Heat flux", value: fmt(r.flux), unit: "W/m²", tone: "result" },
      { label: "Wall resistance", value: fmt(r.R_cond), unit: "K/W" },
      { label: "Air film share", value: fixed((r.R_conv / r.R_total) * 100, 0), unit: "%", sub: "of total resistance" },
    ]
    : [
      { label: "Free growth ΔL", value: fmt(r.dL / MM), unit: "mm", tone: "result" },
      { label: "Clamped stress", value: fmt(r.stress / MPA), unit: "MPa", tone: "result" },
      { label: "Yields at ΔT", value: fmt(r.dT_yield), unit: "°C", sub: "if clamped" },
      statusCell(r.safe, r.fos, "Holds", "Yields"),
    ],
  reading: (r, i) => r.mode === "heat"
    ? `About <b>${fmt(r.q)} W</b> leaks through the wall, roughly ${fmt(r.q * 24 / 1000)} kWh a day. The wall itself takes ${fmt(r.dT_wall)} °C of the ${fmt(i.dTw)} °C drop and the thin layer of outside air takes ${fmt(r.dT_film)} °C. ` +
      (r.R_conv > 0 ? `Ignoring that air layer would overestimate the loss as ${fmt(r.q_wall_only)} W, which is why the two resistances are added in series.` : `With no air film, the wall is the only resistance.`)
    : `Left free, the ${fmt(i.L)} m ${esc(r.material.name)} bar ${i.dT >= 0 ? "grows" : "shrinks"} by <b>${fmt(Math.abs(r.dL) / MM)} mm</b>. Clamped between rigid walls it can't, so it ${i.dT >= 0 ? "pushes" : "pulls"} on them with a stress of <b>${fmt(r.stress / MPA)} MPa</b>, whatever its length. ` +
      (r.safe ? `That is under yield. It would take a ${fmt(r.dT_yield)} °C swing to permanently deform it.` : `That is past yield, so the bar would permanently deform. Leave room for it to move, like an expansion joint.`),
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = 420;
    if (r.mode === "heat") {
      // Geometry for each width: wall position, profile ends, resistor network.
      const G = cp
        ? { wx0: 170, wx1: 226, top: 64, bot: 300, pL: 16, pR: W - 12, air: 288, wave: 12, arrowL: 70, net: [50, 96, 176, 224, 304, 348], resW: 80 }
        : { wx0: 250, wx1: 360, top: 70, bot: 330, pL: 60, pR: 680, air: 530, wave: 20, arrowL: 70, net: [120, 220, 310, 400, 490, 600], resW: 90 };
      const { wx0, wx1, top, bot } = G;
      const Tin = i.dTw, total = i.dTw;
      const ty = linear(0, total, bot - 20, top + 20);
      let g = cp
        ? `<text class="cap" x="16" y="22">SECTION THROUGH WALL</text><text class="cap" x="16" y="38">°C ABOVE OUTSIDE AIR</text>`
        : `<text class="cap" x="40" y="34">SECTION THROUGH WALL · TEMPERATURE ABOVE OUTSIDE AIR</text>`;
      g += `<rect class="slab" x="${wx0}" y="${top}" width="${wx1 - wx0}" height="${bot - top}"/>`;
      let hl = "";
      for (let y = top - (wx1 - wx0); y < bot; y += 12) hl += `M${wx0} ${y + (wx1 - wx0)}L${wx1} ${y}`;
      g += `<defs><clipPath id="wall-clip"><rect x="${wx0}" y="${top}" width="${wx1 - wx0}" height="${bot - top}"/></clipPath></defs>` +
        `<path class="hatch" fill="none" clip-path="url(#wall-clip)" d="${hl}"/>`;
      g += `<rect class="slab-edge" x="${wx0}" y="${top}" width="${wx1 - wx0}" height="${bot - top}"/>`;
      // profile: inside (flat) -> wall (linear) -> air film (curved) -> ambient
      const Tw = r.dT_film; // outer wall surface temperature above ambient
      const k = cp ? 0.6 : 1;
      let d = `M${G.pL} ${ty(Tin)}H${wx0}L${wx1} ${ty(Tw)}`;
      d += `C${wx1 + 40 * k} ${ty(Tw * 0.15)} ${wx1 + 70 * k} ${ty(0)} ${wx1 + 140 * k} ${ty(0)}H${G.pR}`;
      g += `<path class="curve hot" d="${d}"/>`;
      g += `<text class="lbl hot-t" x="${G.pL + 4}" y="${ty(Tin) - 10}">inside +${fmt(Tin)} °C</text>`;
      g += `<text class="lbl" x="${wx1 + 10}" y="${ty(Tw) - 8}">surface +${fmt(Tw)} °C</text>`;
      g += `<text class="lbl" x="${G.pR - 10}" y="${ty(0) - 10}" text-anchor="end">outside air</text>`;
      const w = G.wave;
      for (let n = 0; n < 4; n++) g += `<path class="air" d="M${G.air} ${top + 50 + n * 60}c${w} -10 ${2 * w} 10 ${3 * w} 0s${2 * w} 10 ${3 * w} 0"/>`;
      // heat flow arrows
      for (let n = 0; n < 3; n++) {
        const y = top + 80 + n * 70;
        g += `<g class="load"><line x1="${wx0 - G.arrowL}" y1="${y}" x2="${wx0 - 14}" y2="${y}"/><path class="fill" d="M${wx0 - 6} ${y}l-9 -4v8Z"/></g>`;
      }
      g += `<text class="lbl load-t" x="${wx0 - G.arrowL - 2}" y="${top + 60}">q = ${fmt(r.q)} W</text>`;
      g += dim(wx0, wx1, bot + 26, `${fmt(i.t)} mm`);
      // resistor network
      const ny = H - 30, [n0, n1, n2, n3, n4, n5] = G.net;
      const res = (x, rw, label) => {
        let z = `M${x} ${ny}`;
        for (let q = 0; q < 6; q++) z += `l${rw / 12} ${q % 2 ? 7 : -7}l${rw / 12} ${q % 2 ? -7 : 7}`;
        return `<path class="resistor" d="${z}"/><text class="lbl" x="${x + rw / 2}" y="${ny - 14}" text-anchor="middle">${label}</text>`;
      };
      g += `<line class="wire" x1="${n0}" x2="${n1}" y1="${ny}" y2="${ny}"/>` + res(n1, G.resW, `R wall ${fmt(r.R_cond)}`) +
        `<line class="wire" x1="${n2}" x2="${n3}" y1="${ny}" y2="${ny}"/>` + res(n3, G.resW, `R air ${fmt(r.R_conv)}`) +
        `<line class="wire" x1="${n4}" x2="${n5}" y1="${ny}" y2="${ny}"/>` +
        `<text class="cap" x="${n0 - 8}" y="${ny + 4}" text-anchor="end">T in</text><text class="cap" x="${n5 + 8}" y="${ny + 4}">T out</text>`;
      return svg(W, H, g, "Temperature profile through a wall and its thermal resistance network", cp);
    }
    const x0 = cp ? 24 : 110, len = cp ? 296 : 440, h = 34; // leaves room for the drawn growth (≤ 22 % of len)
    const strain = r.dL / i.L;
    const exag = Math.min(0.22 / Math.max(Math.abs(strain), 1e-9), 4000);
    const grow = strain * exag * len;
    const heat = i.dT >= 0 ? "hot" : "cold";
    let g = `<text class="cap" x="${x0}" y="34">FREE TO MOVE</text>`;
    const y1 = 70;
    g += wall(x0, y1 - 18, y1 + h + 18);
    g += `<rect class="bar-ghost" x="${x0}" y="${y1}" width="${len}" height="${h}"/>`;
    g += `<rect class="bar ${heat}" x="${x0}" y="${y1}" width="${Math.max(10, len + grow)}" height="${h}"/>`;
    // on phones the growth label sits under the bar's end, kept inside the frame
    g += cp
      ? dim(x0 + len, x0 + len + grow, y1 + h + 26, "", "dim res") +
        `<text class="lbl res-t" x="${Math.min(x0 + len + grow, W - 8)}" y="${y1 + h + 46}" text-anchor="end">ΔL ${fmt(Math.abs(r.dL) / MM)} mm</text>`
      : dim(x0 + len, x0 + len + grow, y1 + h + 26, `ΔL ${fmt(Math.abs(r.dL) / MM)} mm`, "dim res");
    g += `<text class="lbl muted" x="${x0 + 8}" y="${y1 + h / 2 + 4}">${esc(r.material.name)} · ${fmt(i.L)} m</text>`;
    const y2 = 230;
    g += `<text class="cap" x="${x0}" y="${y2 - 36}">${cp ? "CLAMPED BETWEEN WALLS" : "CLAMPED BETWEEN RIGID WALLS"}</text>`;
    g += wall(x0, y2 - 18, y2 + h + 18) + wall(x0 + len, y2 - 18, y2 + h + 18, "right");
    g += `<rect class="bar ${heat} stressed" x="${x0}" y="${y2}" width="${len}" height="${h}"/>`;
    const push = i.dT >= 0;
    for (const [x, dir] of [[x0 + (cp ? 20 : 30), push ? -1 : 1], [x0 + len - (cp ? 20 : 30), push ? 1 : -1]]) {
      g += `<g class="res"><line x1="${x}" y1="${y2 + h / 2}" x2="${x + dir * 22}" y2="${y2 + h / 2}"/><path class="fill" d="M${x + dir * 29} ${y2 + h / 2}l${-dir * 8} -4v8Z"/></g>`;
    }
    g += `<text class="lbl res-t" x="${x0 + len / 2}" y="${y2 + h / 2 + 4}" text-anchor="middle">σ = ${fmt(r.stress / MPA)} MPa ${cp ? (push ? "push" : "pull") : push ? "compression" : "tension"}</text>`;
    // stress vs ΔT mini chart
    const cx0 = x0, cx1 = x0 + len, cy0 = 320, cy1 = 392;
    const dmax = Math.max(r.dT_yield * 1.15, Math.abs(i.dT) * 1.1);
    const sxx = linear(0, dmax, cx0, cx1), syy = linear(0, r.material.Sy / MPA * 1.15, cy1, cy0);
    g += `<text class="cap" x="${cx0}" y="${cy0 - 12}">CLAMPED STRESS VS |ΔT|</text>`;
    g += `<path class="axis" d="M${cx0} ${cy0}V${cy1}H${cx1}"/>`;
    g += `<line class="yield" x1="${cx0}" x2="${cx1}" y1="${syy(r.material.Sy / MPA)}" y2="${syy(r.material.Sy / MPA)}"/><text class="lbl" x="${cx0 + 6}" y="${syy(r.material.Sy / MPA) - 6}">yield ${fmt(r.material.Sy / MPA)} MPa</text>`;
    g += `<line class="curve res" x1="${sxx(0)}" y1="${syy(0)}" x2="${sxx(dmax)}" y2="${syy((r.material.E * r.material.alpha * dmax) / MPA)}"/>`;
    g += `<circle class="pt res" cx="${sxx(Math.abs(i.dT))}" cy="${syy(r.stress / MPA)}" r="4"/>`;
    g += `<text class="tick" x="${cx1}" y="${cy1 + 16}" text-anchor="end">${fmt(dmax)} °C</text><text class="tick" x="${cx0}" y="${cy1 + 16}">0</text>`;
    g += `<text class="cap" x="${W - (cp ? 12 : 24)}" y="34" text-anchor="end">${cp ? "" : "GROWTH SHOWN "}×${fmt(exag, 2)}</text>`;
    return svg(W, H, g, "A bar expanding freely, and the same bar clamped between walls", cp);
  },
  code: (i, m) => i.mode === "heat"
    ? `from mech_toolkit import thermodynamics as th

k, A, t, dT, h = ${i.k}, ${i.A}, ${i.t * MM}, ${i.dTw}, ${i.h}

R_wall = th.thermal_resistance_conduction(t, k, A)
R_air = th.thermal_resistance_convection(h, A)
q = dT / (R_wall + R_air)

print(f"Heat loss {q:.0f} W")`
    : `from mech_toolkit import thermodynamics as th, materials_database

mat = materials_database.get_material("${m(i.material)}")

dL = th.linear_thermal_expansion(${i.L}, mat.thermal_expansion, ${i.dT})
stress = th.thermal_stress(mat.thermal_expansion, mat.elastic_modulus, ${Math.abs(i.dT)})

print(f"Free growth {dL*1000:.2f} mm, clamped stress {stress/1e6:.1f} MPa")`,
};

// ===================================================================== 05 BEARINGS

const bearings = {
  id: "bearings",
  title: "Bearings",
  py: "bearing_life",
  tagline: "How long a bearing lasts at a given load and speed, and which one to buy.",
  fields: [
    { key: "type", label: "Bearing type", type: "seg", def: "ball", options: [["ball", "Ball"], ["roller", "Roller"]] },
    { key: "C", label: "Catalogue rating C", type: "number", unit: "kN", def: 14, min: 1, max: 500, step: 0.1, hint: "the dynamic load rating printed in the bearing catalogue" },
    { key: "P", label: "Load on bearing P", type: "number", unit: "kN", def: 2, min: 0.05, max: 300, step: 0.05 },
    { key: "rpm", label: "Shaft speed", type: "number", unit: "rpm", def: 1800, min: 1, max: 30000, step: 10 },
    { key: "target", label: "Life you need", type: "number", unit: "h", def: 20000, min: 100, max: 200000, step: 100, hint: "≈ 20,000 h for machines used 8 h a day" },
  ],
  request: (i) => ({ name: "bearing", args: { C: i.C * KN, P: i.P * KN, type: i.type, rpm: i.rpm, target_hours: i.target } }),
  results: (r) => [
    { label: "L10 life", value: fmt(r.l10_hours), unit: "h", tone: "result" },
    { label: "Revolutions", value: fmt(r.l10_rev), unit: "million", tone: "result" },
    { label: "Rating needed", value: fmt(r.required_C / KN), unit: "kN", sub: "for your target" },
    { label: "Target", value: r.meets_target ? "Met" : "Short", status: r.meets_target ? "Lasts" : "Too short", tone: r.meets_target ? "ok" : "bad" },
  ],
  reading: (r, i) =>
    `90% of bearings like this will still be running after <b>${fmt(r.l10_hours)} hours</b>, that's about ${fmt(r.years_8h, 2)} years of single-shift work or ${fmt(r.years_24h, 2)} years non-stop. ` +
    (r.meets_target
      ? `That clears your ${fmt(i.target)} h target. `
      : `That falls short of your ${fmt(i.target)} h target, so pick a bearing with a rating of at least <b>${fmt(r.required_C / KN)} kN</b>. `) +
    `Life drops with load to the power ${r.exponent === 3 ? "3" : "10/3"}, so doubling the load cuts life to ${fmt(100 / 2 ** r.exponent, 2)}%.`,
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = cp ? 450 : 430, box = cp ? [62, 92, W - 16, 380] : [86, 70, 680, 370];
    const Ps = r.curve_P.map((p) => p / KN), hs = r.curve_h;
    const yMin = Math.min(...hs, i.target) * 0.6, yMax = Math.max(...hs, i.target) * 1.6;
    const x = log(Ps[0], Ps[Ps.length - 1], box[0], box[2]);
    const y = log(yMin, yMax, box[3], box[1]);
    let g = frame({ x, y, box, xLabel: "load on bearing P (kN)", yLabel: "L10 LIFE (HOURS)", yFmt: (v) => fmt(v), xTicks: logTicksFine(Ps[0], Ps[Ps.length - 1]) });
    g += `<path class="curve res" d="${path(Ps, hs, x, y)}"/>`;
    g += `<line class="target" x1="${box[0]}" x2="${box[2]}" y1="${y(i.target)}" y2="${y(i.target)}"/>`;
    g += `<text class="lbl load-t" x="${box[2]}" y="${y(i.target) + (cp ? 16 : -8)}" text-anchor="end">target ${fmt(i.target)} h</text>`;
    const px = x(i.P), py = y(r.l10_hours);
    g += `<line class="dashed" x1="${px}" x2="${px}" y1="${py}" y2="${box[3]}"/><line class="dashed" x1="${box[0]}" x2="${px}" y1="${py}" y2="${py}"/>`;
    g += `<circle class="pt res" cx="${px}" cy="${py}" r="5"/>`;
    const pRight = px > box[2] - (cp ? 150 : 200);
    g += `<text class="lbl res-t" x="${px + (pRight ? -10 : 10)}" y="${py - 10}" text-anchor="${pRight ? "end" : "start"}">${fmt(r.l10_hours)} h at ${fmt(i.P)} kN</text>`;
    // where the curve crosses the target
    const Pcross = (i.C) / Math.pow((i.target * i.rpm * 60) / 1e6, 1 / r.exponent);
    if (Pcross > Ps[0] && Pcross < Ps[Ps.length - 1]) {
      g += `<circle class="pt load" cx="${x(Pcross)}" cy="${y(i.target)}" r="3.5"/>`;
      g += `<text class="lbl" x="${x(Pcross) + 8}" y="${y(i.target) - 8}" text-anchor="start">max ${fmt(Pcross)} kN for target</text>`;
    }
    const cap1 = i.type === "ball" ? "BALL BEARING · L10 = (C/P)³" : "ROLLER BEARING · L10 = (C/P)^10/3", cap2 = `C = ${fmt(i.C)} kN · ${fmt(i.rpm)} rpm`;
    g += cp ? `<text class="cap" x="${box[0]}" y="22">${cap1}</text><text class="cap" x="${box[0]}" y="38">${cap2}</text>`
      : `<text class="cap" x="${box[0]}" y="26">${cap1} · ${cap2}</text>`;
    return svg(W, H, g, "Bearing life against load, on log scales", cp);
  },
  code: (i) => `from mech_toolkit import bearing_life

life = bearing_life.bearing_l10_life(
    dynamic_load_rating=${i.C * KN}, equivalent_load=${i.P * KN},
    bearing_type="${i.type}", speed_rpm=${i.rpm},
)
print(f"L10: {life.l10_hours:,.0f} hours")

# The catalogue rating needed to last ${i.target} h:
target_rev = ${i.target} * ${i.rpm} * 60 / 1e6
print(bearing_life.required_dynamic_load_rating(${i.P * KN}, target_rev, "${i.type}"))`,
};

function logTicksFine(a, b) {
  const out = [];
  for (let e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++)
    for (const m of [1, 2, 5]) { const t = m * 10 ** e; if (t >= a * 0.999 && t <= b * 1.001) out.push(t); }
  return out;
}

// ===================================================================== 06 BUCKLING

const END_LABELS = { "pinned-pinned": "Pinned both ends", "fixed-free": "Fixed base, free top", "fixed-pinned": "Fixed base, pinned top", "fixed-fixed": "Fixed both ends" };

const buckling = {
  id: "buckling",
  title: "Buckling",
  py: "column_buckling",
  tagline: "Will a column bow sideways and collapse before the material itself gives out?",
  fields: [
    { key: "end", label: "End supports", type: "select", def: "pinned-pinned", options: Object.entries(END_LABELS) },
    { key: "L", label: "Column length", type: "number", unit: "m", def: 1.5, min: 0.1, max: 12, step: 0.05 },
    { key: "P", label: "Applied load", type: "number", unit: "kN", def: 20, min: 0, max: 2000, step: 0.5 },
    ...sectionFields.map((f) => ({ ...f, def: { section: "circle", b: 30, h: 40, d: 30, do: 48, di: 40 }[f.key] ?? f.def })),
    materialField("structural steel a36"),
  ],
  request: (i) => ({ name: "buckling", args: { L: i.L, end: i.end, P: i.P * KN, material: i.material, ...sectionArgs(i) } }),
  results: (r) => [
    { label: "Critical load", value: fmt(r.critical_load / KN), unit: "kN", tone: "result" },
    { label: "Slenderness KL/r", value: fmt(r.slenderness), unit: "", tone: "result", sub: `transition ${fmt(r.transition)}` },
    { label: "Method", value: r.method === "euler" ? "Euler" : "Johnson", unit: "", sub: r.method === "euler" ? "long, slender" : "short, stocky" },
    r.fos === null ? { label: "Safety factor", value: "—", sub: "add a load" } : statusCell(r.safe, r.fos, "Stands", "Buckles"),
  ],
  reading: (r, i) => {
    const kind = r.method === "euler"
      ? `It is slender (KL/r ${fmt(r.slenderness)} is above the ${fmt(r.transition)} transition), so it fails by bowing sideways. The Euler formula applies, and the material's strength barely matters, only its stiffness.`
      : `It is fairly stocky (KL/r ${fmt(r.slenderness)} is below the ${fmt(r.transition)} transition), so Euler would overestimate its strength. The Johnson formula takes over, because here yielding and buckling interact.`;
    const verdict = r.fos === null ? "" : r.safe
      ? ` Under ${fmt(i.P)} kN it stands with a safety factor of <b>${fixed(r.fos, 2)}</b>.`
      : ` Under ${fmt(i.P)} kN it <b>buckles</b>. Use a shorter or thicker column, or fix the ends.`;
    return `The column can carry <b>${fmt(r.critical_load / KN)} kN</b> before it collapses. ${kind}${verdict}`;
  },
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = 430, box = cp ? [52, 70, W - 74, 370] : [86, 70, 560, 370];
    const Sy = r.material.Sy / MPA;
    const sMax = r.curve_s[r.curve_s.length - 1];
    const x = linear(0, sMax, box[0], box[2]);
    const y = linear(0, Sy * 1.15, box[3], box[1]);
    const clip = (v) => (v === null ? null : Math.min(v / MPA, Sy * 1.15));
    const eul = r.curve_euler.map(clip), joh = r.curve_johnson.map(clip);
    const eulG = r.curve_s.map((s, k) => (s >= r.transition ? eul[k] : null));
    const eulNG = r.curve_s.map((s, k) => (s <= r.transition * 1.02 ? eul[k] : null));
    let g = frame({ x, y, box, xLabel: cp ? "KL/r" : "slenderness KL/r", yLabel: "CRITICAL STRESS (MPa)", xTicks: cp ? x.ticks(4) : undefined });
    g += `<line class="yield" x1="${box[0]}" x2="${box[2]}" y1="${y(Sy)}" y2="${y(Sy)}"/><text class="lbl" x="${box[2]}" y="${y(Sy) - 6}" text-anchor="end">yield ${fmt(Sy)}</text>`;
    g += `<path class="curve faint" d="${path(r.curve_s, eulNG, x, y)}"/>`;
    g += `<path class="curve res" d="${path(r.curve_s, eulG, x, y)}"/>`;
    g += `<path class="curve res2" d="${path(r.curve_s, joh, x, y)}"/>`;
    g += `<line class="dashed" x1="${x(r.transition)}" x2="${x(r.transition)}" y1="${box[1]}" y2="${box[3]}"/>`;
    g += `<text class="lbl" x="${x(r.transition) + 6}" y="${box[1] + 12}">transition ${fmt(r.transition)}</text>`;
    g += `<text class="lbl res2-t" x="${x(r.transition * 0.35)}" y="${y(Sy * 0.97) + 26}" text-anchor="middle">Johnson</text>`;
    const eLabelS = [r.transition * 1.3, sMax * 0.92].sort((p, q) => Math.abs(q - r.slenderness) - Math.abs(p - r.slenderness))[0];
    g += `<text class="lbl res-t" x="${x(eLabelS) + 8}" y="${y(Math.PI ** 2 * r.material.E / eLabelS ** 2 / MPA) - 8}">Euler</text>`;
    const px = x(r.slenderness), py = y(Math.min(r.critical_stress / MPA, Sy * 1.15));
    const flip = cp && px > box[0] + (box[2] - box[0]) * 0.55;
    g += `<circle class="pt res" cx="${px}" cy="${py}" r="5"/><text class="lbl res-t" x="${px + (flip ? -9 : 9)}" y="${py - 9}" text-anchor="${flip ? "end" : "start"}">fails at ${fmt(r.critical_stress / MPA)} MPa</text>`;
    if (r.applied_stress) {
      const ay = y(Math.min(r.applied_stress / MPA, Sy * 1.15));
      g += `<line class="load" x1="${px}" x2="${px}" y1="${ay}" y2="${box[3]}"/>`;
      g += `<circle class="pt load" cx="${px}" cy="${ay}" r="4"/><text class="lbl load-t" x="${px + (flip ? -9 : 9)}" y="${ay + 14}" text-anchor="${flip ? "end" : "start"}">applied ${fmt(r.applied_stress / MPA)} MPa</text>`;
    }
    // mode shape inset
    const gx = cp ? W - 30 : 640, gy0 = 80, gy1 = 330, a = cp ? 18 : 26;
    const shapes = {
      "pinned-pinned": (s) => Math.sin(Math.PI * s),
      "fixed-free": (s) => 1 - Math.cos((Math.PI * s) / 2),
      "fixed-fixed": (s) => (1 - Math.cos(2 * Math.PI * s)) / 2,
      "fixed-pinned": (s) => (s * s * (1 - s)) / (4 / 27),
    };
    const f = shapes[i.end];
    let d = "";
    for (let k = 0; k <= 40; k++) { const s = k / 40; d += `${k ? "L" : "M"}${(gx + a * f(s)).toFixed(1)} ${(gy1 - (gy1 - gy0) * s).toFixed(1)}`; }
    g += `<text class="cap" x="${cp ? W - 8 : gx}" y="34" text-anchor="${cp ? "end" : "middle"}">${cp ? `K = ${fmt(r.K)}` : `MODE SHAPE · K = ${fmt(r.K)}`}</text>`;
    g += `<line class="phantom" x1="${gx}" x2="${gx}" y1="${gy0}" y2="${gy1}"/><path class="beam thin" d="${d}"/>`;
    const fixedBase = i.end.startsWith("fixed");
    g += fixedBase ? groundH(gx - 20, gx + 20, gy1) : pin(gx, gy1) + groundH(gx - 16, gx + 16, gy1 + 14);
    if (i.end === "fixed-fixed") g += `<g transform="rotate(180 ${gx} ${gy0})">${groundH(gx - 20, gx + 20, gy0)}</g>`;
    if (i.end === "pinned-pinned" || i.end === "fixed-pinned") g += `<circle class="hinge" cx="${gx}" cy="${gy0}" r="4"/><line class="support-line" x1="${gx - 14}" x2="${gx + 14}" y1="${gy0 - 6}" y2="${gy0 - 6}"/>`;
    g += arrowDown(gx + (i.end === "fixed-free" ? a : 0), gy0 - 10, 34, "load", 8);
    return svg(W, H, g, "Euler and Johnson buckling curves with this column marked", cp);
  },
  code: (i, m) => `from mech_toolkit import column_buckling, beam_calculator
import math

${i.section === "rect" ? `A = ${i.b * MM} * ${i.h * MM}\nI = ${i.h * MM} * ${i.b * MM}**3 / 12          # weak axis` : i.section === "circle" ? `A = math.pi * ${i.d * MM}**2 / 4\nI, _ = beam_calculator.circular_section(${i.d * MM})` : `A = math.pi * (${i.do * MM}**2 - ${i.di * MM}**2) / 4\nI, _ = beam_calculator.hollow_circular_section(${i.do * MM}, ${i.di * MM})`}

col = column_buckling.column_critical_load(
    length=${i.L}, area=A, moment_of_inertia=I,
    material="${m(i.material)}",
    end_condition="${i.end}", applied_load=${i.P * KN},
)
print(col.report())`,
};

// ===================================================================== 09 FATIGUE

const steelOnly = (i) => i.material.includes("steel");
const FINISHES = [["ground", "Ground"], ["machined", "Machined / cold-drawn"], ["hot-rolled", "Hot-rolled"], ["as-forged", "As-forged"]];
const CRITERIA = [["goodman", "Goodman"], ["gerber", "Gerber"], ["asme-elliptic", "ASME elliptic"], ["soderberg", "Soderberg"]];
const CRIT_NAME = Object.fromEntries(CRITERIA);
const RELIABILITY = [["0.5", "50 % (mean)"], ["0.9", "90 %"], ["0.99", "99 %"], ["0.999", "99.9 %"]];

/** Cycles as words: 437,514 -> "440,000 cycles" style, kept to 2 significant figures. */
const cycles = (n) => (n === null ? "∞" : n >= 1e9 ? fmt(n, 2) : Number(n.toPrecision(2)).toLocaleString("en-US"));

/** A rough sense of time for N cycles at a given rate. */
function lifeTime(n, perMin) {
  if (n === null) return "";
  const min = n / perMin;
  if (min < 120) return `${fmt(min, 2)} minutes`;
  if (min < 60 * 48) return `${fmt(min / 60, 2)} hours`;
  if (min < 60 * 24 * 730) return `${fmt(min / 1440, 2)} days`;
  return `${fmt(min / 525600, 2)} years`;
}

const fatigueMod = {
  id: "fatigue",
  title: "Fatigue",
  py: "fatigue",
  tagline: "Will a part survive a load that goes up and down millions of times?",
  fields: [
    { key: "smax", label: "Max stress", type: "number", unit: "MPa", def: 150, min: -400, max: 800, step: 1 },
    { key: "smin", label: "Min stress", type: "number", unit: "MPa", def: -30, min: -800, max: 400, step: 1, hint: "nominal stress, before the notch factor" },
    { key: "kf", label: "Notch factor Kf", type: "number", unit: "", def: 1.6, min: 1, max: 4, step: 0.05, hint: "1 for a smooth part; 1.5 to 2.5 at a shoulder, groove or hole" },
    { key: "load_type", label: "Loading", type: "seg", def: "bending", options: [["bending", "Bending"], ["axial", "Axial"], ["torsion", "Torsion"]] },
    { key: "d", label: "Part diameter", type: "number", unit: "mm", def: 25, min: 3, max: 250, step: 1, when: (i) => i.load_type !== "axial" },
    materialField("aisi 1045 steel"),
    { key: "spec", label: "Fatigue strength Sf′", type: "number", unit: "MPa", def: 96.5, min: 5, max: 1000, step: 0.5, when: (i) => !steelOnly(i), hint: "only steels have a true endurance limit; enter a measured value (6061-T6: 96.5 MPa at 5×10⁸ cycles)" },
    { key: "finish", label: "Surface finish", type: "select", def: "machined", options: FINISHES },
    { key: "reliability", label: "Reliability", type: "select", def: "0.5", options: RELIABILITY },
    { key: "criterion", label: "Failure line", type: "select", def: "goodman", options: CRITERIA },
  ],
  request: (i) => ({ name: "fatigue", args: {
    smax: i.smax * MPA, smin: i.smin * MPA, kf: i.kf, load_type: i.load_type, d: i.load_type === "axial" ? null : i.d * MM,
    material: i.material, specimen_se: i.spec * MPA, finish: i.finish, reliability: Number(i.reliability), criterion: i.criterion } }),
  results: (r) => {
    const holds = r.nf === null || r.nf >= 1;
    return [
      { label: "Fatigue safety factor", value: r.nf === null ? "∞" : fixed(r.nf, 2), unit: "", tone: holds ? "ok" : "bad", status: holds ? "Holds" : "Cracks" },
      { label: "Life", value: r.infinite ? "∞" : cycles(r.life), unit: r.infinite ? "" : "cycles", tone: "result", sub: r.infinite ? "below the endurance limit" : r.life < 1e3 ? "low-cycle, outside the S-N fit" : "on the S-N line" },
      { label: "Endurance limit Se", value: fmt(r.se / MPA), unit: "MPa", tone: "result", sub: `${fixed((r.se / r.marin.se_prime) * 100, 0)} % of the lab value` },
      { ...statusCell(r.ny === null || r.ny >= 1, r.ny, "No yield", "Yields"), label: "First-cycle yield" },
    ];
  },
  reading: (r, i) => {
    const m = r.marin;
    const knock = [["surface", m.ka], ["size", m.kb], ["loading", m.kc], ["reliability", m.ke]].filter(([, k]) => k < 0.995)
      .sort((a, b) => a[1] - b[1]).map(([n, k]) => `${n} ×${fixed(k, 2)}`).join(", ");
    const steel = r.material.category === "Steel";
    const se = (steel
      ? `A polished lab specimen of ${esc(r.material.name)} lasts forever below ${fmt(r.marin.se_prime / MPA)} MPa.`
      : `${esc(r.material.name)} has no true endurance limit, so the ${fmt(r.marin.se_prime / MPA)} MPa fatigue strength you entered stands in for one and the life is indicative only.`) +
      ` This part only gets <b>${fmt(r.se / MPA)} MPa</b>${knock ? ` after the real-world corrections (${knock})` : ""}.`;
    const kf = i.kf > 1 ? ` The notch multiplies the stress by ${fixed(i.kf, 2)}, so the metal at its root sees ${fmt(r.sa / MPA)} MPa alternating on top of ${fmt(r.sm / MPA)} MPa mean.` : ` The metal sees ${fmt(r.sa / MPA)} MPa alternating on top of ${fmt(r.sm / MPA)} MPa mean.`;
    let verdict;
    if (r.ny !== null && r.ny < 1) verdict = ` It <b>yields on the first cycle</b>: the peak stress of ${fmt((r.sa + Math.abs(r.sm)) / MPA)} MPa is above the ${fmt(r.sy / MPA)} MPa yield strength${r.infinite ? "" : `, and even if it didn't, it would crack after about ${cycles(r.life)} cycles`}.`;
    else if (r.nf === null || r.nf >= 1) verdict = ` On the ${CRIT_NAME[r.criterion]} line it has a fatigue safety factor of <b>${fixed(r.nf, 2)}</b>: it should never crack, and the load could rise ${fixed(r.nf, 2)}× before it would.`;
    else verdict = ` It will <b>crack after about ${cycles(r.life)} cycles</b>, which is ${lifeTime(r.life, 1000)} at 1000 rpm. Smooth out the notch, polish the surface, or bring the alternating stress down.`;
    const spread = r.others ? ` The other lines give ${CRITERIA.filter(([c]) => c !== r.criterion).map(([c, n]) => `${n} ${r.others[c] === null ? "∞" : fixed(r.others[c], 2)}`).join(", ")}.` : "";
    return se + kf + verdict + spread;
  },
  viz: (r, i, ctx = {}) => {
    // Phones: the legend gets its own row, both charts span the 400-unit
    // width and the labels drop their long-hand words.
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = cp ? 610 : 560;
    const sut = r.sut / MPA, sy = r.sy / MPA, se = r.se / MPA, sa = r.sa / MPA, sm = r.sm / MPA;
    const xMin = Math.min(0, sm * 1.25), xMax = Math.max(sut, sm) * 1.06;
    const yMax = Math.max(se * 1.45, sa * 1.25);
    const box = cp ? [46, 84, W - 14, 352] : [84, 70, 690, 322];
    const x = linear(xMin, xMax, box[0], box[2]), y = linear(0, yMax, box[3], box[1]);
    let g = `<defs><clipPath id="haigh-clip"><rect x="${box[0]}" y="${box[1]}" width="${box[2] - box[0]}" height="${box[3] - box[1]}"/></clipPath></defs>`;
    g += `<text class="cap" x="${box[0]}" y="22">HAIGH DIAGRAM · MPa</text>`;
    // legend
    const lgY = cp ? 44 : 18;
    const lg = (lx, cls, text) => `<line class="${cls}" x1="${lx}" x2="${lx + 18}" y1="${lgY}" y2="${lgY}"/><text class="tick" x="${lx + 24}" y="${lgY + 3.5}">${text}</text>`;
    const lgx = cp ? [box[0], box[0] + 128, box[0] + 238] : [290, 440, 560];
    g += lg(lgx[0], "curve res", CRIT_NAME[r.criterion].toLowerCase()) + lg(lgx[1], "curve faint", "others") + lg(lgx[2], "yield", "yield");
    g += frame({ x, y, box, xLabel: "mean stress σm", yLabel: "ALTERNATING σa" });
    const sel = r.envelopes[r.criterion];
    const em = sel.m.map((v) => v / MPA), ea = sel.a.map((v) => v / MPA);
    let body = "";
    // safe region under the chosen line (and the flat Se shelf for compressive means)
    let safe = `M${x(xMin)} ${y(0)}L${x(xMin)} ${y(se)}L${x(0)} ${y(se)}`;
    em.forEach((m, k) => (safe += `L${x(m).toFixed(1)} ${y(ea[k]).toFixed(1)}`));
    body += `<path class="area m" d="${safe}L${x(em[em.length - 1])} ${y(0)}Z"/>`;
    for (const [c, name] of CRITERIA) {
      if (c === r.criterion) continue;
      const e = r.envelopes[c];
      body += `<path class="curve faint" d="${path(e.m.map((v) => v / MPA), e.a.map((v) => v / MPA), x, y)}"><title>${name}</title></path>`;
    }
    // Langer first-cycle yield line, clipped to the chart
    body += `<path class="yield" style="fill:none" d="M${x(Math.max(xMin, -sy))} ${y(sy + Math.max(xMin, -sy))}L${x(0)} ${y(sy)}L${x(sy)} ${y(0)}"/>`;
    body += `<path class="curve res" d="M${x(xMin)} ${y(se)}H${x(0)}${path(em, ea, x, y).replace(/^M/, "L")}"/>`;
    g += `<g clip-path="url(#haigh-clip)">${body}</g>`;
    g += `<text class="lbl res-t" x="${x(0) + 6}" y="${y(se) - 7}">Se ${fmt(se)}</text>`;
    g += `<text class="tick" x="${x(sut)}" y="${box[3] - 7}" text-anchor="middle">Sut</text>`;
    g += `<text class="tick" x="${x(sy)}" y="${box[3] - 7}" text-anchor="middle" style="fill:var(--bad)">Sy</text>`;
    // load line from the origin through the operating point to failure
    const n = r.nf;
    if (n !== null && sa > 0) {
      const fm = sm * n, fa = sa * n;
      if (fa <= yMax && fm <= xMax && fm >= xMin) {
        g += `<line class="dashed" x1="${x(0)}" y1="${y(0)}" x2="${x(fm)}" y2="${y(fa)}"/>`;
        g += `<circle class="pt res" cx="${x(fm)}" cy="${y(fa)}" r="4"/>`;
        const right = x(fm) < box[2] - (cp ? 110 : 150);
        g += `<text class="lbl res-t" x="${x(fm) + (right ? 10 : -10)}" y="${y(fa) - 9}" text-anchor="${right ? "start" : "end"}">fails at ${fixed(n, 2)}×${cp ? "" : " this load"}</text>`;
      }
    }
    const px = x(sm), py = y(Math.min(sa, yMax));
    g += `<circle class="pt load" cx="${px}" cy="${py}" r="5.5"/>`;
    const lr = px < box[2] - (cp ? 120 : 170);
    g += `<text class="lbl load-t" x="${px + (lr ? 11 : -11)}" y="${py + 17}" text-anchor="${lr ? "start" : "end"}">${cp ? "" : "this part · "}σa ${fmt(sa)} · σm ${fmt(sm)}</text>`;

    // S-N line
    const sb = cp ? [46, 444, W - 14, 556] : [84, 414, 690, 520];
    const nx = log(1e3, 1e9, sb[0], sb[2]);
    const fs = r.sn_s.length ? r.sn_s[0] / MPA : se * 1.6;
    const srev = r.srev === null ? Infinity : r.srev / MPA;
    const sTop = Math.max(fs, Math.min(srev, fs * 1.3)) * 1.08;
    const ny = linear(0, sTop, sb[3], sb[1]);
    g += `<text class="cap" x="${sb[0]}" y="${sb[1] - 32}">${cp ? "S-N LINE · σrev (MPa) vs CYCLES" : "S-N LINE · FULLY REVERSED STRESS (MPa) vs CYCLES TO FAILURE"}</text>`;
    g += frame({ x: nx, y: ny, box: sb, xLabel: "cycles N", yLabel: "", xFmt: (v) => `10${["³", "⁴", "⁵", "⁶", "⁷", "⁸", "⁹"][Math.round(Math.log10(v)) - 3]}`, yTicks: niceTicksFew(0, sTop) });
    if (r.sn_s.length) {
      const sx = r.sn_n.concat([1e9]), sv = r.sn_s.map((v) => v / MPA).concat([se]);
      g += `<path class="curve res" d="${path(sx, sv, nx, ny)}"/>`;
      g += `<text class="lbl res-t" x="${nx(1e6) + 8}" y="${ny(se) - 7}">${cp ? "Se" : "endurance limit"} ${fmt(se)}</text>`;
    }
    if (Number.isFinite(srev) && srev > 0) {
      const yy = ny(Math.min(srev, sTop));
      const lifeN = r.infinite ? 1e9 : Math.max(1e3, Math.min(r.life, 1e9));
      g += `<line class="load" x1="${sb[0]}" x2="${nx(lifeN)}" y1="${yy}" y2="${yy}" style="stroke-width:1.2;stroke-dasharray:5 4"/>`;
      if (!r.infinite) {
        g += `<line class="load" x1="${nx(lifeN)}" x2="${nx(lifeN)}" y1="${yy}" y2="${sb[3]}" style="stroke-width:1.2;stroke-dasharray:5 4"/>`;
        g += `<circle class="pt load" cx="${nx(lifeN)}" cy="${yy}" r="4.5"/>`;
      }
      const tx = r.infinite ? sb[2] : nx(lifeN);
      const anchor = r.infinite || tx > sb[2] - (cp ? 220 : 160) ? "end" : "start";
      const below = r.infinite || srev < se * 1.25;
      g += `<text class="lbl load-t" x="${tx + (anchor === "start" ? 9 : -4)}" y="${below ? yy + 16 : yy - 8}" text-anchor="${anchor}">${r.infinite ? "σrev " + fmt(srev) + " MPa · infinite life" : "σrev " + fmt(srev) + " MPa · " + cycles(r.life) + " cycles"}</text>`;
    }
    return svg(W, H, `<g class="halo">${g}</g>`, "Haigh fatigue diagram with the failure lines and this part's operating point, and the S-N line with its predicted life", cp);
  },
  code: (i, m) => `from mech_toolkit import fatigue

r = fatigue.fatigue_analysis(
    max_stress=${Math.round(i.smax * MPA)}, min_stress=${Math.round(i.smin * MPA)},   # Pa
    material="${m(i.material)}", finish="${i.finish}",
    load_type="${i.load_type}",${i.load_type === "axial" ? "" : ` diameter=${i.d * MM},`}
    kf=${i.kf}, reliability=${i.reliability}, criterion="${i.criterion}",${steelOnly(i) ? "" : `\n    specimen_endurance_limit=${Math.round(i.spec * MPA)},`}
)
print(r.report())`,
};

function niceTicksFew(lo, hi) {
  const t = linear(lo, hi, 0, 1).ticks(3);
  return t;
}

// ===================================================================== 10 SHAFTS

const shaftsMod = {
  id: "shafts",
  title: "Shafts",
  py: "shafts",
  tagline: "Size a spinning shaft so it won't crack, won't yield, and won't whirl.",
  fields: [
    { key: "Ma", label: "Bending moment M", type: "number", unit: "N·m", def: 150, min: 0, max: 5000, step: 1, hint: "at the critical section; a spinning shaft sees it fully reversed" },
    { key: "Tm", label: "Torque T", type: "number", unit: "N·m", def: 120, min: 0, max: 5000, step: 1, hint: "steady torque transmitted" },
    { key: "d", label: "Diameter d", type: "number", unit: "mm", def: 35, min: 5, max: 200, step: 0.5 },
    { key: "kf", label: "Notch factor Kf (bending)", type: "number", unit: "", def: 1.7, min: 1, max: 4, step: 0.05, hint: "shoulder fillet ≈ 1.7, keyseat ≈ 2.1, retaining-ring groove ≈ 4" },
    { key: "kfs", label: "Notch factor Kfs (torsion)", type: "number", unit: "", def: 1.5, min: 1, max: 4, step: 0.05 },
    { key: "n_target", label: "Target safety factor", type: "number", unit: "", def: 2, min: 1, max: 5, step: 0.1 },
    { key: "material", label: "Material", type: "select", options: "steels", def: "aisi 1045 steel" },
    { key: "finish", label: "Surface finish", type: "select", def: "machined", options: FINISHES },
    { key: "reliability", label: "Reliability", type: "select", def: "0.99", options: RELIABILITY },
    { key: "criterion", label: "Failure line", type: "select", def: "goodman", options: CRITERIA },
    { key: "rpm", label: "Running speed", type: "number", unit: "rpm", def: 1750, min: 10, max: 30000, step: 10 },
    { key: "L", label: "Bearing span", type: "number", unit: "mm", def: 600, min: 50, max: 3000, step: 5 },
    { key: "mass", label: "Gear / pulley mass", type: "number", unit: "kg", def: 8, min: 0, max: 200, step: 0.5 },
    { key: "x", label: "Gear position", type: "number", unit: "% of span", def: 40, min: 5, max: 95, step: 1 },
  ],
  request: (i) => ({ name: "shaft", args: {
    Ma: i.Ma, Tm: i.Tm, d: i.d * MM, kf: i.kf, kfs: i.kfs, n_target: i.n_target, material: i.material,
    finish: i.finish, reliability: Number(i.reliability), criterion: i.criterion,
    rpm: i.rpm, L: i.L * MM, mass: i.mass, x: i.x / 100 } }),
  results: (r, i) => {
    const n = Math.min(r.nf ?? Infinity, r.ny ?? Infinity);
    const ok = n >= i.n_target, safe = n >= 1;
    return [
      { label: "Safety factor", value: Number.isFinite(n) ? fixed(n, 2) : "∞", unit: "", tone: ok ? "ok" : safe ? "warn" : "bad", status: ok ? "Meets target" : safe ? "Below target" : "Fails" },
      { label: "Smallest diameter", value: fmt(r.d_min / MM), unit: "mm", tone: "result", sub: `for n = ${fixed(i.n_target, 1)}, ${CRIT_NAME[r.criterion]}` },
      { label: "First critical speed", value: fmt(r.crit_rpm), unit: "rpm", sub: `running at ${fixed(r.speed_ratio * 100, 0)} % of it` },
      { label: "Twist over the span", value: fixed(r.twist_deg, 2), unit: "°", sub: `${fmt(r.power / 1e3)} kW transmitted` },
    ];
  },
  reading: (r, i) => {
    const n = Math.min(r.nf ?? Infinity, r.ny ?? Infinity);
    const by = r.nf <= r.ny ? "fatigue" : "yield";
    const fit = n >= i.n_target
      ? `At Ø${fmt(i.d)} mm the shaft has a safety factor of <b>${fixed(n, 2)}</b> (set by ${by}), above your target of ${fixed(i.n_target, 1)}. It could go down to <b>Ø${fmt(r.d_min / MM)} mm</b> and still meet it.`
      : `At Ø${fmt(i.d)} mm the safety factor is only <b>${fixed(n, 2)}</b> (set by ${by}). Go up to at least <b>Ø${fmt(r.d_min / MM)} mm</b>, ease the notch, or pick a stronger steel.`;
    const why = ` Every revolution flips the bending stress from +${fmt(r.sa / MPA)} to −${fmt(r.sa / MPA)} MPa (von Mises, with Kf), while the torque adds a steady ${fmt(r.sm / MPA)} MPa. The steel's endurance limit at this size is ${fmt(r.se / MPA)} MPa.`;
    const crit = r.speed_ratio < 0.5
      ? ` Whirl is no concern: ${fmt(i.rpm)} rpm is well under the first critical speed of ${fmt(r.crit_rpm)} rpm.`
      : r.speed_ratio < 0.8
        ? ` Watch the speed: ${fmt(i.rpm)} rpm is ${fixed(r.speed_ratio * 100, 0)} % of the ${fmt(r.crit_rpm)} rpm critical speed. Designers usually keep below about half.`
        : ` <b>Danger:</b> ${fmt(i.rpm)} rpm is ${fixed(r.speed_ratio * 100, 0)} % of the first critical speed (${fmt(r.crit_rpm)} rpm), where the shaft whirls violently. Stiffen it (bigger diameter, shorter span) or move the gear toward a bearing.`;
    return fit + why + crit;
  },
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = cp ? 620 : 600;
    // ---- elevation: shaft between bearings with the gear
    const x0 = cp ? 84 : 120, x1 = cp ? W - 44 : 600, cy = 92, L = i.L;
    const sx = linear(0, L, x0, x1);
    const rad = 8 + Math.min(12, i.d / 12);
    const gx = sx((i.x / 100) * L);
    let g = `<text class="cap" x="${cp ? 12 : x0 - 60}" y="24">ELEVATION · NOT TO SCALE</text>`;
    g += `<line class="phantom" x1="${x0 - (cp ? 44 : 50)}" x2="${x1 + (cp ? 40 : 50)}" y1="${cy}" y2="${cy}"/>`;
    g += `<rect class="shaft-body" x="${x0 - 36}" y="${cy - rad}" width="${x1 - x0 + 72}" height="${rad * 2}"/>`;
    // shoulder near the gear (where Kf applies)
    const sh = rad * 1.25;
    g += `<rect class="shaft-body" x="${gx - 34}" y="${cy - sh}" width="68" height="${sh * 2}"/>`;
    if (i.mass > 0) {
      const gr = Math.max(sh + 14, Math.min(54, sh + 6 + Math.sqrt(i.mass) * 9));
      g += `<rect class="gear-body" x="${gx - 16}" y="${cy - gr}" width="32" height="${gr * 2}"/>`;
      g += `<text class="lbl" x="${gx}" y="${cy - gr - 10}" text-anchor="middle">${fmt(i.mass)} kg</text>`;
    }
    for (const bx of [x0, x1]) {
      g += `<rect class="bearing" x="${bx - 10}" y="${cy - rad - 9}" width="20" height="9"/><rect class="bearing" x="${bx - 10}" y="${cy + rad}" width="20" height="9"/>`;
      g += groundH(bx - 18, bx + 18, cy + rad + 22);
      g += `<line class="support-line" x1="${bx}" x2="${bx}" y1="${cy + rad + 9}" y2="${cy + rad + 22}"/>`;
    }
    // torque arrow at the left end
    const tx = x0 - 52;
    g += `<path class="load-line" d="M${tx + 4} ${cy - rad - 8} A ${rad + 10} ${rad + 10} 0 0 0 ${tx + 4} ${cy + rad + 8}"/><path class="fill-load" d="M${tx + 12} ${cy + rad + 8}l-9 -5v10Z"/>`;
    // phones have no room left of the arrow, so the torque reads under it
    g += cp
      ? `<text class="lbl load-t" x="12" y="${cy + rad + 44}">T ${fmt(i.Tm)} N·m</text>`
      : `<text class="lbl load-t" x="${tx - 14}" y="${cy + 4}" text-anchor="end">T ${fmt(i.Tm)} N·m</text>`;
    const dside = gx + 48 + 60 > W ? -1 : 1; // diameter callout flips left near the right edge
    const dxl = gx + dside * 48;
    g += `<g class="dim res"><line x1="${dxl}" y1="${cy - rad}" x2="${dxl}" y2="${cy + rad}"/><path class="fill" d="M${dxl} ${cy - rad}l-3 6h6Z M${dxl} ${cy + rad}l-3 -6h6Z"/></g>`;
    g += `<text class="lbl res-t" x="${dxl + dside * 8}" y="${cy + 4}" text-anchor="${dside > 0 ? "start" : "end"}">Ø${fmt(i.d)}</text>`;
    g += dim(x0, x1, cy + rad + 52, `span ${fmt(L)} mm`);

    // ---- n vs d chart
    const box = cp ? [44, 240, W - 14, 474] : [84, 232, 690, 470];
    const ds = r.curve_d.map((v) => v / MM);
    const nTop = Math.max(i.n_target * 1.8, 3);
    const x = linear(ds[0], ds[ds.length - 1], box[0], box[2]);
    const y = linear(0, nTop, box[3], box[1]);
    const clip = (v) => (v === null ? nTop * 2 : Math.min(v, nTop * 2));
    let body = "";
    g += `<text class="cap" x="${box[0]}" y="${box[1] - 34}">${cp ? "SAFETY FACTOR vs DIAMETER" : "SAFETY FACTOR vs DIAMETER · Se RE-EVALUATED AT EACH SIZE"}</text>`;
    g += frame({ x, y, box, xLabel: "diameter (mm)", yLabel: cp ? "n" : "SAFETY FACTOR n", yTicks: linear(0, nTop, 0, 1).ticks(4) });
    // fail band below n = 1
    g += `<rect class="fail-band" x="${box[0]}" y="${y(1)}" width="${box[2] - box[0]}" height="${box[3] - y(1)}"/>`;
    g += `<text class="tick" x="${box[2] - 6}" y="${y(1) + 14}" text-anchor="end">fails below n = 1</text>`;
    for (const [c, name] of CRITERIA) {
      if (c === r.criterion) continue;
      body += `<path class="curve faint" d="${path(ds, r.curves[c].map(clip), x, y)}"><title>${name}</title></path>`;
    }
    body += `<path class="yield" style="fill:none" d="${path(ds, r.curve_yield.map(clip), x, y)}"/>`;
    body += `<path class="curve res" d="${path(ds, r.curves[r.criterion].map(clip), x, y)}"/>`;
    g += `<defs><clipPath id="shaft-clip"><rect x="${box[0]}" y="${box[1]}" width="${box[2] - box[0]}" height="${box[3] - box[1]}"/></clipPath></defs><g clip-path="url(#shaft-clip)">${body}</g>`;
    // label each line where it leaves the top of the chart
    const exitX = (vals) => { const k = vals.findIndex((v) => v !== null && v >= nTop); return k < 0 ? null : ds[k]; };
    const xy = exitX(r.curve_yield), xc = exitX(r.curves[r.criterion]);
    if (xy !== null) g += `<text class="lbl" x="${x(xy) - 6}" y="${box[1] + 14}" text-anchor="end" style="fill:var(--bad)">yield</text>`;
    if (xc !== null) g += `<text class="lbl res-t" x="${x(xc) + 6}" y="${box[1] + 14}">${CRIT_NAME[r.criterion]}</text>`;
    // target line and minimum diameter
    g += `<line class="load" x1="${box[0]}" x2="${box[2]}" y1="${y(i.n_target)}" y2="${y(i.n_target)}" style="stroke-width:1.2;stroke-dasharray:5 4"/>`;
    g += `<text class="lbl load-t" x="${box[0] + 6}" y="${y(i.n_target) - 7}">target n = ${fixed(i.n_target, 1)}</text>`;
    const dm = r.d_min / MM;
    g += `<line class="dashed" x1="${x(dm)}" x2="${x(dm)}" y1="${y(i.n_target)}" y2="${box[3]}"/>`;
    g += `<circle class="pt load" cx="${x(dm)}" cy="${y(i.n_target)}" r="4.5"/>`;
    g += `<text class="lbl load-t" x="${x(dm) - 6}" y="${box[3] - 8}" text-anchor="end">min Ø${fmt(dm)}</text>`;
    // this design
    const nHere = Math.min(r.nf ?? Infinity, r.ny ?? Infinity);
    const px = x(i.d), py = y(Math.min(r.nf ?? nTop, nTop * 0.97));
    g += `<circle class="pt res" cx="${px}" cy="${py}" r="5.5"/>`;
    const right = px < box[2] - (cp ? 110 : 150);
    g += `<text class="lbl res-t" x="${px + (right ? 10 : -10)}" y="${py - 9}" text-anchor="${right ? "start" : "end"}">Ø${fmt(i.d)} · n ${Number.isFinite(nHere) ? fixed(nHere, 2) : "∞"}</text>`;

    // ---- speed strip
    const s0 = cp ? 44 : 84, s1 = cp ? W - 14 : 690, syy = cp ? 580 : 560;
    g += `<text class="cap" x="${s0}" y="${syy - 36}">${cp ? "RUNNING vs CRITICAL SPEED" : "RUNNING SPEED vs FIRST CRITICAL SPEED"}</text>`;
    const sMax = Math.max(r.crit_rpm * 1.15, i.rpm * 1.1);
    const ss = linear(0, sMax, s0, s1);
    g += `<rect class="speed-warn" x="${ss(r.crit_rpm * 0.5)}" y="${syy - 5}" width="${ss(r.crit_rpm) - ss(r.crit_rpm * 0.5)}" height="10"/>`;
    g += `<line class="axis" x1="${s0}" x2="${s1}" y1="${syy}" y2="${syy}"/>`;
    g += `<line class="yield" x1="${ss(r.crit_rpm)}" x2="${ss(r.crit_rpm)}" y1="${syy - 12}" y2="${syy + 12}" style="stroke-dasharray:none;stroke-width:1.5"/>`;
    const cAnchor = ss(r.crit_rpm) > s1 - 64 ? "end" : "middle";
    g += `<text class="tick" x="${ss(r.crit_rpm) + (cAnchor === "end" ? 6 : 0)}" y="${syy + 24}" text-anchor="${cAnchor}" style="fill:var(--bad)">critical ${fmt(r.crit_rpm)} rpm</text>`;
    g += `<path class="fill-load" d="M${ss(i.rpm)} ${syy - 6}l-5 -9h10Z"/>`;
    g += `<text class="lbl load-t" x="${ss(i.rpm)}" y="${syy - 19}" text-anchor="${ss(i.rpm) > s1 - 80 ? "end" : ss(i.rpm) < s0 + 80 ? "start" : "middle"}">running ${fmt(i.rpm)} rpm</text>`;
    g += `<text class="tick" x="${s0}" y="${syy + 24}">0</text>`;
    return svg(W, H, `<g class="halo">${g}</g>`, "Shaft elevation, safety factor against diameter for each fatigue criterion, and running speed against the first critical speed", cp);
  },
  code: (i, m) => `from mech_toolkit import shafts

kw = dict(material="${m(i.material)}", Kf=${i.kf}, Kfs=${i.kfs},
          finish="${i.finish}", reliability=${i.reliability}, criterion="${i.criterion}")

check = shafts.shaft_analysis(${i.d * MM}, Ma=${i.Ma}, Tm=${i.Tm}, **kw)
print(check.report())

best = shafts.design_shaft(Ma=${i.Ma}, Tm=${i.Tm}, n=${i.n_target}, **kw)
print(f"smallest diameter: {best.diameter*1e3:.1f} mm")
${i.mass > 0 ? `
cs = shafts.critical_speed(${i.L * MM}, ${i.d * MM}, "${m(i.material)}",
                           positions=[${((i.x / 100) * i.L * MM).toFixed(4)}], masses=[${i.mass}])
print(f"first critical speed: {cs.rpm:.0f} rpm")` : `
print(shafts.critical_speed(${i.L * MM}, ${i.d * MM}, "${m(i.material)}").rpm)`}`,
};

// ===================================================================== 07 MATERIALS

const PROPS = {
  rho: { label: "Density", unit: "kg/m³", k: 1 },
  E: { label: "Stiffness E", unit: "GPa", k: 1e9 },
  Sy: { label: "Yield strength", unit: "MPa", k: 1e6 },
  Su: { label: "Ultimate strength", unit: "MPa", k: 1e6 },
  alpha: { label: "Thermal expansion", unit: "µm/m·K", k: 1e-6 },
  specific_stiffness: { label: "Stiffness / weight", unit: "MN·m/kg", k: 1e6 },
  specific_strength: { label: "Strength / weight", unit: "kN·m/kg", k: 1e3 },
};
const propOpts = Object.entries(PROPS).map(([k, v]) => [k, v.label]);

const materials = {
  id: "materials",
  title: "Materials",
  py: "materials_database",
  tagline: "Compare the materials every other module draws from, and pick the right one.",
  fields: [
    { key: "x", label: "Horizontal axis", type: "select", def: "rho", options: propOpts },
    { key: "y", label: "Vertical axis", type: "select", def: "Sy", options: propOpts },
    materialField("aluminum 6061-t6"),
  ],
  request: () => ({ name: "materials", args: {} }),
  results: (r, i) => {
    const m = r.materials.find((q) => q.id === i.material) || r.materials[0];
    return [
      { label: "Stiffness E", value: fmt(m.E / 1e9), unit: "GPa", tone: "result" },
      { label: "Yield strength", value: fmt(m.Sy / MPA), unit: "MPa", tone: "result" },
      { label: "Density", value: fmt(m.rho), unit: "kg/m³" },
      { label: "Strength / weight", value: fmt(m.specific_strength / 1e3), unit: "kN·m/kg", sub: rankText(r.materials, m, "specific_strength") },
    ];
  },
  reading: (r, i) => {
    const m = r.materials.find((q) => q.id === i.material) || r.materials[0];
    const steel = r.materials.find((q) => q.id === "structural steel a36");
    const vsSteel = steel && m.id !== steel.id
      ? ` Compared with A36 steel it is ${fmt(m.rho / steel.rho, 2)}× as heavy, ${fmt(m.E / steel.E, 2)}× as stiff and ${fmt(m.Sy / steel.Sy, 2)}× as strong.`
      : "";
    return `<b>${esc(m.name)}</b> (${esc(m.category.toLowerCase())}) ranks ${rankText(r.materials, m, "specific_strength")} for strength per kilogram and ${rankText(r.materials, m, "specific_stiffness")} for stiffness per kilogram.${vsSteel} Click any point on the chart to switch.`;
  },
  viz: (r, i, ctx = {}) => {
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = cp ? 470 : 450, box = cp ? [58, 64, W - 12, 410] : [92, 70, 690, 386];
    const px = PROPS[i.x], py = PROPS[i.y];
    const xs = r.materials.map((m) => m[i.x] / px.k), ys = r.materials.map((m) => m[i.y] / py.k);
    const span = (v) => [Math.min(...v) / 1.6, Math.max(...v) * 1.6];
    const [xa, xb] = span(xs), [ya, yb] = span(ys);
    const x = log(xa, xb, box[0], box[2]), y = log(ya, yb, box[3], box[1]);
    let g = frame({ x, y, box, xLabel: `${px.label.toLowerCase()} (${px.unit})`, yLabel: `${py.label.toUpperCase()} (${py.unit})`, xTicks: logTicksFine(xa, xb), yTicks: logTicksFine(ya, yb) });
    const cats = [...new Set(r.materials.map((m) => m.category))];
    const placed = [];
    const order = r.materials.map((m, k) => k).sort((a, b) => (r.materials[b].id === i.material) - (r.materials[a].id === i.material));
    const labelY = {};
    for (const k of order) {
      const cx = x(xs[k]), cy = y(ys[k]);
      const w = shortName(r.materials[k].name).length * 6.7 + 10;
      const lx = cx + 9 + w > W - 4 ? cx - 9 - w : cx + 9; // labels near the right edge go on the left
      const free = (ly) => placed.every((b) => lx > b.x + b.w || lx + w < b.x || ly - 9 > b.y + 3 || ly + 3 < b.y - 9);
      const ly = [cy + 4, cy + 15, cy - 7, cy + 26, cy - 18].find(free);
      if (ly !== undefined) { placed.push({ x: lx, y: ly, w }); labelY[k] = [lx, ly]; }
    }
    r.materials.forEach((m, k) => {
      const sel = m.id === i.material;
      const cx = x(xs[k]), cy = y(ys[k]);
      g += `<g class="mat ${sel ? "sel" : ""}" data-set="material=${esc(m.id)}" tabindex="0" role="button" aria-label="${esc(m.name)}">` +
        `<circle class="hit" cx="${cx}" cy="${cy}" r="14"/>` +
        `<circle class="pt cat${cats.indexOf(m.category) % 6}" cx="${cx}" cy="${cy}" r="${sel ? 6.5 : 4.5}"/>` +
        (labelY[k] !== undefined ? `<text class="lbl" x="${labelY[k][0] === cx + 9 ? cx + 9 : cx - 9}" y="${labelY[k][1]}" text-anchor="${labelY[k][0] === cx + 9 ? "start" : "end"}">${esc(shortName(m.name))}</text>` : `<title>${esc(m.name)}</title>`) + `</g>`;
    });
    g += `<text class="cap" x="${box[0]}" y="22">${r.materials.length} MATERIALS · LOG SCALES · ${cp ? "TAP" : "CLICK"} TO SELECT</text>`;
    return svg(W, H, g, "Scatter chart of material properties", cp);
  },
  code: (i, m) => `from mech_toolkit import materials_database

mat = materials_database.get_material("${m(i.material)}")
print(mat)

for m in materials_database.list_materials():
    print(f"{m.name:32s} {m.yield_strength/m.density/1e3:6.1f} kN·m/kg")`,
};

function rankText(list, m, key) {
  const sorted = [...list].sort((a, b) => b[key] - a[key]);
  const n = sorted.findIndex((q) => q.id === m.id) + 1;
  return `#${n} of ${list.length}`;
}
const shortName = (n) => n.replace(/\s*\(.*?\)/, "").replace("Structural ", "").replace(" Plastic", "");

// ===================================================================== 08 UNITS

const UNIT_LABEL = { "N*m": "N·m", "kN*m": "kN·m", "lbf*ft": "lbf·ft", "lbf*in": "lbf·in", C: "°C", F: "°F", K: "K" };
const ul = (u) => UNIT_LABEL[u] ?? u;
const UNIT_DEFAULTS = { length: ["in", "mm"], force: ["lbf", "N"], stress: ["ksi", "MPa"], torque: ["lbf*ft", "N*m"], power: ["hp", "kW"], temperature: ["F", "C"] };

const units = {
  id: "units",
  title: "Units",
  py: "unit_converter",
  tagline: "Imperial to SI and back, for every quantity the other modules use.",
  fields: [
    { key: "category", label: "Quantity", type: "select", def: "stress", options: [["length", "Length"], ["force", "Force"], ["stress", "Stress / pressure"], ["torque", "Torque"], ["power", "Power"], ["temperature", "Temperature"]],
      onChange: (i) => { const [f, t] = UNIT_DEFAULTS[i.category]; i.from = f; i.to = t; } },
    { key: "value", label: "Value", type: "number", unit: "", def: 36, min: -1e9, max: 1e9, step: 0.1, slider: false },
    { key: "from", label: "From", type: "select", def: "ksi", options: (i, cat) => (cat?.units?.[i.category] ?? []).map((u) => [u, ul(u)]) },
    { key: "to", label: "To", type: "select", def: "MPa", options: (i, cat) => (cat?.units?.[i.category] ?? []).map((u) => [u, ul(u)]) },
  ],
  request: (i) => ({ name: "units", args: { category: i.category, value: i.value, from: i.from, to: i.to } }),
  results: (r, i) => [
    { label: "Result", value: fmt(r.result, 5), unit: ul(i.to), tone: "result", wide: true },
    { label: "Factor", value: i.category === "temperature" ? "offset" : fmt(r.result / (i.value || 1), 5), unit: i.category === "temperature" ? "" : `${ul(i.to)} per ${ul(i.from)}` },
  ],
  reading: (r, i) => i.category === "temperature"
    ? `Temperature scales have different zero points, so they can't use a single multiplier. The converter goes through Celsius first, then out to ${ul(i.to)}.`
    : `Every unit is stored once, as its size in SI. Converting ${ul(i.from)} to ${ul(i.to)} multiplies into SI and divides back out, so adding a new unit takes one line of code, not one per pair.`,
  viz: (r, i) => {
    let rows = r.all.map((a) => {
      const sel = a.unit === i.to, src = a.unit === i.from;
      return `<button class="unit-row ${sel ? "sel" : ""} ${src ? "src" : ""}" data-set="to=${esc(a.unit)}" type="button">` +
        `<span class="u">${esc(ul(a.unit))}</span><span class="v">${esc(fmt(a.value, 6))}</span><span class="tag">${src ? "input" : sel ? "result" : ""}</span></button>`;
    }).join("");
    return `<div class="units-viz"><div class="units-hero"><div class="from"><span class="num">${esc(fmt(i.value, 6))}</span><span class="unit">${esc(ul(i.from))}</span></div>` +
      `<div class="eq" aria-hidden="true">=</div><div class="to"><span class="num">${esc(fmt(r.result, 6))}</span><span class="unit">${esc(ul(i.to))}</span></div></div>` +
      `<div class="unit-list" role="list">${rows}</div></div>`;
  },
  code: (i) => i.category === "temperature"
    ? `from mech_toolkit import unit_converter\n\nprint(unit_converter.convert_temperature(${i.value}, "${i.from}", "${i.to}"))`
    : `from mech_toolkit import unit_converter\n\nprint(unit_converter.convert_${i.category}(${i.value}, "${i.from}", "${i.to}"))`,
};

export const MODULES = [beams, stress, gears, thermal, bearings, buckling, materials, units, fatigueMod, shaftsMod, springsMod, jointsMod];
MODULES.forEach((m, k) => (m.num = String(k + 1).padStart(2, "0")));

export function defaults(mod) {
  const o = {};
  for (const f of mod.fields) o[f.key] = structuredClone(f.def);
  return o;
}

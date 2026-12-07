// machine.js — the machine-element tabs that draw real hardware to scale:
// 11 Springs (a coil compressing through its working states) and
// 12 Bolted joints (the clamped section and the joint diagram).
// Same contract as every entry in modules.js.

import { esc, fmt, fixed, linear, frame, svg, path, groundH, dim, COMPACT_W } from "./viz.js";

const MM = 1e-3, KN = 1e3, MPA = 1e6;
const nfx = (n, d = 2) => (n === null || n === undefined ? "∞" : fixed(n, d));
const minN = (...ns) => Math.min(...ns.map((n) => (n === null || n === undefined ? Infinity : n)));
const tone = (n, target = 1.5) => (n >= target ? "ok" : n >= 1 ? "warn" : "bad");

/** Vertical dimension line with a label rotated along it. */
function vdim(x, y0, y1, label, cls = "dim") {
  const my = (y0 + y1) / 2;
  const w = label.length * 6.6 + 14;
  return `<g class="${cls}"><line x1="${x}" y1="${y0}" x2="${x}" y2="${y1}"/>` +
    `<path class="fill" d="M${x} ${y0}l-3 8h6Z M${x} ${y1}l-3 -8h6Z"/>` +
    `<line x1="${x - 7}" y1="${y0}" x2="${x + 7}" y2="${y0}"/><line x1="${x - 7}" y1="${y1}" x2="${x + 7}" y2="${y1}"/>` +
    `<rect class="knock" x="${x - 9}" y="${my - w / 2}" width="18" height="${w}"/>` +
    `<text x="${x}" y="${my + 4}" text-anchor="middle" transform="rotate(-90 ${x} ${my})">${esc(label)}</text></g>`;
}

// ===================================================================== 11 SPRINGS

const END_TYPES = [["plain", "Plain"], ["plain-ground", "Plain and ground"], ["squared", "Squared"], ["squared-ground", "Squared and ground"]];
const SEATS = [["fixed-fixed", "Two flat plates"], ["fixed-pivoted", "Plate and pivot"], ["pivoted-pivoted", "Two pivots"], ["fixed-free", "One plate, other end free"]];
const DEAD_COILS = { plain: 0, "plain-ground": 0.5, squared: 1, "squared-ground": 1 };
const SPRING_CRIT = { gerber: "Gerber", goodman: "Goodman", sines: "Sines" };

/**
 * Side view of a helical spring standing on yBase, `len` mm long, drawn to
 * scale s (px per mm). The back half of each turn is drawn faint and thin,
 * the front half as a round wire with a highlight, so it reads as a helix.
 */
function coil(cx, yBase, len, i, s, nt, ne, id) {
  const R = ((i.OD - i.d) / 2) * s, d = i.d;
  const pa = Math.max(d, (len - d - 2 * ne * d) / i.Na);
  const zAt = (u) => {
    if (u <= ne) return d / 2 + u * d;
    if (u >= nt - ne) return d / 2 + ne * d + i.Na * pa + (u - (nt - ne)) * d;
    return d / 2 + ne * d + (u - ne) * pa;
  };
  const N = Math.max(48, Math.ceil(nt * 28));
  let back = "", front = "";
  let prev = null;
  for (let k = 0; k <= N; k++) {
    const u = (k / N) * nt, th = 2 * Math.PI * u;
    const p = [cx + R * Math.cos(th), yBase - zAt(u) * s, Math.sin(th) > 0];
    if (prev) {
      const seg = `M${prev[0].toFixed(1)} ${prev[1].toFixed(1)}L${p[0].toFixed(1)} ${p[1].toFixed(1)}`;
      if (p[2] && prev[2]) front += seg; else back += seg;
    }
    prev = p;
  }
  const w = Math.max(1.4, d * s);
  const top = yBase - len * s;
  return `<defs><clipPath id="${id}"><rect x="${cx - R - w - 4}" y="${top}" width="${2 * (R + w + 4)}" height="${len * s}"/></clipPath></defs>` +
    `<g clip-path="url(#${id})"><path class="coil-back" style="stroke-width:${(w * 0.7).toFixed(2)}" d="${back}"/>` +
    `<path class="coil" style="stroke-width:${w.toFixed(2)}" d="${front}"/>` +
    (w >= 4 ? `<path class="coil-hi" style="stroke-width:${(w * 0.28).toFixed(2)}" d="${front}"/>` : "") + `</g>` +
    `<rect class="seat" x="${cx - R - w / 2 - 10}" y="${top - 6}" width="${2 * R + w + 20}" height="6"/>`;
}

export const springsMod = {
  id: "springs",
  title: "Springs",
  py: "springs",
  tagline: "A coil spring that gives the right force and never closes solid, buckles or cracks.",
  fields: [
    { key: "Fmin", label: "Installed force", type: "number", unit: "N", def: 40, min: 0, max: 5000, step: 1, hint: "the preload with the mechanism at rest" },
    { key: "Fmax", label: "Working force", type: "number", unit: "N", def: 100, min: 1, max: 5000, step: 1 },
    { key: "d", label: "Wire diameter d", type: "number", unit: "mm", def: 2, min: 0.2, max: 12, step: 0.05 },
    { key: "OD", label: "Outside diameter", type: "number", unit: "mm", def: 16, min: 2, max: 150, step: 0.5 },
    { key: "Na", label: "Active coils", type: "number", unit: "", def: 8, min: 1, max: 40, step: 0.5 },
    { key: "L0", label: "Free length", type: "number", unit: "mm", def: 48, min: 5, max: 600, step: 0.5 },
    { key: "wire", label: "Wire", type: "select", def: "a228",
      options: (i, cat) => (cat?.spring_wires ?? [{ id: "a228", name: "Music wire (ASTM A228)" }]).map((w) => [w.id, w.name]) },
    { key: "end_type", label: "Ends", type: "select", def: "squared-ground", options: END_TYPES },
    { key: "ends", label: "Seated between", type: "select", def: "fixed-fixed", options: SEATS, hint: "sets how easily it buckles" },
    { key: "criterion", label: "Fatigue criterion", type: "seg", def: "gerber", options: Object.entries(SPRING_CRIT) },
    { key: "peened", label: "Surface", type: "seg", def: "no", options: [["no", "As wound"], ["yes", "Shot peened"]] },
  ],
  request: (i) => ({ name: "spring", args: {
    d: i.d * MM, D: (i.OD - i.d) * MM, Na: i.Na, L0: i.L0 * MM, Fmin: i.Fmin, Fmax: i.Fmax,
    wire: i.wire, end_type: i.end_type, ends: i.ends, criterion: i.criterion, peened: i.peened === "yes" } }),
  results: (r, i) => {
    const n = minN(r.nf, r.ns);
    const solid = i.Fmax >= r.F_solid;
    const L2 = solid ? r.Ls : i.L0 * MM - i.Fmax / r.rate;
    return [
      { label: "Spring rate", value: fmt(r.rate / 1e3), unit: "N/mm", tone: "result", sub: `C = ${fixed(r.C, 1)}, KB = ${fixed(r.KB, 3)}` },
      { label: "Safety factor", value: nfx(n === Infinity ? null : n), unit: "", tone: solid || r.buckles ? "bad" : tone(n, 1.2),
        status: solid ? "Closes solid" : r.buckles ? "Buckles" : n >= 1.2 ? "Holds" : n >= 1 ? "Thin margin" : "Fails",
        sub: `fatigue ${nfx(r.nf)} · static ${nfx(r.ns)}` },
      { label: "Length at working force", value: fmt(L2 / MM), unit: "mm", sub: `solid at ${fmt(r.Ls / MM)} mm · ${fixed(r.overrun * 100, 0)} % overrun` },
      { label: "Surge frequency", value: fmt(r.surge), unit: "Hz", sub: r.y_cr === null ? "can't buckle at any length" : `buckles after ${fmt(r.y_cr / MM)} mm of travel` },
    ];
  },
  reading: (r, i) => {
    const n = minN(r.nf, r.ns);
    const travel = (i.Fmax - i.Fmin) / r.rate / MM;
    let out = `This ${esc(r.wire_name.replace(/ \(.*\)/, "").toLowerCase())} spring has a rate of <b>${fmt(r.rate / 1e3)} N/mm</b>, so going from ${fmt(i.Fmin)} N to ${fmt(i.Fmax)} N moves it ${fmt(travel)} mm. `;
    if (i.Fmax >= r.F_solid) {
      out += `<b>It closes solid</b> at ${fmt(r.F_solid)} N, before it reaches ${fmt(i.Fmax)} N. Make it longer, add coils, or use a stiffer spring.`;
      return out;
    }
    out += `At ${fmt(i.Fmax)} N the wire's inner edge sees <b>${fmt(r.tau_max / MPA)} MPa</b> of shear against a torsional yield strength of ${fmt(r.ssy / MPA)} MPa. `;
    if (r.ns_solid < 1) out += `If it is ever pushed flat it will take a permanent set (${fmt(r.tau_solid / MPA)} MPa at solid), so it needs a stop or a set-removal step. `;
    const swing = (r.tau_max - r.tau_min) / 2;
    out += r.nf === null || r.nf >= 1
      ? `Cycling between the two forces swings the stress ±${fmt(swing / MPA)} MPa, which Zimmerli's spring data says it survives indefinitely (n = ${nfx(r.nf)}, ${SPRING_CRIT[i.criterion]}). `
      : `Cycling between the two forces swings the stress ±${fmt(swing / MPA)} MPa, more than Zimmerli's data allows (n = ${nfx(r.nf)}): it will eventually crack. Shot peening, a thicker wire or less travel would fix it. `;
    if (r.buckles) out += `<b>It buckles</b> after ${fmt(r.y_cr / MM)} mm of travel: guide it on a rod or in a bore, or make it shorter and fatter.`;
    else if (r.y_cr !== null) out += `It is long enough to buckle eventually (after ${fmt(r.y_cr / MM)} mm), but not within its working stroke.`;
    else out += `It is short enough relative to its diameter that it can never buckle.`;
    const failed = Object.entries(r.checks).filter(([, ok]) => !ok).map(([k]) => k);
    if (failed.length) out += ` Outside Shigley's guidelines: ${failed.map(esc).join("; ")}.`;
    return out;
  },
  viz: (r, i, ctx = {}) => {
    // Phones: four coils in a 400-unit row (narrower scale, labels on two
    // lines), and the chart's right axis keeps its numbers inside the frame.
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720;
    let H = cp ? 744 : 760;
    const L0 = i.L0, Ls = r.Ls / MM, k = r.rate / 1e3; // mm, N/mm
    const solidAt = (F) => F >= r.F_solid;
    const states = [
      ["FREE", L0, 0],
      ["INSTALLED", solidAt(i.Fmin) ? Ls : L0 - i.Fmin / k, i.Fmin],
      ["WORKING", solidAt(i.Fmax) ? Ls : L0 - i.Fmax / k, i.Fmax],
      ["SOLID", Ls, r.F_solid],
    ];
    const hMax = cp ? 276 : 292;
    const s = Math.min(hMax / L0, (cp ? 68 : 112) / i.OD);
    // a squat spring on a phone is width-limited: close the empty band above it
    const lift = cp ? Math.max(0, hMax - L0 * s - 12) : 0;
    const yBase = (cp ? 356 : 372) - lift;
    const ax = cp ? 40 : 70, gR = cp ? W - 12 : 690; // length axis, right end of the guides
    const ly = linear(0, L0, yBase, yBase - L0 * s);
    const nt = r.Nt, ne = DEAD_COILS[r.end_type] ?? 0;
    let g = `<text class="cap" x="${cp ? 12 : 24}" y="24">SIDE VIEW · TO SCALE · ${esc((cp ? r.wire_name.replace(/^.*\((.*)\)$/, "$1") : r.wire_name).toUpperCase())}</text>`;
    // length axis
    g += `<line class="axis" x1="${ax}" x2="${ax}" y1="${yBase}" y2="${ly(L0)}"/>`;
    for (const t of linear(0, L0, 0, 1).ticks(4)) {
      g += `<line class="axis" x1="${ax - 4}" x2="${ax}" y1="${ly(t)}" y2="${ly(t)}"/><text class="tick" x="${ax - 9}" y="${ly(t) + 3.5}" text-anchor="end">${fmt(t)}</text>`;
    }
    g += `<text class="axis-label" x="${ax}" y="${ly(L0) - 12}" text-anchor="middle">mm</text>`;
    // guides for solid length and the buckling length
    g += `<line class="dashed" x1="${ax + 4}" x2="${gR}" y1="${ly(Ls)}" y2="${ly(Ls)}"/>`;
    if (r.y_cr !== null && r.y_cr / MM < L0 - Ls) {
      const yb = ly(L0 - r.y_cr / MM);
      g += `<line class="yield" x1="${ax + 4}" x2="${gR}" y1="${yb}" y2="${yb}"/><text class="tick" x="${gR}" y="${yb - 6}" text-anchor="end" style="fill:var(--bad)">buckles below ${fmt(L0 - r.y_cr / MM)} mm</text>`;
    }
    g += groundH(cp ? ax + 12 : 96, gR, yBase);
    states.forEach(([name, len, F], j) => {
      const cx = cp ? ax + 52 + j * ((W - ax - 52 - 44) / 3) : 168 + j * 146;
      const bad = (name === "WORKING" && (solidAt(i.Fmax) || r.buckles)) || (name === "INSTALLED" && solidAt(i.Fmin));
      g += coil(cx, yBase, len, i, s, nt, ne, `coil-${j}`);
      if (j > 0 && j < 3) g += `<path class="fill-load" d="M${cx} ${yBase - len * s - 9}l-5 -9h10Z"/><line class="load-line" x1="${cx}" x2="${cx}" y1="${yBase - len * s - 16}" y2="${yBase - len * s - 34}"/>`;
      g += `<text class="cap" x="${cx}" y="${yBase + 32}" text-anchor="middle" ${bad ? 'style="fill:var(--bad)"' : ""}>${name}</text>`;
      g += cp
        ? `<text class="tick" x="${cx}" y="${yBase + 48}" text-anchor="middle">${fmt(len)} mm</text><text class="tick" x="${cx}" y="${yBase + 63}" text-anchor="middle">${fmt(F)} N</text>`
        : `<text class="tick" x="${cx}" y="${yBase + 48}" text-anchor="middle">${fmt(len)} mm · ${fmt(F)} N</text>`;
    });

    // ---- force against deflection, with shear stress on the right axis
    const box = cp ? [44, 512 - lift, W - 50, 696 - lift] : [84, 520, 640, 712];
    H -= lift;
    const ySolid = L0 - Ls;
    const xMax = ySolid * 1.06;
    const Ftop = Math.max(r.F_solid, Math.min(r.F_yield, r.F_solid * 1.6), i.Fmax) * 1.12;
    const x = linear(0, xMax, box[0], box[2]);
    const y = linear(0, Ftop, box[3], box[1]);
    const tauPerN = r.tau_max / i.Fmax;
    g += `<text class="cap" x="${box[0]}" y="${box[1] - 34}">${cp ? "FORCE vs DEFLECTION · τ ON THE RIGHT" : "FORCE vs DEFLECTION · SHEAR STRESS ON THE RIGHT"}</text>`;
    g += frame({ x, y, box, xLabel: "deflection (mm)", yLabel: "FORCE (N)" });
    for (const t of linear(0, (Ftop * tauPerN) / MPA, 0, 1).ticks(4)) {
      const yy = y((t * MPA) / tauPerN);
      g += `<text class="tick" x="${box[2] + 8}" y="${yy + 3.5}">${fmt(t)}</text>`;
    }
    g += `<text class="axis-label" x="${box[2] + 8}" y="${box[1] - 12}">τ (MPa)</text>`;
    const d1 = Math.min(i.Fmin / k, ySolid), d2 = Math.min(i.Fmax / k, ySolid);
    g += `<rect class="band" x="${x(d1)}" y="${box[1]}" width="${Math.max(0, x(d2) - x(d1))}" height="${box[3] - box[1]}"/>`;
    g += `<text class="tick" x="${(x(d1) + x(d2)) / 2}" y="${box[1] + 14}" text-anchor="middle" style="fill:var(--accent)">stroke</text>`;
    if (r.F_yield < Ftop) {
      g += `<line class="yield" x1="${box[0]}" x2="${box[2]}" y1="${y(r.F_yield)}" y2="${y(r.F_yield)}"/>`;
      g += `<text class="tick" x="${box[0] + 6}" y="${y(r.F_yield) - 6}" style="fill:var(--bad)">wire yields · τ = Ssy ${fmt(r.ssy / MPA)} MPa</text>`;
    }
    if (r.y_cr !== null && r.y_cr / MM < xMax) {
      const xb = x(r.y_cr / MM);
      g += `<line class="yield" x1="${xb}" x2="${xb}" y1="${box[1]}" y2="${box[3]}"/><text class="tick" x="${xb - 6}" y="${box[1] + 30}" text-anchor="end" style="fill:var(--bad)">buckles</text>`;
    }
    g += `<path class="curve res" d="M${x(0)} ${y(0)}L${x(ySolid)} ${y(r.F_solid)}"/>`;
    g += `<path class="curve faint" d="M${x(ySolid)} ${y(r.F_solid)}V${box[1]}"/>`;
    g += `<circle class="pt res" cx="${x(ySolid)}" cy="${y(r.F_solid)}" r="4.5"/>`;
    g += `<text class="lbl res-t" x="${x(ySolid) - 8}" y="${y(r.F_solid) - 9}" text-anchor="end">solid · ${fmt(r.F_solid)} N</text>`;
    // a short stroke puts the two points close together: lift the working label above its point
    const close = Math.abs(x(d2) - x(d1)) < 100 && Math.abs(y(Math.min(i.Fmax, r.F_solid)) - y(Math.min(i.Fmin, r.F_solid))) < 24;
    for (const [dd, F, lab] of [[d1, i.Fmin, "installed"], [d2, i.Fmax, "working"]]) {
      if (F <= 0) continue;
      const above = close && lab === "working", left = above && x(dd) > box[0] + 110;
      g += `<circle class="pt load" cx="${x(dd)}" cy="${y(Math.min(F, r.F_solid))}" r="4.5"/>`;
      // above-left when there is room, otherwise level with the point on its right
      const dy = above ? (left ? -10 : 5) : 16;
      g += `<text class="lbl load-t" x="${x(dd) + (left ? -9 : 12)}" y="${y(Math.min(F, r.F_solid)) + dy}"${left ? ' text-anchor="end"' : ""}>${lab} ${fmt(F)} N</text>`;
    }
    return svg(W, H, `<g class="halo">${g}</g>`, "Spring drawn to scale at free, installed, working and solid length, and its force against deflection", cp);
  },
  code: (i) => `from mech_toolkit import springs

s = springs.spring_analysis(
    d=${i.d * MM}, D=${i.OD * MM}, outside_diameter=True,   # wire and outside diameter, m
    Na=${i.Na}, free_length=${i.L0 * MM},
    F_min=${i.Fmin}, F_max=${i.Fmax},                       # N
    wire="${i.wire}", end_type="${i.end_type}", buckling_ends="${i.ends}",
    criterion="${i.criterion}", peened=${i.peened === "yes" ? "True" : "False"},
)
print(s.report())
for check, ok in s.checks().items():
    print(f"{'ok ' if ok else 'NO '} {check}")`,
};

// ===================================================================== 12 BOLTED JOINTS

const THREADS = ["M5", "M6", "M8", "M10", "M12", "M14", "M16", "M20", "M24", "M30", "M36"];
const K_OPTS = [["0.3", "Black oxide, dry (0.30)"], ["0.2", "Zinc plated (0.20)"], ["0.18", "Lubricated (0.18)"], ["0.16", "Cadmium plated (0.16)"], ["0.12", "Anti-seize (0.12)"]];
const N_LABEL = { yield: "proof (yield)", load: "load factor", separation: "separation", fatigue: "fatigue" };

function hatch(x0, y0, x1, y1, step, dir, id) {
  let lines = "";
  const h = y1 - y0;
  for (let x = x0 - h; x < x1 + h; x += step) {
    lines += dir > 0 ? `M${x} ${y1}L${x + h} ${y0}` : `M${x} ${y0}L${x + h} ${y1}`;
  }
  return `<defs><clipPath id="${id}"><rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${h}"/></clipPath></defs>` +
    `<path class="hatch" clip-path="url(#${id})" d="${lines}"/>`;
}

export const jointsMod = {
  id: "joints",
  title: "Bolted joints",
  py: "bolted_joints",
  tagline: "How a preloaded bolt shares the load, and whether it yields, opens or fatigues.",
  fields: [
    { key: "Pmax", label: "Separating force (total)", type: "number", unit: "kN", def: 60, min: 0, max: 2000, step: 0.5, hint: "shared equally by all the bolts" },
    { key: "Pmin", label: "Minimum force", type: "number", unit: "kN", def: 0, min: 0, max: 2000, step: 0.5, hint: "for a fluctuating load; 0 if it switches on and off" },
    { key: "bolts", label: "Number of bolts", type: "number", unit: "", def: 4, min: 1, max: 48, step: 1 },
    { key: "size", label: "Thread", type: "select", def: "M12", options: (i, cat) => (cat?.threads ?? THREADS).filter((t) => THREADS.includes(t)).map((t) => [t, `${t} coarse`]) },
    { key: "grade", label: "Property class", type: "seg", def: "8.8", options: [["8.8", "8.8"], ["9.8", "9.8"], ["10.9", "10.9"], ["12.9", "12.9"]] },
    { key: "t1", label: "Top plate thickness", type: "number", unit: "mm", def: 20, min: 1, max: 200, step: 0.5 },
    { key: "mat1", label: "Top plate", type: "select", options: "materials", def: "structural steel a36" },
    { key: "t2", label: "Bottom plate thickness", type: "number", unit: "mm", def: 20, min: 1, max: 200, step: 0.5 },
    { key: "mat2", label: "Bottom plate", type: "select", options: "materials", def: "gray cast iron" },
    { key: "washers", label: "Washers", type: "seg", def: "yes", options: [["yes", "Both sides"], ["no", "None"]] },
    { key: "preload_mode", label: "Preload set by", type: "seg", def: "pct", options: [["pct", "% of proof load"], ["torque", "Torque"]] },
    { key: "pct", label: "Preload", type: "number", unit: "% proof", def: 75, min: 10, max: 95, step: 1, when: (i) => i.preload_mode === "pct", hint: "75 % for joints that come apart, 90 % for permanent ones" },
    { key: "torque", label: "Tightening torque", type: "number", unit: "N·m", def: 80, min: 1, max: 5000, step: 1, when: (i) => i.preload_mode === "torque" },
    { key: "K", label: "Thread condition", type: "select", def: "0.2", options: K_OPTS },
  ],
  request: (i) => ({ name: "joint", args: {
    size: i.size, grade: i.grade, bolts: i.bolts, t1: i.t1 * MM, mat1: i.mat1, t2: i.t2 * MM, mat2: i.mat2,
    washers: i.washers === "yes", preload_mode: i.preload_mode, pct: i.pct / 100, torque: i.torque,
    K: Number(i.K), Pmax: i.Pmax * KN, Pmin: Math.min(i.Pmin, i.Pmax) * KN } }),
  results: (r) => {
    const n = minN(r.np, r.nL, r.n0, r.nf);
    return [
      { label: "Lowest safety factor", value: nfx(n === Infinity ? null : n), unit: "", tone: tone(n, 1.5),
        status: n >= 1.5 ? "Holds" : n >= 1 ? "Thin margin" : "Fails", sub: `set by ${N_LABEL[r.governing]}` },
      { label: "Joint constant C", value: fixed(r.C, 3), unit: "", tone: "result", sub: `the bolt feels ${fixed(r.C * 100, 0)} % of the load` },
      { label: "Preload per bolt", value: fmt(r.Fi / KN), unit: "kN", tone: "result", sub: `${fixed(r.T, 0)} N·m · ${fixed(r.pct * 100, 0)} % of proof` },
      { label: "Bolt force at max load", value: fmt(r.Fb / KN), unit: "kN", sub: `+${fmt((r.Fb - r.Fi) / KN)} kN over the preload` },
    ];
  },
  reading: (r, i) => {
    const P = r.P / KN;
    let out = `Each ${r.size} bolt is tightened to <b>${fmt(r.Fi / KN)} kN</b> (${fixed(r.T, 0)} N·m). The bolt is ${fmt(r.km / r.kb, 2)}× less stiff than the clamped plates, so of the ${fmt(P)} kN each bolt has to resist, it only feels <b>${fmt((r.C * r.P) / KN)} kN</b>; the other ${fmt(((1 - r.C) * r.P) / KN)} kN just relieves the squeeze on the plates. `;
    if (r.n0 !== null && r.n0 < 1) out += `<b>The joint opens:</b> the load is more than the ${fmt(r.P0 / KN)} kN per bolt that the preload can hold closed, so the bolt takes the whole load and will hammer itself to fatigue. Tighten harder or add bolts. `;
    else out += `The plates stay clamped up to ${fmt(r.P0 / KN)} kN per bolt (n₀ = ${nfx(r.n0)}). `;
    out += r.nf === null || r.nf >= 1
      ? `The load swing only moves the bolt stress ±${fmt(r.sa / MPA)} MPa around its preload stress of ${fmt(r.si / MPA)} MPa, so it survives fatigue with n = ${nfx(r.nf)} (Goodman, Se = ${fmt(r.Se / MPA)} MPa for rolled threads). `
      : `The bolt stress swings ±${fmt(r.sa / MPA)} MPa on top of ${fmt(r.si / MPA)} MPa of preload, too much for rolled threads (n = ${nfx(r.nf)}). `;
    if (r.np < 1) out += `<b>The bolt yields</b>: preload plus its share of the load passes the proof strength.`;
    else if (r.pct > 0.92) out += `A preload this close to the proof load leaves little room for torque scatter, which is ±25 % or more with a plain torque wrench.`;
    if (r.km_w === null) return out + ` Member stiffness by the 30° pressure cones is ${fmt(r.km / 1e6)} MN/m (Wileman's fit only covers plates of one material, so it is not compared here).`;
    const dk = (r.km_w / r.km - 1) * 100;
    out += ` Member stiffness by the 30° pressure cones is ${fmt(r.km / 1e6)} MN/m; Wileman's finite-element fit gives ${fmt(r.km_w / 1e6)} MN/m (${dk >= 0 ? "+" : ""}${fixed(dk, 0)} %).`;
    return out;
  },
  viz: (r, i, ctx = {}) => {
    // Phones: section, joint diagram and safety factors stacked full width.
    const cp = Boolean(ctx.compact);
    const W = cp ? COMPACT_W : 720, H = cp ? 900 : 680;
    const d = r.d / MM, grip = r.grip / MM, L = r.L / MM, tw = r.washer / MM, nut = r.nut / MM;
    const head = 0.65 * d, across = 1.6 * d, wOD = 2.1 * d, Dw = 1.5 * d;
    const plateHalf = Math.max(2.6 * d, Dw / 2 + (grip / 2) * Math.tan(Math.PI / 6) + 0.8 * d);
    const total = head + L;
    const secH = cp ? 290 : 380;
    const s = Math.min(secH / total, (cp ? 128 : 142) / plateHalf);
    const cx = cp ? 168 : 182, y0 = (cp ? 50 : 70) + Math.max(0, (secH - total * s) / 2);
    const X = (mm) => cx + mm * s, Y = (mm) => y0 + mm * s; // mm from the axis / from the head top
    let g = `<text class="cap" x="${cp ? 12 : 24}" y="24">SECTION · TO SCALE · ${esc(r.size)}×${fixed(r.pitch / MM, 2)} CLASS ${esc(i.grade)}</text>`;
    const yHead = head, yTop = head, yGrip = yTop + grip, yEnd = head + L;
    const layers = [];
    let z = yTop;
    if (tw) { layers.push(["washer", z, tw]); z += tw; }
    layers.push(["p1", z, i.t1]); z += i.t1;
    layers.push(["p2", z, i.t2]); z += i.t2;
    if (tw) { layers.push(["washer", z, tw]); z += tw; }
    const hole = d / 2 + Math.max(0.5, 0.06 * d);
    // plates, hatched in opposite directions, with the clearance hole
    for (const [kind, zz, t] of layers) {
      const half = kind === "washer" ? wOD / 2 : plateHalf;
      for (const sg of [-1, 1]) {
        const xa = sg < 0 ? X(-half) : X(hole), xb = sg < 0 ? X(-hole) : X(half);
        g += `<rect class="${kind === "washer" ? "washer" : "plate"}" x="${xa}" y="${Y(zz)}" width="${xb - xa}" height="${t * s}"/>`;
        if (kind !== "washer") g += hatch(xa, Y(zz), xb, Y(zz + t), kind === "p1" ? 7 : 5, kind === "p1" ? 1 : -1, `h-${kind}-${sg}`);
      }
    }
    // pressure cones from the washer faces to mid-grip
    const mid = (yTop + yGrip) / 2, rMid = Dw / 2 + (grip / 2) * Math.tan(Math.PI / 6);
    for (const sg of [-1, 1]) {
      g += `<path class="cone" d="M${X(sg * Dw / 2)} ${Y(yTop)}L${X(sg * rMid)} ${Y(mid)}L${X(sg * Dw / 2)} ${Y(yGrip)}L${X(sg * hole)} ${Y(yGrip)}L${X(sg * hole)} ${Y(yTop)}Z"/>`;
    }
    g += `<line class="phantom" x1="${X(-plateHalf - 6)}" x2="${X(plateHalf + 6)}" y1="${Y(mid)}" y2="${Y(mid)}"/>`;
    // bolt: head, shank, threads, nut
    g += `<rect class="bolt" x="${X(-across / 2)}" y="${Y(0)}" width="${across * s}" height="${head * s}"/>`;
    const yThread = yHead + r.ld / MM;
    g += `<rect class="bolt" x="${X(-d / 2)}" y="${Y(yHead)}" width="${d * s}" height="${(yEnd - yHead) * s}"/>`;
    const minor = d / 2 - 0.61 * (r.pitch / MM);
    g += `<path class="thread" d="M${X(-minor)} ${Y(yThread)}V${Y(yEnd)}M${X(minor)} ${Y(yThread)}V${Y(yEnd)}"/>`;
    g += `<line class="thread" x1="${X(-d / 2)}" x2="${X(d / 2)}" y1="${Y(yThread)}" y2="${Y(yThread)}"/>`;
    g += `<rect class="nut" x="${X(-across / 2)}" y="${Y(yGrip)}" width="${across * s}" height="${nut * s}"/>`;
    g += `<line class="phantom" x1="${cx}" x2="${cx}" y1="${Y(-4)}" y2="${Y(yEnd + 4)}"/>`;
    // labels and dimensions
    const xr = X(plateHalf) + 26;
    g += vdim(xr, Y(yTop), Y(yGrip), `grip ${fmt(grip)}`);
    g += vdim(xr + 34, Y(yHead), Y(yEnd), `L ${fmt(L)}`);
    g += `<text class="tick" x="${X(-plateHalf)}" y="${Y(yTop + i.t1 / 2) + 4}" text-anchor="end" dx="-8">${fmt(i.t1)}</text>`;
    g += `<text class="tick" x="${X(-plateHalf)}" y="${Y(yTop + (tw ? tw : 0) + i.t1 + i.t2 / 2) + 4}" text-anchor="end" dx="-8">${fmt(i.t2)}</text>`;
    g += `<text class="lbl" x="${X(-plateHalf)}" y="${Y(yEnd) + 26}">${esc(r.mat1.name.replace(/\s*\(.*\)/, ""))} on ${esc(r.mat2.name.replace(/\s*\(.*\)/, ""))}</text>`;
    g += `<text class="lbl res-t" x="${X(-plateHalf)}" y="${Y(yEnd) + 44}">30° pressure cones → km ${fmt(r.km / 1e6)} MN/m</text>`;

    // ---- joint diagram
    const box = cp ? [56, 456, W - 20, 680] : [452, 70, 690, 430];
    const db = r.Fi / r.kb, dm = r.Fi / r.km;
    const xMax = Math.max(db + dm, r.P > r.P0 ? r.P / r.kb : 0) * 1.12;
    const proof = r.Sp * r.At;
    const yMax = Math.max(proof, r.Fb) * 1.1;
    const x = linear(0, xMax / 1e-6, box[0], box[2]);
    const y = linear(0, yMax / KN, box[3], box[1]);
    g += `<text class="cap" x="${cp ? 12 : box[0]}" y="${cp ? box[1] - 40 : 24}">JOINT DIAGRAM · ONE BOLT</text>`;
    g += frame({ x, y, box, xLabel: "stretch / squeeze (µm)", yLabel: "FORCE (kN)", xTicks: linear(0, xMax / 1e-6, 0, 1).ticks(3) });
    g += `<line class="yield" x1="${box[0]}" x2="${box[2]}" y1="${y(proof / KN)}" y2="${y(proof / KN)}"/>`;
    g += `<text class="tick" x="${box[0] + 6}" y="${y(proof / KN) - 6}" style="fill:var(--bad)">proof ${fmt(proof / KN)} kN</text>`;
    const u = (m) => m / 1e-6, f = (N) => N / KN;
    const open = r.P > r.P0; // separated: the bolt carries all of P
    const xP = open ? r.P / r.kb : db + r.P / (r.kb + r.km);
    const xb = Math.min(xMax, yMax / r.kb);
    g += `<path class="curve res" d="M${x(0)} ${y(0)}L${x(u(xb))} ${y(f(r.kb * xb))}"/>`;
    const dTop = db + dm - yMax / r.km;
    g += `<path class="curve member" d="M${x(u(db + dm))} ${y(0)}L${x(u(dTop))} ${y(f(yMax))}"/>`;
    g += `<text class="lbl res-t" x="${x(u(db * 0.42))}" y="${y(f(r.kb * db * 0.42)) - 10}" text-anchor="end">bolt</text>`;
    g += `<text class="lbl" x="${x(u(db + dm * 0.72)) + 8}" y="${y(f(r.Fi * 0.28)) - 4}">plates</text>`;
    g += `<line class="dashed" x1="${box[0]}" x2="${x(u(db))}" y1="${y(f(r.Fi))}" y2="${y(f(r.Fi))}"/>`;
    g += `<circle class="pt res" cx="${x(u(db))}" cy="${y(f(r.Fi))}" r="4.5"/>`;
    g += `<text class="tick" x="${box[0] + 6}" y="${y(f(r.Fi)) - 6}">Fi ${fmt(f(r.Fi))}</text>`;
    // the external load: bolt share above, plate relief below
    const yb = y(f(open ? r.P : r.Fi + r.C * r.P)), ym = y(f(open ? 0 : r.Fi - (1 - r.C) * r.P));
    if (r.P > 0) {
      g += `<line class="load-line" x1="${x(u(xP))}" x2="${x(u(xP))}" y1="${yb}" y2="${ym}"/>`;
      g += `<path class="fill-load" d="M${x(u(xP))} ${yb}l-4 8h8Z M${x(u(xP))} ${ym}l-4 -8h8Z"/>`;
      g += `<text class="lbl load-t" x="${x(u(xP)) + 8}" y="${(yb + ym) / 2 + 4}">P ${fmt(f(r.P))}</text>`;
    }
    if (r.n0 !== null && r.n0 < 1.15) g += `<circle class="pt load" cx="${x(u(db + dm))}" cy="${y(f(r.P0))}" r="4"/>`;

    // ---- safety factor strip
    const sb = cp ? [150, 790, W - 50] : [178, 548, 640];
    const nx = linear(0, 4, sb[0], sb[2]);
    g += `<text class="cap" x="${cp ? 12 : 24}" y="${sb[1] - 22}">SAFETY FACTORS · PER BOLT</text>`;
    const rows = [["yield", "Proof (yield)", r.np], ["load", "Load factor", r.nL], ["separation", "Separation", r.n0], ["fatigue", "Fatigue (Goodman)", r.nf]];
    rows.forEach(([key, name, n], j) => {
      const yy = sb[1] + j * 30;
      const v = n === null ? 4 : Math.min(n, 4);
      const gov = key === r.governing;
      g += `<text class="lbl" x="${sb[0] - 14}" y="${yy + 4}" text-anchor="end" ${gov ? 'style="font-weight:600"' : ""}>${name}</text>`;
      g += `<line class="track" x1="${sb[0]}" x2="${sb[2]}" y1="${yy}" y2="${yy}"/>`;
      g += `<line class="nbar ${n !== null && n < 1 ? "bad" : gov ? "gov" : ""}" x1="${sb[0]}" x2="${nx(v)}" y1="${yy}" y2="${yy}"/>`;
      g += `<text class="lbl" style="${n !== null && n < 1 ? "fill:var(--bad);font-weight:600" : gov ? "fill:var(--result);font-weight:600" : ""}" x="${sb[2] + 14}" y="${yy + 4}">${n === null ? "∞" : fixed(n, 2)}</text>`;
    });
    g += `<line class="yield" x1="${nx(1)}" x2="${nx(1)}" y1="${sb[1] - 10}" y2="${sb[1] + 100}"/>`;
    g += `<text class="tick" x="${nx(1)}" y="${sb[1] + 116}" text-anchor="middle" style="fill:var(--bad)">n = 1</text>`;
    for (const t of [2, 3]) g += `<text class="tick" x="${nx(t)}" y="${sb[1] + 116}" text-anchor="middle">${t}</text>`;
    return svg(W, H, `<g class="halo">${g}</g>`, "Bolted joint cross-section with pressure cones, joint diagram, and safety factors", cp);
  },
  code: (i) => {
    const E = (m) => `get_material("${m}").elastic_modulus`;
    const w = i.washers === "yes" ? "(washer, 207e9), " : "";
    const pre = i.preload_mode === "torque" ? `torque=${i.torque}` : `preload=${i.pct / 100} * At_Sp`;
    return `from mech_toolkit import bolted_joints as bj
from mech_toolkit.materials_database import get_material

${i.washers === "yes" ? `washer = {"M5": 1.0, "M6": 1.6, "M8": 1.6, "M10": 2.0, "M12": 2.5, "M14": 2.5,
          "M16": 3.0, "M20": 3.0, "M24": 4.0, "M30": 4.0, "M36": 5.0}["${i.size}"] * 1e-3
` : ""}layers = [${w}(${i.t1 * MM}, ${E(i.mat1)}),
          (${i.t2 * MM}, ${E(i.mat2)})${i.washers === "yes" ? ", (washer, 207e9)" : ""}]
${i.preload_mode === "torque" ? "" : `At_Sp = bj.thread("${i.size}").At * bj.property_class("${i.grade}")["Sp"]
`}
j = bj.joint_analysis("${i.size}", layers, grade="${i.grade}", bolts=${i.bolts},
                      P_max=${i.Pmax * KN}, P_min=${Math.min(i.Pmin, i.Pmax) * KN},
                      ${pre}, torque_coefficient=${Number(i.K)})
print(j.report())`;
  },
};

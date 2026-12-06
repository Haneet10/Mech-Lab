// cli.js — the `mech` terminal command that reproduces each tab's result.
//
// Every builder takes the tab's inputs (in the units shown on screen) and a
// lookup for material data, and returns the shell command, or null when the
// command line has no equivalent (for example the wall heat-loss problem).

const WASHER_MM = { M3: 0.5, M4: 0.8, M5: 1.0, M6: 1.6, M8: 1.6, M10: 2.0, M12: 2.5, M14: 2.5, M16: 3.0, M20: 3.0, M24: 4.0, M30: 4.0, M36: 5.0 };

const n = (v) => String(Number(Number(v).toPrecision(6)));
const quote = (s) => (/^[\w.\-]+$/.test(s) ? s : `'${s}'`);

function section(i) {
  if (i.section === "rect") return [`--width ${n(i.b)}mm`, `--height ${n(i.h)}mm`];
  if (i.section === "circle") return [`--diameter ${n(i.d)}mm`];
  return [`--diameter ${n(i.do)}mm`, `--inner-diameter ${n(i.di)}mm`];
}

/** Join flags onto continuation lines so the command stays readable. */
function command(sub, flags) {
  const lines = [`mech ${sub}`];
  for (const f of flags.filter(Boolean)) {
    const last = lines.length - 1;
    if ((lines[last] + " " + f).length > 64) lines.push("    " + f);
    else lines[last] += " " + f;
  }
  return lines.join(" \\\n");
}

const BEAM_CASE = { "cantilever.point": "cantilever-point", "cantilever.udl": "cantilever-udl", "simple.point": "simple-center", "simple.udl": "simple-udl" };

export const CLI = {
  beams: (i) => command("beam", [i.support === "simple" && i.load_type === "point" && i.pos !== 50
    ? `--case simple-point --at ${n((i.pos / 100) * i.L)}m` : `--case ${BEAM_CASE[`${i.support}.${i.load_type}`]}`, `--span ${n(i.L)}m`, `--load ${n(i.P)}N`,
    ...section(i), `--material ${quote(i.material)}`]),

  stress: (i) => command("stress", [`--sx ${n(i.sx)}MPa`, `--sy ${n(i.sy)}MPa`, `--txy ${n(i.txy)}MPa`, `--material ${quote(i.material)}`]),

  gears: (i) => command("gears", [...i.stages.map(([a, b]) => `--stage ${a}:${b}`), `--speed ${n(i.rpm)}rpm`,
    `--torque ${n(i.torque)}Nm`, `--efficiency ${n(i.eff)}%`, `--module ${n(i.module)}mm`]),

  thermal: (i) => (i.mode === "heat" ? null
    : command("thermal", [`--length ${n(i.L)}m`, `--delta-t ${n(i.dT)}K`, `--material ${quote(i.material)}`])),

  bearings: (i) => command("bearing", [`--rating ${n(i.C)}kN`, `--load ${n(i.P)}kN`, `--speed ${n(i.rpm)}rpm`,
    `--life ${n(i.target)}h`, i.type === "roller" ? "--type roller" : ""]),

  buckling: (i) => command("buckling", [`--length ${n(i.L)}m`, `--end ${i.end}`, ...section(i),
    i.P > 0 ? `--load ${n(i.P)}kN` : "", `--material ${quote(i.material)}`]),

  materials: () => "mech materials",

  units: (i) => {
    const temp = { C: "C", F: "F", K: "K" };
    const u = (x) => (i.category === "temperature" ? temp[x] ?? x : x);
    return `mech convert ${n(i.value)}${u(i.from)} ${quote(u(i.to))}`;
  },

  fatigue: (i, mat) => command("fatigue", [`--max ${n(i.smax)}MPa`, `--min ${n(i.smin)}MPa`, `--kf ${n(i.kf)}`,
    i.load_type !== "bending" ? `--load-type ${i.load_type}` : "", i.load_type !== "axial" ? `--diameter ${n(i.d)}mm` : "",
    `--material ${quote(i.material)}`, mat(i.material)?.category !== "Steel" ? `--se-prime ${n(i.spec)}MPa` : "",
    i.finish !== "machined" ? `--finish ${i.finish}` : "", i.reliability !== "0.5" ? `--reliability ${i.reliability}` : "",
    i.criterion !== "goodman" ? `--criterion ${i.criterion}` : ""]),

  shafts: (i) => command("shaft", [`--diameter ${n(i.d)}mm`, `--ma ${n(i.Ma)}Nm`, `--tm ${n(i.Tm)}Nm`,
    `--kf ${n(i.kf)}`, `--kfs ${n(i.kfs)}`, `--material ${quote(i.material)}`,
    i.finish !== "machined" ? `--finish ${i.finish}` : "", i.reliability !== "0.5" ? `--reliability ${i.reliability}` : "",
    i.criterion !== "goodman" ? `--criterion ${i.criterion}` : ""]),

  springs: (i) => command("spring", [`--wire-d ${n(i.d)}mm`, `--od ${n(i.OD)}mm`, `--active ${n(i.Na)}`,
    `--free-length ${n(i.L0)}mm`, `--fmin ${n(Math.min(i.Fmin, i.Fmax))}N`, `--fmax ${n(i.Fmax)}N`,
    i.wire !== "a228" ? `--wire ${i.wire}` : "", i.end_type !== "squared-ground" ? `--ends ${i.end_type}` : "",
    i.ends !== "fixed-fixed" ? `--seat ${i.ends}` : "", i.criterion !== "gerber" ? `--criterion ${i.criterion}` : "",
    i.peened === "yes" ? "--peened" : ""]),

  joints: (i, mat) => {
    const E = (key) => { const m = mat(key); return m?.E ? `${n(m.E / 1e9)}GPa` : "steel"; };
    const w = i.washers === "yes" ? `--layer ${n(WASHER_MM[i.size])}mm:washer` : "";
    return command("joint", [`--size ${i.size}`, i.grade !== "8.8" ? `--grade ${i.grade}` : "", `--bolts ${i.bolts}`,
      `--pmax ${n(i.Pmax)}kN`, i.Pmin > 0 ? `--pmin ${n(Math.min(i.Pmin, i.Pmax))}kN` : "",
      w, `--layer ${n(i.t1)}mm:${E(i.mat1)}`, `--layer ${n(i.t2)}mm:${E(i.mat2)}`, w,
      i.preload_mode === "torque" ? `--torque ${n(i.torque)}Nm` : (Number(i.pct) === 75 ? "" : `--preload-pct ${n(i.pct)}`),
      `--k ${n(i.K)}`]);
  },
};

"""
cli.py

The ``mech`` command: every Mech Lab module from the terminal.

    mech beam --span 1.5m --load 2kN --width 20mm --height 40mm
    mech shaft --ma 70Nm --tm 45Nm --kf 1.7 --kfs 1.5 --material 1045
    mech joint --size M12 --layer 20mm:steel --layer 20mm:cast-iron --pmax 15kN

Inputs take units (``2kN``, ``300mm``, ``36ksi``); a bare number is SI.
Output is an aligned table with units, a verdict line, and the exit code
says whether the design passes (0 pass, 1 fails a check, 2 bad input).
``--json`` prints the same results as SI values for scripts.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field

from mech_toolkit import (
    __version__, beam_calculator, bearing_life, bolted_joints, column_buckling,
    fatigue, gear_ratio, materials_database, shafts, springs, stress_analysis,
    thermodynamics, unit_converter,
)
from mech_toolkit import quantities as q
from mech_toolkit.materials_database import Material

# ---------------------------------------------------------------------------
# Report model and formatting
# ---------------------------------------------------------------------------

# kind -> (SI unit, display unit, multiplier from SI to display)
KINDS = {
    "length": ("m", "mm", 1e3),
    "length_m": ("m", "m", 1.0),
    "area": ("m^2", "mm²", 1e6),
    "inertia": ("m^4", "mm⁴", 1e12),
    "force": ("N", "N", 1.0),
    "stress": ("Pa", "MPa", 1e-6),
    "modulus": ("Pa", "GPa", 1e-9),
    "moment": ("N*m", "N·m", 1.0),
    "rate": ("N/m", "N/mm", 1e-3),
    "stiffness": ("N/m", "MN/m", 1e-6),
    "speed": ("rpm", "rpm", 1.0),
    "power": ("W", "kW", 1e-3),
    "freq": ("Hz", "Hz", 1.0),
    "angle": ("deg", "°", 1.0),
    "percent": ("1", "%", 100.0),
    "factor": ("1", "", 1.0),
    "number": ("1", "", 1.0),
}


def num(x: float, sig: int = 4) -> str:
    """Format a number to about `sig` significant figures, without exponents
    in the everyday range and with thousands separators for big values."""
    if isinstance(x, str):
        return x
    if math.isinf(x):
        return "infinite" if x > 0 else "-infinite"
    if math.isnan(x):
        return "n/a"
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e12 or a < 1e-6:
        return f"{x:.{sig - 1}e}"
    exponent = math.floor(math.log10(a))
    decimals = max(0, sig - 1 - exponent)
    return f"{x:,.{min(decimals, 6)}f}"


@dataclass
class Row:
    key: str
    label: str
    value: float | str | bool | None
    kind: str = "number"
    unit: str = ""          # overrides the display unit for kind "number"

    def shown(self) -> tuple[str, str]:
        v = self.value
        if v is None:
            return "—", ""
        if isinstance(v, bool):
            return ("yes" if v else "no"), ""
        if isinstance(v, str):
            return v, self.unit
        if isinstance(v, int):
            return f"{v:,}", self.unit
        if self.kind == "force" and abs(v) >= 1e3:
            return num(v / 1e3), "kN"
        if self.kind == "power" and abs(v) < 1e3:
            return num(v), "W"
        if isinstance(v, float) and math.isinf(v):
            return ("infinite" if v > 0 else "-infinite"), ""
        if self.kind == "factor":
            return ("infinite" if math.isinf(v) else f"{v:.2f}"), ""
        _, disp, mult = KINDS[self.kind]
        return num(v * mult), (self.unit or disp)

    def si(self):
        v = self.value
        if isinstance(v, float) and not math.isfinite(v):
            return None  # JSON has no infinity; null with "infinite": true
        return v


@dataclass
class Report:
    command: str
    title: str
    inputs: list[Row] = field(default_factory=list)
    groups: list[tuple[str, list[Row]]] = field(default_factory=list)
    checks: list[tuple[str, bool]] = field(default_factory=list)
    ok: bool | None = None
    verdict: str = ""
    notes: list[str] = field(default_factory=list)

    def group(self, heading: str, rows: list[Row]) -> None:
        self.groups.append((heading, [r for r in rows if r is not None]))

    # -- output ----------------------------------------------------------
    def as_dict(self) -> dict:
        def pack(rows):
            out = {}
            for r in rows:
                entry = {"value": r.si(), "unit": KINDS[r.kind][0] if r.kind != "number" else (r.unit or "1")}
                if isinstance(r.value, (str, bool)) or r.value is None:
                    entry["unit"] = None
                if isinstance(r.value, float) and math.isinf(r.value):
                    entry["infinite"] = True
                out[r.key] = entry
            return out
        results = {}
        for _, rows in self.groups:
            results.update(pack(rows))
        return {
            "command": self.command, "title": self.title,
            "inputs": pack(self.inputs), "results": results,
            "checks": {label: ok for label, ok in self.checks},
            "ok": self.ok, "verdict": self.verdict, "notes": self.notes,
        }

    def text(self, color: bool = False) -> str:
        bold = (lambda s: f"\033[1m{s}\033[0m") if color else (lambda s: s)
        dim = (lambda s: f"\033[2m{s}\033[0m") if color else (lambda s: s)
        green = (lambda s: f"\033[32m{s}\033[0m") if color else (lambda s: s)
        red = (lambda s: f"\033[31m{s}\033[0m") if color else (lambda s: s)

        sections = ([("Inputs", self.inputs)] if self.inputs else []) + self.groups
        shown = [[(r.label, *r.shown(), isinstance(r.value, str)) for r in rows] for _, rows in sections]
        cells = [c for sec in shown for c in sec]
        lw = max([len(c[0]) for c in cells] + [20])
        # Numbers right-align in their own column; text values start where
        # that column starts, so a long name doesn't push the numbers right.
        vw = max([len(c[1]) for c in cells if not c[3]] + [8])
        width = max([4 + lw + 2 + (len(v) if txt else vw + 2 + len(u)) for _, v, u, txt in cells]
                    + [len(self.title) + 4, 40])

        lines = ["", "  " + bold(self.title), "  " + dim("─" * (width - 2))]
        for (heading, _), rows in zip(sections, shown):
            lines.append("  " + dim(heading))
            for label, value, unit, is_text in rows:
                cell = f"{value} {unit}".rstrip() if is_text else f"{value:>{vw}}  {unit}"
                lines.append(f"    {label:<{lw}}  {cell}".rstrip())
            lines.append("")
        if self.checks:
            lines.append("  " + dim("Checks"))
            for label, ok in self.checks:
                mark = green("pass") if ok else red("FAIL")
                lines.append(f"    {mark}  {label}")
            lines.append("")
        if self.verdict:
            if self.ok is None:
                lines.append("  " + self.verdict)
            else:
                tag = green(bold("PASS")) if self.ok else red(bold("FAIL"))
                lines.append(f"  {tag}  {self.verdict}")
        for note in self.notes:
            lines.append("  " + dim("note: ") + note)
        lines.append("")
        return "\n".join(lines)


def factor_verdict(factors: dict[str, float], target: float = 1.0) -> tuple[bool, str]:
    """Verdict from named safety factors: the smallest one governs."""
    name = min(factors, key=factors.get)
    n = factors[name]
    shown = "infinite" if math.isinf(n) else f"{n:.2f}"
    return n >= target, f"safety factor {shown}, governed by {name}"


# ---------------------------------------------------------------------------
# Argument types
# ---------------------------------------------------------------------------


def qty(dimension: str, positive: bool = False):
    """argparse type that reads a quantity with units into SI."""
    def parse(text: str) -> float:
        try:
            v = q.parse(text, dimension)
        except q.UnitError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from None
        if positive and v <= 0:
            raise argparse.ArgumentTypeError(f"must be greater than zero, got '{text}'")
        return v
    parse.__name__ = dimension.replace("_", " ")
    return parse


def positive_float(text: str) -> float:
    try:
        v = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expects a number, got '{text}'") from None
    if not math.isfinite(v) or v <= 0:
        raise argparse.ArgumentTypeError(f"must be a positive number, got '{text}'")
    return v


def fraction(text: str) -> float:
    """A probability like 0.99 or 99%."""
    t = text.strip()
    try:
        v = float(t[:-1]) / 100 if t.endswith("%") else float(t)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expects a fraction like 0.99 or 99%, got '{text}'") from None
    if not 0 < v < 1:
        raise argparse.ArgumentTypeError(f"must be between 0 and 1 (or 0 % and 100 %), got '{text}'")
    return v


def resolve_material(name: str) -> Material:
    """Exact name, or a unique fragment of one: '1045', '6061', 'a36', 'ti-6al'."""
    try:
        return materials_database.get_material(name)
    except KeyError:
        pass
    frag = name.strip().lower()
    hits = [m for m in materials_database.list_materials() if frag in m.name.lower()]
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise ValueError(f"material '{name}' matches {len(hits)} entries "
                         f"({', '.join(m.name for m in hits)}); be more specific")
    raise ValueError(f"no material matches '{name}'; run `mech materials` to see the list")


def material_arg(text: str) -> Material:
    try:
        return resolve_material(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def stage_arg(text: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d+)\s*[:x/]\s*(\d+)\s*", text)
    if not m or 0 in (int(m[1]), int(m[2])):
        raise argparse.ArgumentTypeError(
            f"expects DRIVER:DRIVEN tooth counts like 20:60, got '{text}'")
    return int(m[1]), int(m[2])


# Young's moduli for clamped members, Shigley Table 8-8.
JOINT_MATERIALS = {"steel": 207e9, "washer": 207e9, "aluminum": 71e9, "aluminium": 71e9,
                   "copper": 119e9, "cast-iron": 100e9, "gray-cast-iron": 100e9}
WILEMAN_NAMES = {"steel": "steel", "washer": "steel", "aluminum": "aluminum",
                 "aluminium": "aluminum", "copper": "copper", "cast-iron": "gray cast iron",
                 "gray-cast-iron": "gray cast iron"}


def layer_arg(text: str) -> tuple[float, float, str]:
    """'20mm:steel' or '20mm:71GPa' -> (thickness, E, material label)."""
    thick, _, mat = text.partition(":")
    try:
        t = q.parse(thick, "length")
    except q.UnitError as exc:
        raise argparse.ArgumentTypeError(f"layer thickness {exc}") from None
    if t <= 0:
        raise argparse.ArgumentTypeError(f"layer thickness must be positive, got '{thick}'")
    mat = (mat or "steel").strip().lower()
    if mat in JOINT_MATERIALS:
        return t, JOINT_MATERIALS[mat], mat
    try:
        E = q.parse(mat, "stress")
    except q.UnitError:
        raise argparse.ArgumentTypeError(
            f"layer '{text}': material must be one of {', '.join(JOINT_MATERIALS)} "
            "or a modulus like 207GPa") from None
    return t, E, "custom"


def add_section_args(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("cross section (rectangle or round/tube)")
    g.add_argument("--width", type=qty("length", True), help="rectangle width, e.g. 20mm")
    g.add_argument("--height", type=qty("length", True), help="rectangle height in the bending direction")
    g.add_argument("--diameter", type=qty("length", True), help="round bar or tube outside diameter")
    g.add_argument("--inner-diameter", type=qty("length", True), help="tube inside diameter")


def section_from(args, parser) -> tuple[str, float, float, float]:
    """(description, area, I, c) from the section options."""
    if args.diameter and (args.width or args.height):
        parser.error("give either --width/--height or --diameter, not both")
    if args.diameter:
        D = args.diameter
        if args.inner_diameter:
            d = args.inner_diameter
            if d >= D:
                parser.error("--inner-diameter must be smaller than --diameter")
            I, c = beam_calculator.hollow_circular_section(D, d)
            return f"tube {num(D*1e3)} x {num(d*1e3)} mm", math.pi * (D**2 - d**2) / 4, I, c
        I, c = beam_calculator.circular_section(D)
        return f"round {num(D*1e3)} mm", math.pi * D**2 / 4, I, c
    if args.width and args.height:
        I, c = beam_calculator.rectangular_section(args.width, args.height)
        return (f"rectangle {num(args.width*1e3)} x {num(args.height*1e3)} mm",
                args.width * args.height, I, c)
    parser.error("give the cross section: --width and --height, or --diameter")


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

BEAM_CASES = {
    "cantilever-point": ("Cantilever, point load at the tip", beam_calculator.cantilever_point_load),
    "cantilever-udl": ("Cantilever, uniform load", beam_calculator.cantilever_udl),
    "simple-center": ("Simply supported, centre point load", beam_calculator.simply_supported_center_load),
    "simple-udl": ("Simply supported, uniform load", beam_calculator.simply_supported_udl),
    "simple-point": ("Simply supported, point load at --at", None),
}


def cmd_beam(args, parser) -> Report:
    desc, _, I, c = section_from(args, parser)
    title, fn = BEAM_CASES[args.case]
    at = []
    if args.case == "simple-point":
        if args.at is None:
            parser.error("--case simple-point needs --at, the load's distance from the left support, e.g. --at 0.8m")
        if not 0 < args.at < args.span:
            parser.error(f"--at must lie between the supports, 0 < at < {num(args.span)} m")
        r = beam_calculator.simply_supported_point_load(args.span, args.load, args.at, I, c, material=args.material)
        title = f"Simply supported, point load {args.at:g} m from the left support"
        at = [Row("at", "Load position a", args.at, "length_m")]
    else:
        if args.at is not None:
            parser.error("--at only applies to --case simple-point")
        r = fn(args.span, args.load, I, c, material=args.material)
    rep = Report("beam", title, inputs=[
        Row("span", "Span", args.span, "length_m"),
        Row("load", "Load (total)", args.load, "force"),
        *at,
        Row("section", "Section", desc),
        Row("material", "Material", args.material.name),
    ])
    rep.group("Results", [
        Row("moment_of_inertia", "Second moment I", I, "inertia"),
        Row("max_moment", "Max bending moment", r.max_moment, "moment"),
        Row("max_stress", "Max bending stress", r.max_stress, "stress"),
        Row("max_deflection", "Max deflection", r.max_deflection, "length"),
        Row("span_over_deflection", "Span / deflection (L/n)",
            args.span / r.max_deflection if r.max_deflection else math.inf, "number"),
        Row("yield_strength", "Yield strength", r.yield_strength, "stress"),
        Row("factor_of_safety", "Safety factor (yield)", r.factor_of_safety, "factor"),
    ])
    rep.ok, rep.verdict = factor_verdict({"yield": r.factor_of_safety})
    return rep


def cmd_stress(args, parser) -> Report:
    sx, sy, txy = args.sx, args.sy, args.txy
    p = stress_analysis.principal_stresses(sx, sy, txy)
    vm = stress_analysis.von_mises_stress(sx, sy, txy)
    tau_abs = max(abs(p.sigma_1 - p.sigma_2), abs(p.sigma_1), abs(p.sigma_2)) / 2
    rep = Report("stress", "Plane stress: principal stresses and yield", inputs=[
        Row("sigma_x", "σx", sx, "stress"), Row("sigma_y", "σy", sy, "stress"),
        Row("tau_xy", "τxy", txy, "stress"),
    ])
    rep.group("Mohr's circle", [
        Row("sigma_1", "σ1", p.sigma_1, "stress"), Row("sigma_2", "σ2", p.sigma_2, "stress"),
        Row("max_in_plane_shear", "τmax in plane", p.max_shear_stress, "stress"),
        Row("absolute_max_shear", "τmax absolute (σ3 = 0)", tau_abs, "stress"),
        Row("principal_angle", "Principal angle θp", p.angle_principal_deg, "angle"),
    ])
    sy_strength = args.yield_strength or (args.material.yield_strength if args.material else None)
    if sy_strength:
        n_vm = sy_strength / vm if vm else math.inf
        n_tr = sy_strength / (2 * tau_abs) if tau_abs else math.inf
        rep.group("Yield", [
            Row("von_mises", "von Mises stress", vm, "stress"),
            Row("yield_strength", "Yield strength", sy_strength, "stress"),
            Row("factor_of_safety_von_mises", "Safety factor, distortion energy", n_vm, "factor"),
            Row("factor_of_safety_tresca", "Safety factor, max shear (Tresca)", n_tr, "factor"),
        ])
        rep.ok, rep.verdict = factor_verdict({"distortion energy": n_vm, "Tresca": n_tr})
    else:
        rep.group("Yield", [Row("von_mises", "von Mises stress", vm, "stress")])
        rep.verdict = "Add --yield 250MPa or --material to get safety factors."
    return rep


def cmd_gears(args, parser) -> Report:
    stages = [gear_ratio.GearStage(a, b) for a, b in args.stage]
    train = gear_ratio.GearTrain(stages)
    rep = Report("gears", f"Gear train, {len(stages)} stage{'s' * (len(stages) > 1)}")
    rows = []
    for i, s in enumerate(stages, 1):
        rows.append(Row(f"stage_{i}_ratio", f"Stage {i}  {s.driver_teeth}T → {s.driven_teeth}T",
                        s.ratio, "number", ": 1"))
        if args.module:
            rows.append(Row(f"stage_{i}_center_distance", "  centre distance",
                            gear_ratio.center_distance(args.module, s.driver_teeth, s.driven_teeth),
                            "length"))
    rows.append(Row("overall_ratio", "Overall ratio", train.overall_ratio, "number", ": 1"))
    eff = args.efficiency ** len(stages)
    rows.append(Row("efficiency", "Train efficiency", eff, "percent"))
    rep.group("Ratios", rows)
    out = []
    if args.speed is not None:
        out.append(Row("output_speed", "Output speed", train.output_speed(args.speed), "speed"))
    if args.torque is not None:
        out.append(Row("output_torque", "Output torque",
                       train.output_torque(args.torque, args.efficiency), "moment"))
    if args.speed is not None and args.torque is not None:
        p_in = args.torque * args.speed * 2 * math.pi / 60
        out += [Row("input_power", "Input power", p_in, "power"),
                Row("power_loss", "Power lost in mesh", p_in * (1 - eff), "power")]
    if out:
        rep.group("Output shaft", out)
    rep.verdict = (f"{train.overall_ratio:.3f} : 1 "
                   + ("reduction" if train.overall_ratio > 1 else "overdrive" if train.overall_ratio < 1 else "direct"))
    return rep


def cmd_thermal(args, parser) -> Report:
    m = args.material
    dL = thermodynamics.linear_thermal_expansion(args.length, m.thermal_expansion, args.delta_t)
    sigma = thermodynamics.thermal_stress(m.thermal_expansion, m.elastic_modulus, abs(args.delta_t))
    n = m.yield_strength / sigma if sigma else math.inf
    rep = Report("thermal", "Thermal expansion and restrained stress", inputs=[
        Row("length", "Length", args.length, "length_m"),
        Row("delta_t", "Temperature change", args.delta_t, "number", "K"),
        Row("material", "Material", m.name),
    ])
    rep.group("Free member", [
        Row("alpha", "Expansion coefficient α", m.thermal_expansion * 1e6, "number", "µm/(m·K)"),
        Row("elongation", "Change in length", dL, "length"),
    ])
    rep.group("Both ends fixed", [
        Row("thermal_stress", "Restrained stress E·α·ΔT", sigma, "stress"),
        Row("kind", "Sense", "compressive" if args.delta_t > 0 else "tensile" if args.delta_t < 0 else "none"),
        Row("factor_of_safety", "Safety factor (yield)", n, "factor"),
    ])
    rep.ok, rep.verdict = factor_verdict({"yield if restrained": n})
    return rep


def cmd_bearing(args, parser) -> Report:
    if args.rating is None and args.life is None:
        parser.error("give --rating to get the life, or --life to size the bearing")
    rep = Report("bearing", f"Rolling bearing L10 life ({args.type})", inputs=[
        Row("equivalent_load", "Equivalent load P", args.load, "force"),
        Row("speed", "Speed", args.speed, "speed") if args.speed else None,
    ])
    rep.inputs = [r for r in rep.inputs if r]
    rows = []
    hours_needed = None
    if args.life is not None:
        if args.speed:
            hours_needed = args.life / 3600
            revs = args.life / 60 * args.speed / 1e6
        else:
            parser.error("--life needs --speed to turn hours into revolutions")
        c_req = bearing_life.required_dynamic_load_rating(args.load, revs, args.type)
        rows += [Row("target_life_hours", "Target life", hours_needed, "number", "h"),
                 Row("target_life_revs", "Target life", revs, "number", "million rev"),
                 Row("required_rating", "Required rating C", c_req, "force")]
    if args.rating is not None:
        r = bearing_life.bearing_l10_life(args.rating, args.load, args.type, args.speed)
        rows += [Row("rating", "Dynamic rating C", args.rating, "force"),
                 Row("l10_revs", "L10 life", r.l10_revolutions, "number", "million rev")]
        if r.l10_hours is not None:
            rows.append(Row("l10_hours", "L10 life", r.l10_hours, "number", "h"))
        if hours_needed is not None:
            rep.ok = r.l10_hours >= hours_needed
            rep.verdict = (f"L10 = {num(r.l10_hours)} h against {num(hours_needed)} h needed "
                           f"({r.l10_hours / hours_needed:.2f}x)")
        else:
            rep.verdict = f"90 % of bearings survive {num(r.l10_revolutions)} million revolutions"
    else:
        rep.verdict = f"choose a bearing with C ≥ {num(c_req / 1e3)} kN"
    rep.group("Life", rows)
    return rep


def cmd_buckling(args, parser) -> Report:
    desc, A, I, _ = section_from(args, parser)
    r = column_buckling.column_critical_load(args.length, A, I, args.material, args.end, args.load)
    rep = Report("buckling", "Column buckling, Euler or Johnson", inputs=[
        Row("length", "Length", args.length, "length_m"),
        Row("end_condition", "Ends", args.end),
        Row("section", "Section", desc),
        Row("material", "Material", args.material.name),
        Row("applied_load", "Axial load", args.load, "force") if args.load else None,
    ])
    rep.inputs = [x for x in rep.inputs if x]
    rep.group("Results", [
        Row("area", "Area", A, "area"),
        Row("radius_of_gyration", "Radius of gyration", math.sqrt(I / A), "length"),
        Row("k", "Effective length factor K", column_buckling.effective_length_factor(args.end), "number"),
        Row("slenderness", "Slenderness KL/r", r.slenderness_ratio, "number"),
        Row("transition_slenderness", "Transition (KL/r)₁", r.transition_slenderness, "number"),
        Row("method", "Method", r.method.title()),
        Row("critical_load", "Critical load", r.critical_load, "force"),
        Row("critical_stress", "Critical stress", r.critical_stress, "stress"),
    ] + ([Row("factor_of_safety", "Safety factor", r.factor_of_safety, "factor")] if args.load else []))
    if args.load:
        rep.ok, rep.verdict = factor_verdict({f"{r.method} buckling": r.factor_of_safety})
    else:
        rep.verdict = f"buckles at {num(r.critical_load / 1e3)} kN ({r.method}); add --load to check a design"
    return rep


def marin_rows(k: dict) -> list[Row]:
    names = [("ka", "surface"), ("kb", "size"), ("kc", "load"), ("kd", "temperature"), ("ke", "reliability")]
    return [Row(key, f"Marin {key} ({what})", k[key], "number") for key, what in names if key in k]


def cmd_fatigue(args, parser) -> Report:
    smin = -args.max if args.min is None else args.min
    if args.material.category != "Steel" and args.se is None and args.se_prime is None:
        parser.error(f"{args.material.name} has no endurance limit the 0.5 Sut steel estimate can "
                     "predict; pass its measured fatigue strength with --se-prime "
                     "(for example --se-prime 96.5MPa for 6061-T6 at 5e8 cycles)")
    r = fatigue.fatigue_analysis(args.max, smin, args.material, args.finish, args.diameter,
                                 args.load_type, args.criterion, args.kf, args.temperature,
                                 args.reliability, args.se_prime, args.se)
    rep = Report("fatigue", f"Fatigue, {r.criterion.replace('-', ' ').title()} criterion", inputs=[
        Row("max_stress", "Max stress", args.max, "stress"),
        Row("min_stress", "Min stress", smin, "stress"),
        Row("material", "Material", args.material.name),
        Row("kf", "Kf", args.kf, "number"),
    ])
    rep.group("Endurance limit", marin_rows(r.marin) + [
        Row("specimen_endurance_limit", "Se′ (specimen)", r.marin.get("se_prime", math.nan), "stress"),
        Row("endurance_limit", "Se (corrected)", r.endurance_limit, "stress"),
    ])
    rep.group("Stress cycle", [
        Row("alternating_stress", "σa (with Kf)", r.alternating_stress, "stress"),
        Row("mean_stress", "σm (with Kf)", r.mean_stress, "stress"),
        Row("fatigue_factor", "Fatigue safety factor", r.factor_of_safety, "factor"),
        Row("yield_factor", "First-cycle yield factor", r.yield_factor_of_safety, "factor"),
        Row("cycles_to_failure", "Estimated life", r.cycles_to_failure, "number", "cycles"),
    ])
    rep.ok, rep.verdict = factor_verdict({"fatigue": r.factor_of_safety, "yield": r.yield_factor_of_safety})
    if r.infinite_life:
        rep.verdict += "; infinite life"
    return rep


def cmd_shaft(args, parser) -> Report:
    loads = dict(Ma=args.ma, Tm=args.tm, Mm=args.mm, Ta=args.ta)
    if not any(loads.values()):
        parser.error("give at least one load: --ma, --tm, --mm or --ta")
    common = dict(material=args.material, Kf=args.kf, Kfs=args.kfs, finish=args.finish,
                  reliability=args.reliability, criterion=args.criterion)
    if args.diameter:
        r = shafts.shaft_analysis(args.diameter, **loads, **common)
        title = "Shaft check, DE-" + r.criterion.replace("-", " ").title()
    else:
        r = shafts.design_shaft(**loads, n=args.n, **common)
        title = f"Shaft design for n = {args.n:g}, DE-" + r.criterion.replace("-", " ").title()
    rep = Report("shaft", title, inputs=[
        Row("Ma", "Alternating moment Ma", args.ma, "moment"),
        Row("Tm", "Mean torque Tm", args.tm, "moment"),
        Row("Mm", "Mean moment Mm", args.mm, "moment") if args.mm else None,
        Row("Ta", "Alternating torque Ta", args.ta, "moment") if args.ta else None,
        Row("Kf_Kfs", "Kf / Kfs", f"{args.kf:g} / {args.kfs:g}"),
        Row("material", "Material", args.material.name),
    ])
    rep.inputs = [x for x in rep.inputs if x]
    rows = [Row("diameter", "Diameter" if args.diameter else "Minimum diameter", r.diameter, "length")]
    if not args.diameter:
        rows.append(Row("iterations", "Size-factor iterations", r.iterations, "number"))
    rows += marin_rows(r.marin) + [
        Row("endurance_limit", "Se (corrected)", r.endurance_limit, "stress"),
        Row("sigma_a", "von Mises σa′", r.sigma_a, "stress"),
        Row("sigma_m", "von Mises σm′", r.sigma_m, "stress"),
        Row("fatigue_factor", "Fatigue safety factor", r.fatigue_factor_of_safety, "factor"),
        Row("yield_factor", "First-cycle yield factor", r.yield_factor_of_safety, "factor"),
    ]
    rep.group("Section", rows)
    if args.length:
        T = args.tm + args.ta
        twist = shafts.angle_of_twist(T, args.length, r.diameter, args.material) if T else 0.0
        w = shafts.critical_speed_uniform(args.length, r.diameter, args.material) * 60 / (2 * math.pi)
        dyn = [Row("twist", "Twist over length", math.degrees(twist), "angle"),
               Row("critical_speed", "First critical speed (bare)", w, "speed")]
        if args.speed:
            dyn.append(Row("speed_ratio", "Critical / running", w / args.speed, "number", "x"))
            if w / args.speed < 2:
                rep.notes.append("running speed is within 2x of the first critical speed; "
                                 "Shigley recommends staying well below it.")
        rep.group("Stiffness and whirl", dyn)
    rep.ok, rep.verdict = factor_verdict({"fatigue": r.fatigue_factor_of_safety,
                                          "yield": r.yield_factor_of_safety})
    if not args.diameter:
        rep.verdict = f"use at least {r.diameter * 1e3:.2f} mm; " + rep.verdict
    return rep


def cmd_spring(args, parser) -> Report:
    D = args.coil_d if args.coil_d else args.od
    if not D:
        parser.error("give the coil size: --coil-d (mean) or --od (outside)")
    r = springs.spring_analysis(args.wire_d, D, args.active, args.free_length,
                                F_max=args.fmax, F_min=args.fmin, wire=args.wire,
                                end_type=args.ends, buckling_ends=args.seat,
                                criterion=args.criterion, peened=args.peened,
                                outside_diameter=args.coil_d is None)
    rep = Report("spring", "Helical compression spring", inputs=[
        Row("wire", "Wire", r.wire),
        Row("d", "Wire diameter d", r.d, "length"),
        Row("D", "Mean coil diameter D", r.D, "length"),
        Row("active_coils", "Active coils", r.Na, "number"),
        Row("ends", "Ends", r.end_type),
        Row("load_range", "Working load", f"{num(r.F_min)} – {num(r.F_max)}", "number", "N"),
    ])
    rep.group("Geometry", [
        Row("index", "Spring index C", r.C, "number"),
        Row("rate", "Rate k", r.rate, "rate"),
        Row("free_length", "Free length", r.free_length, "length"),
        Row("working_length", "Length at max load", r.working_length, "length"),
        Row("solid_length", "Solid length", r.solid_length, "length"),
        Row("critical_deflection", "Buckling deflection", r.critical_deflection, "length"),
        Row("surge_hz", "Surge frequency", r.surge_hz, "freq"),
    ])
    rep.group("Strength", [
        Row("ultimate_strength", "Wire Sut", r.ultimate_strength, "stress"),
        Row("tau_max", "Shear stress at max load", r.tau_max, "stress"),
        Row("tau_solid", "Shear stress when solid", r.tau_solid, "stress"),
        Row("static_factor", "Static safety factor", r.static_factor_of_safety, "factor"),
        Row("solid_factor", "Solid safety factor", r.solid_factor_of_safety, "factor"),
        Row("fatigue_factor", f"Fatigue factor ({r.criterion.title()})", r.fatigue_factor_of_safety, "factor"),
    ])
    rep.checks = list(r.checks().items())
    ok, verdict = factor_verdict({"static yield": r.static_factor_of_safety,
                                  "fatigue": r.fatigue_factor_of_safety})
    rep.ok = r.is_safe
    rep.verdict = verdict + ("" if not r.buckles else "; buckles at max load")
    missed = sum(not ok for _, ok in rep.checks)
    if missed:
        rep.verdict += f"; {missed} design guideline{'s' * (missed > 1)} not met"
    rep.notes += r.notes
    return rep


def cmd_joint(args, parser) -> Report:
    if not args.layer:
        parser.error("give the clamped stack with --layer, e.g. --layer 20mm:steel --layer 15mm:aluminum")
    layers = [(t, E) for t, E, _ in args.layer]
    names = {WILEMAN_NAMES.get(m) for _, _, m in args.layer}
    preload = args.preload
    if args.preload_pct is not None:
        if not 0 < args.preload_pct < 100:
            parser.error("--preload-pct must be between 0 and 100")
        th, pc = bolted_joints.thread(args.size), bolted_joints.property_class(args.grade)
        preload = args.preload_pct / 100 * th.At * pc["Sp"]
    k = args.k
    try:
        k = float(k)
    except ValueError:
        pass
    r = bolted_joints.joint_analysis(
        args.size, layers, P_max=args.pmax, P_min=args.pmin, grade=args.grade, bolts=args.bolts,
        preload=preload, torque=args.torque, torque_coefficient=k, reused=not args.permanent,
        bolt_length=args.length, member_material=names.pop() if len(names) == 1 and None not in names else "steel")
    stack = " + ".join(f"{num(t*1e3)} {m}" for t, _, m in args.layer)
    rep = Report("joint", f"Bolted joint, {r.bolts} x {r.size} class {r.grade}", inputs=[
        Row("stack", "Clamped stack (mm)", stack),
        Row("load_range", "External load per bolt", f"{num(r.P_min/1e3)} – {num(r.P_max/1e3)}", "number", "kN"),
    ])
    rep.group("Stiffness", [
        Row("bolt_length", "Bolt length", r.bolt_length, "length"),
        Row("grip", "Grip", r.grip, "length"),
        Row("kb", "Bolt stiffness kb", r.kb, "stiffness"),
        Row("km", "Member stiffness km (frusta)", r.km, "stiffness"),
        Row("km_wileman", "Member stiffness km (Wileman)", r.km_wileman, "stiffness")
        if r.km_wileman else None,
        Row("C", "Joint constant C", r.C, "number"),
    ])
    rep.group("Preload", [
        Row("preload", "Preload Fi", r.preload, "force"),
        Row("preload_fraction", "  of proof load", r.preload / (r.At * r.Sp), "percent"),
        Row("torque", "Tightening torque", r.torque, "moment"),
        Row("separation_load", "Separation load", r.separation_load, "force"),
    ])
    rep.group("Safety factors", [
        Row("yield_factor", "Yield np", r.yield_factor, "factor"),
        Row("load_factor", "Load factor nL", r.load_factor, "factor"),
        Row("separation_factor", "Separation n0", r.separation_factor, "factor"),
        Row("fatigue_factor", "Fatigue nf (Goodman)", r.fatigue_factor, "factor"),
    ])
    rep.ok, rep.verdict = factor_verdict({"yield": r.yield_factor, "load": r.load_factor,
                                          "separation": r.separation_factor, "fatigue": r.fatigue_factor})
    return rep


TEMPERATURE_UNITS = {"c": "C", "degc": "C", "°c": "C", "f": "F", "degf": "F", "°f": "F", "k": "K"}


def cmd_convert(args, parser) -> Report:
    m = re.match(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(.+?)\s*$", args.value)
    if not m:
        parser.error(f"write a value with a unit, like 2kN or 36ksi; got '{args.value}'")
    value, unit = float(m[1]), m[2]
    if unit.lower() in TEMPERATURE_UNITS and args.to.lower() in TEMPERATURE_UNITS:
        out = unit_converter.convert_temperature(value, TEMPERATURE_UNITS[unit.lower()],
                                                 TEMPERATURE_UNITS[args.to.lower()])
        result, dim = out, "temperature"
    else:
        for dim in ("length", "force", "stress", "moment", "power", "mass", "speed", "time"):
            try:
                si = q.parse(args.value, dim)
            except q.UnitError:
                continue
            try:
                result = si / q.parse(f"1{args.to}", dim)
            except q.UnitError as exc:
                raise ValueError(f"can't convert {unit} to '{args.to}': target {exc}") from None
            break
        else:
            raise ValueError(f"unknown unit '{unit}'")
    rep = Report("convert", f"{value:g} {unit} = {result:.6g} {args.to}")
    rep.group(dim.title(), [Row("value", f"{unit} → {args.to}", result, "number", args.to)])
    return rep


def cmd_materials(args, parser) -> Report:
    if args.name:
        m = resolve_material(args.name)
        rep = Report("materials", m.name)
        rep.group(m.category, [
            Row("elastic_modulus", "Elastic modulus E", m.elastic_modulus, "modulus"),
            Row("yield_strength", "Yield strength Sy", m.yield_strength, "stress"),
            Row("ultimate_strength", "Ultimate strength Sut", m.ultimate_strength, "stress"),
            Row("density", "Density", m.density, "number", "kg/m³"),
            Row("poisson_ratio", "Poisson's ratio", m.poisson_ratio, "number"),
            Row("thermal_expansion", "Expansion α", m.thermal_expansion * 1e6, "number", "µm/(m·K)"),
            Row("specific_stiffness", "Specific stiffness E/ρ", m.elastic_modulus / m.density / 1e6, "number", "MJ/kg"),
        ])
        return rep
    rep = Report("materials", "Material database (handbook-typical values)")
    rep.group("E (GPa) · Sy / Sut (MPa) · ρ (kg/m³)", [
        Row(m.name.lower().replace(" ", "_"), m.name,
            f"{m.elastic_modulus/1e9:6.1f} · {m.yield_strength/1e6:4.0f} / {m.ultimate_strength/1e6:4.0f} · {m.density:5.0f}")
        for m in materials_database.list_materials()
    ])
    rep.verdict = "Use a unique fragment anywhere a material is asked for: 1045, 6061, a36, ti-6al."
    return rep


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

COMMANDS = [
    # name, help, function, examples
    ("beam", "deflection, stress and safety factor of a beam", cmd_beam,
     "mech beam --span 2m --load 400N --diameter 50mm\n"
     "  mech beam --case simple-udl --span 3m --load 12kN --width 50mm --height 100mm --material 6061\n"
     "  mech beam --case simple-point --span 3m --at 1m --load 12kN --width 60mm --height 120mm"),
    ("stress", "principal stresses, Mohr's circle and yield safety", cmd_stress,
     "mech stress --sx 80MPa --sy -40MPa --txy 30MPa --material a36"),
    ("gears", "multi-stage gear train speed, torque and power", cmd_gears,
     "mech gears --stage 20:60 --stage 15:45 --speed 1750rpm --torque 10Nm --efficiency 0.98"),
    ("thermal", "thermal expansion and restrained thermal stress", cmd_thermal,
     "mech thermal --length 2m --delta-t 60K --material 6061"),
    ("bearing", "L10 bearing life, or the rating a target life needs", cmd_bearing,
     "mech bearing --rating 30.7kN --load 2.5kN --speed 1200rpm --life 20000h"),
    ("buckling", "column buckling by Euler or Johnson", cmd_buckling,
     "mech buckling --length 1.2m --diameter 25mm --end pinned-pinned --load 20kN"),
    ("fatigue", "endurance limit, Goodman-family safety and life", cmd_fatigue,
     "mech fatigue --max 250MPa --min -50MPa --material 1045 --diameter 25mm --kf 1.4"),
    ("shaft", "DE-Goodman shaft check or minimum diameter", cmd_shaft,
     "mech shaft --ma 70Nm --tm 45Nm --kf 1.7 --kfs 1.5 --n 1.5\n"
     "  mech shaft --diameter 30mm --ma 142Nm --tm 124Nm --kf 1.58 --kfs 1.39 --length 0.6m --speed 1800rpm"),
    ("spring", "helical compression spring: rate, buckling, fatigue", cmd_spring,
     "mech spring --wire-d 2mm --od 16mm --active 8 --free-length 48mm --fmin 40N --fmax 100N"),
    ("joint", "preloaded bolted joint in tension", cmd_joint,
     "mech joint --size M12 --bolts 4 --pmax 60kN --layer 2.5mm:washer --layer 20mm:steel "
     "--layer 20mm:cast-iron --layer 2.5mm:washer"),
    ("convert", "convert a value between units", cmd_convert,
     "mech convert 36ksi MPa\n  mech convert 30lbf-ft Nm"),
    ("materials", "list the material database, or show one material", cmd_materials,
     "mech materials\n  mech materials 6061"),
]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mech",
        description="Mechanical engineering hand calculations from the terminal.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=("Values take units (2kN, 300mm, 36ksi, 45Nm, 1750rpm); bare numbers are SI.\n"
                "Quote values containing * (like 'N*m') so the shell doesn't expand them.\n"
                "Exit status: 0 the design passes, 1 it fails a check, 2 the input is wrong.\n"
                "Run `mech <command> --help` for a command's options and an example."))
    p.add_argument("--version", action="version", version=f"mech {__version__}")
    sub = p.add_subparsers(dest="command", metavar="<command>", title="commands")

    parsers = {}
    for name, help_text, fn, example in COMMANDS:
        sp = sub.add_parser(name, help=help_text, description=help_text[0].upper() + help_text[1:] + ".",
                            epilog="example:\n  " + example,
                            formatter_class=argparse.RawDescriptionHelpFormatter)
        sp.add_argument("--json", action="store_true", help="print results as JSON (SI units)")
        sp.add_argument("--no-color", action="store_true", help="plain output without ANSI colour")
        sp.set_defaults(func=fn, parser=sp)
        parsers[name] = sp

    L, F, S, M = qty("length", True), qty("force", True), qty("stress"), qty("moment")
    steel = "Structural Steel A36"

    b = parsers["beam"]
    b.add_argument("--case", choices=list(BEAM_CASES), default="cantilever-point",
                   help="support and load case (default: cantilever-point)")
    b.add_argument("--span", type=L, required=True, help="beam length, e.g. 1.5m")
    b.add_argument("--load", type=F, required=True, help="point load, or total of a uniform load")
    b.add_argument("--at", type=L, help="simple-point only: load position from the left support")
    b.add_argument("--material", type=material_arg, default=resolve_material(steel), metavar="NAME",
                   help="material name or fragment (default: A36)")
    add_section_args(b)

    s = parsers["stress"]
    s.add_argument("--sx", type=S, default=0.0, help="normal stress σx (tension positive)")
    s.add_argument("--sy", type=S, default=0.0, help="normal stress σy")
    s.add_argument("--txy", type=S, default=0.0, help="shear stress τxy")
    s.add_argument("--yield", dest="yield_strength", type=qty("stress", True), help="yield strength")
    s.add_argument("--material", type=material_arg, metavar="NAME", help="take Sy from a material")

    g = parsers["gears"]
    g.add_argument("--stage", type=stage_arg, action="append", required=True,
                   metavar="DRIVER:DRIVEN", help="tooth counts of one stage; repeat for each stage")
    g.add_argument("--speed", type=qty("speed", True), help="input speed, e.g. 1750rpm")
    g.add_argument("--torque", type=qty("moment", True), help="input torque, e.g. 10Nm")
    g.add_argument("--efficiency", type=fraction, default=1.0, help="per-stage efficiency (default 1)")
    g.add_argument("--module", type=L, help="gear module for centre distances, e.g. 2mm")

    t = parsers["thermal"]
    t.add_argument("--length", type=L, required=True, help="member length")
    t.add_argument("--delta-t", type=qty("delta_t"), required=True, help="temperature change, e.g. 60K or 100F")
    t.add_argument("--material", type=material_arg, default=resolve_material(steel), metavar="NAME")

    br = parsers["bearing"]
    br.add_argument("--load", type=F, required=True, help="equivalent dynamic load P")
    br.add_argument("--rating", type=F, help="catalogue dynamic load rating C")
    br.add_argument("--type", choices=["ball", "roller"], default="ball")
    br.add_argument("--speed", type=qty("speed", True), help="shaft speed, for life in hours")
    br.add_argument("--life", type=qty("time", True), help="target life, e.g. 20000h")

    c = parsers["buckling"]
    c.add_argument("--length", type=L, required=True, help="unsupported length")
    c.add_argument("--end", choices=list(column_buckling.END_CONDITIONS), default="pinned-pinned")
    c.add_argument("--load", type=F, help="applied axial load, for a safety factor")
    c.add_argument("--material", type=material_arg, default=resolve_material(steel), metavar="NAME")
    add_section_args(c)

    f = parsers["fatigue"]
    f.add_argument("--max", type=S, required=True, help="maximum nominal stress")
    f.add_argument("--min", type=S, help="minimum nominal stress (default: -max, fully reversed)")
    f.add_argument("--material", type=material_arg, default=resolve_material("aisi 1045 steel"), metavar="NAME")
    f.add_argument("--finish", choices=list(fatigue.SURFACE_FINISH), default="machined")
    f.add_argument("--diameter", type=L, help="round part diameter, for the size factor")
    f.add_argument("--load-type", choices=list(fatigue.LOAD_TYPE), default="bending")
    f.add_argument("--criterion", choices=list(fatigue.CRITERIA), default="goodman")
    f.add_argument("--kf", type=positive_float, default=1.0, help="fatigue stress concentration factor")
    f.add_argument("--temperature", type=qty("temperature"), help="operating temperature, e.g. 300C")
    f.add_argument("--reliability", type=fraction, default=0.5, help="e.g. 0.99 (default 0.5)")
    f.add_argument("--se", type=qty("stress", True), help="use this corrected endurance limit")
    f.add_argument("--se-prime", type=qty("stress", True), help="measured specimen endurance limit (non-steels)")

    sh = parsers["shaft"]
    for flag, what in (("--ma", "alternating bending moment"), ("--tm", "mean (steady) torque"),
                       ("--mm", "mean bending moment"), ("--ta", "alternating torque")):
        sh.add_argument(flag, type=qty("moment"), default=0.0, help=what)
    sh.add_argument("--diameter", type=L, help="check this diameter (omit to design one)")
    sh.add_argument("--n", type=positive_float, default=1.5, help="design safety factor (default 1.5)")
    sh.add_argument("--kf", type=positive_float, default=1.0, help="bending Kf")
    sh.add_argument("--kfs", type=positive_float, default=1.0, help="torsion Kfs")
    sh.add_argument("--material", type=material_arg, default=resolve_material("aisi 1045 steel"), metavar="NAME")
    sh.add_argument("--finish", choices=list(fatigue.SURFACE_FINISH), default="machined")
    sh.add_argument("--reliability", type=fraction, default=0.5)
    sh.add_argument("--criterion", choices=list(shafts.CRITERIA), default="goodman")
    sh.add_argument("--length", type=L, help="bearing span, for twist and critical speed")
    sh.add_argument("--speed", type=qty("speed", True), help="running speed, compared with critical")

    sp = parsers["spring"]
    sp.add_argument("--wire-d", type=L, required=True, help="wire diameter")
    sp.add_argument("--coil-d", type=L, help="mean coil diameter")
    sp.add_argument("--od", type=L, help="outside coil diameter (instead of --coil-d)")
    sp.add_argument("--active", type=positive_float, required=True, help="active coils")
    sp.add_argument("--free-length", type=L, required=True)
    sp.add_argument("--fmax", type=F, required=True, help="maximum working force")
    sp.add_argument("--fmin", type=qty("force"), default=0.0, help="minimum working force (default 0)")
    sp.add_argument("--wire", choices=list(springs.WIRES), default="a228", help="ASTM wire (default music wire)")
    sp.add_argument("--ends", choices=list(springs.END_TYPES), default="squared-ground")
    sp.add_argument("--seat", choices=list(springs.BUCKLING_ENDS), default="fixed-fixed", help="buckling end condition")
    sp.add_argument("--criterion", choices=list(springs.SPRING_CRITERIA), default="gerber")
    sp.add_argument("--peened", action="store_true", help="shot-peened wire")

    j = parsers["joint"]
    j.add_argument("--size", required=True, type=str.upper, choices=list(bolted_joints.METRIC_COARSE),
                   metavar="M12", help="ISO metric coarse size, M3 to M36")
    j.add_argument("--layer", type=layer_arg, action="append", metavar="T:MATERIAL",
                   help="clamped layer, head side first: 20mm:steel, 15mm:aluminum, 2.5mm:washer, 10mm:110GPa")
    j.add_argument("--pmax", type=qty("force"), required=True, help="total maximum external tensile load")
    j.add_argument("--pmin", type=qty("force"), default=0.0, help="total minimum load (default 0)")
    j.add_argument("--bolts", type=int, default=1, help="bolts sharing the load (default 1)")
    j.add_argument("--grade", choices=list(bolted_joints.PROPERTY_CLASSES), default="8.8")
    pre = j.add_mutually_exclusive_group()
    pre.add_argument("--preload", type=F, help="preload per bolt (default 75 %% of proof load)")
    pre.add_argument("--preload-pct", type=positive_float, metavar="PCT",
                     help="preload as a percentage of the proof load, e.g. 75")
    pre.add_argument("--torque", type=qty("moment", True), help="tightening torque per bolt")
    j.add_argument("--k", default="0.2", help="torque coefficient, number or finish name (default 0.2)")
    j.add_argument("--permanent", action="store_true", help="permanent joint: preload 90 %% of proof")
    j.add_argument("--length", type=L, help="bolt length (default: shortest preferred that fits)")

    cv = parsers["convert"]
    cv.add_argument("value", help="value with unit, e.g. 36ksi")
    cv.add_argument("to", help="target unit, e.g. MPa")

    mt = parsers["materials"]
    mt.add_argument("name", nargs="?", help="material name or fragment")
    return p


_NEG = re.compile(r"^-(\d|\.\d)")


def _join_negative_values(argv: list[str]) -> list[str]:
    """Let `--sy -40MPa` work: argparse would read '-40MPa' as an option."""
    out, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--") and "=" not in a and i + 1 < len(argv) and _NEG.match(argv[i + 1]):
            out.append(f"{a}={argv[i + 1]}")
            i += 2
            continue
        out.append(a)
        i += 1
    return out


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(_join_negative_values(argv))
    if not args.command:
        parser.print_help()
        return 0
    try:
        report = args.func(args, args.parser)
    except (ValueError, KeyError) as exc:
        msg = exc.args[0] if exc.args else str(exc)
        args.parser.exit(2, f"mech {args.command}: error: {msg}\n")
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    else:
        color = (not args.no_color and sys.stdout.isatty() and "NO_COLOR" not in os.environ)
        print(report.text(color))
    return 1 if report.ok is False else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

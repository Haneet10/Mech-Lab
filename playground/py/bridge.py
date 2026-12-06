"""
bridge.py

Thin adapter between the browser playground and mech_toolkit.

The playground sends one JSON object per calculation (all values already in
SI units) and gets one JSON object back. Every engineering number in the
response comes from a mech_toolkit function; this file only picks the right
function, samples curves for plotting, and packages the results.

It runs inside Pyodide (CPython compiled to WebAssembly), but it is plain
Python, so you can also call it from a terminal:

    >>> import json, bridge
    >>> bridge.call("beam", json.dumps({...}))
"""

from __future__ import annotations

import json
import math

from mech_toolkit import (
    beam_calculator,
    bearing_life,
    bolted_joints,
    column_buckling,
    fatigue,
    gear_ratio,
    materials_database,
    shafts,
    springs,
    stress_analysis,
    thermodynamics,
    unit_converter,
)

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _materials():
    # The database is keyed by a short lowercase name; use those keys as ids.
    return materials_database._MATERIALS


def _material(key: str):
    try:
        return _materials()[key]
    except KeyError:
        return materials_database.get_material(key)


def _finite(x):
    """JSON has no Infinity; send None and let the UI show an infinity sign."""
    if x is None or isinstance(x, bool):
        return x
    if isinstance(x, (int, float)) and not math.isfinite(x):
        return None
    return x


def _clean(obj):
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return _finite(obj)


def _section(args):
    """Return (I, c, A, label) for the chosen cross section, in SI units."""
    kind = args.get("section", "rect")
    if kind == "rect":
        b, h = args["b"], args["h"]
        I, c = beam_calculator.rectangular_section(width=b, height=h)
        # weak axis, for buckling
        I_weak = h * b ** 3 / 12.0
        return I, c, b * h, I_weak
    if kind == "circle":
        d = args["d"]
        I, c = beam_calculator.circular_section(diameter=d)
        return I, c, math.pi * d ** 2 / 4.0, I
    if kind == "tube":
        do, di = args["do"], args["di"]
        if di >= do:
            raise ValueError("The inner diameter has to be smaller than the outer diameter.")
        I, c = beam_calculator.hollow_circular_section(outer_diameter=do, inner_diameter=di)
        return I, c, math.pi * (do ** 2 - di ** 2) / 4.0, I
    raise ValueError(f"Unknown section '{kind}'.")


def _material_info(mat):
    return {
        "name": mat.name,
        "category": mat.category,
        "E": mat.elastic_modulus,
        "Sy": mat.yield_strength,
        "Su": mat.ultimate_strength,
        "rho": mat.density,
        "nu": mat.poisson_ratio,
        "alpha": mat.thermal_expansion,
    }


# ---------------------------------------------------------------------------
# 01 Beams
# ---------------------------------------------------------------------------


def _beam_reactions(support, load_type, L, P, a):
    """Support reactions (N, and N*m for the wall moment)."""
    if support == "cantilever":
        return {"R": P, "M_wall": P * L if load_type == "point" else P * L / 2.0}
    if load_type == "point":
        return {"R1": P * (L - a) / L, "R2": P * a / L}
    return {"R1": P / 2.0, "R2": P / 2.0}


def beam(args):
    support = args["support"]          # "cantilever" | "simple"
    load_type = args["load_type"]      # "point" | "udl"
    L, P = args["L"], args["P"]
    mat = _material(args["material"])
    I, c, A, _ = _section(args)
    E = mat.elastic_modulus

    fn = {
        ("cantilever", "point"): beam_calculator.cantilever_point_load,
        ("cantilever", "udl"): beam_calculator.cantilever_udl,
        ("simple", "point"): beam_calculator.simply_supported_center_load,
        ("simple", "udl"): beam_calculator.simply_supported_udl,
    }[(support, load_type)]
    curve = {
        ("cantilever", "point"): beam_calculator.cantilever_point_load_curve,
        ("cantilever", "udl"): beam_calculator.cantilever_udl_curve,
        ("simple", "point"): beam_calculator.simply_supported_center_load_curve,
        ("simple", "udl"): beam_calculator.simply_supported_udl_curve,
    }[(support, load_type)]

    # A point load off midspan on a simply supported beam uses the general
    # case; a (m from the left support) is optional and defaults to L/2.
    a = args.get("a")
    offset = support == "simple" and load_type == "point" and a is not None and abs(a - L / 2.0) > 1e-12 * L
    n = 121
    if offset:
        r = beam_calculator.simply_supported_point_load(L, P, a, I, c, mat)
        xs, ys = beam_calculator.simply_supported_point_load_curve(L, P, a, E, I, num_points=n)
        x_peak = beam_calculator.simply_supported_point_load_max_deflection_x(L, a)
    else:
        a = L / 2.0 if load_type == "point" and support == "simple" else (L if load_type == "point" else None)
        r = fn(L, P, I, c, mat)
        xs, ys = curve(L, P, E, I, num_points=n)
        x_peak = L if support == "cantilever" else L / 2.0

    # Shear and bending moment along the span (sagging moment positive).
    w = P / L
    V, M = [], []
    for x in xs:
        if support == "cantilever" and load_type == "point":
            v, m = P, -P * (L - x)
        elif support == "cantilever":
            v, m = w * (L - x), -w * (L - x) ** 2 / 2.0
        elif load_type == "point":
            R1, R2 = P * (L - a) / L, P * a / L
            v = R1 if x < a else -R2
            m = R1 * x if x <= a else R2 * (L - x)
        else:
            v, m = w * (L / 2.0 - x), w * x * (L - x) / 2.0
        V.append(v)
        M.append(m)

    return {
        "max_moment": r.max_moment,
        "max_stress": r.max_stress,
        "max_deflection": r.max_deflection,
        "fos": r.factor_of_safety,
        "safe": r.is_safe,
        "I": I, "c": c, "A": A,
        "mass": A * L * mat.density,
        "material": _material_info(mat),
        "x": xs, "y": ys, "V": V, "M": M,
        "a": a, "x_peak": x_peak,
        "reactions": _beam_reactions(support, load_type, L, P, a),
        "report": r.report(),
    }


# ---------------------------------------------------------------------------
# 02 Stress
# ---------------------------------------------------------------------------


def stress(args):
    sx, sy, txy = args["sx"], args["sy"], args["txy"]
    mat = _material(args["material"])
    p = stress_analysis.principal_stresses(sx, sy, txy)
    vm = stress_analysis.von_mises_stress(sx, sy, txy)
    fos = stress_analysis.factor_of_safety(mat.yield_strength, vm) if vm > 0 else float("inf")
    # Tresca, for comparison: max shear including the out-of-plane third principal (0)
    s3 = 0.0
    tresca = max(abs(p.sigma_1 - p.sigma_2), abs(p.sigma_1 - s3), abs(p.sigma_2 - s3))
    return {
        "sigma_1": p.sigma_1,
        "sigma_2": p.sigma_2,
        "tau_max": p.max_shear_stress,
        "theta_p": p.angle_principal_deg,
        "center": (sx + sy) / 2.0,
        "von_mises": vm,
        "tresca": tresca,
        "fos": fos,
        "safe": stress_analysis.is_safe(mat.yield_strength, vm) if vm > 0 else True,
        "material": _material_info(mat),
    }


# ---------------------------------------------------------------------------
# 03 Gears
# ---------------------------------------------------------------------------


def gears(args):
    stages = [gear_ratio.GearStage(int(a), int(b)) for a, b in args["stages"]]
    train = gear_ratio.GearTrain(stages)
    rpm, T, eff = args["rpm"], args["torque"], args["efficiency"]
    m = args["module"]
    shafts = [{"rpm": rpm, "torque": T}]
    speed, torque = rpm, T
    rows = []
    for s in stages:
        speed = gear_ratio.output_speed(speed, s.ratio)
        torque = gear_ratio.output_torque(torque, s.ratio, eff)
        shafts.append({"rpm": speed, "torque": torque})
        rows.append({
            "driver": s.driver_teeth,
            "driven": s.driven_teeth,
            "ratio": s.ratio,
            "center_distance": gear_ratio.center_distance(m, s.driver_teeth, s.driven_teeth),
            "d_driver": gear_ratio.pitch_diameter(m, s.driver_teeth),
            "d_driven": gear_ratio.pitch_diameter(m, s.driven_teeth),
        })
    return {
        "overall_ratio": train.overall_ratio,
        "output_rpm": train.output_speed(rpm),
        "output_torque": train.output_torque(T, eff),
        "overall_efficiency": eff ** len(stages),
        "power_in": T * rpm * 2 * math.pi / 60.0,
        "power_out": train.output_torque(T, eff) * train.output_speed(rpm) * 2 * math.pi / 60.0,
        "stages": rows,
        "shafts": shafts,
        "report": train.report(rpm, T, eff),
    }


# ---------------------------------------------------------------------------
# 04 Thermal
# ---------------------------------------------------------------------------


def thermal(args):
    if args.get("mode") == "heat":
        k, A, t, dT, h = args["k"], args["A"], args["t"], args["dT"], args["h"]
        q_cond = thermodynamics.conduction_heat_transfer(k, A, dT, t)
        R_cond = thermodynamics.thermal_resistance_conduction(t, k, A)
        R_conv = thermodynamics.thermal_resistance_convection(h, A) if h > 0 else 0.0
        R_total = R_cond + R_conv
        q = dT / R_total
        # temperature at the wall/fluid interface, measured from the cold side
        T_interface = q * R_conv
        return {
            "mode": "heat", "q_wall_only": q_cond, "q": q,
            "R_cond": R_cond, "R_conv": R_conv, "R_total": R_total,
            "flux": q / A, "dT_wall": q * R_cond, "dT_film": T_interface,
        }

    mat = _material(args["material"])
    L, dT = args["L"], args["dT"]
    a, E = mat.thermal_expansion, mat.elastic_modulus
    dL = thermodynamics.linear_thermal_expansion(L, a, dT)
    sigma = thermodynamics.thermal_stress(a, E, abs(dT))
    fos = stress_analysis.factor_of_safety(mat.yield_strength, sigma) if sigma > 0 else float("inf")
    # temperature change that would just reach yield if the bar is clamped
    dT_yield = mat.yield_strength / (E * a)
    return {
        "mode": "expansion", "dL": dL, "strain": dL / L, "stress": sigma,
        "fos": fos, "safe": fos >= 1.0, "dT_yield": dT_yield,
        "material": _material_info(mat),
    }


# ---------------------------------------------------------------------------
# 05 Bearings
# ---------------------------------------------------------------------------


def bearing(args):
    C, P, kind, rpm = args["C"], args["P"], args["type"], args["rpm"]
    target_h = args["target_hours"]
    r = bearing_life.bearing_l10_life(C, P, kind, rpm)
    target_rev = target_h * rpm * 60.0 / 1e6
    C_req = bearing_life.required_dynamic_load_rating(P, target_rev, kind)
    loads = [P * (0.25 + 2.75 * i / 80) for i in range(81)]
    curve = [bearing_life.bearing_l10_life(C, p, kind, rpm).l10_hours for p in loads]
    return {
        "l10_rev": r.l10_revolutions,
        "l10_hours": r.l10_hours,
        "required_C": C_req,
        "meets_target": r.l10_hours >= target_h,
        "years_8h": r.l10_hours / (8 * 250),          # one shift, 250 working days
        "years_24h": r.l10_hours / (24 * 365),
        "curve_P": loads,
        "curve_h": curve,
        "exponent": bearing_life.life_exponent(kind),
    }


# ---------------------------------------------------------------------------
# 06 Buckling
# ---------------------------------------------------------------------------


def buckling(args):
    mat = _material(args["material"])
    _, _, A, I_weak = _section(args)
    L, end, Papp = args["L"], args["end"], args["P"]
    r = column_buckling.column_critical_load(L, A, I_weak, mat, end, Papp or None)
    E, Sy = mat.elastic_modulus, mat.yield_strength
    t = r.transition_slenderness
    s_max = max(250.0, r.slenderness_ratio * 1.25)
    sl, euler, johnson = [], [], []
    for i in range(1, 161):
        s = s_max * i / 160
        sl.append(s)
        euler.append(math.pi ** 2 * E / s ** 2)
        johnson.append(column_buckling.johnson_critical_stress(E, Sy, s) if s < t else None)
    return {
        "critical_load": r.critical_load,
        "critical_stress": r.critical_stress,
        "slenderness": r.slenderness_ratio,
        "transition": t,
        "method": r.method,
        "K": column_buckling.effective_length_factor(end),
        "r": column_buckling.radius_of_gyration(I_weak, A),
        "A": A,
        "I": I_weak,
        "fos": r.factor_of_safety if Papp else None,
        "safe": r.is_safe if Papp else None,
        "applied_stress": (Papp / A) if Papp else None,
        "material": _material_info(mat),
        "curve_s": sl, "curve_euler": euler, "curve_johnson": johnson,
    }


# ---------------------------------------------------------------------------
# 09 Fatigue
# ---------------------------------------------------------------------------


def _log_points(lo, hi, n):
    return [lo * (hi / lo) ** (k / (n - 1)) for k in range(n)]


def fatigue_check(args):
    mat = _material(args["material"])
    spec = args.get("specimen_se") if mat.category != "Steel" else None
    r = fatigue.fatigue_analysis(
        args["smax"], args["smin"], material=mat, finish=args["finish"],
        diameter=args.get("d") or None, load_type=args["load_type"],
        criterion=args["criterion"], kf=args["kf"],
        reliability=args["reliability"], specimen_endurance_limit=spec,
    )
    sut, sy, se = r.ultimate_strength, r.yield_strength, r.endurance_limit
    env = {}
    for c in fatigue.CRITERIA:
        ms, as_ = fatigue.failure_envelope(c, se, sut, sy, points=81)
        env[c] = {"m": ms, "a": as_}
    others = {c: fatigue.fatigue_factor_of_safety(r.alternating_stress, r.mean_stress, se, sut, sy, c)
              for c in fatigue.CRITERIA}
    # S-N line from 10^3 to 10^6 cycles, flat beyond
    sn_n, sn_s = [], []
    if r.sn_a:
        sn_n = _log_points(1e3, 1e6, 31)
        sn_s = [r.sn_a * n ** r.sn_b for n in sn_n]
    return {
        "sa": r.alternating_stress, "sm": r.mean_stress, "se": se,
        "sut": sut, "sy": sy, "nf": r.factor_of_safety, "ny": r.yield_factor_of_safety,
        "safe": r.is_safe, "governing": r.governing, "criterion": r.criterion,
        "life": r.cycles_to_failure, "infinite": r.infinite_life, "srev": r.reversed_stress,
        "marin": r.marin, "others": others, "envelopes": env,
        "sn_n": sn_n, "sn_s": sn_s, "f": fatigue.fatigue_strength_fraction(sut),
        "material": _material_info(mat), "report": r.report(),
    }


# ---------------------------------------------------------------------------
# 10 Shafts
# ---------------------------------------------------------------------------


def shaft(args):
    mat = _material(args["material"])
    d, Ma, Tm = args["d"], args["Ma"], args["Tm"]
    Kf, Kfs, n_target = args["kf"], args["kfs"], args["n_target"]
    common = dict(material=mat, Kf=Kf, Kfs=Kfs, finish=args["finish"],
                  reliability=args["reliability"], criterion=args["criterion"])
    r = shafts.shaft_analysis(d, Ma=Ma, Tm=Tm, **common)
    design = shafts.design_shaft(Ma=Ma, Tm=Tm, n=n_target, **common)
    # n against d for every criterion, each with Se re-evaluated at that d
    lo, hi = 0.4 * min(d, design.diameter), 1.8 * max(d, design.diameter)
    ds = [lo + (hi - lo) * k / 120 for k in range(121)]
    curves = {c: [] for c in shafts.CRITERIA}
    yield_curve = []
    for di in ds:
        se, _ = shafts.shaft_endurance_limit(di, mat, args["finish"], args["reliability"])
        for c in shafts.CRITERIA:
            curves[c].append(shafts.fatigue_safety_factor(
                di, Ma, 0, 0, Tm, endurance_limit=se, ultimate_strength=mat.ultimate_strength,
                yield_strength=mat.yield_strength, Kf=Kf, Kfs=Kfs, criterion=c))
        yield_curve.append(shafts.yield_safety_factor(di, Ma, 0, 0, Tm, yield_strength=mat.yield_strength,
                                                      Kf=Kf, Kfs=Kfs))
    L, m, x, rpm = args["L"], args["mass"], args["x"], args["rpm"]
    cs = shafts.critical_speed(L, d, mat, [x * L], [m]) if m > 0 else shafts.critical_speed(L, d, mat)
    twist = shafts.angle_of_twist(Tm, L, d, mat)
    w_run = rpm * 2 * math.pi / 60.0
    power = Tm * w_run
    return {
        "nf": r.fatigue_factor_of_safety, "ny": r.yield_factor_of_safety,
        "safe": r.is_safe, "se": r.endurance_limit, "sa": r.sigma_a, "sm": r.sigma_m,
        "marin": r.marin, "criterion": r.criterion,
        "d_min": design.diameter, "d_min_iter": design.iterations,
        "curve_d": ds, "curves": curves, "curve_yield": yield_curve,
        "crit_rpm": cs.rpm, "crit_shaft_rpm": cs.shaft * 60 / (2 * math.pi),
        "crit_rayleigh_rpm": (cs.rayleigh * 60 / (2 * math.pi)) if m > 0 else None,
        "deflection": cs.deflections[0] if cs.deflections else 0.0,
        "speed_ratio": rpm / cs.rpm if cs.rpm else 0.0,
        "twist_deg": math.degrees(twist), "power": power,
        "material": _material_info(mat), "report": r.report(),
    }


# ---------------------------------------------------------------------------
# 11 Springs
# ---------------------------------------------------------------------------


def spring(args):
    d, D, Na, L0 = args["d"], args["D"], args["Na"], args["L0"]
    r = springs.spring_analysis(
        d, D, Na, L0, F_max=args["Fmax"], F_min=args["Fmin"], wire=args["wire"],
        end_type=args["end_type"], buckling_ends=args["ends"],
        criterion=args["criterion"], peened=bool(args.get("peened")),
    )
    w = springs.get_wire(args["wire"])
    # force at which the wire reaches its torsional yield strength
    F_yield = r.torsional_yield * math.pi * d ** 3 / (8 * r.KB * D)
    others = {}
    tau_a, tau_m = (r.tau_max - r.tau_min) / 2, (r.tau_max + r.tau_min) / 2
    for c in springs.SPRING_CRITERIA:
        others[c] = springs.fatigue_factor_of_safety(tau_a, tau_m, r.ultimate_strength, c, r.peened)[0]
    return {
        "rate": r.rate, "C": r.C, "KB": r.KB, "Nt": r.total_coils, "Ls": r.solid_length,
        "pitch": r.pitch, "sut": r.ultimate_strength, "ssy": r.torsional_yield,
        "E": r.E, "G": r.G, "tau_min": r.tau_min, "tau_max": r.tau_max,
        "tau_solid": r.tau_solid, "F_solid": r.F_solid, "F_yield": F_yield,
        "ns": r.static_factor_of_safety, "ns_solid": r.solid_factor_of_safety,
        "nf": r.fatigue_factor_of_safety, "others": others, "overrun": r.overrun,
        "L_stable": r.stability_length, "y_cr": r.critical_deflection,
        "buckles": r.buckles, "surge": r.surge_hz, "safe": r.is_safe,
        "checks": r.checks(), "notes": r.notes, "end_type": r.end_type,
        "wire_name": w.name, "d_range": list(w.d_range), "report": r.report(),
    }


# ---------------------------------------------------------------------------
# 12 Bolted joints
# ---------------------------------------------------------------------------

# ISO 7089 plain washer thickness by size, mm
_WASHER_T = {"M3": 0.5, "M4": 0.8, "M5": 1.0, "M6": 1.6, "M8": 1.6, "M10": 2.0, "M12": 2.5,
             "M14": 2.5, "M16": 3.0, "M20": 3.0, "M24": 4.0, "M30": 4.0, "M36": 5.0}


def _wileman_material(mat) -> str:
    cat = mat.category.lower()
    if "alum" in cat:
        return "aluminum"
    if "iron" in cat:
        return "gray cast iron"
    if "copper" in cat:
        return "copper"
    return "steel"


def joint(args):
    size = args["size"]
    th = bolted_joints.thread(size)
    m1, m2 = _material(args["mat1"]), _material(args["mat2"])
    layers = []
    tw = _WASHER_T[th.size] * 1e-3 if args.get("washers") else 0.0
    if tw:
        layers.append((tw, bolted_joints.E_STEEL))
    layers += [(args["t1"], m1.elastic_modulus), (args["t2"], m2.elastic_modulus)]
    if tw:
        layers.append((tw, bolted_joints.E_STEEL))
    common = dict(P_max=args["Pmax"], P_min=args["Pmin"], grade=args["grade"],
                  bolts=int(args["bolts"]), torque_coefficient=args["K"],
                  member_material=_wileman_material(m1))
    if args["preload_mode"] == "torque":
        r = bolted_joints.joint_analysis(size, layers, torque=args["torque"], **common)
    else:
        pc = bolted_joints.property_class(args["grade"])
        r = bolted_joints.joint_analysis(size, layers, preload=args["pct"] * th.At * pc["Sp"], **common)
    return {
        "size": r.size, "d": th.d, "pitch": th.pitch, "At": th.At, "nut": th.nut_height,
        "washer": tw, "L": r.bolt_length, "grip": r.grip, "ld": r.ld, "lt": r.lt,
        "LT": bolted_joints.thread_length(th.d, r.bolt_length),
        "kb": r.kb, "km": r.km, "C": r.C,
        # Wileman's fit is for members of one material (washers ignored)
        "km_w": (bolted_joints.member_stiffness_wileman(th.d, r.grip, m1.elastic_modulus,
                                                        _wileman_material(m1))
                 if m1.elastic_modulus == m2.elastic_modulus else None),
        "Fi": r.preload, "T": r.torque, "pct": r.preload / (th.At * r.Sp),
        "P": r.P_max, "Pmin": r.P_min, "P0": r.separation_load,
        "Fb": r.bolt_load_max, "Fm": r.member_load_max,
        "np": r.yield_factor, "nL": r.load_factor, "n0": r.separation_factor,
        "nf": r.fatigue_factor, "sa": r.sigma_a, "sm": r.sigma_m, "si": r.sigma_i,
        "Sp": r.Sp, "Sut": r.Sut, "Se": r.Se, "governing": r.governing, "safe": r.is_safe,
        "frusta": [{"t": f[0], "D": f[1], "E": f[2], "k": f[3]} for f in r.frusta],
        "mat1": _material_info(m1), "mat2": _material_info(m2), "report": r.report(),
    }


# ---------------------------------------------------------------------------
# 07 Materials
# ---------------------------------------------------------------------------


def materials(args):
    out = []
    for key, m in _materials().items():
        info = _material_info(m)
        info["id"] = key
        info["specific_stiffness"] = m.elastic_modulus / m.density
        info["specific_strength"] = m.yield_strength / m.density
        out.append(info)
    return {"materials": out}


# ---------------------------------------------------------------------------
# 08 Units
# ---------------------------------------------------------------------------

_UNIT_TABLES = {
    "length": (unit_converter._LENGTH_TO_M, unit_converter.convert_length),
    "force": (unit_converter._FORCE_TO_N, unit_converter.convert_force),
    "stress": (unit_converter._STRESS_TO_PA, unit_converter.convert_stress),
    "torque": (unit_converter._TORQUE_TO_NM, unit_converter.convert_torque),
    "power": (unit_converter._POWER_TO_W, unit_converter.convert_power),
}


def units(args):
    cat, value, frm, to = args["category"], args["value"], args["from"], args["to"]
    if cat == "temperature":
        options = ["C", "F", "K"]
        conv = unit_converter.convert_temperature
    else:
        table, conv = _UNIT_TABLES[cat]
        options = list(table.keys())
    return {
        "result": conv(value, frm, to),
        "all": [{"unit": u, "value": conv(value, frm, u)} for u in options],
        "options": options,
    }


def unit_options():
    out = {cat: list(t.keys()) for cat, (t, _) in _UNIT_TABLES.items()}
    out["temperature"] = ["C", "F", "K"]
    return out


def catalog(_args=None):
    """Everything the UI needs to build its dropdowns."""
    return {
        "materials": [{"id": k, "name": m.name, "category": m.category, "E": m.elastic_modulus}
                      for k, m in _materials().items()],
        "units": unit_options(),
        "end_conditions": list(column_buckling.END_CONDITIONS.keys()),
        "finishes": list(fatigue.SURFACE_FINISH.keys()),
        "spring_wires": [{"id": k, "name": w.name, "d_range": list(w.d_range)}
                         for k, w in springs.WIRES.items()],
        "threads": list(bolted_joints.METRIC_COARSE),
        "property_classes": list(bolted_joints.PROPERTY_CLASSES),
    }


# ---------------------------------------------------------------------------

HANDLERS = {
    "beam": beam, "stress": stress, "gears": gears, "thermal": thermal,
    "bearing": bearing, "buckling": buckling, "fatigue": fatigue_check, "shaft": shaft,
    "spring": spring, "joint": joint,
    "materials": materials,
    "units": units, "catalog": catalog,
}


def call(name: str, payload: str) -> str:
    """Entry point used by the web worker: JSON in, JSON out, errors included."""
    try:
        args = json.loads(payload) if payload else {}
        result = HANDLERS[name](args)
        return json.dumps({"ok": True, "result": _clean(result)})
    except Exception as exc:  # surface any problem to the UI as a message
        return json.dumps({"ok": False, "error": str(exc), "error_type": type(exc).__name__})

"""
Tests for playground/py/bridge.py, the adapter the live web playground uses.

Each handler must succeed on the playground's default inputs, return
numbers that match calling mech_toolkit directly, and report bad input as
a message instead of crashing.
"""

import json

import pytest
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "playground", "py"))

import bridge  # noqa: E402
from mech_toolkit import beam_calculator, bearing_life, column_buckling, gear_ratio  # noqa: E402


def call(name, args):
    out = json.loads(bridge.call(name, json.dumps(args)))
    return out


def ok(name, args):
    out = call(name, args)
    assert out["ok"], out
    return out["result"]


BEAM = dict(support="cantilever", load_type="point", L=2.0, P=400.0, material="structural steel a36",
            section="rect", b=0.025, h=0.060, d=0.03, do=0.06, di=0.05)


def test_beam_matches_toolkit_for_every_case():
    I, c = beam_calculator.rectangular_section(0.025, 0.060)
    cases = {
        ("cantilever", "point"): beam_calculator.cantilever_point_load,
        ("cantilever", "udl"): beam_calculator.cantilever_udl,
        ("simple", "point"): beam_calculator.simply_supported_center_load,
        ("simple", "udl"): beam_calculator.simply_supported_udl,
    }
    for (support, load_type), fn in cases.items():
        r = ok("beam", {**BEAM, "support": support, "load_type": load_type})
        ref = fn(2.0, 400.0, I, c, "structural steel a36")
        assert math.isclose(r["max_stress"], ref.max_stress)
        assert math.isclose(r["max_deflection"], ref.max_deflection)
        # the plotted curve must reach the reported maximum
        assert math.isclose(max(abs(y) for y in r["y"]), ref.max_deflection, rel_tol=1e-6)
        # bending moment diagram peaks at the reported max moment
        assert math.isclose(max(abs(m) for m in r["M"]), abs(ref.max_moment), rel_tol=1e-3)


def test_beam_offset_point_load_uses_the_general_case():
    I, c = beam_calculator.rectangular_section(0.025, 0.060)
    r = ok("beam", {**BEAM, "support": "simple", "a": 0.5})
    ref = beam_calculator.simply_supported_point_load(2.0, 400.0, 0.5, I, c, "structural steel a36")
    assert r["max_moment"] == pytest.approx(ref.max_moment)
    assert r["max_deflection"] == pytest.approx(ref.max_deflection)
    assert r["reactions"]["R1"] == pytest.approx(300.0)
    assert r["reactions"]["R2"] == pytest.approx(100.0)
    # the moment diagram peaks under the load, the deflection does not
    assert max(r["M"]) == pytest.approx(ref.max_moment, rel=2e-2)
    assert max(r["y"]) == pytest.approx(ref.max_deflection, rel=1e-4)
    assert 0.5 < r["x_peak"] < 1.0
    # at midspan the result is the familiar PL/4 case
    mid = ok("beam", {**BEAM, "support": "simple", "a": 1.0})
    assert mid["max_moment"] == pytest.approx(400.0 * 2.0 / 4)
    assert mid["reactions"] == {"R1": 200.0, "R2": 200.0}


def test_beam_load_off_the_span_is_an_error_message():
    out = call("beam", {**BEAM, "support": "simple", "a": 2.5})
    assert not out["ok"] and "between the supports" in out["error"]


def test_beam_bad_tube_is_an_error_message():
    out = call("beam", {**BEAM, "section": "tube", "do": 0.04, "di": 0.05})
    assert not out["ok"] and "inner diameter" in out["error"]


def test_stress_principal_values():
    r = ok("stress", dict(sx=80e6, sy=-20e6, txy=30e6, material="structural steel a36"))
    assert math.isclose(r["sigma_1"] + r["sigma_2"], 60e6)
    assert math.isclose(r["tau_max"], math.hypot(50e6, 30e6))
    assert r["safe"] is True


def test_gears_shaft_speeds_and_torques():
    r = ok("gears", dict(stages=[[18, 54], [16, 48]], rpm=1750, torque=4.5, efficiency=0.97, module=2))
    train = gear_ratio.GearTrain([gear_ratio.GearStage(18, 54), gear_ratio.GearStage(16, 48)])
    assert math.isclose(r["overall_ratio"], 9.0)
    assert math.isclose(r["shafts"][-1]["rpm"], train.output_speed(1750))
    assert math.isclose(r["shafts"][-1]["torque"], train.output_torque(4.5, 0.97))
    assert math.isclose(r["stages"][0]["center_distance"], 72.0)


def test_thermal_both_modes():
    r = ok("thermal", dict(mode="expansion", material="aluminum 6061-t6", L=1.0, dT=60))
    assert math.isclose(r["dL"], 23.6e-6 * 60)
    h = ok("thermal", dict(mode="heat", k=0.8, A=10, t=0.2, dT=20, h=10))
    assert math.isclose(h["q"], 20 / (0.2 / 8 + 1 / 100))
    assert math.isclose(h["dT_wall"] + h["dT_film"], 20)


def test_bearing_life_and_required_rating_agree():
    r = ok("bearing", dict(C=14000, P=2000, type="ball", rpm=1800, target_hours=20000))
    assert math.isclose(r["l10_hours"], bearing_life.bearing_l10_life(14000, 2000, "ball", 1800).l10_hours)
    # a bearing with exactly the required rating just meets the target
    again = bearing_life.bearing_l10_life(r["required_C"], 2000, "ball", 1800).l10_hours
    assert math.isclose(again, 20000, rel_tol=1e-9)


def test_buckling_matches_toolkit():
    args = dict(section="circle", d=0.03, b=0.03, h=0.04, do=0.048, di=0.04, L=1.5,
                end="pinned-pinned", P=20000, material="structural steel a36")
    r = ok("buckling", args)
    A = math.pi * 0.03 ** 2 / 4
    I, _ = beam_calculator.circular_section(0.03)
    ref = column_buckling.column_critical_load(1.5, A, I, "structural steel a36", "pinned-pinned", 20000)
    assert math.isclose(r["critical_load"], ref.critical_load)
    assert r["method"] == ref.method


def test_materials_units_and_catalog():
    mats = ok("materials", {})["materials"]
    assert any(m["id"] == "structural steel a36" for m in mats)
    u = ok("units", {"category": "length", "value": 1, "from": "in", "to": "mm"})
    assert math.isclose(u["result"], 25.4)
    t = ok("units", {"category": "temperature", "value": 212, "from": "F", "to": "C"})
    assert math.isclose(t["result"], 100)
    cat = ok("catalog", {})
    assert set(cat["end_conditions"]) == set(column_buckling.END_CONDITIONS)
    # every material id in the catalog resolves (some display names differ from their keys)
    for m in cat["materials"]:
        ok("thermal", dict(mode="expansion", material=m["id"], L=1, dT=10))


def test_bridge_imports_without_numpy_or_matplotlib():
    """The browser build ships no numpy/matplotlib, so the bridge must not need them."""
    import subprocess
    code = ("import sys; sys.path[:0] = [%r, %r]; import bridge; "
            "assert 'matplotlib' not in sys.modules and 'numpy' not in sys.modules") % (
        ROOT, os.path.join(ROOT, "playground", "py"))
    subprocess.run([sys.executable, "-c", code], check=True)


# ------------------------------------------------------------ fatigue, shafts

from mech_toolkit import fatigue, shafts  # noqa: E402

FATIGUE = dict(smax=150e6, smin=-30e6, kf=1.6, load_type="bending", d=0.025, material="aisi 1045 steel",
               specimen_se=96.5e6, finish="machined", reliability=0.5, criterion="goodman")


def test_fatigue_matches_toolkit_for_every_criterion():
    for c in fatigue.CRITERIA:
        r = ok("fatigue", {**FATIGUE, "criterion": c})
        ref = fatigue.fatigue_analysis(150e6, -30e6, material="aisi 1045 steel", diameter=0.025,
                                       kf=1.6, criterion=c)
        assert math.isclose(r["nf"], ref.factor_of_safety)
        assert math.isclose(r["others"][c], ref.factor_of_safety)
        assert math.isclose(r["se"], ref.endurance_limit)
        # every envelope starts at Se and is plotted with enough points
        assert math.isclose(r["envelopes"][c]["a"][0], r["se"]) and len(r["envelopes"][c]["m"]) > 40


def test_fatigue_infinite_life_is_sent_as_null_and_finite_life_as_number():
    r = ok("fatigue", FATIGUE)
    assert r["infinite"] and r["life"] is None
    r = ok("fatigue", {**FATIGUE, "smax": 300e6, "smin": -300e6})
    assert not r["infinite"] and r["life"] > 1e3
    assert r["sn_n"][0] == 1e3 and math.isclose(r["sn_n"][-1], 1e6)


def test_fatigue_uses_specimen_strength_only_for_non_steels():
    steel = ok("fatigue", {**FATIGUE, "specimen_se": 1e6})
    assert steel["marin"]["se_prime"] > 1e8  # ignored for steel
    alu = ok("fatigue", {**FATIGUE, "material": "aluminum 6061-t6", "smax": 60e6, "smin": -20e6})
    assert math.isclose(alu["marin"]["se_prime"], 96.5e6)


def test_fatigue_axial_ignores_diameter():
    r = ok("fatigue", {**FATIGUE, "load_type": "axial", "d": None})
    assert r["marin"]["kb"] == 1.0 and r["marin"]["kc"] == 0.85


SHAFT = dict(Ma=150.0, Tm=120.0, d=0.035, kf=1.7, kfs=1.5, n_target=2.0, material="aisi 1045 steel",
             finish="machined", reliability=0.99, criterion="goodman", rpm=1750.0, L=0.6, mass=8.0, x=0.4)


def test_shaft_matches_toolkit():
    r = ok("shaft", SHAFT)
    kw = dict(material="aisi 1045 steel", Kf=1.7, Kfs=1.5, finish="machined", reliability=0.99, criterion="goodman")
    ref = shafts.shaft_analysis(0.035, Ma=150, Tm=120, **kw)
    assert math.isclose(r["nf"], ref.fatigue_factor_of_safety)
    assert math.isclose(r["ny"], ref.yield_factor_of_safety)
    best = shafts.design_shaft(Ma=150, Tm=120, n=2.0, **kw)
    assert math.isclose(r["d_min"], best.diameter)
    cs = shafts.critical_speed(0.6, 0.035, "aisi 1045 steel", [0.24], [8.0])
    assert math.isclose(r["crit_rpm"], cs.rpm)
    assert math.isclose(r["speed_ratio"], 1750 / cs.rpm)


def test_shaft_curve_passes_through_the_design_point():
    r = ok("shaft", SHAFT)
    ds, ns = r["curve_d"], r["curves"]["goodman"]
    assert ds[0] < r["d_min"] < ds[-1] and ds[0] < 0.035 < ds[-1]
    assert all(b > a for a, b in zip(ns, ns[1:]))  # n grows with d
    k = min(range(len(ds)), key=lambda j: abs(ds[j] - r["d_min"]))
    assert math.isclose(ns[k], 2.0, rel_tol=0.08)


def test_shaft_without_gear_uses_bare_shaft_speed_and_rejects_aluminium():
    r = ok("shaft", {**SHAFT, "mass": 0})
    assert math.isclose(r["crit_rpm"], r["crit_shaft_rpm"]) and r["crit_rayleigh_rpm"] is None
    out = call("shaft", {**SHAFT, "material": "aluminum 6061-t6"})
    assert not out["ok"] and "steel" in out["error"]


SPRING = dict(d=0.002, D=0.014, Na=8, L0=0.048, Fmin=40.0, Fmax=100.0, wire="a228",
              end_type="squared-ground", ends="fixed-fixed", criterion="gerber", peened=False)


def test_spring_matches_toolkit():
    from mech_toolkit import springs
    r = ok("spring", SPRING)
    direct = springs.spring_analysis(0.002, 0.014, 8, 0.048, F_max=100, F_min=40, wire="a228")
    assert math.isclose(r["rate"], direct.rate)
    assert math.isclose(r["nf"], direct.fatigue_factor_of_safety)
    assert math.isclose(r["nf"], r["others"]["gerber"])
    # the yield force puts the wire exactly at Ssy
    assert math.isclose(springs.shear_stress(r["F_yield"], 0.014, 0.002), r["ssy"], rel_tol=1e-9)
    assert r["y_cr"] is None and r["safe"]  # stable: infinity sent as null


def test_spring_reports_bad_geometry():
    out = call("spring", {**SPRING, "L0": 0.015})
    assert not out["ok"] and "solid length" in out["error"]


JOINT = dict(size="M12", grade="8.8", bolts=4, t1=0.020, mat1="structural steel a36",
             t2=0.020, mat2="gray cast iron", washers=True, preload_mode="pct", pct=0.75,
             torque=90.0, K=0.2, Pmax=60e3, Pmin=0.0)


def test_joint_matches_toolkit():
    from mech_toolkit import bolted_joints as bj
    r = ok("joint", JOINT)
    layers = [(0.0025, bj.E_STEEL), (0.020, 200e9), (0.020, 110e9), (0.0025, bj.E_STEEL)]
    direct = bj.joint_analysis("M12", layers, P_max=60e3, bolts=4, preload=0.75 * 84.3e-6 * 600e6,
                               member_material="steel")
    assert math.isclose(r["C"], direct.C)
    assert math.isclose(r["grip"], 0.045)
    assert math.isclose(r["nf"], direct.fatigue_factor)
    assert math.isclose(r["pct"], 0.75)
    # symmetric stack: each cone covers one washer and one whole plate
    assert len(r["frusta"]) == 4


def test_joint_torque_mode_and_errors():
    r = ok("joint", {**JOINT, "preload_mode": "torque", "torque": 60.0})
    assert math.isclose(r["Fi"], 60 / (0.2 * 0.012))
    out = call("joint", {**JOINT, "preload_mode": "pct", "pct": 1.2})
    assert not out["ok"] and "proof load" in out["error"]


def test_catalog_lists_spring_wires_and_threads():
    cat = ok("catalog", {})
    assert {w["id"] for w in cat["spring_wires"]} >= {"a228", "a229", "a401"}
    assert "M12" in cat["threads"] and "10.9" in cat["property_classes"]

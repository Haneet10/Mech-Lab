"""
Tests for bolted_joints.py.

Expected values are hand calculations from the equations of Budynas &
Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 8, worked
independently here, plus the identities a preloaded joint must satisfy.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import bolted_joints as bj  # noqa: E402

IN, PSI = 0.0254, 6894.757
LBF_IN = 4.4482216 / 0.0254
MM = 1e-3


def test_member_stiffness_example_8_2_setup():
    # Two 1/2 in steel plates (30 Mpsi) and a 0.095 in washer, 1/2 in bolt.
    # Grip 1.095 in, every frustum is steel, so the stack is two frusta of
    # height 0.5475 in from a 0.75 in face:
    # k = 0.5774 pi E d / ln[(1.155 t + D - d)(D + d) / ((1.155 t + D + d)(D - d))]
    #   = 31.94 Mlbf/in, km = k / 2 = 15.97 Mlbf/in; Wileman gives 15.73 Mlbf/in.
    E = 30e6 * PSI
    layers = [(0.5 * IN, E), (0.5 * IN, E), (0.095 * IN, E)]
    m = bj.member_stiffness(0.5 * IN, layers)
    assert math.isclose(m["grip"] / IN, 1.095)
    assert math.isclose(m["km"] / LBF_IN / 1e6, 15.97, rel_tol=2e-3)
    kw = bj.member_stiffness_wileman(0.5 * IN, 1.095 * IN, E)
    assert math.isclose(kw / LBF_IN / 1e6, 15.73, rel_tol=2e-3)


def test_frusta_split_at_layer_boundaries():
    E = 207e9
    m = bj.member_stiffness(0.012, [(0.015, E), (0.010, E)])
    # head cone: 12.5 mm in the top plate; nut cone: 10 mm bottom + 2.5 mm top
    hs = [round(f[0] * 1e3, 6) for f in m["frusta"]]
    assert hs == [12.5, 10.0, 2.5]
    assert math.isclose(sum(hs), 25.0)
    # the second piece of the nut cone starts where the first one ended
    assert math.isclose(m["frusta"][2][1], 0.018 + 2 * 0.010 * bj.TAN30)


def test_equal_plates_match_closed_form_eq_8_22():
    E, d, l = 207e9, 0.010, 0.040
    km = bj.member_stiffness(d, [(l / 2, E), (l / 2, E)])["km"]
    closed = 0.5774 * math.pi * E * d / (2 * math.log(5 * (0.5774 * l + 0.5 * d) / (0.5774 * l + 2.5 * d)))
    assert math.isclose(km, closed, rel_tol=1e-4)


def test_softer_layer_lowers_member_stiffness():
    d = 0.010
    steel = bj.member_stiffness(d, [(0.02, 207e9), (0.02, 207e9)])["km"]
    mixed = bj.member_stiffness(d, [(0.02, 207e9), (0.02, 71e9)])["km"]
    alu = bj.member_stiffness(d, [(0.02, 71e9), (0.02, 71e9)])["km"]
    assert alu < mixed < steel
    assert math.isclose(alu / steel, 71 / 207, rel_tol=1e-9)


def test_bolt_stiffness_hand_calc():
    # M12 x 50 through a 30 mm grip: LT = 2*12 + 6 = 30 mm, so ld = 20, lt = 10
    th = bj.thread("M12")
    b = bj.bolt_stiffness(th.d, th.At, 0.030, 0.050)
    assert math.isclose(b["LT"], 0.030) and math.isclose(b["ld"], 0.020) and math.isclose(b["lt"], 0.010)
    Ad, At, E = math.pi * 12 ** 2 / 4, 84.3, 207e3  # mm^2, MPa
    expected = Ad * At * E / (Ad * 10 + At * 20) * 1e3  # N/mm -> N/m
    assert math.isclose(b["kb"], expected, rel_tol=1e-9)


@pytest.mark.parametrize("L, LT", [(0.100, 0.030), (0.150, 0.036), (0.250, 0.049)])
def test_thread_length_eq_8_14(L, LT):
    assert math.isclose(bj.thread_length(0.012, L), LT)


def test_standard_length_rounds_up():
    assert bj.standard_length(0.0412) == pytest.approx(0.045)
    assert bj.standard_length(0.040) == pytest.approx(0.040)
    with pytest.raises(ValueError, match="300 mm"):
        bj.standard_length(0.5)


def test_preload_and_torque_m12_class_8_8():
    th, pc = bj.thread("M12"), bj.property_class("8.8")
    Fi = bj.recommended_preload(th.At, pc["Sp"])
    assert math.isclose(Fi, 0.75 * 84.3e-6 * 600e6)          # 37.9 kN
    T = bj.tightening_torque(Fi, th.d, 0.2)
    assert math.isclose(T, 0.2 * Fi * 0.012)                 # 91.0 N*m
    assert math.isclose(bj.preload_from_torque(T, th.d, "zinc-plated"), Fi)
    assert math.isclose(bj.recommended_preload(th.At, pc["Sp"], reused=False) / Fi, 1.2)


@pytest.fixture(scope="module")
def joint():
    # Two 20 mm steel flanges, M12 class 8.8, 4 bolts sharing 0-40 kN.
    return bj.joint_analysis("M12", [(0.020, 207e9), (0.020, 207e9)],
                             P_max=40e3, bolts=4, grade="8.8")


def test_joint_identities(joint):
    r = joint
    assert math.isclose(r.C, r.kb / (r.kb + r.km))
    assert 0.1 < r.C < 0.4  # typical for steel members
    # yield factor: bolt force C P + Fi against the proof load
    assert math.isclose(r.yield_factor * (r.C * r.P_max + r.preload), r.Sp * r.At)
    # load factor: at nL * P the bolt reaches its proof load
    assert math.isclose(r.C * r.load_factor * r.P_max + r.preload, r.Sp * r.At)
    # separation: at n0 * P the members just unload
    assert math.isclose((1 - r.C) * r.separation_factor * r.P_max, r.preload)
    assert math.isclose(r.separation_load, r.separation_factor * r.P_max)
    assert r.member_load_max < 0 and r.bolt_load_max > r.preload


def test_joint_fatigue_matches_simplified_goodman(joint):
    # P from 0: Sa = Se (Sut - sigma_i) / (Sut + Se), n_f = Sa / sigma_a (Eq. 8-38)
    r = joint
    Sa = r.Se * (r.Sut - r.sigma_i) / (r.Sut + r.Se)
    assert math.isclose(r.fatigue_factor, Sa / r.sigma_a, rel_tol=1e-9)
    assert math.isclose(r.sigma_a, r.C * r.P_max / (2 * r.At))


def test_default_length_clears_nut(joint):
    th = bj.thread("M12")
    assert joint.bolt_length >= joint.grip + th.nut_height
    assert round(joint.bolt_length * 1e3) in bj.PREFERRED_LENGTHS


def test_preload_raises_fatigue_and_separation_margin():
    layers = [(0.015, 207e9), (0.015, 207e9)]
    lo = bj.joint_analysis("M10", layers, P_max=8e3, preload=10e3)
    hi = bj.joint_analysis("M10", layers, P_max=8e3, preload=25e3)
    assert hi.separation_factor > lo.separation_factor
    assert hi.yield_factor < lo.yield_factor


def test_torque_input_and_report():
    r = bj.joint_analysis("M8", [(0.01, 207e9), (0.01, 71e9)], P_max=4e3, P_min=1e3,
                          torque=25, torque_coefficient="lubricated", grade="10.9")
    assert math.isclose(r.preload, 25 / (0.18 * 0.008))
    assert math.isclose(r.torque, 25)
    text = r.report()
    assert "Joint constant" in text and "M8" in text and "10.9" in text
    assert r.governing in ("yield", "load", "separation", "fatigue")


@pytest.mark.parametrize("kwargs, msg", [
    (dict(size="M7"), "Unknown thread size"),
    (dict(grade="7.7"), "Unknown property class"),
    (dict(preload=1e6), "exceeds the proof load"),
    (dict(preload=1e4, torque=50), "not both"),
    (dict(P_min=50e3), "P_min"),
    (dict(bolts=0), "at least one bolt"),
])
def test_helpful_errors(kwargs, msg):
    args = dict(size="M12", layers=[(0.02, 207e9)], P_max=10e3)
    args.update(kwargs)
    with pytest.raises(ValueError, match=msg):
        bj.joint_analysis(**args)


def test_torque_condition_names_are_checked():
    th = bj.thread("M12")
    assert math.isclose(bj.tightening_torque(1e4, th.d, "Lubricated"),
                        bj.tightening_torque(1e4, th.d, 0.18))
    with pytest.raises(ValueError, match="Unknown torque condition 'greased'"):
        bj.preload_from_torque(50, th.d, "greased")
    for bad in (0, -0.2, math.nan):
        with pytest.raises(ValueError, match="positive number"):
            bj.tightening_torque(1e4, th.d, bad)

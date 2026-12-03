"""
Tests for shafts.py.

Expected values are hand calculations and worked examples from Budynas &
Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 7.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import shafts as s  # noqa: E402
from mech_toolkit.fatigue import KPSI  # noqa: E402
from mech_toolkit.materials_database import Material  # noqa: E402

IN, LBF_IN, LBF = 0.0254, 0.1129848, 4.4482216

# Example 7-1: shoulder on a machined steel shaft, d = 1.100 in,
# Ma = 1260 lbf*in (rotating bending), Tm = 1100 lbf*in (steady torque),
# Sut = 105 kpsi, Sy = 82 kpsi, Kf = 1.58, Kfs = 1.39, Se = 29.3 kpsi.
EX71 = Material("Ex 7-1 steel", "Steel", 207e9, 82 * KPSI, 105 * KPSI, 7850, 0.29, 11e-6)
D71, MA71, TM71 = 1.1 * IN, 1260 * LBF_IN, 1100 * LBF_IN
SE71 = 29.3 * KPSI
K71 = dict(endurance_limit=SE71, ultimate_strength=105 * KPSI, yield_strength=82 * KPSI, Kf=1.58, Kfs=1.39)


@pytest.mark.parametrize("criterion, expected", [
    ("goodman", 1.62), ("soderberg", 1.56), ("gerber", 1.87), ("asme-elliptic", 1.88),
])
def test_shigley_example_7_1_fatigue(criterion, expected):
    n = s.fatigue_safety_factor(D71, MA71, 0, 0, TM71, criterion=criterion, **K71)
    assert math.isclose(n, expected, rel_tol=7e-3)


def test_shigley_example_7_1_yield():
    # sigma'_max = 18.3 kpsi, n_y = 82 / 18.3 = 4.48
    n = s.yield_safety_factor(D71, MA71, 0, 0, TM71, yield_strength=82 * KPSI, Kf=1.58, Kfs=1.39)
    assert math.isclose(n, 4.48, rel_tol=5e-3)


def test_shigley_example_7_1_endurance_limit():
    # ka = 0.787, kb = 0.870, ke = 0.814 (99 %) -> Se = 29.3 kpsi
    se, k = s.shaft_endurance_limit(D71, EX71, finish="machined", reliability=0.99)
    assert math.isclose(k["ka"], 0.787, rel_tol=2e-3)
    assert math.isclose(k["kb"], 0.870, rel_tol=3e-3)
    assert math.isclose(se / KPSI, 29.3, rel_tol=5e-3)


def test_von_mises_pure_bending_and_pure_torsion():
    d = 0.03
    sa, sm = s.von_mises_stresses(d, Ma=100)
    assert math.isclose(sa, 32 * 100 / (math.pi * d ** 3)) and sm == 0
    _, sm = s.von_mises_stresses(d, Tm=100)
    assert math.isclose(sm, math.sqrt(3) * 16 * 100 / (math.pi * d ** 3))


def test_minimum_diameter_inverts_safety_factor():
    for c in s.CRITERIA:
        d = s.minimum_diameter(2.0, MA71, 0, 0, TM71, criterion=c, **K71)
        n = s.fatigue_safety_factor(d, MA71, 0, 0, TM71, criterion=c, **K71)
        assert math.isclose(n, 2.0, rel_tol=1e-9), c


def test_safety_factor_scales_with_d_cubed():
    n1 = s.fatigue_safety_factor(0.02, 50, 0, 0, 40, **K71)
    n2 = s.fatigue_safety_factor(0.04, 50, 0, 0, 40, **K71)
    assert math.isclose(n2 / n1, 8.0)


def test_design_shaft_converges_with_size_factor():
    r = s.design_shaft(Ma=200, Tm=150, n=2.0, material="aisi 1045 steel", Kf=1.7, Kfs=1.5)
    assert math.isclose(r.fatigue_factor_of_safety, 2.0, rel_tol=1e-5)
    # Se must be the one for the final diameter, not the kb = 1 starting guess
    se, _ = s.shaft_endurance_limit(r.diameter, "aisi 1045 steel")
    assert math.isclose(se, r.endurance_limit)
    assert 1 < r.iterations < 20
    assert "DE-Goodman" in r.report()


def test_shaft_analysis_ok_and_errors():
    r = s.shaft_analysis(0.03, Ma=100, Tm=80, material="aisi 1045 steel")
    assert r.is_safe and r.factor_of_safety == min(r.fatigue_factor_of_safety, r.yield_factor_of_safety)
    with pytest.raises(ValueError, match="steel"):
        s.shaft_analysis(0.03, Ma=100, material="aluminum 6061-t6")
    with pytest.raises(ValueError, match="non-negative"):
        s.shaft_analysis(0.03, Ma=-100)
    with pytest.raises(ValueError, match="no load"):
        s.minimum_diameter(2, endurance_limit=1e8, ultimate_strength=5e8)


def test_angle_of_twist_hand_calc():
    # A36: G = 200e9 / (2*1.26) = 79.37 GPa; T = 100 N*m, L = 1 m, d = 20 mm
    # J = pi*0.02^4/32 = 1.5708e-8 -> theta = 100 / (79.37e9 * 1.5708e-8) = 0.0802 rad
    theta = s.angle_of_twist(100, 1.0, 0.02, "structural steel a36")
    assert math.isclose(theta, 0.08021, rel_tol=1e-3)


# Example 7-5: 1 in steel shaft, 31 in between bearings, gears of 35 lbf at
# 7 in and 55 lbf at 23 in. E = 30 Mpsi, rho = 0.282 lbm/in^3.
EX75 = Material("Ex 7-5 steel", "Steel", 30e6 * 6894.757, 1, 2, 0.282 * 27679.9, 0.29, 11e-6)
W75 = [35 * LBF / s.G0, 55 * LBF / s.G0]
X75 = [7 * IN, 23 * IN]


def test_influence_coefficients_example_7_5():
    EI = EX75.elastic_modulus * math.pi * IN ** 4 / 64
    to_in_per_lbf = LBF / IN
    d11 = s.influence_coefficient(X75[0], X75[0], 31 * IN, EI) * to_in_per_lbf
    d12 = s.influence_coefficient(X75[0], X75[1], 31 * IN, EI) * to_in_per_lbf
    d21 = s.influence_coefficient(X75[1], X75[0], 31 * IN, EI) * to_in_per_lbf
    d22 = s.influence_coefficient(X75[1], X75[1], 31 * IN, EI) * to_in_per_lbf
    assert math.isclose(d11, 2.061e-4, rel_tol=2e-3)
    assert math.isclose(d22, 2.475e-4, rel_tol=2e-3)
    assert math.isclose(d12, 1.734e-4, rel_tol=2e-3)
    assert math.isclose(d12, d21)  # Maxwell reciprocity


def test_critical_speeds_example_7_5():
    # Rayleigh 143.8 rad/s, Dunkerley 136.3 rad/s, bare shaft 520 rad/s
    cs = s.critical_speed(31 * IN, 1 * IN, EX75, X75, W75)
    assert math.isclose(cs.rayleigh, 143.8, rel_tol=3e-3)
    assert math.isclose(cs.dunkerley, 136.3, rel_tol=3e-3)
    assert math.isclose(cs.shaft, 520, rel_tol=3e-3)
    # Dunkerley is a lower bound, Rayleigh an upper bound
    assert cs.dunkerley < cs.rayleigh
    assert cs.combined < min(cs.rayleigh, cs.shaft)
    assert math.isclose(cs.rpm, cs.combined * 60 / (2 * math.pi))


def test_single_mass_rayleigh_is_exact():
    # One mass: Rayleigh and Dunkerley both reduce to sqrt(k/m) = sqrt(g / delta_static)
    m, L, d = 10.0, 0.8, 0.03
    cs = s.critical_speed(L, d, "aisi 1045 steel", [0.3], [m])
    assert math.isclose(cs.rayleigh, cs.dunkerley, rel_tol=1e-12)
    assert math.isclose(cs.rayleigh, math.sqrt(s.G0 / cs.deflections[0]), rel_tol=1e-12)


def test_bare_shaft_and_bad_positions():
    cs = s.critical_speed(1.0, 0.025, "aisi 1045 steel")
    assert cs.combined == cs.shaft and math.isinf(cs.rayleigh)
    with pytest.raises(ValueError, match="between the bearings"):
        s.critical_speed(1.0, 0.025, "aisi 1045 steel", [1.2], [5.0])
    with pytest.raises(ValueError, match="same length"):
        s.critical_speed(1.0, 0.025, "aisi 1045 steel", [0.5], [])

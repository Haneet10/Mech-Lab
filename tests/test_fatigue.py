"""
Tests for fatigue.py.

Expected values are hand calculations and worked examples from Budynas &
Nisbett, Shigley's Mechanical Engineering Design, 10th ed., Ch. 6. Shigley
works in kpsi; the conversions are done here so the module stays SI.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import fatigue as f  # noqa: E402
from mech_toolkit.materials_database import Material  # noqa: E402

MPa = 1e6
KPSI = f.KPSI

# Round numbers for the failure criteria:
#   Se = 200 MPa, Sut = 600 MPa, Sy = 400 MPa, sigma_a = 80 MPa, sigma_m = 120 MPa
SE, SUT, SY, SA, SM = 200 * MPa, 600 * MPa, 400 * MPa, 80 * MPa, 120 * MPa

# AISI 1050 cold-drawn, as used in Shigley Example 6-10
STEEL_1050_CD = Material("AISI 1050 CD", "Steel", 207e9, 84 * KPSI, 100 * KPSI, 7850, 0.29, 11e-6)


# --------------------------------------------------------------- stress cycle

def test_alternating_and_mean():
    # Cycling 200 to -40 MPa: sigma_a = 120, sigma_m = 80
    sa, sm = f.alternating_and_mean(200 * MPa, -40 * MPa)
    assert math.isclose(sa, 120 * MPa)
    assert math.isclose(sm, 80 * MPa)


# --------------------------------------------------------------- Marin factors

def test_uncorrected_endurance_limit_and_cap():
    assert math.isclose(f.uncorrected_endurance_limit(625 * MPa), 312.5 * MPa)
    # Above Sut = 1400 MPa the estimate caps at 700 MPa
    assert math.isclose(f.uncorrected_endurance_limit(1600 * MPa), 700 * MPa)


def test_surface_factor_matches_shigley_example_6_3():
    # Example 6-3: machined, Sut = 520 MPa -> ka = 4.51 * 520^-0.265 = 0.860
    assert math.isclose(f.surface_factor(520 * MPa, "machined"), 0.860, rel_tol=2e-3)


def test_surface_factor_ordering():
    # Smoother surfaces keep more of the endurance limit
    ks = [f.surface_factor(700 * MPa, s) for s in ("ground", "machined", "hot-rolled", "as-forged")]
    assert ks == sorted(ks, reverse=True)


def test_size_factor_hand_calc():
    # 32 mm rotating shaft: kb = 1.24 * 32^-0.107 = 0.856
    assert math.isclose(f.size_factor(0.032), 0.856, rel_tol=1e-3)


def test_size_factor_ranges():
    assert f.size_factor(None) == 1.0
    assert f.size_factor(0.002) == 1.0
    assert f.size_factor(0.050, "axial") == 1.0
    # Both branches agree closely at the 51 mm boundary
    assert math.isclose(f.size_factor(0.051), f.size_factor(0.0510001), rel_tol=1e-2)
    assert math.isclose(f.size_factor(0.100), 1.51 * 100 ** -0.157)
    with pytest.raises(ValueError):
        f.size_factor(0.300)


def test_reliability_factor_matches_table_6_5():
    table = {0.5: 1.000, 0.9: 0.897, 0.95: 0.868, 0.99: 0.814, 0.999: 0.753, 0.9999: 0.702}
    for r, ke in table.items():
        assert math.isclose(f.reliability_factor(r), ke, abs_tol=1.5e-3), r
    with pytest.raises(ValueError):
        f.reliability_factor(1.0)


def test_temperature_factor_matches_table_6_4():
    # Table 6-4 (S_T/S_RT): the Eq. 6-27 fit tracks the tabulated data within 1 %
    table = {20: 1.000, 100: 1.020, 150: 1.025, 250: 1.000, 300: 0.975, 400: 0.900, 500: 0.768}
    for t, kd in table.items():
        assert math.isclose(f.temperature_factor(t), kd, rel_tol=1e-2), t
    assert f.temperature_factor(None) == 1.0
    with pytest.raises(ValueError):
        f.temperature_factor(600)


def test_load_factor():
    assert f.load_factor("bending") == 1.0
    assert f.load_factor("Axial") == 0.85
    assert f.load_factor("torsion") == 0.59
    with pytest.raises(ValueError, match="Unknown load type"):
        f.load_factor("shear")


# --------------------------------------------------------------- notches

def test_notch_sensitivity_matches_shigley_example_7_1():
    # Example 7-1: r = 0.11 in, Sut = 105 kpsi -> q = 0.85 in bending
    q = f.notch_sensitivity(0.11 * 0.0254, 105 * KPSI, "bending")
    assert math.isclose(q, 0.85, abs_tol=5e-3)
    # Torsion is less notch sensitive in sqrt(a), so q is higher
    assert f.notch_sensitivity(0.11 * 0.0254, 105 * KPSI, "torsion") > q


def test_kf_between_one_and_kt():
    kf = f.fatigue_stress_concentration(1.68, 0.11 * 0.0254, 105 * KPSI)
    # Example 7-1: Kf = 1 + 0.85 * 0.68 = 1.58
    assert math.isclose(kf, 1.58, abs_tol=5e-3)
    assert 1.0 < kf < 1.68
    with pytest.raises(ValueError):
        f.fatigue_stress_concentration(0.9, 0.001, 600 * MPa)


# --------------------------------------------------------------- criteria

def test_goodman_hand_calc():
    # 1/n = 80/200 + 120/600 = 0.6
    assert math.isclose(f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, "goodman"), 1 / 0.6)


def test_soderberg_hand_calc():
    # 1/n = 80/200 + 120/400 = 0.7
    assert math.isclose(f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, "soderberg"), 1 / 0.7)


def test_gerber_satisfies_its_own_equation():
    n = f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, "gerber")
    assert math.isclose(n * SA / SE + (n * SM / SUT) ** 2, 1.0)


def test_asme_elliptic_hand_calc():
    # 1/n = sqrt(0.4^2 + 0.3^2) = 0.5
    assert math.isclose(f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, "ASME elliptic"), 2.0)


def test_criteria_ordering():
    # For a tensile mean, Soderberg < Goodman < Gerber (Fig. 6-27)
    n = {c: f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, c) for c in f.CRITERIA}
    assert n["soderberg"] < n["goodman"] < n["gerber"]


def test_compressive_mean_uses_alternating_only():
    assert math.isclose(f.fatigue_factor_of_safety(SA, -SM, SE, SUT, SY), SE / SA)
    assert f.fatigue_factor_of_safety(0, -SM, SE, SUT, SY) == math.inf


def test_criterion_errors():
    with pytest.raises(ValueError, match="Unknown criterion"):
        f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, "morrow")
    with pytest.raises(ValueError, match="yield_strength"):
        f.fatigue_factor_of_safety(SA, SM, SE, SUT, None, "soderberg")


def test_envelope_endpoints():
    for c in f.CRITERIA:
        ms, as_ = f.failure_envelope(c, SE, SUT, SY, points=11)
        assert math.isclose(as_[0], SE)
        assert as_[-1] == pytest.approx(0, abs=1e-6)
        assert ms[-1] == (SY if c in ("soderberg", "asme-elliptic") else SUT)


def test_operating_point_scaled_by_n_lies_on_envelope():
    # The defining property of n: (n*sm, n*sa) sits on the failure line
    for c in f.CRITERIA:
        n = f.fatigue_factor_of_safety(SA, SM, SE, SUT, SY, c)
        m, a = n * SM, n * SA
        end = SY if c in ("soderberg", "asme-elliptic") else SUT
        line = {"goodman": SE * (1 - m / end), "soderberg": SE * (1 - m / end),
                "gerber": SE * (1 - (m / SUT) ** 2),
                "asme-elliptic": SE * math.sqrt(1 - (m / SY) ** 2)}[c]
        assert math.isclose(a, line, rel_tol=1e-9), c


# --------------------------------------------------------------- S-N line

def test_fatigue_strength_matches_shigley_example_6_2():
    # Data of Example 6-2: 1050 HR, Sut = 90 kpsi, Se' = 45 kpsi, f = 0.867 (Fig. 6-18)
    #   a = (0.867*90)^2/45 = 135.3 kpsi, b = -0.0797, Sf(10^4) = 65 kpsi
    a, b = f.basquin_constants(90 * KPSI, 45 * KPSI, f=0.867)
    assert math.isclose(a / KPSI, 135.3, rel_tol=1e-3)
    assert math.isclose(b, -0.0797, abs_tol=2e-4)
    assert math.isclose(f.fatigue_strength_at(1e4, 90 * KPSI, 45 * KPSI, f=0.867) / KPSI, 65.0, rel_tol=1e-2)


def test_fatigue_strength_fraction_close_to_fig_6_18():
    # Fig. 6-18 reads f = 0.867 at 90 kpsi and about 0.82 at 120 kpsi; Eq. 6-10 is within 2 %
    assert math.isclose(f.fatigue_strength_fraction(90 * KPSI), 0.867, rel_tol=2e-2)
    assert math.isclose(f.fatigue_strength_fraction(120 * KPSI), 0.82, rel_tol=2e-2)
    assert f.fatigue_strength_fraction(60 * KPSI) == 0.9


def test_sn_line_hits_both_anchors():
    a, b = f.basquin_constants(SUT, SE)
    fs = f.fatigue_strength_fraction(SUT) * SUT
    assert math.isclose(a * 1e3 ** b, fs, rel_tol=1e-9)
    assert math.isclose(a * 1e6 ** b, SE, rel_tol=1e-9)


def test_cycles_to_failure_round_trip_and_infinite():
    s = f.fatigue_strength_at(2e5, SUT, SE)
    assert math.isclose(f.cycles_to_failure(s, SUT, SE), 2e5, rel_tol=1e-9)
    assert f.cycles_to_failure(0.99 * SE, SUT, SE) == math.inf


def test_equivalent_reversed_stress():
    # sa / (1 - sm/Sut) = 80 / (1 - 0.2) = 100 MPa
    assert math.isclose(f.equivalent_reversed_stress(SA, SM, SUT), 100 * MPa)
    assert f.equivalent_reversed_stress(SA, -SM, SUT) == SA


# --------------------------------------------------------------- full analysis

def test_shigley_example_6_10_gerber_and_asme():
    # 1.5 in bar, 1050 CD, axial load 0 to 16 kip, Kf = 1.85.
    # Shigley: sigma_a = sigma_m = 8.38 kpsi, Se = 33.9 kpsi,
    #          Gerber n_f = 3.68, ASME-elliptic n_f = 3.75, yield n_y = 5.01
    area = math.pi / 4 * (1.5 * 0.0254) ** 2
    smax = 16e3 * 4.4482216 / area
    common = dict(material=STEEL_1050_CD, load_type="axial", kf=1.85, diameter=1.5 * 0.0254)
    g = f.fatigue_analysis(smax, 0, criterion="gerber", **common)
    assert math.isclose(g.alternating_stress / KPSI, 8.38, rel_tol=2e-3)
    assert math.isclose(g.endurance_limit / KPSI, 33.9, rel_tol=5e-3)
    assert math.isclose(g.factor_of_safety, 3.68, rel_tol=5e-3)
    assert math.isclose(g.yield_factor_of_safety, 5.01, rel_tol=5e-3)
    e = f.fatigue_analysis(smax, 0, criterion="asme-elliptic", **common)
    assert math.isclose(e.factor_of_safety, 3.75, rel_tol=5e-3)
    assert g.infinite_life and g.is_safe


def test_finite_life_reported_on_sn_line():
    r = f.fatigue_analysis(300 * MPa, -300 * MPa, material="aisi 1045 steel", diameter=0.02)
    assert not r.infinite_life
    # the reported life must reproduce the reversed stress on the S-N line
    assert math.isclose(r.sn_a * r.cycles_to_failure ** r.sn_b, r.reversed_stress, rel_tol=1e-9)
    assert r.factor_of_safety < 1 and not r.is_safe
    assert "cycles" in r.report()


def test_marin_factors_returned_and_multiply_to_se():
    r = f.fatigue_analysis(200 * MPa, 0, material="aisi 1045 steel", diameter=0.03,
                           reliability=0.99, temperature_c=300)
    k = r.marin
    prod = k["ka"] * k["kb"] * k["kc"] * k["kd"] * k["ke"] * k["se_prime"]
    assert math.isclose(prod, r.endurance_limit)


def test_non_steel_needs_measured_endurance_limit():
    with pytest.raises(ValueError, match="no endurance limit"):
        f.fatigue_analysis(100 * MPa, 0, material="aluminum 6061-t6")
    r = f.fatigue_analysis(60 * MPa, -60 * MPa, material="aluminum 6061-t6",
                           specimen_endurance_limit=96.5 * MPa, finish="machined")
    assert r.endurance_limit < 96.5 * MPa


def test_endurance_limit_override_and_input_checks():
    r = f.fatigue_analysis(100 * MPa, 0, endurance_limit=150 * MPa)
    assert r.endurance_limit == 150 * MPa
    with pytest.raises(ValueError):
        f.fatigue_analysis(0, 100 * MPa)
    with pytest.raises(ValueError):
        f.fatigue_analysis(100 * MPa, 0, kf=0.5)

"""
Tests for springs.py.

Expected values are worked examples from Budynas & Nisbett, Shigley's
Mechanical Engineering Design, 10th ed., Ch. 10 (in US units, converted
here), plus closed-form checks. Table 10-4's SI constants differ from the
US ones by up to 0.3 % after conversion, hence the tolerances.
"""

import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import springs as s  # noqa: E402
from mech_toolkit.fatigue import KPSI  # noqa: E402

IN, LBF = 0.0254, 4.4482216
LBF_IN = LBF / IN


# --- Example 10-1: No. 16 music wire (0.037 in), OD 7/16 in, squared ends,
#     12.5 total turns. Ssy = 146 kpsi, F = 6.46 lbf, k = 4.13 lbf/in,
#     Ls = 0.500 in, L0 = 2.06 in, stable since 2.63 D / alpha = 2.11 in.

D101, d101 = (7 / 16 - 0.037) * IN, 0.037 * IN


def test_example_10_1_strength_and_yield_load():
    w = s.get_wire("a228")
    sut = w.ultimate_strength(d101)
    assert math.isclose(sut / KPSI, 324.6, rel_tol=4e-3)
    ssy = w.torsional_yield_ratio * sut
    C = s.spring_index(D101, d101)
    assert math.isclose(C, 10.82, rel_tol=1e-3)
    assert math.isclose(s.bergstrasser_factor(C), 1.124, rel_tol=1e-3)
    F = math.pi * d101 ** 3 * ssy / (8 * s.bergstrasser_factor(C) * D101)
    assert math.isclose(F / LBF, 6.46, rel_tol=6e-3)
    # the stress at that load is the torsional yield strength
    assert math.isclose(s.shear_stress(F, D101, d101), ssy, rel_tol=1e-12)


def test_example_10_1_rate_lengths_and_buckling():
    w = s.get_wire("a228")
    E, G = w.moduli(d101)
    assert G == pytest.approx(81.7e9)  # 0.94 mm wire, Table 10-5
    k = s.spring_rate(d101, D101, 10.5, G)
    assert math.isclose(k / LBF_IN, 4.13, rel_tol=5e-3)
    geo = s.end_geometry("squared", 10.5, d101, free_length=2.06 * IN)
    assert geo["total_coils"] == 12.5
    assert math.isclose(geo["solid_length"] / IN, 0.4995, rel_tol=1e-9)
    assert math.isclose(geo["pitch"] / IN, 0.186, rel_tol=5e-3)
    # Shigley's steel shortcut 2.63 D / alpha (alpha = 0.5) assumes
    # E = 30 Mpsi, G = 11.5 Mpsi, and calls the spring stable.
    E30, G115 = 30e6 * 6894.757, 11.5e6 * 6894.757
    L_stable = s.absolute_stability_length(D101, E30, G115, "fixed-fixed")
    assert math.isclose(L_stable / IN, 2.11, rel_tol=5e-3)
    assert math.isinf(s.critical_deflection(2.06 * IN, D101, E30, G115, "fixed-fixed"))
    # With the music-wire moduli of Table 10-5 the limit drops to 2.03 in, so
    # this 2.06 in spring is only conditionally stable: it would buckle at
    # about 1.45 in of travel, a little before it closes solid (1.56 in).
    assert math.isclose(s.absolute_stability_length(D101, E, G) / IN, 2.03, rel_tol=5e-3)
    y_cr = s.critical_deflection(2.06 * IN, D101, E, G, "fixed-fixed")
    assert 1.4 * IN < y_cr < (2.06 - 0.4995) * IN


# --- Example 10-4: music wire 0.092 in, OD 9/16 in, L0 = 4.375 in, Na = 21,
#     squared and ground, unpeened, 5 lbf preload to 35 lbf.
#     tau_a = 29.7, tau_m = 39.6 kpsi; n_f = 1.21 Gerber-Zimmerli, 1.18 Sines,
#     1.23 Goodman; surge frequency 281 Hz.

d104, D104 = 0.092 * IN, (9 / 16 - 0.092) * IN


@pytest.fixture(scope="module")
def ex104():
    return dict(d=d104, D=D104, Na=21, free_length=4.375 * IN,
                F_min=5 * LBF, F_max=35 * LBF, wire="a228", end_type="squared-ground")


def test_example_10_4_stresses(ex104):
    r = s.spring_analysis(**ex104)
    assert math.isclose(r.ultimate_strength / KPSI, 284.1, rel_tol=4e-3)
    assert math.isclose(r.KB, 1.287, rel_tol=1e-3)
    tau_a = (r.tau_max - r.tau_min) / 2
    tau_m = (r.tau_max + r.tau_min) / 2
    assert math.isclose(tau_a / KPSI, 29.7, rel_tol=4e-3)
    assert math.isclose(tau_m / KPSI, 39.6, rel_tol=4e-3)


@pytest.mark.parametrize("criterion, expected", [("gerber", 1.21), ("sines", 1.18), ("goodman", 1.23)])
def test_example_10_4_fatigue(ex104, criterion, expected):
    r = s.spring_analysis(**ex104, criterion=criterion)
    assert math.isclose(r.fatigue_factor_of_safety, expected, rel_tol=8e-3)


def test_example_10_4_surge_frequency(ex104):
    r = s.spring_analysis(**ex104)
    assert math.isclose(r.rate / LBF_IN, 48.1, rel_tol=6e-3)
    assert math.isclose(r.surge_hz, 281, rel_tol=8e-3)


# --- Closed-form and behavioural checks


def test_wahl_and_bergstrasser_agree_closely():
    # the two curvature factors differ by about 1 % over the useful range
    for C in (4, 6, 8, 10, 12):
        assert 0 < s.wahl_factor(C) / s.bergstrasser_factor(C) - 1 < 0.015


def test_rate_scales_with_d4_and_inverse_D3_Na():
    k0 = s.spring_rate(0.002, 0.016, 10, 79e9)
    assert math.isclose(s.spring_rate(0.004, 0.016, 10, 79e9), 16 * k0)
    assert math.isclose(s.spring_rate(0.002, 0.032, 10, 79e9), k0 / 8)
    assert math.isclose(s.spring_rate(0.002, 0.016, 20, 79e9), k0 / 2)
    assert math.isclose(s.active_coils_for_rate(k0, 0.002, 0.016, 79e9), 10)


def test_coils_for_rate_checks_geometry():
    with pytest.raises(ValueError, match="larger than the wire"):
        s.active_coils_for_rate(1000, 0.016, 0.002, 79e9)


@pytest.mark.parametrize("k, Na, rho, msg", [
    (0, 10, 7850, "rate"),
    (-500, 10, 7850, "rate"),
    (500, 0, 7850, "active coils"),
    (500, 10, 0, "density"),
])
def test_surge_frequency_rejects_non_positive_inputs(k, Na, rho, msg):
    with pytest.raises(ValueError, match=msg):
        s.surge_frequency(k, 0.002, 0.016, Na, rho)


@pytest.mark.parametrize("end, Nt, Ls, L0", [
    ("plain", 10, 11, 10 * 5 + 1),
    ("plain-ground", 11, 11, 11 * 5),
    ("squared", 12, 13, 10 * 5 + 3),
    ("squared-ground", 12, 12, 10 * 5 + 2),
])
def test_end_types_table_10_1(end, Nt, Ls, L0):
    g = s.end_geometry(end, 10, 1.0, pitch=5.0)
    assert g["total_coils"] == Nt
    assert math.isclose(g["solid_length"], Ls)
    assert math.isclose(g["free_length"], L0)
    back = s.end_geometry(end, 10, 1.0, free_length=L0)
    assert math.isclose(back["pitch"], 5.0)


def test_end_type_aliases():
    assert s.end_geometry("Squared & ground", 5, 1, pitch=3)["end_type"] == "squared-ground"
    assert s.end_geometry("closed", 5, 1, pitch=3)["end_type"] == "squared"


def test_critical_deflection_matches_absolute_stability_boundary():
    E, G = 200e9, 79e9
    D = 0.02
    L_abs = s.absolute_stability_length(D, E, G, "pivoted-pivoted")
    assert math.isinf(s.critical_deflection(0.999 * L_abs, D, E, G, "pivoted-pivoted"))
    y = s.critical_deflection(1.001 * L_abs, D, E, G, "pivoted-pivoted")
    assert math.isfinite(y)
    # just past the boundary the spring buckles at the deflection where
    # sqrt term vanishes: y = L0 * C1'
    assert math.isclose(y, 1.001 * L_abs * E / (2 * (E - G)), rel_tol=0.1)
    # a much longer spring buckles at a smaller fraction of its length
    y_long = s.critical_deflection(3 * L_abs, D, E, G, "pivoted-pivoted")
    assert y_long / (3 * L_abs) < y / (1.001 * L_abs)


def test_steel_stability_shortcut():
    # Shigley: for steels L0 < 2.63 D / alpha (with E = 30 Mpsi, G = 11.5 Mpsi)
    E, G = 30e6 * 6894.757, 11.5e6 * 6894.757
    for ends, alpha in s.BUCKLING_ENDS.items():
        assert math.isclose(s.absolute_stability_length(0.01, E, G, ends), 2.63 * 0.01 / alpha, rel_tol=1e-2)


def test_peening_raises_fatigue_factor(ex104):
    plain = s.spring_analysis(**ex104).fatigue_factor_of_safety
    peened = s.spring_analysis(**ex104, peened=True).fatigue_factor_of_safety
    assert peened > 1.4 * plain


def test_static_load_gives_zimmerli_sse():
    # tau_m = 0 (fully reversed is impossible in a compression spring, but the
    # formula's zero-mean limit is the endurance strength Sse)
    nf, ssa, sse = s.fatigue_factor_of_safety(100e6, 0.0, 1500e6, "goodman")
    assert ssa == sse and math.isclose(nf, sse / 100e6)
    assert s.fatigue_factor_of_safety(0, 50e6, 1500e6)[0] == math.inf


def test_report_checks_and_solid(ex104):
    r = s.spring_analysis(**ex104)
    assert r.F_solid > r.F_max and r.overrun > 0.15
    assert math.isclose(r.working_length, r.free_length - r.F_max / r.rate)
    text = r.report()
    assert "Spring rate" in text and "Hz" in text
    assert set(r.checks()) >= {"index 4 <= C <= 12", "no buckling at max load"}
    assert r.checks()["active coils 3 <= Na <= 15"] is False  # 21 coils


def test_long_spring_buckles():
    r = s.spring_analysis(0.003, 0.024, 20, 0.30, F_max=200, wire="a229",
                          buckling_ends="pivoted-pivoted")
    assert math.isfinite(r.critical_deflection)
    assert r.buckles and not r.is_safe


def test_outside_diameter_flag_and_notes():
    r = s.spring_analysis(0.012, 0.072, 6, 0.2, F_max=1000, wire="a229", outside_diameter=True)
    assert math.isclose(r.D, 0.060)
    assert any("10 mm" in n for n in r.notes)


@pytest.mark.parametrize("kwargs, msg", [
    (dict(d=0.002, D=0.0015, Na=8, free_length=0.05, F_max=10), "larger than the wire"),
    (dict(d=0.002, D=0.016, Na=8, free_length=0.015, F_max=10), "solid length"),
    (dict(d=0.002, D=0.016, Na=8, free_length=0.05, F_max=10, F_min=20), "F_min"),
    (dict(d=0.002, D=0.016, Na=8, free_length=0.05, F_max=10, wire="unobtanium"), "Unknown spring wire"),
    (dict(d=0.002, D=0.016, Na=8, free_length=0.05, F_max=10, criterion="soderberg"), "Unknown criterion"),
    (dict(d=0.002, D=0.016, Na=8, free_length=0.05, F_max=10, end_type="hooked"), "Unknown end type"),
])
def test_helpful_errors(kwargs, msg):
    with pytest.raises(ValueError, match=msg):
        s.spring_analysis(**kwargs)


def test_shear_stress_curvature_choice():
    D, d, F = 0.03, 0.003, 100.0
    C = D / d
    base = 8 * F * D / (math.pi * d ** 3)
    assert math.isclose(s.shear_stress(F, D, d, "wahl"), s.wahl_factor(C) * base)
    assert math.isclose(s.shear_stress(F, D, d, " Wahl"), s.wahl_factor(C) * base)
    assert math.isclose(s.shear_stress(F, D, d), s.bergstrasser_factor(C) * base)
    with pytest.raises(ValueError, match="curvature"):
        s.shear_stress(F, D, d, "wall")

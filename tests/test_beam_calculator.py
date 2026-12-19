"""
Tests for beam_calculator.py, checked against hand-calculated values
from standard cantilever and simply-supported beam formulas.
"""

import math

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import beam_calculator


def test_rectangular_section_properties():
    I, c = beam_calculator.rectangular_section(width=0.02, height=0.04)
    assert math.isclose(I, 0.02 * 0.04 ** 3 / 12, rel_tol=1e-9)
    assert math.isclose(c, 0.02, rel_tol=1e-9)


def test_circular_section_properties():
    I, c = beam_calculator.circular_section(diameter=0.05)
    assert math.isclose(I, math.pi * 0.05 ** 4 / 64, rel_tol=1e-9)
    assert math.isclose(c, 0.025, rel_tol=1e-9)


def test_hollow_circular_section_properties():
    I, c = beam_calculator.hollow_circular_section(outer_diameter=0.05, inner_diameter=0.04)
    expected_I = math.pi * (0.05 ** 4 - 0.04 ** 4) / 64
    assert math.isclose(I, expected_I, rel_tol=1e-9)
    assert math.isclose(c, 0.025, rel_tol=1e-9)


@pytest.mark.parametrize("call", [
    lambda: beam_calculator.rectangular_section(0.0, 0.04),
    lambda: beam_calculator.rectangular_section(0.02, -0.04),
    lambda: beam_calculator.circular_section(float("nan")),
    lambda: beam_calculator.hollow_circular_section(0.05, 0.05),
    lambda: beam_calculator.hollow_circular_section(0.05, 0.06),
    lambda: beam_calculator.hollow_circular_section(0.05, -0.01),
])
def test_sections_reject_impossible_dimensions(call):
    with pytest.raises(ValueError):
        call()


def test_hollow_section_with_no_bore_is_the_solid_bar():
    assert beam_calculator.hollow_circular_section(0.05, 0.0) == beam_calculator.circular_section(0.05)


def test_cantilever_point_load_matches_hand_calc():
    # Hand calc: L=1m, P=1000N, rectangular 0.02 x 0.04 m section, steel E=200GPa
    length, load = 1.0, 1000.0
    I, c = beam_calculator.rectangular_section(0.02, 0.04)
    result = beam_calculator.cantilever_point_load(
        length, load, I, c, material="Structural Steel A36"
    )

    expected_moment = load * length  # 1000 N*m
    expected_deflection = load * length ** 3 / (3 * 200e9 * I)
    expected_stress = expected_moment * c / I

    assert math.isclose(result.max_moment, expected_moment, rel_tol=1e-6)
    assert math.isclose(result.max_deflection, expected_deflection, rel_tol=1e-6)
    assert math.isclose(result.max_stress, expected_stress, rel_tol=1e-6)


def test_cantilever_factor_of_safety_and_status():
    # Small load -> high FOS -> should be SAFE
    I, c = beam_calculator.rectangular_section(0.025, 0.06)
    result = beam_calculator.cantilever_point_load(2.0, 50, I, c, material="Structural Steel A36")
    assert result.is_safe
    assert result.factor_of_safety > 1.0

    # Huge load -> low FOS -> should be UNSAFE
    result_unsafe = beam_calculator.cantilever_point_load(2.0, 50000, I, c, material="Structural Steel A36")
    assert not result_unsafe.is_safe
    assert result_unsafe.factor_of_safety < 1.0


def test_simply_supported_center_load_matches_hand_calc():
    length, load = 2.0, 800.0
    I, c = beam_calculator.rectangular_section(0.03, 0.05)
    result = beam_calculator.simply_supported_center_load(length, load, I, c)

    expected_moment = load * length / 4.0
    expected_deflection = load * length ** 3 / (48 * result.elastic_modulus * I)

    assert math.isclose(result.max_moment, expected_moment, rel_tol=1e-6)
    assert math.isclose(result.max_deflection, expected_deflection, rel_tol=1e-6)


def test_simply_supported_udl_matches_hand_calc():
    length, total_load = 3.0, 900.0
    I, c = beam_calculator.rectangular_section(0.03, 0.06)
    result = beam_calculator.simply_supported_udl(length, total_load, I, c)

    w = total_load / length
    expected_moment = w * length ** 2 / 8.0
    expected_deflection = 5 * w * length ** 4 / (384 * result.elastic_modulus * I)

    assert math.isclose(result.max_moment, expected_moment, rel_tol=1e-6)
    assert math.isclose(result.max_deflection, expected_deflection, rel_tol=1e-6)


def test_cantilever_udl_matches_hand_calc():
    length, total_load = 2.0, 1000.0
    I, c = beam_calculator.rectangular_section(0.02, 0.05)
    result = beam_calculator.cantilever_udl(length, total_load, I, c)

    w = total_load / length
    expected_moment = w * length ** 2 / 2.0
    expected_deflection = w * length ** 4 / (8 * result.elastic_modulus * I)

    assert math.isclose(result.max_moment, expected_moment, rel_tol=1e-6)
    assert math.isclose(result.max_deflection, expected_deflection, rel_tol=1e-6)


def test_report_contains_expected_fields():
    I, c = beam_calculator.rectangular_section(0.025, 0.06)
    result = beam_calculator.cantilever_point_load(2.0, 400, I, c)
    report = result.report()
    assert "Cantilever Beam Analysis" in report
    assert "Maximum Stress" in report
    assert "Maximum Deflection" in report
    assert "Factor of Safety" in report
    assert "Beam Status" in report


def test_udl_curves_peak_at_the_closed_form_max_deflection():
    """The UDL deflection curves must agree with the max-deflection formulas."""
    L, W, E, I = 3.0, 6000.0, 200e9, 8e-6
    c = beam_calculator.cantilever_udl(L, W, I, 0.05)
    xs, ys = beam_calculator.cantilever_udl_curve(L, W, E, I, num_points=101)
    assert ys[0] == 0
    assert math.isclose(ys[-1], c.max_deflection, rel_tol=1e-12)

    s = beam_calculator.simply_supported_udl(L, W, I, 0.05)
    xs, ys = beam_calculator.simply_supported_udl_curve(L, W, E, I, num_points=101)
    assert math.isclose(ys[0], 0, abs_tol=1e-15) and math.isclose(ys[-1], 0, abs_tol=1e-15)
    assert math.isclose(max(ys), s.max_deflection, rel_tol=1e-12)
    assert math.isclose(ys[50], s.max_deflection, rel_tol=1e-12)   # peak at midspan


def test_package_imports_without_loading_matplotlib():
    """Calculations should not drag in matplotlib (keeps the browser build light)."""
    import subprocess
    code = ("import sys, mech_toolkit; "
            "assert 'matplotlib' not in sys.modules; "
            "mech_toolkit.plotting; "
            "assert 'matplotlib' in sys.modules")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    subprocess.run([sys.executable, "-c", code], check=True, cwd=root)


# --- point load anywhere on a simply supported span -------------------------

def test_offset_point_load_at_midspan_reduces_to_centre_case():
    I, c = beam_calculator.rectangular_section(0.03, 0.05)
    mid = beam_calculator.simply_supported_center_load(2.0, 800.0, I, c)
    off = beam_calculator.simply_supported_point_load(2.0, 800.0, 1.0, I, c)
    assert math.isclose(off.max_moment, mid.max_moment, rel_tol=1e-12)
    assert math.isclose(off.max_deflection, mid.max_deflection, rel_tol=1e-12)
    assert math.isclose(off.max_stress, mid.max_stress, rel_tol=1e-12)
    xs, ys = beam_calculator.simply_supported_point_load_curve(2.0, 800.0, 1.0, mid.elastic_modulus, I, 41)
    xc, yc = beam_calculator.simply_supported_center_load_curve(2.0, 800.0, mid.elastic_modulus, I, 41)
    assert all(math.isclose(p, q, rel_tol=1e-9, abs_tol=1e-15) for p, q in zip(ys, yc))


def test_offset_point_load_hand_calc():
    # Hand calc: L = 3 m, P = 12 kN at a = 1 m (b = 2 m), 60 x 120 mm A36 bar.
    # M = P a b / L = 8 kN*m.  s = min(a, b) = 1 m.
    # d_max = P s (L^2 - s^2)^1.5 / (9 sqrt3 L E I) = 12e3 * 8^1.5 / (9 sqrt3 * 3 * E * I)
    # at sqrt((9 - 1) / 3) = 1.633 m from the far (right) support -> x = 1.367 m.
    I, c = beam_calculator.rectangular_section(0.06, 0.12)
    r = beam_calculator.simply_supported_point_load(3.0, 12e3, 1.0, I, c)
    E = r.elastic_modulus
    assert math.isclose(r.max_moment, 8000.0, rel_tol=1e-12)
    assert math.isclose(r.max_stress, 8000.0 * 0.06 / I, rel_tol=1e-12)
    d = 12e3 * 8 ** 1.5 / (9 * math.sqrt(3) * 3 * E * I)
    assert math.isclose(r.max_deflection, d, rel_tol=1e-12)
    x_peak = beam_calculator.simply_supported_point_load_max_deflection_x(3.0, 1.0)
    assert math.isclose(x_peak, 3.0 - math.sqrt(8 / 3), rel_tol=1e-12)
    # the closed-form peak agrees with the densely sampled curve
    xs, ys = beam_calculator.simply_supported_point_load_curve(3.0, 12e3, 1.0, E, I, 3001)
    k = max(range(len(ys)), key=ys.__getitem__)
    assert math.isclose(max(ys), d, rel_tol=1e-6)
    assert abs(xs[k] - x_peak) < 2e-3
    # deflection under the load: P a^2 b^2 / (3 E I L)
    j = round(1.0 / 3.0 * 3000)
    assert math.isclose(ys[j], 12e3 * 1 * 4 / (3 * E * I * 3.0), rel_tol=1e-9)


def test_offset_point_load_is_mirror_symmetric():
    I, c = beam_calculator.rectangular_section(0.03, 0.05)
    left = beam_calculator.simply_supported_point_load(2.5, 500.0, 0.6, I, c)
    right = beam_calculator.simply_supported_point_load(2.5, 500.0, 1.9, I, c)
    assert math.isclose(left.max_deflection, right.max_deflection, rel_tol=1e-12)
    assert math.isclose(beam_calculator.simply_supported_point_load_max_deflection_x(2.5, 0.6),
                        2.5 - beam_calculator.simply_supported_point_load_max_deflection_x(2.5, 1.9),
                        rel_tol=1e-12)


@pytest.mark.parametrize("a", [0.0, -0.1, 2.0, 3.5])
def test_offset_point_load_rejects_positions_off_the_span(a):
    I, c = beam_calculator.rectangular_section(0.03, 0.05)
    with pytest.raises(ValueError, match="between the supports"):
        beam_calculator.simply_supported_point_load(2.0, 100.0, a, I, c)

"""
Tests for stress_analysis.py.
"""

import math

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import stress_analysis


def test_bending_stress():
    # sigma = M*c/I
    result = stress_analysis.bending_stress(moment=1000, c=0.05, moment_of_inertia=2e-6)
    assert math.isclose(result, 1000 * 0.05 / 2e-6, rel_tol=1e-9)


def test_rectangular_max_shear_stress():
    # tau_max = 1.5 * V / A
    result = stress_analysis.rectangular_max_shear_stress(shear_force=1000, width=0.02, height=0.04)
    area = 0.02 * 0.04
    assert math.isclose(result, 1.5 * 1000 / area, rel_tol=1e-9)


def test_circular_max_shear_stress():
    result = stress_analysis.circular_max_shear_stress(shear_force=500, diameter=0.03)
    area = math.pi * 0.03 ** 2 / 4
    assert math.isclose(result, (4.0 / 3.0) * 500 / area, rel_tol=1e-9)


def test_solid_shaft_polar_moment():
    J = stress_analysis.solid_shaft_polar_moment(diameter=0.02)
    assert math.isclose(J, math.pi * 0.02 ** 4 / 32, rel_tol=1e-9)


def test_torsional_shear_stress():
    J = stress_analysis.solid_shaft_polar_moment(0.02)
    tau = stress_analysis.torsional_shear_stress(torque=50, r=0.01, polar_moment_j=J)
    assert math.isclose(tau, 50 * 0.01 / J, rel_tol=1e-9)


def test_max_torque_for_solid_shaft_round_trip():
    diameter = 0.025
    allowable = 80e6
    T_max = stress_analysis.max_torque_for_solid_shaft(diameter, allowable)

    J = stress_analysis.solid_shaft_polar_moment(diameter)
    r = diameter / 2
    back_calc_stress = stress_analysis.torsional_shear_stress(T_max, r, J)
    assert math.isclose(back_calc_stress, allowable, rel_tol=1e-6)


def test_principal_stresses_pure_uniaxial():
    # Pure uniaxial stress: sigma_x=100MPa, sigma_y=0, tau_xy=0
    # Principal stresses should just be 100MPa and 0.
    result = stress_analysis.principal_stresses(100e6, 0, 0)
    assert math.isclose(result.sigma_1, 100e6, rel_tol=1e-6)
    assert math.isclose(result.sigma_2, 0, abs_tol=1e-3)
    assert math.isclose(result.max_shear_stress, 50e6, rel_tol=1e-6)


def test_von_mises_pure_uniaxial_equals_stress():
    # Under pure uniaxial stress, von Mises stress should equal the applied stress
    result = stress_analysis.von_mises_stress(150e6, 0, 0)
    assert math.isclose(result, 150e6, rel_tol=1e-6)


def test_von_mises_pure_shear():
    # Under pure shear, von Mises stress = sqrt(3) * tau
    tau = 40e6
    result = stress_analysis.von_mises_stress(0, 0, tau)
    assert math.isclose(result, math.sqrt(3) * tau, rel_tol=1e-6)


def test_factor_of_safety():
    assert math.isclose(stress_analysis.factor_of_safety(250e6, 100e6), 2.5, rel_tol=1e-9)
    assert stress_analysis.factor_of_safety(250e6, 0) == float("inf")


def test_compressive_stress_gives_a_positive_factor_of_safety():
    assert math.isclose(stress_analysis.factor_of_safety(250e6, -100e6), 2.5, rel_tol=1e-9)
    assert stress_analysis.is_safe(250e6, -100e6)
    assert not stress_analysis.is_safe(250e6, -300e6)


def test_is_safe():
    assert stress_analysis.is_safe(250e6, 100e6)
    assert not stress_analysis.is_safe(250e6, 300e6)


def test_general_plane_stress_hand_calc():
    # sx = 80, sy = -20, txy = 30 MPa (the playground's default element).
    # centre c = 30, radius R = sqrt(50^2 + 30^2) = 58.310 MPa
    # s1 = 88.310, s2 = -28.310, tau_max = 58.310 MPa
    # 2 theta_p = atan2(30, 50) = 30.964 deg -> theta_p = 15.482 deg
    # von Mises = sqrt(s1^2 - s1 s2 + s2^2) = sqrt(80^2 + 80*20 + 20^2 + 3*30^2) = 105.357 MPa
    r = stress_analysis.principal_stresses(80e6, -20e6, 30e6)
    assert math.isclose(r.sigma_1, 88.3095e6, rel_tol=1e-5)
    assert math.isclose(r.sigma_2, -28.3095e6, rel_tol=1e-5)
    assert math.isclose(r.max_shear_stress, 58.3095e6, rel_tol=1e-5)
    assert math.isclose(r.angle_principal_deg, 15.4819, rel_tol=1e-4)
    vm = stress_analysis.von_mises_stress(80e6, -20e6, 30e6)
    assert math.isclose(vm, 105.357e6, rel_tol=1e-5)
    # the invariant form and the principal form agree
    assert math.isclose(vm, math.sqrt(r.sigma_1 ** 2 - r.sigma_1 * r.sigma_2 + r.sigma_2 ** 2), rel_tol=1e-12)


def _normal_stress_on_plane(sx, sy, txy, theta_deg):
    t = math.radians(theta_deg)
    return (sx + sy) / 2 + (sx - sy) / 2 * math.cos(2 * t) + txy * math.sin(2 * t)


def test_principal_angle_points_at_sigma_1_for_negative_pure_shear():
    # Pure shear with tau_xy < 0: sigma_1 acts at -45 deg, not +45 deg.
    r = stress_analysis.principal_stresses(0, 0, -50e6)
    assert math.isclose(r.angle_principal_deg, -45.0, rel_tol=1e-12)
    assert math.isclose(_normal_stress_on_plane(0, 0, -50e6, r.angle_principal_deg),
                        r.sigma_1, rel_tol=1e-12)


def test_principal_angle_points_at_sigma_1_in_every_quadrant():
    for sx, sy, txy in [(80e6, -20e6, 30e6), (-20e6, 80e6, 30e6),
                        (-20e6, 80e6, -30e6), (10e6, 10e6, 25e6), (40e6, 40e6, 0)]:
        r = stress_analysis.principal_stresses(sx, sy, txy)
        assert math.isclose(_normal_stress_on_plane(sx, sy, txy, r.angle_principal_deg),
                            r.sigma_1, rel_tol=1e-9, abs_tol=1e-3)


def test_hollow_shaft_polar_moment_matches_solid_minus_bore():
    J = stress_analysis.hollow_shaft_polar_moment(0.05, 0.03)
    expected = stress_analysis.solid_shaft_polar_moment(0.05) - stress_analysis.solid_shaft_polar_moment(0.03)
    assert math.isclose(J, expected, rel_tol=1e-12)
    assert stress_analysis.hollow_shaft_polar_moment(0.05, 0) == stress_analysis.solid_shaft_polar_moment(0.05)


@pytest.mark.parametrize("outer, inner", [(0.03, 0.05), (0.05, 0.05), (0.05, -0.01),
                                          (0, 0), (float("nan"), 0.01)])
def test_hollow_shaft_polar_moment_rejects_impossible_sections(outer, inner):
    with pytest.raises(ValueError):
        stress_analysis.hollow_shaft_polar_moment(outer, inner)


def test_shaft_angle_of_twist_hand_calc():
    # 500 N*m on a 1 m long, 40 mm steel shaft (G = 79.3 GPa):
    # J = pi * 0.04^4 / 32 = 2.5133e-7 m^4, theta = T L / (G J) = 0.025087 rad
    J = stress_analysis.solid_shaft_polar_moment(0.04)
    theta = stress_analysis.shaft_angle_of_twist(500, 1.0, 79.3e9, J)
    assert math.isclose(theta, 0.025087, rel_tol=1e-4)
    # twist grows linearly with length
    assert math.isclose(stress_analysis.shaft_angle_of_twist(500, 2.0, 79.3e9, J), 2 * theta, rel_tol=1e-12)


def test_general_shear_formula_matches_rectangle_at_neutral_axis():
    # At the neutral axis of a b x h rectangle, Q = b*(h/2)*(h/4) and t = b,
    # so V Q / (I t) must reduce to the 1.5 V / A shortcut.
    V, b, h = 12e3, 0.04, 0.10
    Q = b * (h / 2) * (h / 4)
    I = b * h ** 3 / 12
    general = stress_analysis.transverse_shear_stress(V, Q, I, b)
    assert math.isclose(general, stress_analysis.rectangular_max_shear_stress(V, b, h), rel_tol=1e-12)


def test_von_mises_3d_matches_plane_stress_form():
    # With sigma_3 = 0 the principal form must equal the plane-stress form.
    r = stress_analysis.principal_stresses(80e6, -20e6, 30e6)
    vm3 = stress_analysis.von_mises_stress_3d(r.sigma_1, r.sigma_2, 0.0)
    assert math.isclose(vm3, stress_analysis.von_mises_stress(80e6, -20e6, 30e6), rel_tol=1e-12)
    # hydrostatic stress causes no distortion
    assert stress_analysis.von_mises_stress_3d(-50e6, -50e6, -50e6) == 0.0

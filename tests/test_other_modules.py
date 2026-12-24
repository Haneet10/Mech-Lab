"""
Tests for gear_ratio.py, thermodynamics.py, unit_converter.py,
bearing_life.py, and materials_database.py.
"""

import math
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mech_toolkit import gear_ratio, thermodynamics, unit_converter, bearing_life, materials_database
from mech_toolkit.gear_ratio import GearStage, GearTrain


# ---------------------------------------------------------------------
# gear_ratio.py
# ---------------------------------------------------------------------

def test_gear_ratio_reduction():
    # 20 tooth driver, 60 tooth driven -> 3:1 reduction
    assert math.isclose(gear_ratio.gear_ratio(20, 60), 3.0, rel_tol=1e-9)


@pytest.mark.parametrize("teeth", [20.5, float("nan"), float("inf"), True, "20"])
def test_gear_ratio_rejects_non_whole_teeth(teeth):
    with pytest.raises(ValueError, match="positive integers"):
        gear_ratio.gear_ratio(teeth, 60)


def test_gear_ratio_accepts_whole_valued_floats():
    # the playground hands JavaScript numbers across as floats
    assert gear_ratio.gear_ratio(20.0, 60.0) == 3.0


def test_gear_ratio_rejects_nonpositive_teeth():
    with pytest.raises(ValueError):
        gear_ratio.gear_ratio(0, 20)


def test_output_speed_and_torque():
    ratio = gear_ratio.gear_ratio(20, 60)  # 3:1
    speed = gear_ratio.output_speed(1800, ratio)
    assert math.isclose(speed, 600, rel_tol=1e-9)

    torque = gear_ratio.output_torque(10, ratio, efficiency=1.0)
    assert math.isclose(torque, 30, rel_tol=1e-9)


def test_spur_geometry_from_module():
    assert gear_ratio.pitch_diameter(2.0, 30) == 60.0
    assert gear_ratio.center_distance(2.0, 20, 40) == 60.0


@pytest.mark.parametrize("call", [
    lambda: gear_ratio.output_speed(1800, 0),
    lambda: gear_ratio.output_speed(1800, float("nan")),
    lambda: gear_ratio.output_torque(10, -3.0),
    lambda: gear_ratio.output_torque(10, float("inf")),
    lambda: gear_ratio.pitch_diameter(float("nan"), 30),
    lambda: gear_ratio.pitch_diameter(0, 30),
    lambda: gear_ratio.pitch_diameter(2.0, -5),
    lambda: gear_ratio.center_distance(-1.0, 20, 40),
    lambda: gear_ratio.center_distance(2.0, 20, 0),
])
def test_gear_helpers_reject_nonpositive_inputs(call):
    with pytest.raises(ValueError):
        call()


def test_gear_train_overall_ratio_multiplies_stages():
    train = GearTrain([GearStage(20, 60), GearStage(15, 45)])  # 3:1 * 3:1 = 9:1
    assert math.isclose(train.overall_ratio, 9.0, rel_tol=1e-9)


def test_gear_train_output_speed():
    train = GearTrain([GearStage(20, 60), GearStage(15, 45)])
    speed = train.output_speed(1800)
    assert math.isclose(speed, 200, rel_tol=1e-9)


def test_gear_train_requires_at_least_one_stage():
    with pytest.raises(ValueError):
        GearTrain([])


# ---------------------------------------------------------------------
# thermodynamics.py
# ---------------------------------------------------------------------

def test_linear_thermal_expansion():
    dl = thermodynamics.linear_thermal_expansion(1.0, 12e-6, 100)
    assert math.isclose(dl, 12e-6 * 1.0 * 100, rel_tol=1e-9)


def test_area_and_volume_expansion_match_exact_growth_to_first_order():
    # A 50 mm aluminium cube heated 80 K: each side grows by (1 + alpha*dT),
    # so the face grows by (1 + alpha*dT)^2 - 1 and the volume by ^3 - 1.
    # The 2*alpha and 3*alpha rules drop only the second-order terms.
    side, alpha, dT = 0.05, 23e-6, 80.0
    growth = 1 + alpha * dT
    dA = thermodynamics.area_thermal_expansion(side**2, alpha, dT)
    dV = thermodynamics.volumetric_thermal_expansion(side**3, alpha, dT)
    assert math.isclose(dA, 2 * alpha * side**2 * dT, rel_tol=1e-12)
    assert math.isclose(dV, 3 * alpha * side**3 * dT, rel_tol=1e-12)
    assert math.isclose(dA, side**2 * (growth**2 - 1), rel_tol=2 * alpha * dT)
    assert math.isclose(dV, side**3 * (growth**3 - 1), rel_tol=2 * alpha * dT)
    # Cooling shrinks by the same amount
    assert math.isclose(thermodynamics.volumetric_thermal_expansion(side**3, alpha, -dT), -dV)


def test_thermal_stress():
    stress = thermodynamics.thermal_stress(12e-6, 200e9, 50)
    assert math.isclose(stress, 200e9 * 12e-6 * 50, rel_tol=1e-9)


def test_thermal_stress_follows_sign_of_delta_t():
    assert thermodynamics.thermal_stress(12e-6, 200e9, -50) < 0
    assert thermodynamics.thermal_stress(12e-6, 200e9, 0.0) == 0.0


@pytest.mark.parametrize("call, name", [
    (lambda: thermodynamics.thermal_stress(12e-6, 0.0, 50), "elastic_modulus"),
    (lambda: thermodynamics.thermal_stress(12e-6, -200e9, 50), "elastic_modulus"),
    (lambda: thermodynamics.thermal_stress(float("nan"), 200e9, 50), "expansion_coeff"),
    (lambda: thermodynamics.thermal_stress(12e-6, 200e9, float("inf")), "delta_t"),
])
def test_thermal_stress_rejects_bad_inputs(call, name):
    with pytest.raises(ValueError, match=name):
        call()


def test_ideal_gas_law_round_trip():
    P, V, n, T = 101325.0, 0.0224, 1.0, 273.15
    # Check PV = nRT roughly holds for one mole of gas at STP
    computed_T = thermodynamics.ideal_gas_temperature(P, V, n)
    assert math.isclose(computed_T, T, rel_tol=0.02)


@pytest.mark.parametrize("call", [
    lambda: thermodynamics.linear_thermal_expansion(0.0, 12e-6, 100),
    lambda: thermodynamics.area_thermal_expansion(-0.01, 12e-6, 100),
    lambda: thermodynamics.volumetric_thermal_expansion(float("nan"), 12e-6, 100),
])
def test_thermal_expansion_rejects_non_positive_size(call):
    with pytest.raises(ValueError, match="positive, finite"):
        call()


def test_thermal_expansion_rejects_non_finite_coefficient_or_delta_t():
    with pytest.raises(ValueError, match="expansion_coeff"):
        thermodynamics.linear_thermal_expansion(1.0, float("inf"), 100)
    with pytest.raises(ValueError, match="delta_t"):
        thermodynamics.linear_thermal_expansion(1.0, 12e-6, float("nan"))


def test_thermal_expansion_allows_cooling_and_negative_alpha():
    assert thermodynamics.linear_thermal_expansion(1.0, 12e-6, -50) < 0
    assert thermodynamics.linear_thermal_expansion(1.0, -0.5e-6, 50) < 0


def test_ideal_gas_solvers_agree_with_each_other():
    P, V, n, T = 250e3, 0.004, 0.37, 310.0
    P = thermodynamics.ideal_gas_pressure(V, n, T)
    assert math.isclose(thermodynamics.ideal_gas_volume(P, n, T), V, rel_tol=1e-12)
    assert math.isclose(thermodynamics.ideal_gas_moles(P, V, T), n, rel_tol=1e-12)
    assert math.isclose(thermodynamics.ideal_gas_temperature(P, V, n), T, rel_tol=1e-12)


@pytest.mark.parametrize("call", [
    lambda: thermodynamics.ideal_gas_pressure(0.0, 1.0, 300.0),
    lambda: thermodynamics.ideal_gas_volume(101325.0, -1.0, 300.0),
    lambda: thermodynamics.ideal_gas_temperature(101325.0, 0.02, float("nan")),
    lambda: thermodynamics.ideal_gas_moles(float("inf"), 0.02, 300.0),
])
def test_ideal_gas_rejects_non_positive_inputs(call):
    with pytest.raises(ValueError, match="positive, finite"):
        call()


def test_ideal_gas_hints_at_celsius_for_negative_temperature():
    with pytest.raises(ValueError, match="kelvin"):
        thermodynamics.ideal_gas_pressure(0.02, 1.0, -20.0)


def test_conduction_heat_transfer():
    Q = thermodynamics.conduction_heat_transfer(
        thermal_conductivity=50, area=0.01, delta_t=100, thickness=0.005)
    assert math.isclose(Q, 50 * 0.01 * 100 / 0.005, rel_tol=1e-9)


def test_convection_heat_transfer():
    Q = thermodynamics.convection_heat_transfer(25, 0.5, 40)
    assert math.isclose(Q, 25 * 0.5 * 40, rel_tol=1e-9)


def test_thermal_resistances_match_direct_heat_rates():
    # R = dT / Q, so each resistance must agree with its direct formula
    k, h, area, thickness, dT = 50.0, 25.0, 0.01, 0.005, 100.0
    R_cond = thermodynamics.thermal_resistance_conduction(thickness, k, area)
    R_conv = thermodynamics.thermal_resistance_convection(h, area)
    assert math.isclose(dT / R_cond,
                        thermodynamics.conduction_heat_transfer(k, area, dT, thickness),
                        rel_tol=1e-12)
    assert math.isclose(dT / R_conv,
                        thermodynamics.convection_heat_transfer(h, area, dT),
                        rel_tol=1e-12)


@pytest.mark.parametrize("call", [
    lambda: thermodynamics.conduction_heat_transfer(50.0, 0.01, 100.0, 0.0),
    lambda: thermodynamics.conduction_heat_transfer(-50.0, 0.01, 100.0, 0.005),
    lambda: thermodynamics.convection_heat_transfer(25.0, float("nan"), 40.0),
    lambda: thermodynamics.thermal_resistance_conduction(0.005, 0.0, 0.01),
    lambda: thermodynamics.thermal_resistance_convection(0.0, 1.0),
])
def test_heat_transfer_rejects_non_positive_properties(call):
    # a zero thickness or area used to surface as ZeroDivisionError
    with pytest.raises(ValueError, match="positive, finite"):
        call()


def test_heat_transfer_allows_negative_temperature_difference():
    # heat flowing the other way is a valid state, not an input error
    assert thermodynamics.conduction_heat_transfer(50.0, 0.01, -100.0, 0.005) < 0
    assert thermodynamics.convection_heat_transfer(25.0, 0.5, -40.0) < 0


@pytest.mark.parametrize("call", [
    lambda: thermodynamics.conduction_heat_transfer(50.0, 0.01, float("nan"), 0.005),
    lambda: thermodynamics.convection_heat_transfer(25.0, 0.5, float("inf")),
])
def test_heat_transfer_rejects_non_finite_temperature_difference(call):
    with pytest.raises(ValueError, match="delta_t must be a finite number"):
        call()


def test_plane_wall_with_convection_in_series():
    # 10 mm steel plate (k = 50) with h = 25 on one face, 1 m^2, 80 K overall.
    # Series network: R_total = L/(kA) + 1/(hA) = 0.0002 + 0.04 = 0.0402 K/W
    R_total = (thermodynamics.thermal_resistance_conduction(0.010, 50.0, 1.0)
               + thermodynamics.thermal_resistance_convection(25.0, 1.0))
    assert math.isclose(R_total, 0.0402, rel_tol=1e-12)
    assert math.isclose(80.0 / R_total, 1990.05, rel_tol=1e-5)


# ---------------------------------------------------------------------
# unit_converter.py
# ---------------------------------------------------------------------

def test_convert_stress_psi_to_pa():
    result = unit_converter.convert_stress(1, "psi", "Pa")
    assert math.isclose(result, 6894.757293168, rel_tol=1e-6)


def test_convert_length_round_trip():
    val = unit_converter.convert_length(10, "ft", "m")
    back = unit_converter.convert_length(val, "m", "ft")
    assert math.isclose(back, 10, rel_tol=1e-9)


def test_convert_temperature_freezing_and_boiling():
    assert math.isclose(unit_converter.convert_temperature(0, "C", "F"), 32, rel_tol=1e-9)
    assert math.isclose(unit_converter.convert_temperature(100, "C", "F"), 212, rel_tol=1e-9)
    assert math.isclose(unit_converter.convert_temperature(0, "C", "K"), 273.15, rel_tol=1e-9)


def test_convert_temperature_accepts_absolute_zero():
    assert math.isclose(unit_converter.convert_temperature(0, "K", "C"), -273.15, rel_tol=1e-9)
    assert math.isclose(unit_converter.convert_temperature(-459.67, "F", "K"), 0.0, abs_tol=1e-9)


@pytest.mark.parametrize("value,unit", [(-1, "K"), (-300, "C"), (-500, "F")])
def test_convert_temperature_below_absolute_zero_raises(value, unit):
    with pytest.raises(ValueError, match="absolute zero"):
        unit_converter.convert_temperature(value, unit, "C")


def test_convert_unknown_unit_raises():
    with pytest.raises(ValueError):
        unit_converter.convert_length(1, "furlong", "m")


def test_force_conversions_match_exact_definitions():
    # 1 lbf = 0.45359237 kg x 9.80665 m/s^2 (exact)
    assert math.isclose(unit_converter.convert_force(1, "lbf", "N"), 4.4482216152605, rel_tol=1e-14)
    assert math.isclose(unit_converter.convert_force(1, "kgf", "N"), 9.80665, rel_tol=1e-15)
    assert math.isclose(unit_converter.convert_force(2.5, "kN", "N"), 2500, rel_tol=1e-15)


def test_imperial_torque_units_are_exactly_twelve_to_one():
    # The old rounded factors gave 12.0000000027 here
    assert math.isclose(unit_converter.convert_torque(1, "lbf*ft", "lbf*in"), 12.0, rel_tol=1e-14)
    assert math.isclose(unit_converter.convert_torque(100, "lbf*ft", "N*m"), 135.58179483314, rel_tol=1e-12)


def test_ksi_is_a_thousand_psi():
    assert math.isclose(unit_converter.convert_stress(1, "ksi", "psi"), 1000.0, rel_tol=1e-14)
    assert math.isclose(unit_converter.convert_stress(1, "ksi", "MPa"), 6.894757293168361, rel_tol=1e-14)


def test_power_conversions():
    # mechanical horsepower = 550 ft*lbf/s
    assert math.isclose(unit_converter.convert_power(1, "hp", "W"), 745.69987158227, rel_tol=1e-13)
    assert math.isclose(unit_converter.convert_power(3, "kW", "W"), 3000, rel_tol=1e-15)


# ---------------------------------------------------------------------
# bearing_life.py
# ---------------------------------------------------------------------

def test_bearing_l10_life_ball():
    result = bearing_life.bearing_l10_life(dynamic_load_rating=10000, equivalent_load=2000, bearing_type="ball")
    expected = (10000 / 2000) ** 3
    assert math.isclose(result.l10_revolutions, expected, rel_tol=1e-9)


def test_bearing_l10_life_with_speed_gives_hours():
    result = bearing_life.bearing_l10_life(
        dynamic_load_rating=10000, equivalent_load=2000, bearing_type="ball", speed_rpm=1000
    )
    # 125 million revolutions at 1000 rpm = 125e6 / 60000 h
    assert math.isclose(result.l10_hours, 125e6 / (1000 * 60), rel_tol=1e-12)


@pytest.mark.parametrize("rpm", [0, -1500, float("nan"), float("inf")])
def test_bearing_l10_rejects_bad_speed(rpm):
    # A zero or negative speed used to be ignored silently, leaving l10_hours None
    with pytest.raises(ValueError, match="speed_rpm"):
        bearing_life.bearing_l10_life(10000, 2000, speed_rpm=rpm)


@pytest.mark.parametrize("C, P", [(float("nan"), 2000), (10000, float("inf")), (10000, float("nan"))])
def test_bearing_l10_rejects_non_finite_loads(C, P):
    with pytest.raises(ValueError, match="finite"):
        bearing_life.bearing_l10_life(C, P)


def test_required_rating_rejects_non_finite_target():
    with pytest.raises(ValueError, match="target_l10_millions_rev"):
        bearing_life.required_dynamic_load_rating(2000, float("nan"))


def test_bearing_l10_invalid_type_raises():
    with pytest.raises(ValueError):
        bearing_life.bearing_l10_life(10000, 2000, bearing_type="square")


@pytest.mark.parametrize("kind", [3, None, 10 / 3])
def test_bearing_type_must_be_a_name_not_an_exponent(kind):
    # Passing the exponent itself (3 or 10/3) used to fail with an
    # AttributeError from str.lower() instead of saying what was expected.
    with pytest.raises(TypeError, match="'ball' or 'roller'"):
        bearing_life.bearing_l10_life(10000, 2000, bearing_type=kind)


def test_required_dynamic_load_rating_round_trip():
    C = bearing_life.required_dynamic_load_rating(equivalent_load=2000, target_l10_millions_rev=125, bearing_type="ball")
    result = bearing_life.bearing_l10_life(C, 2000, bearing_type="ball")
    assert math.isclose(result.l10_revolutions, 125, rel_tol=1e-6)


# ---------------------------------------------------------------------
# materials_database.py
# ---------------------------------------------------------------------

def test_get_material_case_insensitive():
    m1 = materials_database.get_material("Structural Steel A36")
    m2 = materials_database.get_material("structural steel a36")
    assert m1 == m2


def test_get_material_unknown_raises():
    with pytest.raises(KeyError):
        materials_database.get_material("unobtainium")


def test_get_material_suggests_the_closest_name_for_a_typo():
    with pytest.raises(KeyError, match="Did you mean 'Aluminum 6061-T6'"):
        materials_database.get_material("aluminium 6061-t6")


def test_get_material_gives_no_suggestion_for_an_unrelated_name():
    with pytest.raises(KeyError) as err:
        materials_database.get_material("unobtainium")
    assert "Did you mean" not in str(err.value)


def test_list_materials_nonempty():
    materials = materials_database.list_materials()
    assert len(materials) > 5


def test_every_built_in_material_is_physically_consistent():
    # Guards the handbook table against unit slips (MPa typed as Pa, a
    # modulus in GPa) and swapped yield/ultimate columns.
    for m in materials_database.list_materials():
        assert 1e9 <= m.elastic_modulus <= 500e9, m.name
        assert 0 < m.yield_strength <= m.ultimate_strength, m.name
        assert 500 <= m.density <= 25000, m.name
        assert 0 < m.poisson_ratio < 0.5, m.name
        assert 0 < m.thermal_expansion < 300e-6, m.name


def test_add_material():
    custom = materials_database.Material(
        "Test Alloy X", "Experimental", 100e9, 200e6, 250e6, 5000, 0.30, 15e-6
    )
    materials_database.add_material(custom)
    fetched = materials_database.get_material("Test Alloy X")
    assert fetched.yield_strength == 200e6


@pytest.mark.parametrize("overrides", [
    {"name": "  "},
    {"elastic_modulus": 0},
    {"yield_strength": -1e6},
    {"density": float("nan")},
    {"yield_strength": 300e6, "ultimate_strength": 250e6},
    {"poisson_ratio": 0.5},
    {"thermal_expansion": float("inf")},
])
def test_add_material_rejects_inconsistent_properties(overrides):
    fields = dict(name="Bad Alloy", category="Experimental", elastic_modulus=100e9,
                  yield_strength=200e6, ultimate_strength=250e6, density=5000,
                  poisson_ratio=0.30, thermal_expansion=15e-6)
    fields.update(overrides)
    with pytest.raises(ValueError):
        materials_database.add_material(materials_database.Material(**fields))
    with pytest.raises(KeyError):
        materials_database.get_material("Bad Alloy")


def test_life_exponent_ball_and_roller():
    assert bearing_life.life_exponent("ball") == 3.0
    assert math.isclose(bearing_life.life_exponent(" Roller "), 10.0 / 3.0)


@pytest.mark.parametrize("C", [0, -5000])
def test_bearing_l10_rejects_non_positive_rating(C):
    with pytest.raises(ValueError, match="dynamic_load_rating"):
        bearing_life.bearing_l10_life(C, 2000)


def test_required_rating_rejects_bad_inputs():
    with pytest.raises(ValueError, match="equivalent_load"):
        bearing_life.required_dynamic_load_rating(0, 125)
    with pytest.raises(ValueError, match="target_l10"):
        bearing_life.required_dynamic_load_rating(2000, -1)


def test_two_stage_reducer_hand_calc():
    # 1750 rpm, 4.5 N*m motor into 18:54 then 16:48 (3 x 3 = 9:1), 97 % per mesh.
    # out speed = 1750 / 9 = 194.44 rpm; out torque = 4.5 * 9 * 0.97^2 = 38.106 N*m
    train = GearTrain([GearStage(18, 54), GearStage(16, 48)])
    assert math.isclose(train.overall_ratio, 9.0, rel_tol=1e-12)
    assert math.isclose(train.output_speed(1750), 194.444, rel_tol=1e-5)
    assert math.isclose(train.output_torque(4.5, efficiency_per_stage=0.97), 38.10645, rel_tol=1e-5)


def test_ball_bearing_hours_hand_calc():
    # C = 14 kN, P = 2 kN, ball (p = 3): L10 = 7^3 = 343 million rev;
    # at 1800 rpm that is 343e6 / (1800 * 60) = 3175.9 h.
    r = bearing_life.bearing_l10_life(14_000, 2_000, bearing_type="ball", speed_rpm=1800)
    assert math.isclose(r.l10_revolutions, 343.0, rel_tol=1e-12)
    assert math.isclose(r.l10_hours, 3175.93, rel_tol=1e-5)

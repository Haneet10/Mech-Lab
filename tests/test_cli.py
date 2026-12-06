"""The `mech` command line: every subcommand against a hand calculation or
the library call it wraps, plus the error paths people actually hit."""

import json
import math

import pytest

from mech_toolkit import bolted_joints, cli, shafts, springs


def run(capsys, *argv):
    """Run `mech ...`; return (exit code, stdout, stderr)."""
    try:
        code = cli.main(list(argv))
    except SystemExit as exc:  # argparse errors and --help
        code = exc.code
    out, err = capsys.readouterr()
    return code, out, err


def run_json(capsys, *argv):
    code, out, err = run(capsys, *argv, "--json")
    assert err == ""
    return code, json.loads(out)


def value(data, key):
    return data["results"][key]["value"]


# --- beam -------------------------------------------------------------------

def test_beam_cantilever_matches_hand_calc(capsys):
    # 1 kN at the tip of a 1 m cantilever, 40 mm round A36 bar:
    # M = PL = 1000 N*m, I = pi d^4 / 64, sigma = M c / I, y = P L^3 / (3 E I).
    code, d = run_json(capsys, "beam", "--span", "1m", "--load", "1kN", "--diameter", "40mm")
    I = math.pi * 0.04 ** 4 / 64
    assert value(d, "max_moment") == pytest.approx(1000.0)
    assert value(d, "max_stress") == pytest.approx(1000 * 0.02 / I)
    assert value(d, "max_deflection") == pytest.approx(1000 / (3 * 200e9 * I))
    assert value(d, "factor_of_safety") == pytest.approx(250e6 / (1000 * 0.02 / I))
    assert d["ok"] is True and code == 0
    assert d["inputs"]["load"] == {"value": 1000.0, "unit": "N"}


def test_beam_simply_supported_udl_rectangle(capsys):
    # w L^2 / 8 with W = wL: M = W L / 8; y = 5 W L^3 / (384 E I).
    _, d = run_json(capsys, "beam", "--case", "simple-udl", "--span", "3m", "--load", "12kN",
                    "--width", "50mm", "--height", "100mm", "--material", "6061")
    I = 0.05 * 0.1 ** 3 / 12
    assert value(d, "max_moment") == pytest.approx(12e3 * 3 / 8)
    assert value(d, "max_deflection") == pytest.approx(5 * 12e3 * 27 / (384 * 68.9e9 * I))


def test_beam_failing_design_exits_1(capsys):
    code, out, _ = run(capsys, "beam", "--span", "2m", "--load", "400N", "--diameter", "30mm")
    assert code == 1
    assert "FAIL" in out and "governed by yield" in out


def test_beam_tube_and_section_errors(capsys):
    _, d = run_json(capsys, "beam", "--span", "1m", "--load", "1kN",
                    "--diameter", "40mm", "--inner-diameter", "30mm")
    assert value(d, "moment_of_inertia") == pytest.approx(math.pi * (0.04**4 - 0.03**4) / 64)
    code, _, err = run(capsys, "beam", "--span", "1m", "--load", "1kN")
    assert code == 2 and "--width and --height, or --diameter" in err
    code, _, err = run(capsys, "beam", "--span", "1m", "--load", "1kN", "--diameter", "3mm",
                       "--width", "1mm")
    assert code == 2 and "not both" in err
    code, _, err = run(capsys, "beam", "--span", "1m", "--load", "1kN",
                       "--diameter", "30mm", "--inner-diameter", "30mm")
    assert code == 2 and "smaller" in err


def test_unit_errors_are_explained(capsys):
    code, _, err = run(capsys, "beam", "--span", "2kN", "--load", "1", "--diameter", "3mm")
    assert code == 2
    assert "argument --span: expects a length like 1.5m" in err and "force unit" in err
    code, _, err = run(capsys, "beam", "--span", "-2m", "--load", "1", "--diameter", "3mm")
    assert code == 2 and "greater than zero" in err


# --- stress -----------------------------------------------------------------

def test_stress_mohr_circle_and_negative_values(capsys):
    # sigma_x = 80, sigma_y = -40, tau = 30 MPa: centre 20, radius sqrt(60^2 + 30^2).
    code, d = run_json(capsys, "stress", "--sx", "80MPa", "--sy", "-40MPa", "--txy", "30MPa",
                       "--yield", "250MPa")
    R = math.hypot(60, 30)
    assert value(d, "sigma_1") == pytest.approx((20 + R) * 1e6)
    assert value(d, "sigma_2") == pytest.approx((20 - R) * 1e6)
    assert value(d, "principal_angle") == pytest.approx(0.5 * math.degrees(math.atan2(60, 120)))
    vm = math.sqrt(80**2 + 80 * 40 + 40**2 + 3 * 30**2)
    assert value(d, "von_mises") == pytest.approx(vm * 1e6)
    assert value(d, "factor_of_safety_von_mises") == pytest.approx(250 / vm)
    # sigma_1 and sigma_2 have opposite signs, so Tresca uses sigma_1 - sigma_2.
    assert value(d, "factor_of_safety_tresca") == pytest.approx(250 / (2 * R))
    assert code == 0


def test_stress_without_strength_has_no_verdict(capsys):
    code, out, _ = run(capsys, "stress", "--sx", "100MPa")
    assert code == 0 and "--yield" in out and "PASS" not in out


def test_ambiguous_material(capsys):
    code, _, err = run(capsys, "stress", "--sx", "1MPa", "--material", "steel")
    assert code == 2 and "matches 4 entries" in err
    code, _, err = run(capsys, "stress", "--sx", "1MPa", "--material", "unobtainium")
    assert code == 2 and "mech materials" in err


# --- gears, thermal, bearing, buckling ---------------------------------------

def test_gears(capsys):
    _, d = run_json(capsys, "gears", "--stage", "20:60", "--stage", "15:45", "--speed", "1750rpm",
                    "--torque", "10N*m", "--efficiency", "98%", "--module", "2mm")
    assert value(d, "overall_ratio") == pytest.approx(9.0)
    assert value(d, "output_speed") == pytest.approx(1750 / 9)
    assert value(d, "output_torque") == pytest.approx(10 * 9 * 0.98 ** 2)
    assert value(d, "stage_1_center_distance") == pytest.approx(0.080)
    assert value(d, "input_power") == pytest.approx(10 * 1750 * 2 * math.pi / 60)
    code, _, err = run(capsys, "gears", "--stage", "20-60")
    assert code == 2 and "DRIVER:DRIVEN" in err


def test_thermal(capsys):
    _, d = run_json(capsys, "thermal", "--length", "2m", "--delta-t", "60K", "--material", "6061")
    assert value(d, "elongation") == pytest.approx(23.6e-6 * 2 * 60)
    assert value(d, "thermal_stress") == pytest.approx(68.9e9 * 23.6e-6 * 60)
    _, d = run_json(capsys, "thermal", "--length", "1m", "--delta-t", "108F")
    assert value(d, "elongation") == pytest.approx(12e-6 * 60)


def test_bearing_life_and_sizing(capsys):
    code, d = run_json(capsys, "bearing", "--rating", "30.7kN", "--load", "2.5kN",
                       "--speed", "1200rpm", "--life", "20000h")
    L10 = (30.7 / 2.5) ** 3
    assert value(d, "l10_revs") == pytest.approx(L10)
    assert value(d, "l10_hours") == pytest.approx(L10 * 1e6 / (1200 * 60))
    assert value(d, "required_rating") == pytest.approx(2500 * (20000 * 60 * 1200 / 1e6) ** (1 / 3))
    assert d["ok"] is True and code == 0
    code, d = run_json(capsys, "bearing", "--rating", "20kN", "--load", "2.5kN",
                       "--speed", "1200rpm", "--life", "20000h", "--type", "roller")
    assert value(d, "l10_revs") == pytest.approx(8 ** (10 / 3))
    assert code == 1
    code, _, err = run(capsys, "bearing", "--load", "1kN", "--life", "100h")
    assert code == 2 and "--speed" in err


def test_buckling_picks_euler_for_slender_columns(capsys):
    _, d = run_json(capsys, "buckling", "--length", "1.2m", "--diameter", "25mm", "--load", "20kN")
    I = math.pi * 0.025 ** 4 / 64
    assert value(d, "method") == "Euler"
    assert value(d, "critical_load") == pytest.approx(math.pi ** 2 * 200e9 * I / 1.2 ** 2)
    assert value(d, "slenderness") == pytest.approx(1.2 / 0.00625)
    _, d = run_json(capsys, "buckling", "--length", "0.3m", "--diameter", "25mm", "--end", "fixed-fixed")
    assert value(d, "method") == "Johnson"
    assert d["ok"] is None  # no load, no verdict


# --- machine design ----------------------------------------------------------

def test_fatigue_matches_shigley_marin_chain(capsys):
    # 1045: Sut 625 MPa -> Se' = 312.5; machined ka = 4.51 * 625^-0.265;
    # kb = 1.24 * 25^-0.107. Fully reversed by default.
    code, d = run_json(capsys, "fatigue", "--max", "150MPa", "--material", "1045",
                       "--diameter", "25mm")
    ka, kb = 4.51 * 625 ** -0.265, 1.24 * 25 ** -0.107
    assert value(d, "ka") == pytest.approx(ka)
    assert value(d, "kb") == pytest.approx(kb)
    assert value(d, "endurance_limit") == pytest.approx(ka * kb * 312.5e6)
    assert value(d, "mean_stress") == pytest.approx(0.0, abs=1e-6)
    assert value(d, "fatigue_factor") == pytest.approx(ka * kb * 312.5 / 150)
    assert d["results"]["cycles_to_failure"] == {"value": None, "unit": "cycles", "infinite": True}
    assert code == 0


def test_fatigue_non_steel_needs_specimen_limit(capsys):
    code, _, err = run(capsys, "fatigue", "--max", "100MPa", "--material", "6061")
    assert code == 2 and "--se-prime" in err
    code, d = run_json(capsys, "fatigue", "--max", "50MPa", "--material", "6061",
                       "--se-prime", "96.5MPa", "--reliability", "99%")
    assert value(d, "ke") == pytest.approx(0.814, abs=5e-4)  # Table 6-5


def test_shaft_design_matches_library(capsys):
    _, d = run_json(capsys, "shaft", "--ma", "70N*m", "--tm", "45N*m", "--kf", "1.7",
                    "--kfs", "1.5", "--n", "1.5")
    ref = shafts.design_shaft(70, 45, Kf=1.7, Kfs=1.5, n=1.5)
    assert value(d, "diameter") == pytest.approx(ref.diameter)
    assert value(d, "fatigue_factor") == pytest.approx(1.5, rel=1e-5)
    assert isinstance(value(d, "iterations"), int)


def test_shaft_check_with_whirl(capsys):
    # Shigley Example 7-1 style section: 30 mm, Ma 142, Tm 124 N*m.
    code, d = run_json(capsys, "shaft", "--diameter", "30mm", "--ma", "142N*m", "--tm", "124N*m",
                       "--kf", "1.58", "--kfs", "1.39", "--length", "0.6m", "--speed", "1800rpm")
    ref = shafts.shaft_analysis(0.03, 142, 124, Kf=1.58, Kfs=1.39)
    assert value(d, "fatigue_factor") == pytest.approx(ref.fatigue_factor_of_safety)
    w = shafts.critical_speed_uniform(0.6, 0.03, "AISI 1045 Steel") * 60 / (2 * math.pi)
    assert value(d, "critical_speed") == pytest.approx(w)
    assert code == 0
    code, _, err = run(capsys, "shaft", "--diameter", "30mm")
    assert code == 2 and "at least one load" in err


def test_spring_matches_library_and_lists_checks(capsys):
    code, out, _ = run(capsys, "spring", "--wire-d", "2mm", "--od", "16mm", "--active", "8",
                       "--free-length", "48mm", "--fmin", "40N", "--fmax", "100N", "--no-color")
    ref = springs.spring_analysis(0.002, 0.016, 8, 0.048, F_min=40, F_max=100,
                                  outside_diameter=True)
    assert f"{ref.rate / 1e3:.3f}  N/mm" in out
    assert "FAIL  solid safety factor >= 1.2" in out
    assert "1 design guideline not met" in out
    assert code == 0  # the guideline is advice; the spring itself is safe
    _, d = run_json(capsys, "spring", "--wire-d", "2mm", "--coil-d", "14mm", "--active", "8",
                    "--free-length", "48mm", "--fmax", "100N")
    assert value(d, "rate") == pytest.approx(ref.rate)
    assert d["checks"]["index 4 <= C <= 12"] is True
    code, _, err = run(capsys, "spring", "--wire-d", "2mm", "--active", "8",
                       "--free-length", "48mm", "--fmax", "100N")
    assert code == 2 and "--coil-d" in err


def test_joint_matches_library(capsys):
    code, d = run_json(capsys, "joint", "--size", "m12", "--bolts", "4", "--pmax", "60kN",
                       "--layer", "2.5mm:washer", "--layer", "20mm:steel",
                       "--layer", "20mm:cast-iron", "--layer", "2.5mm:washer")
    layers = [(0.0025, 207e9), (0.020, 207e9), (0.020, 100e9), (0.0025, 207e9)]
    ref = bolted_joints.joint_analysis("M12", layers, P_max=60e3, bolts=4)
    assert value(d, "C") == pytest.approx(ref.C)
    assert value(d, "yield_factor") == pytest.approx(ref.yield_factor)
    assert value(d, "preload_fraction") == pytest.approx(0.75)
    assert "km_wileman" not in d["results"]  # mixed moduli
    assert code == 0


def test_joint_uniform_stack_reports_wileman_and_torque_preload(capsys):
    _, d = run_json(capsys, "joint", "--size", "M10", "--pmax", "5kN", "--layer", "15mm:aluminum",
                    "--layer", "15mm:aluminum", "--torque", "40N*m", "--k", "lubricated")
    assert value(d, "preload") == pytest.approx(40 / (0.18 * 0.010))
    ref = bolted_joints.member_stiffness_wileman(0.010, 0.030, 71e9, "aluminum")
    assert value(d, "km_wileman") == pytest.approx(ref)


def test_joint_input_errors(capsys):
    code, _, err = run(capsys, "joint", "--size", "M12", "--pmax", "1kN")
    assert code == 2 and "--layer" in err
    code, _, err = run(capsys, "joint", "--size", "M12", "--pmax", "1kN", "--layer", "10mm:wood")
    assert code == 2 and "207GPa" in err
    code, _, err = run(capsys, "joint", "--size", "M12", "--pmax", "1kN", "--layer", "10mm",
                       "--preload", "100kN")
    assert code == 2 and "proof load" in err


# --- reference commands ------------------------------------------------------

@pytest.mark.parametrize("src, to, expected", [
    ("36ksi", "MPa", 248.2113),
    ("30lbf*ft", "N*m", 40.67454),
    ("100F", "C", 37.77778),
    ("1in", "mm", 25.4),
])
def test_convert(capsys, src, to, expected):
    _, d = run_json(capsys, "convert", src, to)
    assert value(d, "value") == pytest.approx(expected, rel=1e-6)


def test_convert_errors(capsys):
    code, _, err = run(capsys, "convert", "2kN", "mm")
    assert code == 2 and "can't convert" in err
    code, _, err = run(capsys, "convert", "2 furlongs", "m")
    assert code == 2 and "unknown unit" in err


def test_materials(capsys):
    code, out, _ = run(capsys, "materials")
    assert code == 0 and "Ti-6Al-4V" in out and "Nylon 6/6" in out
    _, d = run_json(capsys, "materials", "7075")
    assert value(d, "yield_strength") == 503e6


def test_help_version_and_no_command(capsys):
    code, out, _ = run(capsys)
    assert code == 0 and "beam" in out and "Exit status" in out
    code, out, _ = run(capsys, "--version")
    assert code == 0 and out.startswith("mech ")
    code, out, _ = run(capsys, "shaft", "--help")
    assert code == 0 and "example:" in out


def test_every_command_has_a_test():
    tested = {"beam", "stress", "gears", "thermal", "bearing", "buckling", "fatigue",
              "shaft", "spring", "joint", "convert", "materials"}
    assert {name for name, *_ in cli.COMMANDS} == tested


def test_number_formatting():
    assert cli.num(0) == "0"
    assert cli.num(1234567) == "1,234,567"
    assert cli.num(0.012345) == "0.01235"
    assert cli.num(math.inf) == "infinite"
    assert cli.num(1e-9).endswith("e-09")


def test_joint_preload_percentage(capsys):
    _, d = run_json(capsys, "joint", "--size", "M12", "--pmax", "10kN", "--layer", "20mm",
                    "--preload-pct", "60")
    assert value(d, "preload_fraction") == pytest.approx(0.60)
    code, _, err = run(capsys, "joint", "--size", "M12", "--pmax", "10kN", "--layer", "20mm",
                       "--preload-pct", "120")
    assert code == 2 and "between 0 and 100" in err


def test_convert_power(capsys):
    _, d = run_json(capsys, "convert", "2hp", "kW")
    assert value(d, "value") == pytest.approx(2 * 0.7456998715822702)


def test_beam_point_load_anywhere_on_the_span(capsys):
    # 12 kN at 1 m on a 3 m simply supported 60 x 120 mm bar: M = P a b / L = 8 kN*m.
    code, d = run_json(capsys, "beam", "--case", "simple-point", "--span", "3m", "--at", "1m",
                       "--load", "12kN", "--width", "60mm", "--height", "120mm")
    assert code == 0
    assert value(d, "max_moment") == pytest.approx(8000.0)
    assert d["inputs"]["at"]["value"] == pytest.approx(1.0)


def test_beam_point_load_position_errors(capsys):
    base = ("beam", "--span", "3m", "--load", "1kN", "--diameter", "40mm")
    code, _, err = run(capsys, *base, "--case", "simple-point")
    assert code == 2 and "needs --at" in err
    code, _, err = run(capsys, *base, "--case", "simple-point", "--at", "4m")
    assert code == 2 and "between the supports" in err
    code, _, err = run(capsys, *base, "--at", "1m")
    assert code == 2 and "only applies" in err

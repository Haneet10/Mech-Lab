"""Quantity parsing for the command line: units in, SI out."""

import math

import pytest

from mech_toolkit import quantities as q


@pytest.mark.parametrize("text, dim, expected", [
    ("2kN", "force", 2000.0),
    ("2 kN", "force", 2000.0),
    ("450lbf", "force", 450 * 4.4482216152605),
    ("1kip", "force", 4448.2216152605),
    ("300mm", "length", 0.3),
    ("12in", "length", 0.3048),
    ("1.5", "length", 1.5),             # bare numbers are SI
    ("2e-3m", "length", 0.002),
    ("250MPa", "stress", 250e6),
    ("1ksi", "stress", 6894757.293168361),
    ("207 GPa", "stress", 207e9),
    ("45N*m", "moment", 45.0),
    ("45 N·m", "moment", 45.0),
    ("45N.m", "moment", 45.0),
    ("45Nm", "moment", 45.0),
    ("1kNm", "moment", 1000.0),
    ("1lbf*ft", "moment", 1.3558179483314),
    ("1 lbf-in", "moment", 0.112984829027617),
    ("1750rpm", "speed", 1750.0),
    ("30Hz", "speed", 1800.0),
    ("1rad/s", "speed", 60 / (2 * math.pi)),
    ("100F", "delta_t", 100 * 5 / 9),
    ("2h", "time", 7200.0),
    ("-40MPa", "stress", -40e6),
])
def test_parse(text, dim, expected):
    assert q.parse(text, dim) == pytest.approx(expected, rel=1e-12)


def test_case_insensitive_fallback_only_when_unambiguous():
    assert q.parse("250mpa", "stress") == 250e6
    with pytest.raises(q.UnitError, match="ambiguous"):
        q.parse("3mn", "force")  # mN or MN?


def test_wrong_dimension_names_the_dimension():
    with pytest.raises(q.UnitError, match="expects a length.*'kN' is a force unit"):
        q.parse("2kN", "length")


def test_unknown_unit_lists_options():
    with pytest.raises(q.UnitError, match="unknown force unit 'furlong'.*kN"):
        q.parse("2 furlong", "force")


@pytest.mark.parametrize("bad", ["", "kN", "two kN", "1,5mm", "nan", "1e999m"])
def test_unreadable(bad):
    with pytest.raises(q.UnitError):
        q.parse(bad, "length")


def test_numbers_pass_through():
    assert q.parse(3, "force") == 3.0
    assert q.base_unit("moment") == "N*m"
    assert "mm" in q.units("length")

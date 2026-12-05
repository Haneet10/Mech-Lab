"""
quantities.py

Parse quantities with units, such as ``2kN``, ``1.5 m``, ``250MPa`` or
``45 N*m``, into SI values. This is what lets the ``mech`` command line
take ``--load 2kN --span 1.5m`` instead of making people convert first.

Every dimension converts to one base unit (m, N, Pa, N*m, kg, rev/min,
K), the same design as :mod:`mech_toolkit.unit_converter`. A bare number
is read as the base unit, so ``--span 1.5`` means 1.5 m.

Conversion factors are exact by definition where one exists (inch =
25.4 mm, pound-force = 4.4482216152605 N, NIST SP 811 Appendix B).
"""

from __future__ import annotations

import math
import re

LBF = 4.4482216152605      # N, exact (NIST SP 811)
INCH = 0.0254              # m, exact
FOOT = 0.3048              # m, exact
PSI = LBF / INCH ** 2      # Pa

# dimension -> (base unit, {unit: factor to base}, example for error messages)
DIMENSIONS: dict[str, tuple[str, dict[str, float], str]] = {
    "length": ("m", {
        "m": 1.0, "mm": 1e-3, "cm": 1e-2, "km": 1e3, "um": 1e-6, "µm": 1e-6,
        "in": INCH, "ft": FOOT, "yd": 0.9144, "thou": INCH / 1000, "mil": INCH / 1000,
    }, "1.5m, 300mm or 12in"),
    "force": ("N", {
        "N": 1.0, "kN": 1e3, "MN": 1e6, "mN": 1e-3,
        "lbf": LBF, "lb": LBF, "kip": 1e3 * LBF, "kgf": 9.80665,
    }, "2kN, 500N or 450lbf"),
    "stress": ("Pa", {
        "Pa": 1.0, "kPa": 1e3, "MPa": 1e6, "GPa": 1e9, "N/mm^2": 1e6, "N/mm2": 1e6,
        "bar": 1e5, "psi": PSI, "ksi": 1e3 * PSI, "kpsi": 1e3 * PSI, "Mpsi": 1e6 * PSI,
    }, "250MPa, 207GPa or 36ksi"),
    "moment": ("N*m", {
        "N*m": 1.0, "Nm": 1.0, "kN*m": 1e3, "kNm": 1e3, "N*mm": 1e-3, "Nmm": 1e-3,
        "lbf*ft": LBF * FOOT, "ft*lbf": LBF * FOOT, "lb*ft": LBF * FOOT, "ft*lb": LBF * FOOT,
        "lbf*in": LBF * INCH, "in*lbf": LBF * INCH, "lb*in": LBF * INCH, "in*lb": LBF * INCH,
        "kip*in": 1e3 * LBF * INCH,
    }, "45Nm, 1.2kNm or 30lbf-ft"),
    "mass": ("kg", {
        "kg": 1.0, "g": 1e-3, "t": 1e3, "lbm": 0.45359237, "lb": 0.45359237,
    }, "2.5kg or 300g"),
    "speed": ("rpm", {
        "rpm": 1.0, "rev/min": 1.0, "r/min": 1.0, "rev/s": 60.0, "rps": 60.0, "Hz": 60.0,
        "rad/s": 60.0 / (2.0 * math.pi),
    }, "1750rpm or 30Hz"),
    "power": ("W", {
        "W": 1.0, "kW": 1e3, "MW": 1e6, "hp": 745.6998715822702,  # mechanical horsepower
    }, "1.5kW or 2hp"),
    "temperature": ("C", {"C": 1.0, "degC": 1.0, "°C": 1.0}, "80C"),
    "delta_t": ("K", {
        "K": 1.0, "C": 1.0, "degC": 1.0, "°C": 1.0, "F": 5.0 / 9.0, "degF": 5.0 / 9.0, "°F": 5.0 / 9.0,
    }, "60K or 100F"),
    "time": ("s", {"s": 1.0, "ms": 1e-3, "min": 60.0, "h": 3600.0, "hr": 3600.0}, "2h or 30min"),
}

_NUMBER = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(.*?)\s*$")


class UnitError(ValueError):
    """A quantity string that can't be read as the expected dimension."""


def _normalise_unit(unit: str) -> str:
    """Spell products one way: 'N·m', 'N.m', 'N-m', 'N m' all become 'N*m'."""
    u = unit.strip().replace("·", "*").replace("×", "*")
    u = re.sub(r"(?<=[A-Za-zµ°])\s*[.\- ]\s*(?=[A-Za-zµ°])", "*", u)
    return u.replace("²", "^2")


def _which_dimension(unit: str) -> str | None:
    """Name the dimension a unit belongs to, for a friendlier error."""
    for name, (_, table, _) in DIMENSIONS.items():
        if name in ("temperature", "delta_t"):
            continue
        if unit in table:
            return name
    lowered = unit.lower()
    for name, (_, table, _) in DIMENSIONS.items():
        if any(k.lower() == lowered for k in table):
            return name
    return None


def _factor(unit: str, dimension: str) -> float:
    base, table, example = DIMENSIONS[dimension]
    u = _normalise_unit(unit)
    if u in table:
        return table[u]
    # Case-insensitive fallback, but only when it is unambiguous ('mpa' -> MPa,
    # but 'mn' could be mN or MN, so that one stays an error).
    matches = [k for k in table if k.lower() == u.lower()]
    if len(set(table[k] for k in matches)) == 1:
        return table[matches[0]]
    label = dimension.replace("_", " ")
    other = _which_dimension(u)
    if other and other != dimension:
        raise UnitError(f"expects a {label} like {example}; '{unit}' is a {other} unit")
    if len(matches) > 1:
        raise UnitError(f"'{unit}' is ambiguous; write one of {', '.join(sorted(matches))}")
    raise UnitError(f"unknown {label} unit '{unit}'; use one of {', '.join(table)}")


def parse(text: str | float | int, dimension: str) -> float:
    """Read a quantity and return it in the dimension's SI base unit.

    >>> parse("2kN", "force")
    2000.0
    >>> parse("300 mm", "length")
    0.3
    >>> parse("1.5", "length")     # bare numbers are already SI
    1.5
    """
    if dimension not in DIMENSIONS:
        raise KeyError(f"unknown dimension '{dimension}'")
    if isinstance(text, (int, float)):
        value = float(text)
    else:
        m = _NUMBER.match(text)
        if not m:
            example = DIMENSIONS[dimension][2]
            raise UnitError(f"can't read '{text}' as a {dimension.replace('_', ' ')}; "
                            f"write a number and a unit, like {example}")
        number, unit = m.groups()
        value = float(number)
        if unit:
            value *= _factor(unit, dimension)
    if not math.isfinite(value):
        raise UnitError(f"'{text}' is not a finite number")
    return value


def base_unit(dimension: str) -> str:
    """The SI unit :func:`parse` returns for a dimension."""
    return DIMENSIONS[dimension][0]


def units(dimension: str) -> list[str]:
    """Units accepted for a dimension, in table order."""
    return list(DIMENSIONS[dimension][1])

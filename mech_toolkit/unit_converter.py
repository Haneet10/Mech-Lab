"""
unit_converter.py

Simple, explicit unit conversions for the quantities that show up
constantly in mechanical engineering coursework: length, force,
stress/pressure, torque, temperature, and power.

Design choice: every category converts through one SI base unit
(meters, newtons, pascals, newton-meters, kelvin, watts), so adding
a new unit only means adding one conversion factor, not one factor
per unit pair.
"""

# Exact by definition: the international inch and pound (1959) and
# standard gravity. Imperial factors below are built from these rather
# than typed in rounded, so pairs like lbf*ft and lbf*in stay exactly 12x.
_INCH_M = 0.0254
_FOOT_M = 0.3048
_LBF_N = 0.45359237 * 9.80665  # 4.4482216152605 N

# Each dict maps unit name -> multiplier to reach the SI base unit.
_LENGTH_TO_M = {
    "m": 1.0,
    "mm": 1e-3,
    "cm": 1e-2,
    "km": 1e3,
    "in": _INCH_M,
    "ft": _FOOT_M,
    "yd": 0.9144,
}

_FORCE_TO_N = {
    "N": 1.0,
    "kN": 1e3,
    "lbf": _LBF_N,
    "kgf": 9.80665,
}

_STRESS_TO_PA = {
    "Pa": 1.0,
    "kPa": 1e3,
    "MPa": 1e6,
    "GPa": 1e9,
    "psi": _LBF_N / _INCH_M**2,
    "ksi": 1e3 * _LBF_N / _INCH_M**2,
}

_TORQUE_TO_NM = {
    "N*m": 1.0,
    "kN*m": 1e3,
    "lbf*ft": _LBF_N * _FOOT_M,
    "lbf*in": _LBF_N * _INCH_M,
}

_POWER_TO_W = {
    "W": 1.0,
    "kW": 1e3,
    "hp": 550 * _LBF_N * _FOOT_M,  # mechanical horsepower, 550 ft*lbf/s
}


def _convert_through_base(value: float, from_unit: str, to_unit: str, table: dict, category: str) -> float:
    if from_unit not in table:
        raise ValueError(f"Unknown {category} unit '{from_unit}'. Options: {list(table.keys())}")
    if to_unit not in table:
        raise ValueError(f"Unknown {category} unit '{to_unit}'. Options: {list(table.keys())}")
    base_value = value * table[from_unit]
    return base_value / table[to_unit]


def convert_length(value: float, from_unit: str, to_unit: str) -> float:
    """
    Convert a length between units. Unit names are case-sensitive.

    Units: m, mm, cm, km, in, ft, yd.
    Raises ValueError for a unit not in that list.

    >>> round(convert_length(12, "in", "ft"), 12)
    1.0
    """
    return _convert_through_base(value, from_unit, to_unit, _LENGTH_TO_M, "length")


def convert_force(value: float, from_unit: str, to_unit: str) -> float:
    """
    Convert a force between units. Unit names are case-sensitive.

    Units: N, kN, lbf, kgf.
    Raises ValueError for a unit not in that list.

    >>> round(convert_force(1, "lbf", "N"), 4)
    4.4482
    """
    return _convert_through_base(value, from_unit, to_unit, _FORCE_TO_N, "force")


def convert_stress(value: float, from_unit: str, to_unit: str) -> float:
    """
    Convert a stress or pressure between units. Unit names are case-sensitive.

    Units: Pa, kPa, MPa, GPa, psi, ksi.
    Raises ValueError for a unit not in that list.

    >>> round(convert_stress(36, "ksi", "MPa"), 1)
    248.2
    """
    return _convert_through_base(value, from_unit, to_unit, _STRESS_TO_PA, "stress")


def convert_torque(value: float, from_unit: str, to_unit: str) -> float:
    """
    Convert a torque between units. Unit names are case-sensitive.

    Units: N*m, kN*m, lbf*ft, lbf*in.
    Raises ValueError for a unit not in that list.

    >>> round(convert_torque(1, "lbf*ft", "lbf*in"), 12)
    12.0
    """
    return _convert_through_base(value, from_unit, to_unit, _TORQUE_TO_NM, "torque")


def convert_power(value: float, from_unit: str, to_unit: str) -> float:
    """
    Convert a power between units. Unit names are case-sensitive.

    Units: W, kW, hp (mechanical, 550 ft*lbf/s).
    Raises ValueError for a unit not in that list.

    >>> round(convert_power(1, "hp", "W"), 1)
    745.7
    """
    return _convert_through_base(value, from_unit, to_unit, _POWER_TO_W, "power")


_ABSOLUTE_ZERO_C = -273.15


def convert_temperature(value: float, from_unit: str, to_unit: str) -> float:
    """
    Temperature does not scale through a single multiplier (there are
    offsets), so it gets its own conversion path via Celsius.
    """
    from_unit = from_unit.upper()
    to_unit = to_unit.upper()

    # Convert input to Celsius first.
    if from_unit == "C":
        celsius = value
    elif from_unit == "F":
        celsius = (value - 32) * 5.0 / 9.0
    elif from_unit == "K":
        celsius = value - 273.15
    else:
        raise ValueError(f"Unknown temperature unit '{from_unit}'. Options: C, F, K")

    # Anything colder than absolute zero is a typo (often a missing
    # minus sign moved to the wrong unit), not a physical temperature.
    if celsius < _ABSOLUTE_ZERO_C - 1e-9:
        raise ValueError(
            f"{value} {from_unit} is below absolute zero (-273.15 C / -459.67 F / 0 K)."
        )

    # Convert Celsius to the target unit.
    if to_unit == "C":
        return celsius
    elif to_unit == "F":
        return celsius * 9.0 / 5.0 + 32
    elif to_unit == "K":
        return celsius + 273.15
    else:
        raise ValueError(f"Unknown temperature unit '{to_unit}'. Options: C, F, K")

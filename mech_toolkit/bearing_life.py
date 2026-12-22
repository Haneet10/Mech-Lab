"""
bearing_life.py

L10 basic rating life for rolling element bearings, per the standard
ISO 281 approach (the same method used in most bearing manufacturer
catalogs, e.g. SKF, Timken).

L10 is the life that 90% of a population of identical bearings is
expected to reach or exceed, under a given constant load, before the
first sign of fatigue.
"""

import math
from dataclasses import dataclass
from typing import Optional


@dataclass
class BearingLifeResult:
    l10_revolutions: float   # millions of revolutions
    l10_hours: Optional[float] = None  # hours, only if speed was provided


def _require_positive(name: str, value: float) -> None:
    """Raise ValueError unless value is a finite number greater than zero."""
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive, finite number, got {value!r}.")


def life_exponent(bearing_type: str) -> float:
    """
    Load-life exponent p from ISO 281: 3 for ball bearings (point
    contact) and 10/3 for roller bearings (line contact).
    """
    if not isinstance(bearing_type, str):
        raise TypeError(
            f"bearing_type must be the string 'ball' or 'roller', got {bearing_type!r}"
        )
    kind = bearing_type.lower().strip()
    if kind == "ball":
        return 3.0
    if kind == "roller":
        return 10.0 / 3.0
    raise ValueError(f"bearing_type must be 'ball' or 'roller', got {bearing_type!r}")


def bearing_l10_life(dynamic_load_rating: float, equivalent_load: float,
                      bearing_type: str = "ball",
                      speed_rpm: Optional[float] = None) -> BearingLifeResult:
    """
    L10 life in millions of revolutions: L10 = (C / P)^p

    dynamic_load_rating: C, the bearing's basic dynamic load rating (N),
        this comes from the bearing manufacturer's catalog
    equivalent_load: P, the equivalent dynamic bearing load (N)
    bearing_type: 'ball' (p=3) or 'roller' (p=10/3)
    speed_rpm: optional, if given, also computes life in hours; it
        must then be a positive, finite shaft speed

    Reference: ISO 281, basic rating life.
    """
    p = life_exponent(bearing_type)

    _require_positive("dynamic_load_rating", dynamic_load_rating)
    _require_positive("equivalent_load", equivalent_load)
    if speed_rpm is not None:
        _require_positive("speed_rpm", speed_rpm)

    l10_millions_rev = (dynamic_load_rating / equivalent_load) ** p

    l10_hours = None
    if speed_rpm is not None:
        l10_hours = (l10_millions_rev * 1e6) / (speed_rpm * 60.0)

    return BearingLifeResult(l10_revolutions=l10_millions_rev, l10_hours=l10_hours)


def required_dynamic_load_rating(equivalent_load: float, target_l10_millions_rev: float,
                                  bearing_type: str = "ball") -> float:
    """
    Rearranges the L10 equation to solve for the dynamic load rating
    C a bearing needs in order to hit a target L10 life.
    """
    p = life_exponent(bearing_type)

    _require_positive("equivalent_load", equivalent_load)
    _require_positive("target_l10_millions_rev", target_l10_millions_rev)

    return equivalent_load * (target_l10_millions_rev ** (1.0 / p))

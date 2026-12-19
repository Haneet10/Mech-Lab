"""
beam_calculator.py

Deflection, bending stress, and factor of safety for common beam
loading cases: cantilever and simply supported beams, under a point
load (at the tip, at midspan, or anywhere on a simply supported span)
or a uniformly distributed load (UDL).

Formulas are standard Euler-Bernoulli beam theory (small deflection,
linear elastic material, constant cross section). Source: any
Mechanics of Materials text, e.g. Hibbeler, tables of beam
deflection.

Sign convention: deflection magnitude is reported as a positive
number (the "how far did it move" answer most people actually want),
not signed downward-negative.
"""

import math
from dataclasses import dataclass

from mech_toolkit.materials_database import get_material, Material


@dataclass
class BeamResult:
    beam_type: str
    length: float            # m
    load: float               # N (total load, or total of a UDL)
    material_name: str
    elastic_modulus: float    # Pa
    moment_of_inertia: float  # m^4
    max_moment: float         # N*m
    max_stress: float         # Pa
    max_deflection: float     # m
    yield_strength: float     # Pa

    @property
    def factor_of_safety(self) -> float:
        if self.max_stress == 0:
            return float("inf")
        return self.yield_strength / self.max_stress

    @property
    def is_safe(self) -> bool:
        return self.factor_of_safety >= 1.0

    def report(self) -> str:
        fos = self.factor_of_safety
        status = "SAFE" if self.is_safe else "UNSAFE - REDESIGN REQUIRED"
        fos_str = "inf" if math.isinf(fos) else f"{fos:.1f}"
        width = 40
        lines = [
            "=" * width,
            self.beam_type,
            "=" * width,
            "",
            f"Length:      {self.length:.2f} m",
            f"Load:        {self.load:.1f} N",
            f"Material:    {self.material_name}",
            "",
            "Maximum Bending Moment:",
            f"{self.max_moment:.1f} N*m",
            "",
            "Maximum Stress:",
            f"{self.max_stress/1e6:.1f} MPa",
            "",
            "Maximum Deflection:",
            f"{self.max_deflection*1000:.2f} mm",
            "",
            "Factor of Safety:",
            fos_str,
            "",
            "Beam Status:",
            status,
            "=" * width,
        ]
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.report()


# ---------------------------------------------------------------------
# Cross-section helpers
# ---------------------------------------------------------------------

def _require_dimension(name: str, value: float) -> None:
    if not (isinstance(value, (int, float)) and math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be a positive, finite length in metres, got {value!r}.")


def rectangular_section(width: float, height: float):
    """
    Returns (I, c) for a solid rectangular cross section.
    width, height in meters. Bending is assumed about the axis
    parallel to 'width' (i.e. 'height' is the dimension in the
    direction of bending).
    """
    _require_dimension("width", width)
    _require_dimension("height", height)
    I = width * height ** 3 / 12.0
    c = height / 2.0
    return I, c


def circular_section(diameter: float):
    """Returns (I, c) for a solid circular cross section."""
    _require_dimension("diameter", diameter)
    I = math.pi * diameter ** 4 / 64.0
    c = diameter / 2.0
    return I, c


def hollow_circular_section(outer_diameter: float, inner_diameter: float):
    """Returns (I, c) for a hollow circular (tube) cross section.

    An inner diameter of 0 gives the solid bar.
    """
    _require_dimension("outer_diameter", outer_diameter)
    if not (math.isfinite(inner_diameter) and 0.0 <= inner_diameter < outer_diameter):
        raise ValueError(
            "inner_diameter must be at least 0 and smaller than outer_diameter "
            f"({outer_diameter:g} m), got {inner_diameter!r}."
        )
    I = math.pi * (outer_diameter ** 4 - inner_diameter ** 4) / 64.0
    c = outer_diameter / 2.0
    return I, c


# ---------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------

def _resolve_material(material) -> Material:
    if isinstance(material, Material):
        return material
    return get_material(material)


# ---------------------------------------------------------------------
# Cantilever beam
# ---------------------------------------------------------------------

def cantilever_point_load(length: float, load: float, moment_of_inertia: float,
                           section_modulus_c: float, material="Structural Steel A36") -> BeamResult:
    """
    Cantilever beam, fixed at one end, point load P at the free end.

    Max moment:      M = P * L                  (at the fixed end)
    Max deflection:  d = P * L^3 / (3 * E * I)   (at the free end)
    Max stress:      s = M * c / I
    """
    mat = _resolve_material(material)
    E = mat.elastic_modulus

    max_moment = load * length
    max_deflection = load * length ** 3 / (3 * E * moment_of_inertia)
    max_stress = max_moment * section_modulus_c / moment_of_inertia

    return BeamResult(
        beam_type="Cantilever Beam Analysis (Point Load)",
        length=length, load=load, material_name=mat.name,
        elastic_modulus=E, moment_of_inertia=moment_of_inertia,
        max_moment=max_moment, max_stress=max_stress,
        max_deflection=max_deflection, yield_strength=mat.yield_strength,
    )


def cantilever_udl(length: float, total_load: float, moment_of_inertia: float,
                    section_modulus_c: float, material="Structural Steel A36") -> BeamResult:
    """
    Cantilever beam, fixed at one end, uniformly distributed load
    over the full length. `total_load` is the total force (w * L),
    not the load-per-length.

    Max moment:      M = w * L^2 / 2 = (total_load * L) / 2
    Max deflection:  d = w * L^4 / (8 * E * I) = (total_load * L^3) / (8 * E * I)
    """
    mat = _resolve_material(material)
    E = mat.elastic_modulus
    w = total_load / length  # load per unit length

    max_moment = w * length ** 2 / 2.0
    max_deflection = w * length ** 4 / (8 * E * moment_of_inertia)
    max_stress = max_moment * section_modulus_c / moment_of_inertia

    return BeamResult(
        beam_type="Cantilever Beam Analysis (UDL)",
        length=length, load=total_load, material_name=mat.name,
        elastic_modulus=E, moment_of_inertia=moment_of_inertia,
        max_moment=max_moment, max_stress=max_stress,
        max_deflection=max_deflection, yield_strength=mat.yield_strength,
    )


# ---------------------------------------------------------------------
# Simply supported beam
# ---------------------------------------------------------------------

def simply_supported_center_load(length: float, load: float, moment_of_inertia: float,
                                  section_modulus_c: float, material="Structural Steel A36") -> BeamResult:
    """
    Simply supported beam, point load P at midspan.

    Max moment:      M = P * L / 4              (at midspan)
    Max deflection:  d = P * L^3 / (48 * E * I)  (at midspan)
    """
    mat = _resolve_material(material)
    E = mat.elastic_modulus

    max_moment = load * length / 4.0
    max_deflection = load * length ** 3 / (48 * E * moment_of_inertia)
    max_stress = max_moment * section_modulus_c / moment_of_inertia

    return BeamResult(
        beam_type="Simply Supported Beam Analysis (Center Point Load)",
        length=length, load=load, material_name=mat.name,
        elastic_modulus=E, moment_of_inertia=moment_of_inertia,
        max_moment=max_moment, max_stress=max_stress,
        max_deflection=max_deflection, yield_strength=mat.yield_strength,
    )


def _check_position(length: float, position: float) -> None:
    if not 0.0 < position < length:
        raise ValueError(
            f"load position must lie between the supports (0 < a < {length:g} m), got {position:g} m"
        )


def simply_supported_point_load_max_deflection_x(length: float, position: float) -> float:
    """
    Where the deflection of a simply supported beam with one point load
    peaks, measured from the left support.

    With the load at a from the left and b = L - a, the peak lies in the
    longer segment, at sqrt((L^2 - s^2) / 3) from the far support, where
    s = min(a, b). It sits at midspan only when the load does.
    """
    _check_position(length, position)
    a, b = position, length - position
    if a >= b:
        return math.sqrt((length ** 2 - b ** 2) / 3.0)
    return length - math.sqrt((length ** 2 - a ** 2) / 3.0)


def simply_supported_point_load(length: float, load: float, position: float,
                                moment_of_inertia: float, section_modulus_c: float,
                                material="Structural Steel A36") -> BeamResult:
    """
    Simply supported beam, point load P anywhere on the span, at a from
    the left support (b = L - a).

    Reactions:       R1 = P * b / L,  R2 = P * a / L
    Max moment:      M = P * a * b / L                       (under the load)
    Max deflection:  d = P * s * (L^2 - s^2)^1.5 / (9 * sqrt(3) * L * E * I),
                     s = min(a, b), at sqrt((L^2 - s^2) / 3) from the far support

    Source: Hibbeler, Mechanics of Materials, Appendix C; Shigley,
    Table A-9-6. With a = L/2 this reduces to the midspan case.
    """
    _check_position(length, position)
    mat = _resolve_material(material)
    E = mat.elastic_modulus
    a, b = position, length - position
    s = min(a, b)

    max_moment = load * a * b / length
    max_deflection = (load * s * (length ** 2 - s ** 2) ** 1.5
                      / (9 * math.sqrt(3) * length * E * moment_of_inertia))
    max_stress = max_moment * section_modulus_c / moment_of_inertia

    return BeamResult(
        beam_type=f"Simply Supported Beam Analysis (Point Load at {position:.3g} m)",
        length=length, load=load, material_name=mat.name,
        elastic_modulus=E, moment_of_inertia=moment_of_inertia,
        max_moment=max_moment, max_stress=max_stress,
        max_deflection=max_deflection, yield_strength=mat.yield_strength,
    )


def simply_supported_udl(length: float, total_load: float, moment_of_inertia: float,
                          section_modulus_c: float, material="Structural Steel A36") -> BeamResult:
    """
    Simply supported beam, uniformly distributed load over the full
    span. `total_load` is the total force (w * L).

    Max moment:      M = w * L^2 / 8              (at midspan)
    Max deflection:  d = 5 * w * L^4 / (384 * E * I)
    """
    mat = _resolve_material(material)
    E = mat.elastic_modulus
    w = total_load / length

    max_moment = w * length ** 2 / 8.0
    max_deflection = 5 * w * length ** 4 / (384 * E * moment_of_inertia)
    max_stress = max_moment * section_modulus_c / moment_of_inertia

    return BeamResult(
        beam_type="Simply Supported Beam Analysis (UDL)",
        length=length, load=total_load, material_name=mat.name,
        elastic_modulus=E, moment_of_inertia=moment_of_inertia,
        max_moment=max_moment, max_stress=max_stress,
        max_deflection=max_deflection, yield_strength=mat.yield_strength,
    )


# ---------------------------------------------------------------------
# Deflection curves (used by plotting.py)
# ---------------------------------------------------------------------

def cantilever_point_load_curve(length: float, load: float, elastic_modulus: float,
                                 moment_of_inertia: float, num_points: int = 100):
    """
    Returns (x, y) arrays of the deflection shape for a cantilever
    beam with a point load at the free end. y(x) = P*x^2*(3L - x) / (6EI)
    """
    xs = [length * i / (num_points - 1) for i in range(num_points)]
    ys = [
        (load * x ** 2 * (3 * length - x)) / (6 * elastic_modulus * moment_of_inertia)
        for x in xs
    ]
    return xs, ys


def simply_supported_center_load_curve(length: float, load: float, elastic_modulus: float,
                                        moment_of_inertia: float, num_points: int = 100):
    """
    Returns (x, y) arrays of the deflection shape for a simply
    supported beam with a point load at midspan. Uses the standard
    piecewise closed-form solution.
    """
    E, I, P, L = elastic_modulus, moment_of_inertia, load, length
    xs = [L * i / (num_points - 1) for i in range(num_points)]
    ys = []
    for x in xs:
        if x <= L / 2:
            y = (P * x * (3 * L ** 2 - 4 * x ** 2)) / (48 * E * I)
        else:
            xp = L - x
            y = (P * xp * (3 * L ** 2 - 4 * xp ** 2)) / (48 * E * I)
        ys.append(y)
    return xs, ys


def simply_supported_point_load_curve(length: float, load: float, position: float,
                                      elastic_modulus: float, moment_of_inertia: float,
                                      num_points: int = 100):
    """
    Returns (x, y) arrays of the deflection shape for a simply supported
    beam with a point load at a from the left support (b = L - a):

        y = P b x (L^2 - b^2 - x^2) / (6 E I L)          for x <= a
        y = P a x' (L^2 - a^2 - x'^2) / (6 E I L)        for x >= a, x' = L - x
    """
    _check_position(length, position)
    E, I, P, L = elastic_modulus, moment_of_inertia, load, length
    a, b = position, length - position
    xs = [L * i / (num_points - 1) for i in range(num_points)]
    ys = []
    for x in xs:
        if x <= a:
            ys.append(P * b * x * (L ** 2 - b ** 2 - x ** 2) / (6 * E * I * L))
        else:
            xp = L - x
            ys.append(P * a * xp * (L ** 2 - a ** 2 - xp ** 2) / (6 * E * I * L))
    return xs, ys


def cantilever_udl_curve(length: float, total_load: float, elastic_modulus: float,
                         moment_of_inertia: float, num_points: int = 100):
    """
    Returns (x, y) arrays of the deflection shape for a cantilever beam
    under a full-length UDL, measured from the fixed end.
    y(x) = w*x^2*(6L^2 - 4Lx + x^2) / (24EI), with w = total_load / L
    """
    E, I, L = elastic_modulus, moment_of_inertia, length
    w = total_load / L
    xs = [L * i / (num_points - 1) for i in range(num_points)]
    ys = [w * x ** 2 * (6 * L ** 2 - 4 * L * x + x ** 2) / (24 * E * I) for x in xs]
    return xs, ys


def simply_supported_udl_curve(length: float, total_load: float, elastic_modulus: float,
                               moment_of_inertia: float, num_points: int = 100):
    """
    Returns (x, y) arrays of the deflection shape for a simply supported
    beam under a full-span UDL.
    y(x) = w*x*(L^3 - 2Lx^2 + x^3) / (24EI), with w = total_load / L
    """
    E, I, L = elastic_modulus, moment_of_inertia, length
    w = total_load / L
    xs = [L * i / (num_points - 1) for i in range(num_points)]
    ys = [w * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / (24 * E * I) for x in xs]
    return xs, ys

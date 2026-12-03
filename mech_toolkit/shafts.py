"""
shafts.py

Size a rotating shaft so it survives fatigue, doesn't yield, and spins
safely below its first critical speed.

A rotating shaft carrying a gear or pulley sees a bending moment that
flips from tension to compression every revolution (fully reversed) plus
the torque it transmits (usually steady). This module combines the two
with the distortion-energy (von Mises) theory and a mean-stress fatigue
criterion, the "DE-Goodman" family of equations used for shaft design:

    - fatigue_safety_factor   n for a given diameter
    - minimum_diameter        smallest d for a target n, at a fixed Se
    - design_shaft            the same, iterating the size factor kb with d
    - shaft_analysis          everything at once for an existing shaft
    - critical speeds         uniform shaft, Rayleigh with attached masses,
                              and Dunkerley's combination of the two
    - angle_of_twist          torsional stiffness check

Moments in N*m, lengths in m, stresses in Pa, masses in kg.

Reference: Budynas & Nisbett, Shigley's Mechanical Engineering Design,
10th ed., Ch. 7 (equation numbers below refer to it).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from mech_toolkit import fatigue
from mech_toolkit.materials_database import Material, get_material

G0 = 9.80665  # m/s^2

CRITERIA = fatigue.CRITERIA


def _mat(material) -> Material:
    return material if isinstance(material, Material) else get_material(material)


def _check_loads(diameter=None, **loads):
    if diameter is not None and diameter <= 0:
        raise ValueError("diameter must be positive.")
    for k, v in loads.items():
        if v < 0:
            raise ValueError(f"{k} must be non-negative (give magnitudes).")


def _amplitudes(Ma, Ta, Mm, Tm, Kf, Kfs):
    """A and B of Eq. 7-7: von Mises-combined alternating and mean moments."""
    A = math.sqrt(4 * (Kf * Ma) ** 2 + 3 * (Kfs * Ta) ** 2)
    B = math.sqrt(4 * (Kf * Mm) ** 2 + 3 * (Kfs * Tm) ** 2)
    return A, B


# ---------------------------------------------------------------------------
# Fatigue and yield for a known diameter
# ---------------------------------------------------------------------------


def von_mises_stresses(diameter: float, Ma: float = 0.0, Ta: float = 0.0,
                       Mm: float = 0.0, Tm: float = 0.0,
                       Kf: float = 1.0, Kfs: float = 1.0):
    """Alternating and mean von Mises stresses at the shaft surface (Eqs. 7-5, 7-6).

    sigma'_a = sqrt((32 Kf Ma / pi d^3)^2 + 3 (16 Kfs Ta / pi d^3)^2), likewise
    for the mean parts. Returns (sigma_a', sigma_m') in Pa.
    """
    _check_loads(diameter, Ma=Ma, Ta=Ta, Mm=Mm, Tm=Tm)
    A, B = _amplitudes(Ma, Ta, Mm, Tm, Kf, Kfs)
    k = 16.0 / (math.pi * diameter ** 3)
    return k * A, k * B


def fatigue_safety_factor(diameter: float, Ma: float = 0.0, Ta: float = 0.0,
                          Mm: float = 0.0, Tm: float = 0.0, *,
                          endurance_limit: float, ultimate_strength: float,
                          yield_strength: float | None = None,
                          Kf: float = 1.0, Kfs: float = 1.0,
                          criterion: str = "goodman") -> float:
    """Fatigue safety factor of a round shaft (Eqs. 7-8, 7-10, 7-12, 7-14)."""
    sa, sm = von_mises_stresses(diameter, Ma, Ta, Mm, Tm, Kf, Kfs)
    if sa == 0 and sm == 0:
        return math.inf
    return fatigue.fatigue_factor_of_safety(sa, sm, endurance_limit, ultimate_strength,
                                            yield_strength, criterion)


def yield_safety_factor(diameter: float, Ma: float = 0.0, Ta: float = 0.0,
                        Mm: float = 0.0, Tm: float = 0.0, *,
                        yield_strength: float,
                        Kf: float = 1.0, Kfs: float = 1.0) -> float:
    """First-cycle yield check on the peak von Mises stress (Eqs. 7-15, 7-16)."""
    _check_loads(diameter, Ma=Ma, Ta=Ta, Mm=Mm, Tm=Tm)
    d3 = math.pi * diameter ** 3
    sigma = 32 * Kf * (Mm + Ma) / d3
    tau = 16 * Kfs * (Tm + Ta) / d3
    peak = math.hypot(sigma, math.sqrt(3) * tau)
    return math.inf if peak == 0 else yield_strength / peak


def minimum_diameter(n: float, Ma: float = 0.0, Ta: float = 0.0,
                     Mm: float = 0.0, Tm: float = 0.0, *,
                     endurance_limit: float, ultimate_strength: float,
                     yield_strength: float | None = None,
                     Kf: float = 1.0, Kfs: float = 1.0,
                     criterion: str = "goodman") -> float:
    """Smallest diameter (m) that gives fatigue safety factor n at a fixed Se.

    The n-d relation is n proportional to d^3 for every criterion, so the
    answer is exact: d = d_ref * (n / n_ref)^(1/3).
    """
    if n <= 0:
        raise ValueError("n must be positive.")
    n_ref = fatigue_safety_factor(1.0, Ma, Ta, Mm, Tm,
                                  endurance_limit=endurance_limit,
                                  ultimate_strength=ultimate_strength,
                                  yield_strength=yield_strength,
                                  Kf=Kf, Kfs=Kfs, criterion=criterion)
    if math.isinf(n_ref):
        raise ValueError("The shaft carries no load, so any diameter works.")
    return (n / n_ref) ** (1.0 / 3.0)


# ---------------------------------------------------------------------------
# Design and analysis with the material and Marin factors
# ---------------------------------------------------------------------------


@dataclass
class ShaftResult:
    """Outcome of :func:`shaft_analysis` or :func:`design_shaft`."""

    diameter: float                 # m
    endurance_limit: float          # Pa, corrected Se at this diameter
    criterion: str
    fatigue_factor_of_safety: float
    yield_factor_of_safety: float
    sigma_a: float                  # Pa, von Mises alternating
    sigma_m: float                  # Pa, von Mises mean
    marin: dict = field(default_factory=dict)
    iterations: int = 0

    @property
    def factor_of_safety(self) -> float:
        return min(self.fatigue_factor_of_safety, self.yield_factor_of_safety)

    @property
    def is_safe(self) -> bool:
        return self.factor_of_safety >= 1.0

    def report(self) -> str:
        return "\n".join([
            "Shaft Analysis",
            "=" * 40,
            f"Diameter:             {self.diameter*1e3:.2f} mm",
            f"Endurance limit Se:   {self.endurance_limit/1e6:.1f} MPa",
            f"von Mises alt / mean: {self.sigma_a/1e6:.1f} / {self.sigma_m/1e6:.1f} MPa",
            f"Criterion:            DE-{self.criterion.replace('-', ' ').title()}",
            f"Fatigue FoS:          {self.fatigue_factor_of_safety:.2f}",
            f"Yield FoS:            {self.yield_factor_of_safety:.2f}",
            f"Status:               {'SAFE' if self.is_safe else 'FAILS'}",
        ])


def shaft_endurance_limit(diameter: float, material, finish: str = "machined",
                          reliability: float = 0.5, temperature_c: float | None = None) -> tuple:
    """Corrected Se for a rotating shaft of this diameter, and its Marin factors.

    kc = 1: the von Mises combination already accounts for the torsion
    (Shigley Sec. 7-4).
    """
    mat = _mat(material)
    if mat.category != "Steel":
        raise ValueError(f"Shaft fatigue estimates assume steel; {mat.name} is {mat.category}.")
    k = fatigue.marin_factors(mat.ultimate_strength, finish, diameter, "bending",
                              temperature_c, reliability)
    se_prime = fatigue.uncorrected_endurance_limit(mat.ultimate_strength)
    se = k["ka"] * k["kb"] * k["kc"] * k["kd"] * k["ke"] * se_prime
    k["se_prime"] = se_prime
    return se, k


def shaft_analysis(diameter: float, Ma: float = 0.0, Tm: float = 0.0,
                   Mm: float = 0.0, Ta: float = 0.0, *,
                   material="AISI 1045 Steel", Kf: float = 1.0, Kfs: float = 1.0,
                   finish: str = "machined", reliability: float = 0.5,
                   temperature_c: float | None = None,
                   criterion: str = "goodman",
                   endurance_limit: float | None = None) -> ShaftResult:
    """Check an existing shaft section.

    Ma: alternating bending moment (a rotating shaft's bending moment)
    Tm: steady torque; Mm and Ta for the less common mean bending and
    alternating torque. endurance_limit overrides the Marin estimate.
    """
    mat = _mat(material)
    if endurance_limit is None:
        se, k = shaft_endurance_limit(diameter, mat, finish, reliability, temperature_c)
    else:
        se, k = endurance_limit, {}
    sa, sm = von_mises_stresses(diameter, Ma, Ta, Mm, Tm, Kf, Kfs)
    crit = fatigue._criterion(criterion)
    n_f = fatigue_safety_factor(diameter, Ma, Ta, Mm, Tm, endurance_limit=se,
                                ultimate_strength=mat.ultimate_strength,
                                yield_strength=mat.yield_strength,
                                Kf=Kf, Kfs=Kfs, criterion=crit)
    n_y = yield_safety_factor(diameter, Ma, Ta, Mm, Tm, yield_strength=mat.yield_strength,
                              Kf=Kf, Kfs=Kfs)
    return ShaftResult(diameter, se, crit, n_f, n_y, sa, sm, k)


def design_shaft(Ma: float = 0.0, Tm: float = 0.0, Mm: float = 0.0, Ta: float = 0.0, *,
                 n: float = 1.5, material="AISI 1045 Steel",
                 Kf: float = 1.0, Kfs: float = 1.0, finish: str = "machined",
                 reliability: float = 0.5, temperature_c: float | None = None,
                 criterion: str = "goodman", tol: float = 1e-7,
                 max_iter: int = 50) -> ShaftResult:
    """Smallest diameter that gives fatigue safety factor n.

    Se depends on d through the size factor kb, so start from kb = 1 and
    repeat d -> Se(d) -> d until it settles (it converges in a handful of
    steps because kb varies only as d^-0.107). Yield is reported, not
    designed for; check yield_factor_of_safety on the result.
    """
    mat = _mat(material)
    crit = fatigue._criterion(criterion)
    d, se = None, None
    for it in range(1, max_iter + 1):
        se, _ = shaft_endurance_limit(d, mat, finish, reliability, temperature_c)
        d_new = minimum_diameter(n, Ma, Ta, Mm, Tm, endurance_limit=se,
                                 ultimate_strength=mat.ultimate_strength,
                                 yield_strength=mat.yield_strength,
                                 Kf=Kf, Kfs=Kfs, criterion=crit)
        if d is not None and abs(d_new - d) <= tol * d_new:
            d = d_new
            break
        d = d_new
    result = shaft_analysis(d, Ma, Tm, Mm, Ta, material=mat, Kf=Kf, Kfs=Kfs, finish=finish,
                            reliability=reliability, temperature_c=temperature_c,
                            criterion=crit)
    result.iterations = it
    return result


# ---------------------------------------------------------------------------
# Torsional stiffness
# ---------------------------------------------------------------------------


def shear_modulus(material) -> float:
    """G = E / (2 (1 + nu)) for an isotropic material (Pa)."""
    mat = _mat(material)
    return mat.elastic_modulus / (2.0 * (1.0 + mat.poisson_ratio))


def angle_of_twist(torque: float, length: float, diameter: float, material) -> float:
    """Twist (rad) of a solid round shaft: theta = T L / (G J), J = pi d^4 / 32."""
    if length <= 0 or diameter <= 0:
        raise ValueError("length and diameter must be positive.")
    J = math.pi * diameter ** 4 / 32.0
    return torque * length / (shear_modulus(material) * J)


# ---------------------------------------------------------------------------
# Critical speeds
# ---------------------------------------------------------------------------


def critical_speed_uniform(length: float, diameter: float, material) -> float:
    """First critical speed (rad/s) of a uniform, simply supported solid shaft.

    omega = (pi / l)^2 * sqrt(E I / (rho A))  (Eq. 7-22)
    """
    if length <= 0 or diameter <= 0:
        raise ValueError("length and diameter must be positive.")
    mat = _mat(material)
    I = math.pi * diameter ** 4 / 64.0
    A = math.pi * diameter ** 2 / 4.0
    return (math.pi / length) ** 2 * math.sqrt(mat.elastic_modulus * I / (mat.density * A))


def influence_coefficient(x: float, a: float, length: float, EI: float) -> float:
    """Deflection at x from a unit load at a on a simply supported beam (Eq. 7-24)."""
    l = length
    if not (0 <= x <= l and 0 <= a <= l):
        raise ValueError("Positions must lie between the bearings (0 to length).")
    if x > a:  # symmetry: mirror so that x <= a
        x, a = l - x, l - a
    b = l - a
    return b * x * (l ** 2 - b ** 2 - x ** 2) / (6.0 * EI * l)


@dataclass
class CriticalSpeed:
    """Critical speed estimates in rad/s; rpm properties for convenience."""

    rayleigh: float               # attached masses only (Eq. 7-23)
    dunkerley: float              # attached masses only (Eq. 7-32)
    shaft: float                  # the bare shaft (Eq. 7-22)
    combined: float               # Rayleigh masses combined with the shaft (Dunkerley)
    deflections: list = field(default_factory=list)  # static deflection under each mass, m

    @staticmethod
    def _rpm(w):
        return w * 60.0 / (2.0 * math.pi)

    @property
    def rpm(self) -> float:
        """Best single estimate (combined), in rev/min."""
        return self._rpm(self.combined)


def critical_speed(length: float, diameter: float, material,
                   positions=(), masses=(), include_shaft: bool = True) -> CriticalSpeed:
    """First critical speed of a simply supported shaft carrying point masses.

    Rayleigh's method uses the static deflection curve under gravity,
    omega^2 = g sum(m y) / sum(m y^2); it slightly overestimates the true
    value. Dunkerley's sum 1/omega^2 = sum 1/omega_ii^2 underestimates it.
    The bare shaft is folded in with Dunkerley (Shigley Sec. 7-6).
    """
    if len(positions) != len(masses):
        raise ValueError("positions and masses must be the same length.")
    if any(m <= 0 for m in masses):
        raise ValueError("masses must be positive.")
    mat = _mat(material)
    EI = mat.elastic_modulus * math.pi * diameter ** 4 / 64.0
    w_shaft = critical_speed_uniform(length, diameter, mat)
    if not masses:
        return CriticalSpeed(math.inf, math.inf, w_shaft, w_shaft, [])
    W = [m * G0 for m in masses]
    y = [sum(influence_coefficient(xi, aj, length, EI) * Wj for aj, Wj in zip(positions, W))
         for xi in positions]
    w_r = math.sqrt(G0 * sum(Wi * yi for Wi, yi in zip(W, y)) / sum(Wi * yi ** 2 for Wi, yi in zip(W, y)))
    inv = sum(m * influence_coefficient(a, a, length, EI) for a, m in zip(positions, masses))
    w_d = 1.0 / math.sqrt(inv)
    w_c = 1.0 / math.sqrt(1.0 / w_r ** 2 + 1.0 / w_shaft ** 2) if include_shaft else w_r
    return CriticalSpeed(w_r, w_d, w_shaft, w_c, y)

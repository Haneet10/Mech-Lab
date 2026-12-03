"""
fatigue.py

Fatigue life check for parts under repeated (cyclic) loading.

A shaft, spring or bracket that sees a load go up and down millions of
times can crack at a stress well below its yield strength. This module

1. estimates the material's endurance limit and corrects it for the real
   part with the Marin factors (surface finish, size, type of loading,
   temperature, reliability),
2. turns a geometric stress concentration Kt into a fatigue stress
   concentration Kf with Neuber's notch sensitivity,
3. checks a fluctuating stress against the classic mean-stress failure
   lines (Goodman, Soderberg, Gerber, ASME-elliptic) plus first-cycle
   yield (Langer), and
4. estimates the life in cycles on the Basquin S-N line when the part is
   not good for infinite life.

The endurance-limit estimate (Se' = 0.5 * Sut) is for steels. Aluminium,
copper alloys and polymers have no true endurance limit, so pass a
measured fatigue strength with `specimen_endurance_limit=` for those.

All stresses are in Pa, lengths in m and temperatures in degrees Celsius.

Reference: Budynas & Nisbett, Shigley's Mechanical Engineering Design,
10th ed., Ch. 6 (equation numbers below refer to it).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import NormalDist

from mech_toolkit.materials_database import Material, get_material

KPSI = 6.894757e6  # Pa per kpsi

# Surface factor ka = a * Sut^b, Sut in MPa (Table 6-2).
SURFACE_FINISH = {
    "ground": (1.58, -0.085),
    "machined": (4.51, -0.265),
    "cold-drawn": (4.51, -0.265),
    "hot-rolled": (57.7, -0.718),
    "as-forged": (272.0, -0.995),
}

# Load factor kc (Eq. 6-26).
LOAD_TYPE = {"bending": 1.0, "axial": 0.85, "torsion": 0.59}

CRITERIA = ("goodman", "soderberg", "gerber", "asme-elliptic")

# The S-N line is drawn from 10^3 cycles (strength f*Sut) to the endurance
# limit at 10^6 cycles (Fig. 6-10).
LOW_CYCLE_N = 1e3
ENDURANCE_N = 1e6


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------


@dataclass
class FatigueResult:
    """Outcome of :func:`fatigue_analysis`. Stresses in Pa."""

    alternating_stress: float       # sigma_a, after Kf
    mean_stress: float              # sigma_m, after Kf
    endurance_limit: float          # corrected Se
    criterion: str
    factor_of_safety: float         # fatigue safety factor n_f
    yield_factor_of_safety: float   # first-cycle (Langer) yield n_y
    ultimate_strength: float = 0.0
    yield_strength: float = 0.0
    marin: dict = field(default_factory=dict)  # ka, kb, kc, kd, ke and Se'
    reversed_stress: float = 0.0    # equivalent fully reversed stress (Goodman)
    cycles_to_failure: float = math.inf
    sn_a: float = 0.0               # Basquin coefficient a (Pa)
    sn_b: float = 0.0               # Basquin exponent b

    @property
    def is_safe(self) -> bool:
        return min(self.factor_of_safety, self.yield_factor_of_safety) >= 1.0

    @property
    def infinite_life(self) -> bool:
        return math.isinf(self.cycles_to_failure)

    @property
    def governing(self) -> str:
        """'fatigue' or 'yield', whichever safety factor is lower."""
        return "fatigue" if self.factor_of_safety <= self.yield_factor_of_safety else "yield"

    def report(self) -> str:
        life = ("infinite (below the endurance limit)" if self.infinite_life
                else f"{self.cycles_to_failure:,.0f} cycles")
        return "\n".join([
            "Fatigue Analysis",
            "=" * 40,
            f"Alternating stress:   {self.alternating_stress/1e6:.1f} MPa",
            f"Mean stress:          {self.mean_stress/1e6:.1f} MPa",
            f"Endurance limit Se:   {self.endurance_limit/1e6:.1f} MPa",
            f"Criterion:            {self.criterion.replace('-', ' ').title()}",
            f"Fatigue FoS:          {_fmt_n(self.factor_of_safety)}",
            f"Yield FoS:            {_fmt_n(self.yield_factor_of_safety)}",
            f"Estimated life:       {life}",
            f"Status:               {'SAFE' if self.is_safe else 'FAILS'}",
        ])


def _fmt_n(n: float) -> str:
    return "infinite" if math.isinf(n) else f"{n:.2f}"


def _lookup(table: dict, key: str, what: str):
    k = key.strip().lower()
    if k not in table:
        raise ValueError(f"Unknown {what} '{key}'. Use one of: {', '.join(table)}")
    return table[k]


def _criterion(name: str) -> str:
    c = name.strip().lower().replace("_", "-").replace(" ", "-")
    if c in ("asme", "elliptic"):
        c = "asme-elliptic"
    if c not in CRITERIA:
        raise ValueError(f"Unknown criterion '{name}'. Use one of: {', '.join(CRITERIA)}")
    return c


# ---------------------------------------------------------------------------
# Endurance limit and Marin factors
# ---------------------------------------------------------------------------


def uncorrected_endurance_limit(ultimate_strength: float) -> float:
    """Rotating-beam endurance limit Se' for steel (Eq. 6-8).

    0.5 * Sut, capped at 700 MPa when Sut is above 1400 MPa.
    """
    if ultimate_strength <= 0:
        raise ValueError("ultimate_strength must be positive.")
    return min(0.5 * ultimate_strength, 700e6)


def surface_factor(ultimate_strength: float, finish: str = "machined") -> float:
    """Marin surface factor ka = a * Sut^b (Eq. 6-19, Sut converted to MPa)."""
    if ultimate_strength <= 0:
        raise ValueError("ultimate_strength must be positive.")
    a, b = _lookup(SURFACE_FINISH, finish, "surface finish")
    return a * (ultimate_strength / 1e6) ** b


def size_factor(diameter: float | None = None, load_type: str = "bending") -> float:
    """Marin size factor kb for a round part (Eq. 6-20). Diameter in m.

    1.0 for axial loading, when no diameter is given, or below 2.79 mm.
    """
    if diameter is None or load_type.strip().lower() == "axial":
        return 1.0
    if diameter <= 0:
        raise ValueError("diameter must be positive.")
    d_mm = diameter * 1e3
    if d_mm <= 2.79:
        return 1.0
    if d_mm <= 51:
        return 1.24 * d_mm ** -0.107
    if d_mm <= 254:
        return 1.51 * d_mm ** -0.157
    raise ValueError("The size factor correlation only covers diameters up to 254 mm.")


def load_factor(load_type: str = "bending") -> float:
    """Marin load factor kc: 1 bending, 0.85 axial, 0.59 torsion (Eq. 6-26)."""
    return _lookup(LOAD_TYPE, load_type, "load type")


def temperature_factor(temperature_c: float | None = None) -> float:
    """Marin temperature factor kd (Eq. 6-27, a fourth-order fit in deg F).

    Room temperature and below give 1.0. Valid up to 538 C (1000 F).
    """
    if temperature_c is None:
        return 1.0
    tf = temperature_c * 9.0 / 5.0 + 32.0
    if tf > 1000.0:
        raise ValueError("The temperature factor fit only covers temperatures up to 538 C.")
    tf = max(tf, 70.0)
    kd = (0.975 + 0.432e-3 * tf - 0.115e-5 * tf ** 2
          + 0.104e-8 * tf ** 3 - 0.595e-12 * tf ** 4)
    return kd


def reliability_factor(reliability: float = 0.5) -> float:
    """Marin reliability factor ke = 1 - 0.08 * z_a (Eq. 6-29, Table 6-5).

    reliability is a fraction (0.99 for 99 %). 0.5 gives 1.0, the mean
    endurance limit the 0.5 * Sut estimate represents.
    """
    if not 0.5 <= reliability < 1.0:
        raise ValueError("reliability must be at least 0.5 and below 1 (e.g. 0.99).")
    return 1.0 - 0.08 * NormalDist().inv_cdf(reliability)


def marin_factors(ultimate_strength: float, finish: str = "machined",
                  diameter: float | None = None, load_type: str = "bending",
                  temperature_c: float | None = None,
                  reliability: float = 0.5) -> dict:
    """All five Marin factors as a dict: ka, kb, kc, kd, ke."""
    return {
        "ka": surface_factor(ultimate_strength, finish),
        "kb": size_factor(diameter, load_type),
        "kc": load_factor(load_type),
        "kd": temperature_factor(temperature_c),
        "ke": reliability_factor(reliability),
    }


def corrected_endurance_limit(ultimate_strength: float, finish: str = "machined",
                              diameter: float | None = None, load_type: str = "bending",
                              temperature_c: float | None = None,
                              reliability: float = 0.5,
                              specimen_endurance_limit: float | None = None) -> float:
    """Se = ka * kb * kc * kd * ke * Se' (Eq. 6-18).

    specimen_endurance_limit replaces the steel estimate of Se' with a
    measured rotating-beam value (Pa); the Marin factors still apply.
    """
    k = marin_factors(ultimate_strength, finish, diameter, load_type, temperature_c, reliability)
    se_prime = specimen_endurance_limit or uncorrected_endurance_limit(ultimate_strength)
    return k["ka"] * k["kb"] * k["kc"] * k["kd"] * k["ke"] * se_prime


# ---------------------------------------------------------------------------
# Stress concentration
# ---------------------------------------------------------------------------


def neuber_constant(ultimate_strength: float, load_type: str = "bending") -> float:
    """Neuber constant sqrt(a) in sqrt(m) (Eqs. 6-35a and 6-35b, Sut in kpsi).

    Fit valid for steels with Sut between 50 and 250 kpsi (345 to 1720 MPa).
    """
    s = ultimate_strength / KPSI
    if load_type.strip().lower() == "torsion":
        root_a_in = 0.190 - 2.51e-3 * s + 1.35e-5 * s ** 2 - 2.67e-8 * s ** 3
    else:
        root_a_in = 0.246 - 3.08e-3 * s + 1.51e-5 * s ** 2 - 2.67e-8 * s ** 3
    return max(root_a_in, 0.0) * math.sqrt(0.0254)


def notch_sensitivity(notch_radius: float, ultimate_strength: float,
                      load_type: str = "bending") -> float:
    """Notch sensitivity q = 1 / (1 + sqrt(a) / sqrt(r)) (Eq. 6-34). Radius in m."""
    if notch_radius <= 0:
        raise ValueError("notch_radius must be positive.")
    return 1.0 / (1.0 + neuber_constant(ultimate_strength, load_type) / math.sqrt(notch_radius))


def fatigue_stress_concentration(kt: float, notch_radius: float, ultimate_strength: float,
                                 load_type: str = "bending") -> float:
    """Kf = 1 + q * (Kt - 1) (Eq. 6-32)."""
    if kt < 1:
        raise ValueError("Kt must be at least 1.")
    return 1.0 + notch_sensitivity(notch_radius, ultimate_strength, load_type) * (kt - 1.0)


# ---------------------------------------------------------------------------
# Stress cycle and failure criteria
# ---------------------------------------------------------------------------


def alternating_and_mean(max_stress: float, min_stress: float):
    """sigma_a = |max - min| / 2, sigma_m = (max + min) / 2 (Eq. 6-36)."""
    return abs(max_stress - min_stress) / 2.0, (max_stress + min_stress) / 2.0


def fatigue_factor_of_safety(alternating_stress: float, mean_stress: float,
                             endurance_limit: float, ultimate_strength: float,
                             yield_strength: float | None = None,
                             criterion: str = "goodman") -> float:
    """Fatigue safety factor n_f along a load line through the origin.

    Goodman      1/n = sa/Se + sm/Sut                     (Eq. 6-41)
    Soderberg    1/n = sa/Se + sm/Sy                      (Eq. 6-40)
    Gerber       n*sa/Se + (n*sm/Sut)^2 = 1               (Eq. 6-42)
    ASME-ellip.  (n*sa/Se)^2 + (n*sm/Sy)^2 = 1            (Eq. 6-43)

    A compressive mean stress is treated as neither helping nor hurting:
    n = Se / sa (Fig. 6-27).
    """
    sa, sm, se = alternating_stress, mean_stress, endurance_limit
    crit = _criterion(criterion)
    if sa < 0:
        raise ValueError("alternating_stress must be non-negative.")
    if se <= 0 or ultimate_strength <= 0:
        raise ValueError("endurance_limit and ultimate_strength must be positive.")
    if crit in ("soderberg", "asme-elliptic") and not yield_strength:
        raise ValueError(f"The {crit} criterion needs yield_strength.")
    if sm <= 0:
        return math.inf if sa == 0 else se / sa
    if crit == "goodman":
        return 1.0 / (sa / se + sm / ultimate_strength)
    if crit == "soderberg":
        return 1.0 / (sa / se + sm / yield_strength)
    if crit == "asme-elliptic":
        return 1.0 / math.hypot(sa / se, sm / yield_strength)
    # Gerber, solved for n (Table 6-7)
    if sa == 0:
        return ultimate_strength / sm
    r = 2.0 * sm * se / (ultimate_strength * sa)
    return 0.5 * (ultimate_strength / sm) ** 2 * (sa / se) * (-1.0 + math.sqrt(1.0 + r ** 2))


def yield_factor_of_safety(alternating_stress: float, mean_stress: float,
                           yield_strength: float) -> float:
    """First-cycle (Langer) yield: n_y = Sy / (sa + |sm|) (Eq. 6-44)."""
    peak = alternating_stress + abs(mean_stress)
    return math.inf if peak == 0 else yield_strength / peak


def failure_envelope(criterion: str, endurance_limit: float, ultimate_strength: float,
                     yield_strength: float | None = None, points: int = 61):
    """Sample a failure line on the Haigh (sigma_m, sigma_a) diagram.

    Returns two lists, mean stresses and alternating stresses (Pa), from
    sigma_m = 0 to where the line meets the sigma_m axis.
    """
    crit = _criterion(criterion)
    se, sut, sy = endurance_limit, ultimate_strength, yield_strength
    end = sy if crit in ("soderberg", "asme-elliptic") else sut
    if end is None:
        raise ValueError(f"The {crit} criterion needs yield_strength.")
    ms, as_ = [], []
    for i in range(points):
        m = end * i / (points - 1)
        if crit in ("goodman", "soderberg"):
            a = se * (1.0 - m / end)
        elif crit == "gerber":
            a = se * (1.0 - (m / sut) ** 2)
        else:
            a = se * math.sqrt(max(0.0, 1.0 - (m / sy) ** 2))
        ms.append(m)
        as_.append(max(a, 0.0))
    return ms, as_


# ---------------------------------------------------------------------------
# S-N line and life
# ---------------------------------------------------------------------------


def fatigue_strength_fraction(ultimate_strength: float) -> float:
    """Fraction f of Sut that the part survives for 10^3 cycles (Eq. 6-10).

    Uses sigma'_F = Sut + 345 MPa and Se' = 0.5 Sut. Below Sut = 490 MPa
    (70 kpsi) Shigley recommends the conservative f = 0.9.
    """
    sut = ultimate_strength
    if sut < 70 * KPSI:
        return 0.9
    sigma_f = sut + 50 * KPSI
    se_prime = uncorrected_endurance_limit(sut)
    b = -math.log10(sigma_f / se_prime) / math.log10(2 * ENDURANCE_N)
    return sigma_f / sut * (2 * LOW_CYCLE_N) ** b


def basquin_constants(ultimate_strength: float, endurance_limit: float,
                      f: float | None = None):
    """Coefficients of Sf = a * N^b between 10^3 and 10^6 cycles (Eqs. 6-14, 6-15).

    a = (f Sut)^2 / Se, b = -log10(f Sut / Se) / 3. Returns (a in Pa, b).
    """
    f = fatigue_strength_fraction(ultimate_strength) if f is None else f
    fs = f * ultimate_strength
    if fs <= endurance_limit:
        raise ValueError("f * Sut must be above the endurance limit for an S-N line.")
    return fs ** 2 / endurance_limit, -math.log10(fs / endurance_limit) / 3.0


def fatigue_strength_at(cycles: float, ultimate_strength: float, endurance_limit: float,
                        f: float | None = None) -> float:
    """Fatigue strength Sf (Pa) at a life between 10^3 and 10^6 cycles."""
    if not LOW_CYCLE_N <= cycles <= ENDURANCE_N:
        raise ValueError("cycles must be between 1e3 and 1e6 for the S-N line.")
    a, b = basquin_constants(ultimate_strength, endurance_limit, f)
    return a * cycles ** b


def cycles_to_failure(reversed_stress: float, ultimate_strength: float,
                      endurance_limit: float, f: float | None = None) -> float:
    """Life N = (sigma_rev / a)^(1/b) (Eq. 6-16). math.inf below Se.

    Lives under 10^3 cycles are outside the high-cycle line; they are still
    returned (extrapolated) so callers can flag them.
    """
    if reversed_stress <= endurance_limit:
        return math.inf
    a, b = basquin_constants(ultimate_strength, endurance_limit, f)
    return (reversed_stress / a) ** (1.0 / b)


def equivalent_reversed_stress(alternating_stress: float, mean_stress: float,
                               ultimate_strength: float) -> float:
    """Fully reversed stress with the same Goodman life: sa / (1 - sm/Sut) (Eq. 6-59)."""
    if mean_stress <= 0:
        return alternating_stress
    if mean_stress >= ultimate_strength:
        return math.inf
    return alternating_stress / (1.0 - mean_stress / ultimate_strength)


# ---------------------------------------------------------------------------
# One-call analysis
# ---------------------------------------------------------------------------


def fatigue_analysis(max_stress: float, min_stress: float,
                     material: Material | str = "AISI 1045 Steel",
                     finish: str = "machined",
                     diameter: float | None = None,
                     load_type: str = "bending",
                     criterion: str = "goodman",
                     kf: float = 1.0,
                     temperature_c: float | None = None,
                     reliability: float = 0.5,
                     specimen_endurance_limit: float | None = None,
                     endurance_limit: float | None = None) -> FatigueResult:
    """
    Full fatigue check for a nominal stress cycling between min_stress and
    max_stress (Pa).

    material: a Material, or a name from materials_database
    finish: 'ground', 'machined', 'cold-drawn', 'hot-rolled', 'as-forged'
    diameter: round part diameter (m) for the size factor, optional
    load_type: 'bending', 'axial' or 'torsion'
    criterion: 'goodman', 'soderberg', 'gerber' or 'asme-elliptic'
    kf: fatigue stress concentration factor, applied to both stress parts
    temperature_c: operating temperature, for the temperature factor
    reliability: e.g. 0.99 for a 99 % chance the part meets Se
    specimen_endurance_limit: measured Se' (Pa); required for non-steels
    endurance_limit: skip the Marin correction and use this Se (Pa)
    """
    mat = material if isinstance(material, Material) else get_material(material)
    sut, sy = mat.ultimate_strength, mat.yield_strength
    if kf < 1:
        raise ValueError("kf must be at least 1.")
    if max_stress < min_stress:
        raise ValueError("max_stress must be at least min_stress.")

    k = marin_factors(sut, finish, diameter, load_type, temperature_c, reliability)
    if endurance_limit is None and specimen_endurance_limit is None and mat.category != "Steel":
        raise ValueError(
            f"{mat.name} has no endurance limit the 0.5*Sut steel estimate can predict. "
            "Pass specimen_endurance_limit= with its measured fatigue strength in Pa "
            "(for example 96.5e6 for 6061-T6 at 5e8 cycles).")
    se_prime = specimen_endurance_limit or uncorrected_endurance_limit(sut)
    se = endurance_limit or k["ka"] * k["kb"] * k["kc"] * k["kd"] * k["ke"] * se_prime
    k["se_prime"] = se_prime

    sa, sm = alternating_and_mean(kf * max_stress, kf * min_stress)
    n_f = fatigue_factor_of_safety(sa, sm, se, sut, sy, criterion)
    n_y = yield_factor_of_safety(sa, sm, sy)

    s_rev = equivalent_reversed_stress(sa, sm, sut)
    try:
        a, b = basquin_constants(sut, se)
        life = cycles_to_failure(s_rev, sut, se)
    except ValueError:  # Se so high the S-N line degenerates; life is infinite
        a, b, life = 0.0, 0.0, math.inf
    return FatigueResult(sa, sm, se, _criterion(criterion), n_f, n_y, sut, sy, k,
                         s_rev, life, a, b)

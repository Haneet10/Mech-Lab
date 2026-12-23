"""
springs.py

Helical compression springs: how stiff, how highly stressed, how long,
whether they buckle or surge, and how long they last under cycling.

A coil spring is a long wire twisted into a helix. Pushing on it twists
the wire, so the spring rate comes from the wire's shear modulus, and the
stress that breaks it is torsional shear on the inside of the coil, where
curvature piles it up. This module covers

    - spring rate, coil index and the Bergstraesser / Wahl curvature factors
    - end types: free, solid and pitch lengths, total coils (Table 10-1)
    - wire strengths Sut = A / d^m for the common spring wires (Table 10-4)
    - static checks: stress at solid, the robust-linearity "overrun" margin
    - buckling, both the absolute-stability length and the critical deflection
    - surge (first natural) frequency
    - fatigue with Zimmerli's spring data through the Gerber, Goodman or
      Sines criteria

Lengths in m, forces in N, stresses in Pa, frequencies in Hz.

Reference: Budynas & Nisbett, Shigley's Mechanical Engineering Design,
10th ed., Ch. 10 (equation and table numbers below refer to it).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

G0 = 9.80665  # m/s^2
STEEL_DENSITY = 7860.0  # kg/m^3 (0.284 lb/in^3, the value Shigley uses for spring steel)

# ---------------------------------------------------------------------------
# Wire materials (Tables 10-4, 10-5, 10-6)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SpringWire:
    """A spring wire: Sut = A / d^m with d in mm and Sut in MPa."""

    key: str
    name: str
    A: float                       # MPa * mm^m
    m: float
    d_range: tuple                 # valid wire diameters, mm
    torsional_yield_ratio: float   # Ssy / Sut before set removal (Table 10-6)
    E_G: tuple                     # ((d_max_mm, E_GPa, G_GPa), ...) ascending
    density: float = STEEL_DENSITY

    def ultimate_strength(self, d: float) -> float:
        """Minimum tensile strength (Pa) of wire with diameter d (m), Eq. 10-14."""
        if d <= 0:
            raise ValueError("wire diameter must be positive.")
        return self.A / (d * 1e3) ** self.m * 1e6

    def moduli(self, d: float) -> tuple:
        """(E, G) in Pa for wire of diameter d (m), Table 10-5."""
        dmm = d * 1e3
        for d_max, E, G in self.E_G:
            if dmm <= d_max:
                return E * 1e9, G * 1e9
        _, E, G = self.E_G[-1]
        return E * 1e9, G * 1e9

    def in_range(self, d: float) -> bool:
        lo, hi = self.d_range
        return lo <= d * 1e3 <= hi


WIRES = {
    "a228": SpringWire("a228", "Music wire (ASTM A228)", 2211, 0.145, (0.10, 6.5), 0.45,
                       ((0.8, 203.4, 82.7), (1.6, 200.0, 81.7), (3.0, 196.5, 81.0), (math.inf, 193.0, 80.0))),
    "a227": SpringWire("a227", "Hard-drawn wire (ASTM A227)", 1783, 0.190, (0.7, 12.7), 0.45,
                       ((0.8, 198.6, 80.7), (1.6, 197.9, 80.0), (3.0, 197.2, 79.3), (math.inf, 196.5, 78.6))),
    "a229": SpringWire("a229", "Oil-tempered wire (ASTM A229)", 1855, 0.187, (0.5, 12.7), 0.50,
                       ((math.inf, 196.5, 77.2),)),
    "a232": SpringWire("a232", "Chrome-vanadium (ASTM A232)", 2005, 0.168, (0.8, 11.1), 0.50,
                       ((math.inf, 203.4, 77.2),)),
    "a401": SpringWire("a401", "Chrome-silicon (ASTM A401)", 1974, 0.108, (1.6, 9.5), 0.50,
                       ((math.inf, 203.4, 77.2),)),
    "a313": SpringWire("a313", "302 stainless (ASTM A313)", 1867, 0.146, (0.3, 2.5), 0.35,
                       ((math.inf, 193.0, 69.0),), density=7920.0),
}

# Number of inactive (end) coils Ne and the solid / free length rules (Table 10-1).
END_TYPES = ("plain", "plain-ground", "squared", "squared-ground")

# Buckling end-condition constant alpha (Table 10-2).
BUCKLING_ENDS = {
    "fixed-fixed": 0.5,       # both ends on flat parallel plates (the usual case)
    "fixed-pivoted": 0.707,
    "pivoted-pivoted": 1.0,
    "fixed-free": 2.0,
}

# Zimmerli's fatigue data, valid for all spring steels with d < 10 mm:
# (Ssa, Ssm) for infinite life, in Pa (Eqs. 10-28, 10-29).
ZIMMERLI = {"unpeened": (241e6, 379e6), "peened": (398e6, 534e6)}

SPRING_CRITERIA = ("gerber", "goodman", "sines")


def _lookup(table: dict, key: str, what: str):
    k = key.strip().lower()
    if k not in table:
        raise ValueError(f"Unknown {what} '{key}'. Use one of: {', '.join(table)}")
    return table[k]


def get_wire(wire) -> SpringWire:
    return wire if isinstance(wire, SpringWire) else _lookup(WIRES, wire, "spring wire")


def _end_type(name: str) -> str:
    e = name.strip().lower().replace("_", "-").replace(" ", "-").replace("&", "").replace("--", "-")
    e = {"closed": "squared", "squared-and-ground": "squared-ground",
         "closed-ground": "squared-ground", "plain-and-ground": "plain-ground"}.get(e, e)
    if e not in END_TYPES:
        raise ValueError(f"Unknown end type '{name}'. Use one of: {', '.join(END_TYPES)}")
    return e


# ---------------------------------------------------------------------------
# Geometry, rate and stress
# ---------------------------------------------------------------------------


def spring_index(D: float, d: float) -> float:
    """C = D / d, mean coil diameter over wire diameter (Eq. 10-1)."""
    if d <= 0 or D <= 0:
        raise ValueError("diameters must be positive.")
    if D <= d:
        raise ValueError("mean coil diameter must be larger than the wire diameter.")
    return D / d


def bergstrasser_factor(C: float) -> float:
    """KB = (4C + 2) / (4C - 3), curvature plus direct shear (Eq. 10-5)."""
    return (4 * C + 2) / (4 * C - 3)


def wahl_factor(C: float) -> float:
    """KW = (4C - 1) / (4C - 4) + 0.615 / C (Eq. 10-6); within 1 % of KB."""
    return (4 * C - 1) / (4 * C - 4) + 0.615 / C


def shear_stress(F: float, D: float, d: float, curvature: str = "bergstrasser") -> float:
    """Peak torsional shear stress tau = K 8 F D / (pi d^3) at the coil's inner edge (Eq. 10-7).

    ``curvature`` picks the stress-correction factor: "bergstrasser" (default)
    or "wahl". Any other value raises ValueError rather than quietly falling
    back to the default.
    """
    factors = {"bergstrasser": bergstrasser_factor, "wahl": wahl_factor}
    key = curvature.strip().lower() if isinstance(curvature, str) else curvature
    if key not in factors:
        raise ValueError(
            f"curvature must be 'bergstrasser' or 'wahl', got {curvature!r}.")
    C = spring_index(D, d)
    K = factors[key](C)
    return K * 8 * F * D / (math.pi * d ** 3)


def spring_rate(d: float, D: float, Na: float, G: float) -> float:
    """k = d^4 G / (8 D^3 Na) in N/m (Eq. 10-9)."""
    spring_index(D, d)
    if Na <= 0:
        raise ValueError("number of active coils must be positive.")
    return d ** 4 * G / (8 * D ** 3 * Na)


def active_coils_for_rate(k: float, d: float, D: float, G: float) -> float:
    """Na that gives rate k (N/m): Na = d^4 G / (8 D^3 k)."""
    spring_index(D, d)
    if k <= 0:
        raise ValueError("spring rate must be positive.")
    return d ** 4 * G / (8 * D ** 3 * k)


def end_geometry(end_type: str, Na: float, d: float, free_length: float | None = None,
                 pitch: float | None = None) -> dict:
    """Total coils, solid length and free length / pitch for an end type (Table 10-1).

    Give either the free length or the pitch; the other is returned.
    """
    e = _end_type(end_type)
    Ne = {"plain": 0, "plain-ground": 1, "squared": 2, "squared-ground": 2}[e]
    Nt = Na + Ne
    Ls = d * (Nt + 1) if e in ("plain", "squared") else d * Nt
    # free length = p * (coils that set the pitch) + extra
    span, extra = {"plain": (Na, d), "plain-ground": (Na + 1, 0.0),
                   "squared": (Na, 3 * d), "squared-ground": (Na, 2 * d)}[e]
    if (free_length is None) == (pitch is None):
        raise ValueError("give either free_length or pitch.")
    if free_length is not None:
        pitch = (free_length - extra) / span
    else:
        free_length = pitch * span + extra
    return {"end_type": e, "inactive_coils": Ne, "total_coils": Nt, "solid_length": Ls,
            "free_length": free_length, "pitch": pitch}


# ---------------------------------------------------------------------------
# Buckling and surge
# ---------------------------------------------------------------------------


def absolute_stability_length(D: float, E: float, G: float, ends: str = "fixed-fixed") -> float:
    """Longest free length that can never buckle (Eq. 10-13): L0 < (pi D / alpha) sqrt(2 (E - G) / (2G + E))."""
    alpha = _lookup(BUCKLING_ENDS, ends, "buckling end condition")
    return math.pi * D / alpha * math.sqrt(2 * (E - G) / (2 * G + E))


def critical_deflection(free_length: float, D: float, E: float, G: float,
                        ends: str = "fixed-fixed") -> float:
    """Deflection at which the spring buckles (Eq. 10-10), math.inf if it never does.

    y_cr = L0 C1' [1 - sqrt(1 - C2' / lambda_eff^2)], lambda_eff = alpha L0 / D,
    C1' = E / (2 (E - G)), C2' = 2 pi^2 (E - G) / (2G + E).
    """
    alpha = _lookup(BUCKLING_ENDS, ends, "buckling end condition")
    lam = alpha * free_length / D
    c1 = E / (2 * (E - G))
    c2 = 2 * math.pi ** 2 * (E - G) / (2 * G + E)
    disc = 1 - c2 / lam ** 2
    if disc <= 0:
        return math.inf
    return free_length * c1 * (1 - math.sqrt(disc))


def surge_frequency(k: float, d: float, D: float, Na: float, density: float = STEEL_DENSITY,
                    one_end_free: bool = False) -> float:
    """First surge frequency in Hz (Eqs. 10-24 to 10-26).

    Active-coil mass m = pi^2 d^2 D Na rho / 4; f = (1/2) sqrt(k / m) between two
    flat plates, (1/4) sqrt(k / m) with one end free.
    """
    spring_index(D, d)
    if k <= 0:
        raise ValueError("spring rate must be positive.")
    if Na <= 0:
        raise ValueError("number of active coils must be positive.")
    if density <= 0:
        raise ValueError("wire density must be positive.")
    mass = math.pi ** 2 * d ** 2 * D * Na * density / 4
    return (0.25 if one_end_free else 0.5) * math.sqrt(k / mass)


# ---------------------------------------------------------------------------
# Fatigue (Sec. 10-9)
# ---------------------------------------------------------------------------


def torsional_ultimate(ultimate_strength: float) -> float:
    """Ssu = 0.67 Sut (Eq. 10-30)."""
    return 0.67 * ultimate_strength


def fatigue_factor_of_safety(tau_a: float, tau_m: float, ultimate_strength: float,
                             criterion: str = "gerber", peened: bool = False) -> tuple:
    """Fatigue safety factor with Zimmerli's data on a load line through the origin.

    Returns (n_f, Ssa, Sse): the safety factor, the alternating strength on the
    load line, and the endurance strength at zero mean stress.

    gerber   Zimmerli point fitted with Gerber, intersected with r = tau_a / tau_m
    goodman  the same with a Goodman line
    sines    mean stress has no effect in torsion: Ssa = Zimmerli Ssa
    """
    crit = criterion.strip().lower()
    if crit not in SPRING_CRITERIA:
        raise ValueError(f"Unknown criterion '{criterion}'. Use one of: {', '.join(SPRING_CRITERIA)}")
    if tau_a < 0 or tau_m < 0:
        raise ValueError("stresses must be non-negative.")
    ssa_z, ssm_z = ZIMMERLI["peened" if peened else "unpeened"]
    ssu = torsional_ultimate(ultimate_strength)
    if tau_a == 0:
        return math.inf, math.inf, math.nan
    if crit == "sines":
        return ssa_z / tau_a, ssa_z, ssa_z
    if ssm_z >= ssu:
        raise ValueError("Zimmerli's mean stress exceeds Ssu: the wire is too weak for this data.")
    if crit == "goodman":
        sse = ssa_z / (1 - ssm_z / ssu)
        if tau_m == 0:
            ssa = sse
        else:
            r = tau_a / tau_m
            ssa = r * sse * ssu / (r * ssu + sse)
    else:
        sse = ssa_z / (1 - (ssm_z / ssu) ** 2)
        if tau_m == 0:
            ssa = sse
        else:
            r = tau_a / tau_m
            ssa = r ** 2 * ssu ** 2 / (2 * sse) * (-1 + math.sqrt(1 + (2 * sse / (r * ssu)) ** 2))
    return ssa / tau_a, ssa, sse


# ---------------------------------------------------------------------------
# Full analysis
# ---------------------------------------------------------------------------


@dataclass
class SpringResult:
    """Outcome of :func:`spring_analysis`. SI units throughout."""

    wire: str
    d: float
    D: float
    Na: float
    end_type: str
    C: float
    KB: float
    rate: float                     # N/m
    total_coils: float
    free_length: float
    solid_length: float
    pitch: float
    ultimate_strength: float
    torsional_yield: float
    E: float
    G: float
    F_min: float
    F_max: float
    tau_min: float
    tau_max: float
    tau_solid: float
    F_solid: float
    static_factor_of_safety: float  # at F_max
    solid_factor_of_safety: float   # when closed solid (ns >= 1.2 recommended)
    overrun: float                  # fractional overrun to closure xi (>= 0.15)
    stability_length: float         # absolute-stability free length
    critical_deflection: float      # math.inf when stable
    surge_hz: float
    criterion: str
    fatigue_factor_of_safety: float
    fatigue_strength: float         # Ssa on the load line
    peened: bool = False
    buckling_ends: str = "fixed-fixed"
    notes: list = field(default_factory=list)

    @property
    def deflection_max(self) -> float:
        return self.F_max / self.rate

    @property
    def working_length(self) -> float:
        return self.free_length - self.deflection_max

    @property
    def buckles(self) -> bool:
        return self.deflection_max >= self.critical_deflection

    @property
    def is_safe(self) -> bool:
        return (min(self.static_factor_of_safety, self.fatigue_factor_of_safety) >= 1.0
                and not self.buckles and self.F_max < self.F_solid)

    def checks(self) -> dict:
        """Shigley's design guidelines (Sec. 10-8), each True when met."""
        return {
            "index 4 <= C <= 12": 4 <= self.C <= 12,
            "active coils 3 <= Na <= 15": 3 <= self.Na <= 15,
            "overrun to solid >= 15 %": self.overrun >= 0.15,
            "solid safety factor >= 1.2": self.solid_factor_of_safety >= 1.2,
            "no buckling at max load": not self.buckles,
        }

    def report(self) -> str:
        nf = "infinite" if math.isinf(self.fatigue_factor_of_safety) else f"{self.fatigue_factor_of_safety:.2f}"
        buck = ("stable at any deflection" if math.isinf(self.critical_deflection)
                else f"buckles at {self.critical_deflection*1e3:.1f} mm")
        lines = [
            "Helical Compression Spring",
            "=" * 40,
            f"Wire:                 {self.wire}, d = {self.d*1e3:.2f} mm",
            f"Mean coil diameter:   {self.D*1e3:.2f} mm (C = {self.C:.2f}, KB = {self.KB:.3f})",
            f"Coils:                {self.Na:g} active, {self.total_coils:g} total ({self.end_type})",
            f"Spring rate:          {self.rate/1e3:.3f} N/mm",
            f"Free / solid length:  {self.free_length*1e3:.1f} / {self.solid_length*1e3:.1f} mm",
            f"Shear stress max:     {self.tau_max/1e6:.0f} MPa (solid {self.tau_solid/1e6:.0f} MPa)",
            f"Torsional yield Ssy:  {self.torsional_yield/1e6:.0f} MPa",
            f"Static FoS:           {self.static_factor_of_safety:.2f} (solid {self.solid_factor_of_safety:.2f})",
            f"Fatigue FoS:          {nf} ({self.criterion.title()}, Zimmerli"
            f"{' peened' if self.peened else ''})",
            f"Buckling:             {buck}",
            f"Surge frequency:      {self.surge_hz:.0f} Hz",
            f"Status:               {'SAFE' if self.is_safe else 'FAILS'}",
        ]
        return "\n".join(lines + [f"Note: {n}" for n in self.notes])


def spring_analysis(d: float, D: float, Na: float, free_length: float, *,
                    F_max: float, F_min: float = 0.0, wire="a228",
                    end_type: str = "squared-ground", buckling_ends: str = "fixed-fixed",
                    criterion: str = "gerber", peened: bool = False,
                    outside_diameter: bool = False) -> SpringResult:
    """Check a helical compression spring cycling between F_min and F_max.

    d: wire diameter, D: mean coil diameter (or outside diameter with
    outside_diameter=True), Na: active coils, free_length: unloaded length.
    """
    if outside_diameter:
        D = D - d
    w = get_wire(wire)
    if F_max <= 0:
        raise ValueError("F_max must be positive.")
    if not 0 <= F_min <= F_max:
        raise ValueError("F_min must be between 0 and F_max.")
    C = spring_index(D, d)
    KB = bergstrasser_factor(C)
    E, G = w.moduli(d)
    k = spring_rate(d, D, Na, G)
    geo = end_geometry(end_type, Na, d, free_length=free_length)
    if geo["solid_length"] >= free_length:
        raise ValueError("free length must be longer than the solid length "
                         f"({geo['solid_length']*1e3:.1f} mm).")
    sut = w.ultimate_strength(d)
    ssy = w.torsional_yield_ratio * sut
    tau = lambda F: KB * 8 * F * D / (math.pi * d ** 3)  # noqa: E731
    F_solid = k * (free_length - geo["solid_length"])
    tau_max, tau_min, tau_solid = tau(F_max), tau(F_min), tau(F_solid)
    tau_a, tau_m = (tau_max - tau_min) / 2, (tau_max + tau_min) / 2
    n_f, ssa, _ = fatigue_factor_of_safety(tau_a, tau_m, sut, criterion, peened)
    notes = []
    if not w.in_range(d):
        notes.append(f"d = {d*1e3:.2f} mm is outside the {w.d_range[0]}-{w.d_range[1]} mm range "
                     f"of the strength fit for {w.name}.")
    if d >= 0.010:
        notes.append("Zimmerli's fatigue data is for wire under 10 mm.")
    return SpringResult(
        wire=w.name, d=d, D=D, Na=Na, end_type=geo["end_type"], C=C, KB=KB, rate=k,
        total_coils=geo["total_coils"], free_length=free_length,
        solid_length=geo["solid_length"], pitch=geo["pitch"],
        ultimate_strength=sut, torsional_yield=ssy, E=E, G=G,
        F_min=F_min, F_max=F_max, tau_min=tau_min, tau_max=tau_max,
        tau_solid=tau_solid, F_solid=F_solid,
        static_factor_of_safety=ssy / tau_max, solid_factor_of_safety=ssy / tau_solid,
        overrun=F_solid / F_max - 1,
        stability_length=absolute_stability_length(D, E, G, buckling_ends),
        critical_deflection=critical_deflection(free_length, D, E, G, buckling_ends),
        surge_hz=surge_frequency(k, d, D, Na, w.density),
        criterion=criterion.strip().lower(), fatigue_factor_of_safety=n_f,
        fatigue_strength=ssa, peened=peened, buckling_ends=buckling_ends, notes=notes,
    )

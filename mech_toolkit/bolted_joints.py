"""
bolted_joints.py

Preloaded bolted joints in tension: how the external load splits between
bolt and clamped parts, and whether the bolt yields, the joint opens, or
the bolt fatigues.

Tightening a bolt stretches it like a stiff spring and squeezes the parts
it clamps. When an external load then pulls the joint apart, the bolt only
picks up a fraction C of it (the joint constant), because most of the load
goes into relieving the squeeze on the members. That is why a properly
preloaded bolt survives loads that would break a loose one. This module

    - looks up ISO metric coarse threads and property classes (8.8 ... 12.9)
    - computes bolt stiffness from the threaded and unthreaded lengths
    - computes member stiffness with the conical frustum method (any stack
      of plates and washers) and with Wileman's exponential fit
    - turns tightening torque into preload, or a target preload into torque
    - checks the yield (proof) factor of safety, the load factor, the
      separation factor and the Goodman fatigue factor of safety

Lengths in m, forces in N, stresses in Pa, torques in N*m.

Reference: Budynas & Nisbett, Shigley's Mechanical Engineering Design,
10th ed., Ch. 8 (equation and table numbers below refer to it).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# ISO metric coarse threads (Table 8-1) and hex nut height (Table A-31).
# size: (d mm, pitch mm, tensile-stress area At mm^2, minor area Ar mm^2, nut height mm)
METRIC_COARSE = {
    "M3": (3, 0.5, 5.03, 4.47, 2.4),
    "M4": (4, 0.7, 8.78, 7.75, 3.2),
    "M5": (5, 0.8, 14.2, 12.7, 4.7),
    "M6": (6, 1.0, 20.1, 17.9, 5.2),
    "M8": (8, 1.25, 36.6, 32.8, 6.8),
    "M10": (10, 1.5, 58.0, 52.3, 8.4),
    "M12": (12, 1.75, 84.3, 76.3, 10.8),
    "M14": (14, 2.0, 115.0, 104.0, 12.8),
    "M16": (16, 2.0, 157.0, 144.0, 14.8),
    "M20": (20, 2.5, 245.0, 225.0, 18.0),
    "M24": (24, 3.0, 353.0, 324.0, 21.5),
    "M30": (30, 3.5, 561.0, 519.0, 25.6),
    "M36": (36, 4.0, 817.0, 759.0, 31.0),
}

# ISO property classes (Table 8-11): (proof Sp, ultimate Sut, yield Sy) in MPa,
# and the fully corrected endurance strength Se for rolled threads (Table 8-17).
PROPERTY_CLASSES = {
    "8.8": (600, 830, 660, 129),
    "9.8": (650, 900, 720, 140),
    "10.9": (830, 1040, 940, 162),
    "12.9": (970, 1220, 1100, 190),
}

# Torque coefficient K in T = K Fi d (Table 8-15).
TORQUE_COEFFICIENTS = {
    "black": 0.30,          # non-plated, black finish
    "zinc-plated": 0.20,
    "lubricated": 0.18,
    "cadmium-plated": 0.16,
    "anti-seize": 0.12,
}

# Preferred fastener lengths, mm (Table A-17).
PREFERRED_LENGTHS = (6, 8, 10, 12, 14, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75,
                     80, 85, 90, 95, 100, 110, 120, 130, 140, 150, 160, 180, 200, 220, 240,
                     260, 280, 300)

# Wileman's member-stiffness constants km / (E d) = A exp(B d / l) (Table 8-8).
WILEMAN = {"steel": (0.78715, 0.62873), "aluminum": (0.79670, 0.63816),
           "copper": (0.79568, 0.63553), "gray cast iron": (0.77871, 0.61616)}

E_STEEL = 207e9

TAN30 = math.tan(math.radians(30))


def _lookup(table: dict, key: str, what: str):
    k = key.strip()
    for name in table:
        if name.lower() == k.lower():
            return table[name]
    raise ValueError(f"Unknown {what} '{key}'. Use one of: {', '.join(table)}")


@dataclass(frozen=True)
class Thread:
    size: str
    d: float        # nominal (major) diameter, m
    pitch: float    # m
    At: float       # tensile-stress area, m^2
    Ar: float       # minor-diameter area, m^2
    nut_height: float

    @property
    def Ad(self) -> float:
        """Area of the unthreaded shank, pi d^2 / 4."""
        return math.pi * self.d ** 2 / 4


def thread(size: str) -> Thread:
    """Metric coarse thread data for a size such as "M12" (Table 8-1), in SI units."""
    d, p, At, Ar, H = _lookup(METRIC_COARSE, size, "thread size")
    return Thread(size.upper(), d * 1e-3, p * 1e-3, At * 1e-6, Ar * 1e-6, H * 1e-3)


def property_class(grade: str) -> dict:
    """Proof, tensile, yield and endurance strengths of a metric grade such as "8.8", in Pa."""
    sp, sut, sy, se = _lookup(PROPERTY_CLASSES, grade, "property class")
    return {"Sp": sp * 1e6, "Sut": sut * 1e6, "Sy": sy * 1e6, "Se": se * 1e6}


# ---------------------------------------------------------------------------
# Fastener length and stiffness
# ---------------------------------------------------------------------------


def thread_length(d: float, L: float) -> float:
    """Threaded length of a metric bolt (Eq. 8-14): 2d + 6, 2d + 12 or 2d + 25 mm."""
    dmm, Lmm = d * 1e3, L * 1e3
    extra = 6 if Lmm <= 125 else 12 if Lmm <= 200 else 25
    return min(L, (2 * dmm + extra) * 1e-3)


def standard_length(min_length: float) -> float:
    """Shortest preferred length (Table A-17) at least min_length (m)."""
    for Lmm in PREFERRED_LENGTHS:
        if Lmm * 1e-3 >= min_length - 1e-12:
            return Lmm * 1e-3
    raise ValueError(f"No preferred bolt length reaches {min_length*1e3:.0f} mm (max 300 mm).")


def bolt_stiffness(d: float, At: float, grip: float, L: float, E: float = E_STEEL) -> dict:
    """Bolt stiffness kb = Ad At E / (Ad lt + At ld) (Eq. 8-17).

    ld is the unthreaded shank length inside the grip, lt the threaded part.
    """
    if grip <= 0:
        raise ValueError("grip length must be positive.")
    if L < grip:
        raise ValueError("bolt must be at least as long as the grip.")
    LT = thread_length(d, L)
    ld = max(0.0, min(L - LT, grip))
    lt = grip - ld
    Ad = math.pi * d ** 2 / 4
    kb = Ad * At * E / (Ad * lt + At * ld)
    return {"kb": kb, "ld": ld, "lt": lt, "LT": LT}


def frustum_stiffness(E: float, t: float, D: float, d: float) -> float:
    """Stiffness of one 30-degree conical frustum (Eq. 8-20).

    t: height, D: diameter of its small end, d: bolt hole diameter.
    """
    num = (1.155 * t + D - d) * (D + d)
    den = (1.155 * t + D + d) * (D - d)
    return 0.5774 * math.pi * E * d / math.log(num / den)


def member_stiffness(d: float, layers: list, washer_face: float | None = None) -> dict:
    """Member stiffness of a stack of layers by the frustum method (Sec. 8-5).

    layers: [(thickness, E), ...] from the head side to the nut side,
    washers included. Two 30-degree cones grow from the bearing faces
    (diameter 1.5 d unless washer_face is given) and meet at mid-grip; every
    piece of a cone that sits in one layer is a frustum, and all frusta act
    as springs in series.
    Returns km and the list of frusta (t, D, E, k) for drawing.
    """
    if not layers:
        raise ValueError("give at least one clamped layer.")
    for t, E in layers:
        if t <= 0 or E <= 0:
            raise ValueError("layer thickness and modulus must be positive.")
    Dw = 1.5 * d if washer_face is None else washer_face
    l = sum(t for t, _ in layers)
    half = l / 2
    frusta = []

    def cone(stack):
        z, Dz = 0.0, Dw
        for t, E in stack:
            if z >= half - 1e-15:
                break
            h = min(t, half - z)
            frusta.append((h, Dz, E, frustum_stiffness(E, h, Dz, d)))
            z += h
            Dz += 2 * h * TAN30

    cone(layers)
    cone(list(reversed(layers)))
    km = 1.0 / sum(1.0 / f[3] for f in frusta)
    return {"km": km, "grip": l, "frusta": frusta}


def member_stiffness_wileman(d: float, grip: float, E: float, material: str = "steel") -> float:
    """km = E d A exp(B d / l), Wileman et al.'s finite-element fit (Eq. 8-23)."""
    A, B = _lookup(WILEMAN, material, "Wileman material")
    return E * d * A * math.exp(B * d / grip)


def joint_constant(kb: float, km: float) -> float:
    """C = kb / (kb + km), the share of the external load the bolt carries (Eq. 8-24)."""
    return kb / (kb + km)


# ---------------------------------------------------------------------------
# Preload and torque
# ---------------------------------------------------------------------------


def recommended_preload(At: float, Sp: float, reused: bool = True) -> float:
    """Fi = 0.75 At Sp for reusable joints, 0.90 At Sp for permanent ones (Eq. 8-31)."""
    return (0.75 if reused else 0.90) * At * Sp


def tightening_torque(Fi: float, d: float, K: float | str = 0.2) -> float:
    """T = K Fi d (Eq. 8-27). K is a number or a finish name from TORQUE_COEFFICIENTS."""
    return _torque_coefficient(K) * Fi * d


def preload_from_torque(T: float, d: float, K: float | str = 0.2) -> float:
    """Preload a tightening torque produces, Fi = T / (K d) (Eq. 8-27 rearranged)."""
    return T / (_torque_coefficient(K) * d)


def _torque_coefficient(K: float | str) -> float:
    k = _lookup(TORQUE_COEFFICIENTS, K, "torque condition") if isinstance(K, str) else K
    if not (isinstance(k, (int, float)) and math.isfinite(k) and k > 0):
        raise ValueError(f"Torque coefficient K must be a positive number, got {K!r}")
    return k


# ---------------------------------------------------------------------------
# Safety factors under an external tensile load
# ---------------------------------------------------------------------------


def yield_factor(At: float, Sp: float, C: float, P: float, Fi: float) -> float:
    """Proof (yielding) factor of safety np = Sp At / (C P + Fi) (Eq. 8-28)."""
    return Sp * At / (C * P + Fi)


def load_factor(At: float, Sp: float, C: float, P: float, Fi: float) -> float:
    """Load factor nL = (Sp At - Fi) / (C P): how many times P the bolt can take (Eq. 8-29)."""
    return math.inf if P == 0 else (Sp * At - Fi) / (C * P)


def separation_factor(C: float, P: float, Fi: float) -> float:
    """Load factor against joint separation n0 = Fi / (P (1 - C)) (Eq. 8-30)."""
    return math.inf if P == 0 else Fi / (P * (1 - C))


def fatigue_factor(At: float, C: float, P_max: float, P_min: float, Fi: float,
                   Se: float, Sut: float) -> tuple:
    """Goodman fatigue factor of safety with the preload as the load-line origin (Eq. 8-38).

    n_f = Se (Sut - sigma_i) / (Sut sigma_a + Se (sigma_m - sigma_i)),
    sigma_a = C (Pmax - Pmin) / (2 At), sigma_m = C (Pmax + Pmin) / (2 At) + sigma_i.
    Returns (n_f, sigma_a, sigma_m, sigma_i).
    """
    sigma_i = Fi / At
    sigma_a = C * (P_max - P_min) / (2 * At)
    sigma_m = C * (P_max + P_min) / (2 * At) + sigma_i
    if sigma_a == 0:
        return math.inf, sigma_a, sigma_m, sigma_i
    nf = Se * (Sut - sigma_i) / (Sut * sigma_a + Se * (sigma_m - sigma_i))
    return nf, sigma_a, sigma_m, sigma_i


# ---------------------------------------------------------------------------
# Whole joint
# ---------------------------------------------------------------------------


@dataclass
class JointResult:
    """Outcome of :func:`joint_analysis`. SI units throughout."""

    size: str
    grade: str
    bolts: int
    bolt_length: float
    grip: float
    kb: float
    km: float
    km_wileman: float | None     # None when the layers differ in modulus
    C: float
    preload: float
    torque: float
    P_max: float                 # per bolt
    P_min: float
    yield_factor: float
    load_factor: float
    separation_factor: float
    fatigue_factor: float
    sigma_a: float
    sigma_m: float
    sigma_i: float
    Sp: float
    Sut: float
    Se: float
    At: float
    ld: float
    lt: float
    frusta: list = field(default_factory=list)

    @property
    def bolt_load_max(self) -> float:
        """Fb = C P + Fi while the joint stays closed (Eq. 8-24a)."""
        return self.C * self.P_max + self.preload if self.P_max < self.separation_load else self.P_max

    @property
    def member_load_max(self) -> float:
        """Fm = (1 - C) P - Fi, negative = still in compression (Eq. 8-24b)."""
        return min(0.0, (1 - self.C) * self.P_max - self.preload)

    @property
    def separation_load(self) -> float:
        """External load per bolt at which the members unload: P0 = Fi / (1 - C)."""
        return self.preload / (1 - self.C)

    @property
    def governing(self) -> str:
        n = {"yield": self.yield_factor, "load": self.load_factor,
             "separation": self.separation_factor, "fatigue": self.fatigue_factor}
        return min(n, key=n.get)

    @property
    def is_safe(self) -> bool:
        return min(self.yield_factor, self.load_factor, self.separation_factor,
                   self.fatigue_factor) >= 1.0

    def report(self) -> str:
        f = lambda n: "infinite" if math.isinf(n) else f"{n:.2f}"  # noqa: E731
        return "\n".join([
            "Bolted Joint (tension)",
            "=" * 40,
            f"Bolts:                {self.bolts} x {self.size} class {self.grade}, L = {self.bolt_length*1e3:.0f} mm",
            f"Grip:                 {self.grip*1e3:.1f} mm (shank {self.ld*1e3:.1f}, thread {self.lt*1e3:.1f})",
            f"Stiffness kb / km:    {self.kb/1e6:.0f} / {self.km/1e6:.0f} MN/m"
            + (f" (Wileman {self.km_wileman/1e6:.0f})" if self.km_wileman else ""),
            f"Joint constant C:     {self.C:.3f}",
            f"Preload Fi:           {self.preload/1e3:.2f} kN ({self.preload/(self.At*self.Sp)*100:.0f} % of proof load)",
            f"Tightening torque:    {self.torque:.1f} N*m",
            f"External load/bolt:   {self.P_min/1e3:.2f} to {self.P_max/1e3:.2f} kN",
            f"Yield FoS np:         {f(self.yield_factor)}",
            f"Load factor nL:       {f(self.load_factor)}",
            f"Separation n0:        {f(self.separation_factor)}",
            f"Fatigue FoS nf:       {f(self.fatigue_factor)} (Goodman)",
            f"Status:               {'SAFE' if self.is_safe else 'FAILS'} (governed by {self.governing})",
        ])


def joint_analysis(size: str, layers: list, *, P_max: float, P_min: float = 0.0,
                   grade: str = "8.8", bolts: int = 1, preload: float | None = None,
                   torque: float | None = None, torque_coefficient: float | str = 0.2,
                   reused: bool = True, bolt_length: float | None = None,
                   nut: bool = True, member_material: str = "steel",
                   bolt_E: float = E_STEEL) -> JointResult:
    """Check a preloaded through-bolted joint under a fluctuating tensile load.

    size: "M12" etc. layers: [(thickness, E), ...] clamped by each bolt, washers
    included. P_max / P_min: total external load shared by `bolts` bolts.
    Preload: give `preload` (N) or `torque` (N*m); if neither, the recommended
    0.75 Sp At (0.90 if reused=False). bolt_length defaults to the shortest
    preferred length that clears the grip plus a nut. Wileman's member
    stiffness is reported only when every layer has the same modulus.
    """
    th = thread(size)
    pc = property_class(grade)
    if bolts < 1:
        raise ValueError("need at least one bolt.")
    if P_max < 0 or not 0 <= P_min <= P_max:
        raise ValueError("loads must satisfy 0 <= P_min <= P_max.")
    if preload is not None and torque is not None:
        raise ValueError("give preload or torque, not both.")
    mem = member_stiffness(th.d, layers)
    grip = mem["grip"]
    if bolt_length is None:
        bolt_length = standard_length(grip + (th.nut_height + 2 * th.pitch if nut else 0.0))
    b = bolt_stiffness(th.d, th.At, grip, bolt_length, bolt_E)
    km = mem["km"]
    moduli = {E for _, E in layers}
    km_w = (member_stiffness_wileman(th.d, grip, moduli.pop(), member_material)
            if len(moduli) == 1 else None)
    C = joint_constant(b["kb"], km)
    if torque is not None:
        Fi = preload_from_torque(torque, th.d, torque_coefficient)
    elif preload is not None:
        Fi = preload
    else:
        Fi = recommended_preload(th.At, pc["Sp"], reused)
    if Fi <= 0:
        raise ValueError("preload must be positive.")
    if Fi >= th.At * pc["Sp"]:
        raise ValueError(f"preload {Fi/1e3:.1f} kN exceeds the proof load "
                         f"{th.At*pc['Sp']/1e3:.1f} kN: the bolt would yield while tightening.")
    T = tightening_torque(Fi, th.d, torque_coefficient)
    p_max, p_min = P_max / bolts, P_min / bolts
    nf, sa, sm, si = fatigue_factor(th.At, C, p_max, p_min, Fi, pc["Se"], pc["Sut"])
    return JointResult(
        size=th.size, grade=grade, bolts=bolts, bolt_length=bolt_length, grip=grip,
        kb=b["kb"], km=km, km_wileman=km_w, C=C, preload=Fi, torque=T,
        P_max=p_max, P_min=p_min,
        yield_factor=yield_factor(th.At, pc["Sp"], C, p_max, Fi),
        load_factor=load_factor(th.At, pc["Sp"], C, p_max, Fi),
        separation_factor=separation_factor(C, p_max, Fi),
        fatigue_factor=nf, sigma_a=sa, sigma_m=sm, sigma_i=si,
        Sp=pc["Sp"], Sut=pc["Sut"], Se=pc["Se"], At=th.At, ld=b["ld"], lt=b["lt"],
        frusta=mem["frusta"],
    )

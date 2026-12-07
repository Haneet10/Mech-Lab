# Formula Reference

This is the theory behind every calculation in the toolkit, so you (or anyone reviewing the code) can check it against a textbook. Notation follows standard Mechanics of Materials texts (Hibbeler, Beer & Johnston). How closely the code reproduces hand calculations and textbook worked examples is tabulated in [validation.md](validation.md).

## Beam Calculator

**Cantilever beam, point load P at free end**
- Max moment (at fixed end): `M = P * L`
- Max deflection (at free end): `delta = P * L^3 / (3 * E * I)`

**Cantilever beam, uniformly distributed load w over length L**
- Max moment (at fixed end): `M = w * L^2 / 2`
- Max deflection (at free end): `delta = w * L^4 / (8 * E * I)`

**Simply supported beam, point load P at midspan**
- Max moment (at midspan): `M = P * L / 4`
- Max deflection (at midspan): `delta = P * L^3 / (48 * E * I)`

**Simply supported beam, point load P anywhere on the span** (a from the left support, b = L - a; Hibbeler App. C, Shigley Table A-9-6)
- Reactions: `R1 = P * b / L`, `R2 = P * a / L`
- Max moment (under the load): `M = P * a * b / L`
- Deflection: `y = P * b * x * (L^2 - b^2 - x^2) / (6 * E * I * L)` for `x <= a`, mirrored for `x >= a`
- Max deflection, with `s = min(a, b)`: `delta = P * s * (L^2 - s^2)^1.5 / (9 * sqrt(3) * L * E * I)`, at `sqrt((L^2 - s^2) / 3)` from the support farther from the load. The beam sags most between the load and midspan, not under the load; with `a = L/2` everything reduces to the midspan case above.

**Simply supported beam, uniformly distributed load w**
- Max moment (at midspan): `M = w * L^2 / 8`
- Max deflection (at midspan): `delta = 5 * w * L^4 / (384 * E * I)`

**Bending stress**
- `sigma = M * c / I`, where `c` is the distance from the neutral axis to the outer fiber.

**Section properties**
- Rectangle: `I = b * h^3 / 12`, `c = h / 2`
- Solid circle: `I = pi * d^4 / 64`, `c = d / 2`
- Hollow circle: `I = pi * (d_o^4 - d_i^4) / 64`, `c = d_o / 2`

## Stress Analysis

**Transverse shear**
- `tau = V * Q / (I * t)`
- Solid rectangle, max at neutral axis: `tau_max = 1.5 * V / A`
- Solid circle, max at neutral axis: `tau_max = (4/3) * V / A`

**Torsion (circular shaft)**
- `tau = T * r / J`
- Solid shaft: `J = pi * d^4 / 32`
- Hollow shaft: `J = pi * (d_o^4 - d_i^4) / 32`
- Angle of twist: `theta = T * L / (G * J)`

**Principal stresses (2D / plane stress)**
- `sigma_avg = (sigma_x + sigma_y) / 2`
- `R = sqrt( ((sigma_x - sigma_y)/2)^2 + tau_xy^2 )`
- `sigma_1 = sigma_avg + R`, `sigma_2 = sigma_avg - R`
- `tau_max = R`

**Von Mises equivalent stress**
- 2D: `sigma_vm = sqrt(sigma_x^2 - sigma_x*sigma_y + sigma_y^2 + 3*tau_xy^2)`
- 3D (principal stresses): `sigma_vm = sqrt( 0.5 * [(s1-s2)^2 + (s2-s3)^2 + (s3-s1)^2] )`

**Factor of safety**
- `FOS = yield_strength / applied_stress`

## Gear Ratio

- Single stage ratio: `ratio = driven_teeth / driver_teeth`
- Output speed: `N_out = N_in / ratio`
- Output torque: `T_out = T_in * ratio * efficiency`
- Compound train overall ratio: product of each stage's ratio
- Center distance: `C = m * (N1 + N2) / 2`, where `m` is the gear module

## Thermodynamics

- Linear thermal expansion: `dL = alpha * L0 * dT`
- Area expansion: `dA = 2 * alpha * A0 * dT`
- Volumetric expansion: `dV = 3 * alpha * V0 * dT`
- Thermal stress (fully constrained member): `sigma = E * alpha * dT`
- Ideal gas law: `P * V = n * R * T`, with `R = 8.314462618 J/(mol*K)`
- Conduction (Fourier's law): `Q = k * A * dT / L`
- Convection (Newton's law of cooling): `Q = h * A * dT`

## Bearing Life (ISO 281)

- `L10 = (C / P)^p`, in millions of revolutions
  - `p = 3` for ball bearings
  - `p = 10/3` for roller bearings
- `C` = dynamic load rating (from manufacturer catalog)
- `P` = equivalent dynamic load
- Life in hours: `L10_hours = (L10 * 10^6) / (N * 60)`, where `N` is speed in RPM

## Column Buckling

- Effective length: `Le = K * L`
  - `K = 1.0` pinned-pinned, `2.0` fixed-free, `0.699` fixed-pinned, `0.5` fixed-fixed (theoretical)
- Radius of gyration: `r = sqrt(I / A)`, using the weak-axis `I`
- Slenderness ratio: `K * L / r`
- Transition slenderness: `(KL/r)_t = sqrt(2 * pi^2 * E / Sy)`
- Long columns (`KL/r >= (KL/r)_t`), Euler: `P_cr = pi^2 * E * I / (K * L)^2`
- Intermediate columns (`KL/r < (KL/r)_t`), J.B. Johnson: `sigma_cr = Sy - (Sy * (KL/r) / (2 * pi))^2 / E`, `P_cr = sigma_cr * A`
- The two curves meet tangentially at `(KL/r)_t`, where `sigma_cr = Sy / 2`

## Fatigue

Reference: Budynas & Nisbett, *Shigley's Mechanical Engineering Design*, 10th ed., Ch. 6. Equation numbers refer to it.

- Alternating and mean stress (Eq. 6-36): `sigma_a = |sigma_max - sigma_min| / 2`, `sigma_m = (sigma_max + sigma_min) / 2`. A fatigue stress concentration `Kf` multiplies both.
- Rotating-beam endurance limit for steel (Eq. 6-8): `Se' = 0.5 * Sut` for `Sut <= 1400 MPa`, otherwise `700 MPa`. Non-steels have no endurance limit; pass a measured fatigue strength instead.
- Corrected endurance limit (Eq. 6-18): `Se = ka * kb * kc * kd * ke * Se'`
  - Surface (Eq. 6-19, Table 6-2): `ka = a * Sut^b`, `Sut` in MPa. `(a, b)` = ground `(1.58, -0.085)`, machined or cold-drawn `(4.51, -0.265)`, hot-rolled `(57.7, -0.718)`, as-forged `(272, -0.995)`
  - Size, round parts in bending or torsion (Eq. 6-20): `kb = 1.24 * d^-0.107` for `2.79 <= d <= 51 mm`, `1.51 * d^-0.157` for `51 < d <= 254 mm`; `kb = 1` for axial loading
  - Load (Eq. 6-26): `kc = 1` bending, `0.85` axial, `0.59` torsion
  - Temperature (Eq. 6-27): `kd = 0.975 + 0.432e-3 T - 0.115e-5 T^2 + 0.104e-8 T^3 - 0.595e-12 T^4`, `T` in degrees F, 70 to 1000 F
  - Reliability (Eq. 6-29): `ke = 1 - 0.08 * z_a`, with `z_a` the standard normal variate (0.814 at 99 %)
- Notch sensitivity (Eqs. 6-32 to 6-35): `Kf = 1 + q * (Kt - 1)`, `q = 1 / (1 + sqrt(a) / sqrt(r))`, with Neuber's `sqrt(a) = 0.246 - 3.08e-3 Sut + 1.51e-5 Sut^2 - 2.67e-8 Sut^3` (bending or axial) or `0.190 - 2.51e-3 Sut + 1.35e-5 Sut^2 - 2.67e-8 Sut^3` (torsion), `Sut` in kpsi and `sqrt(a)` in sqrt(in)
- Fatigue safety factor along a load line through the origin, `sigma_m > 0`:
  - Goodman (Eq. 6-41): `1/n = sigma_a/Se + sigma_m/Sut`
  - Soderberg (Eq. 6-40): `1/n = sigma_a/Se + sigma_m/Sy`
  - Gerber (Eq. 6-42, Table 6-7): `n * sigma_a/Se + (n * sigma_m/Sut)^2 = 1`, so `n = 0.5 (Sut/sigma_m)^2 (sigma_a/Se) [-1 + sqrt(1 + (2 sigma_m Se / (Sut sigma_a))^2)]`
  - ASME elliptic (Eq. 6-43): `(n sigma_a/Se)^2 + (n sigma_m/Sy)^2 = 1`
  - For `sigma_m <= 0`: `n = Se / sigma_a`
- First-cycle yield, Langer line (Eq. 6-44): `n_y = Sy / (sigma_a + |sigma_m|)`
- S-N line between `10^3` and `10^6` cycles (Eqs. 6-13 to 6-16): `Sf = a N^b`, `a = (f Sut)^2 / Se`, `b = -log10(f Sut / Se) / 3`, life `N = (sigma_rev / a)^(1/b)`
  - `f` from Eq. 6-10 with `sigma'_F = Sut + 345 MPa`; `f = 0.9` below `Sut = 490 MPa`
  - Mean stress folded in with Goodman (Eq. 6-59): `sigma_rev = sigma_a / (1 - sigma_m / Sut)`

## Shafts

Reference: Shigley 10th ed., Ch. 7.

- Von Mises alternating and mean stresses at the surface of a solid round shaft (Eqs. 7-5, 7-6): `sigma'_a = (16 / (pi d^3)) * sqrt(4 (Kf Ma)^2 + 3 (Kfs Ta)^2)`, and the same with `Mm`, `Tm` for `sigma'_m`
- These go into the fatigue criteria above, giving the DE-Goodman, DE-Gerber, DE-ASME-elliptic and DE-Soderberg shaft equations (Eqs. 7-7 to 7-14). For every criterion `n` scales with `d^3`, so the diameter for a target `n` is exact: `d = d_ref * (n / n_ref)^(1/3)`.
- `Se` depends on `d` through `kb`, so `design_shaft` iterates `d -> Se(d) -> d` from `kb = 1`; `kc = 1` because von Mises already accounts for the torsion.
- First-cycle yield (Eqs. 7-15, 7-16): `sigma'_max = sqrt((32 Kf (Mm + Ma) / (pi d^3))^2 + 3 (16 Kfs (Tm + Ta) / (pi d^3))^2)`, `n_y = Sy / sigma'_max`
- Twist: `theta = T L / (G J)`, `J = pi d^4 / 32`, `G = E / (2 (1 + nu))`
- First critical speed of a uniform simply supported shaft (Eq. 7-22): `omega = (pi / l)^2 sqrt(E I / (rho A))`
- Attached masses, influence coefficients for a simply supported beam (Eq. 7-24): `delta_ij = b_j x_i (l^2 - b_j^2 - x_i^2) / (6 E I l)` for `x_i <= a_j`
  - Rayleigh (Eq. 7-23): `omega^2 = g sum(w_i y_i) / sum(w_i y_i^2)`, `y` the static deflection under gravity (slightly high)
  - Dunkerley (Eq. 7-32): `1/omega^2 = sum(m_i delta_ii)` (slightly low)
  - The shaft's own mass is combined with Dunkerley: `1/omega^2 = 1/omega_masses^2 + 1/omega_shaft^2`

## Springs

Reference: Shigley 10th ed., Ch. 10. Helical compression springs of round wire.

- Spring index `C = D / d` (`D` mean coil diameter). Shigley recommends `4 <= C <= 12` and `3 <= Na <= 15`.
- Peak shear stress (Eqs. 10-5, 10-7): `tau = KB * 8 F D / (pi d^3)`, Bergsträsser factor `KB = (4C + 2) / (4C - 3)`; the Wahl factor `KW = (4C - 1)/(4C - 4) + 0.615/C` is within about 1.5 % and available for comparison.
- Rate (Eq. 10-9): `k = d^4 G / (8 D^3 Na)`
- End types (Table 10-1), with `Ne` inactive coils, `Nt = Na + Ne`:
  - plain: `Ls = d (Nt + 1)`, `L0 = p Na + d`
  - plain and ground: `Ls = d Nt`, `L0 = p (Na + 1)`
  - squared: `Ls = d (Nt + 1)`, `L0 = p Na + 3d`
  - squared and ground: `Ls = d Nt`, `L0 = p Na + 2d`
- Wire strength (Eq. 10-14, Table 10-4): `Sut = A / d^m`, `d` in mm, `Sut` in MPa, for A228, A227, A229, A232, A401 and A313. Torsional yield `Ssy` = 45 % of `Sut` for music and hard-drawn wire, 50 % for hardened-and-tempered carbon and low-alloy wire, 35 % for stainless (Table 10-6). `E` and `G` from Table 10-5.
- Robust linearity: overrun to closure `xi = Fs / Fmax - 1 >= 0.15`; at solid `ns = Ssy / tau_s >= 1.2` so the spring takes no set if it is ever pushed flat.
- Buckling (Eqs. 10-10 to 10-13): `y_cr = L0 C1' [1 - sqrt(1 - C2' / lambda_eff^2)]`, `lambda_eff = alpha L0 / D`, `C1' = E / (2 (E - G))`, `C2' = 2 pi^2 (E - G) / (2G + E)`; absolutely stable when `L0 < (pi D / alpha) sqrt(2 (E - G) / (2G + E))`. `alpha` = 0.5 (two flat plates), 0.707, 1 (two pivots), 2 (one end free). Shigley's steel shortcut `2.63 D / alpha` assumes `E = 30 Mpsi`, `G = 11.5 Mpsi`; the code uses the wire's own moduli, which gives about 2.5 for music wire.
- Surge frequency (Eqs. 10-24 to 10-26): `f = (1/2) sqrt(k / m)` between flat plates, `(1/4) sqrt(k / m)` with one end free, active-coil mass `m = pi^2 d^2 D Na rho / 4`. Keep it 15 to 20 times the forcing frequency.
- Fatigue (Sec. 10-9): Zimmerli's infinite-life data for spring steel under 10 mm, `Ssa = 241 MPa, Ssm = 379 MPa` unpeened, `398 / 534 MPa` peened, with `Ssu = 0.67 Sut` (Eq. 10-30). With `r = tau_a / tau_m`:
  - Gerber: `Sse = Ssa / (1 - (Ssm / Ssu)^2)`, `Sa = r^2 Ssu^2 / (2 Sse) [-1 + sqrt(1 + (2 Sse / (r Ssu))^2)]`
  - Goodman: `Sse = Ssa / (1 - Ssm / Ssu)`, `Sa = r Sse Ssu / (r Ssu + Sse)`
  - Sines: mean stress has no effect in torsion, `Sa = Ssa`
  - `n_f = Sa / tau_a`

## Bolted Joints

Reference: Shigley 10th ed., Ch. 8. Preloaded through-bolts in tension.

- Threads and property classes: ISO metric coarse (Table 8-1: `d`, pitch, `At`, `Ar`), classes 8.8, 9.8, 10.9, 12.9 (Table 8-11: `Sp`, `Sut`, `Sy`), fully corrected endurance strength of rolled threads (Table 8-17: 129, 140, 162, 190 MPa).
- Thread length (Eq. 8-14): `LT = 2d + 6` mm for `L <= 125`, `2d + 12` for `L <= 200`, `2d + 25` beyond. Default bolt length: the shortest preferred length (Table A-17) that clears the grip plus a hex nut and two threads.
- Bolt stiffness (Eq. 8-17): `kb = Ad At E / (Ad lt + At ld)`, with `ld` the unthreaded shank in the grip and `lt = l - ld`.
- Member stiffness by conical frusta (Eq. 8-20): `k = 0.5774 pi E d / ln[(1.155 t + D - d)(D + d) / ((1.155 t + D + d)(D - d))]`. Two 30° cones grow from the bearing faces (`D = 1.5 d`) and meet at mid-grip; each piece of cone inside one layer is a frustum, and `1/km = sum(1/ki)`. For two equal plates this reduces to Eq. 8-22.
- Wileman's fit (Eq. 8-23, Table 8-8): `km = E d A exp(B d / l)`, steel `A = 0.78715, B = 0.62873`. Reported only when every layer has the same modulus.
- Joint constant (Eq. 8-24): `C = kb / (kb + km)`; bolt load `Fb = C P + Fi`, member load `Fm = (1 - C) P - Fi` while the joint is closed.
- Preload and torque: `Fi = 0.75 At Sp` for reusable joints, `0.90 At Sp` for permanent ones (Eq. 8-31); `T = K Fi d` (Eq. 8-27) with `K` from Table 8-15 (0.30 black, 0.20 zinc, 0.18 lubricated, 0.16 cadmium, 0.12 anti-seize).
- Safety factors: yield `np = Sp At / (C P + Fi)` (Eq. 8-28), load factor `nL = (Sp At - Fi) / (C P)` (Eq. 8-29), separation `n0 = Fi / (P (1 - C))` (Eq. 8-30).
- Fatigue, Goodman with the load line starting at the preload (Eq. 8-38): `sigma_i = Fi / At`, `sigma_a = C (Pmax - Pmin) / (2 At)`, `sigma_m = C (Pmax + Pmin) / (2 At) + sigma_i`, `n_f = Se (Sut - sigma_i) / (Sut sigma_a + Se (sigma_m - sigma_i))`.

## Notes on Assumptions

- Beam formulas assume linear-elastic material behavior, small deflections, and a beam that is long relative to its cross section (Euler-Bernoulli theory, not Timoshenko).
- Column buckling assumes a straight, concentrically loaded, prismatic column. Real columns have initial crookedness and load eccentricity, so use a generous factor of safety, and prefer the recommended design K values (AISC: 2.1 for fixed-free, 0.80 for fixed-pinned, 0.65 for fixed-fixed) over the theoretical ones.
- Fatigue estimates assume ductile steel and a load line through the origin (constant stress ratio). The endurance-limit correlation has roughly ±15 % scatter, so treat safety factors under about 1.5 with caution, and prefer test data for critical parts.
- Material property values in `materials_database.py` are typical handbook figures. For a real design, confirm against a certified material data sheet or mill certificate.
- The stress-strain curve in `plotting.py` is a simplified elastic-perfectly-plastic model for visualization. It does not model strain hardening, necking, or a true tensile test curve.

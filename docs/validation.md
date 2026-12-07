# Validation

Every number Mech Lab gives you is checked against an independent answer in the test suite: a closed-form hand calculation, a table from a standard, or a worked example from a textbook. This page gathers those comparisons in one place, module by module, so you can see how close the code lands and which test keeps it there.

- **Closed form** rows are exact formulas worked by hand. The code must match to rounding (`rel_tol` 1e-6 or tighter).
- **Textbook** rows reproduce a published worked example. Textbooks round intermediate values to three figures, so a difference in the third figure is expected; the tests allow 0.2 to 0.7 %.
- The *Test* column names the function in [`tests/`](../tests) that fails if the result drifts. CI runs all of them, and every example script, on Python 3.10 to 3.13 for each push.

Formulas and their derivations are in [`theory.md`](theory.md). "Shigley" means Budynas and Nisbett, *Shigley's Mechanical Engineering Design*, 10th ed.

Contents: [Beams](#beams) · [Stress](#stress) · [Gears](#gears) · [Thermal](#thermal) · [Bearings](#bearings) · [Buckling](#buckling) · [Fatigue](#fatigue) · [Shafts](#shafts) · [Springs](#springs) · [Bolted joints](#bolted-joints) · [Units](#units) · [Reproduce](#reproduce)

## Beams

Euler-Bernoulli closed forms (Hibbeler, *Mechanics of Materials*, beam deflection tables). E = 200 GPa.

| Case | Quantity | Hand calculation | Mech Lab | Test |
|---|---|---|---|---|
| Cantilever, 1 m, 1 kN at the tip, 20 × 40 mm | M<sub>max</sub> = PL | 1,000 N·m | 1,000 N·m | `test_cantilever_point_load_matches_hand_calc` |
| | δ = PL³/3EI | 15.625 mm | 15.625 mm | |
| | σ = Mc/I | 187.5 MPa | 187.5 MPa | |
| Simply supported, 2 m, 800 N at midspan, 30 × 50 mm | M = PL/4, δ = PL³/48EI | 400 N·m, 2.133 mm | 400 N·m, 2.133 mm | `test_simply_supported_center_load_matches_hand_calc` |
| Simply supported, 3 m, 900 N spread evenly, 30 × 60 mm | M = wL²/8, δ = 5wL⁴/384EI | 337.5 N·m, 2.930 mm | 337.5 N·m, 2.930 mm | `test_simply_supported_udl_matches_hand_calc` |
| Cantilever, 2 m, 1 kN spread evenly, 20 × 50 mm | M = wL²/2, δ = wL⁴/8EI | 1,000 N·m, 24.00 mm | 1,000 N·m, 24.00 mm | `test_cantilever_udl_matches_hand_calc` |
| Simply supported, 3 m, 12 kN at 1 m, 60 × 120 mm | M = Pab/L | 8,000 N·m | 8,000 N·m | `test_offset_point_load_hand_calc` |
| | δ<sub>max</sub> = Pb(L²−b²)<sup>3/2</sup>/(9√3 LEI) | 3.360 mm | 3.360 mm | |
| | location of δ<sub>max</sub> = L − √((L²−b²)/3) | 1.367 m | 1.367 m | |

The sampled deflection curves drawn in the playground are also checked: their peak equals the closed-form maximum (`test_udl_curves_peak_at_the_closed_form_max_deflection`).

## Stress

Mohr's circle relations for plane stress (Hibbeler; Beer and Johnston).

| Case | Quantity | Hand calculation | Mech Lab | Test |
|---|---|---|---|---|
| σx = 80, σy = −20, τxy = 30 MPa | σ₁, σ₂ = c ± R | 88.31, −28.31 MPa | 88.31, −28.31 MPa | `test_general_plane_stress_hand_calc` |
| | τ<sub>max</sub> = R | 58.31 MPa | 58.31 MPa | |
| | θ<sub>p</sub> = ½ atan2(2τ, σx − σy) | 15.48° | 15.48° | |
| | von Mises | 105.36 MPa | 105.36 MPa | |
| Uniaxial 150 MPa | von Mises = σ | 150 MPa | 150 MPa | `test_von_mises_pure_uniaxial_equals_stress` |
| Pure shear 40 MPa | von Mises = √3 τ | 69.28 MPa | 69.28 MPa | `test_von_mises_pure_shear` |

## Gears

| Case | Quantity | Hand calculation | Mech Lab | Test |
|---|---|---|---|---|
| 18:54 then 16:48, 1,750 rpm, 4.5 N·m, 97 % per mesh | ratio = 3 × 3 | 9.000 | 9.000 | `test_two_stage_reducer_hand_calc` |
| | output speed = 1750 / 9 | 194.44 rpm | 194.44 rpm | |
| | output torque = 4.5 × 9 × 0.97² | 38.106 N·m | 38.106 N·m | |

## Thermal

| Case | Quantity | Hand calculation | Mech Lab | Test |
|---|---|---|---|---|
| 1 m bar, α = 12 µ/K, ΔT = 100 K | ΔL = αLΔT | 1.200 mm | 1.200 mm | `test_linear_thermal_expansion` |
| E = 200 GPa, α = 12 µ/K, ΔT = 50 K, ends held | σ = EαΔT | 120.0 MPa | 120.0 MPa | `test_thermal_stress` |
| 10 mm steel plate (k = 50), h = 25 W/m²K, 1 m², 80 K | R = L/kA + 1/hA = 0.0402 K/W, q = ΔT/R | 1,990.05 W | 1,990.05 W | `test_plane_wall_with_convection_in_series` |

## Bearings

ISO 281 basic rating life, L₁₀ = (C/P)<sup>p</sup>, p = 3 for ball and 10/3 for roller bearings.

| Case | Quantity | Hand calculation | Mech Lab | Test |
|---|---|---|---|---|
| Ball, C = 14 kN, P = 2 kN, 1,800 rpm | L₁₀ = 7³ | 343 million rev | 343 million rev | `test_ball_bearing_hours_hand_calc` |
| | hours = L₁₀ × 10⁶ / (60 n) | 3,175.9 h | 3,175.9 h | |
| Ball, P = 2 kN, target 125 million rev | C = P × 125<sup>1/3</sup> (round trip) | 10.0 kN | 10.0 kN | `test_required_dynamic_load_rating_round_trip` |

## Buckling

Euler and J. B. Johnson columns (Shigley Ch. 4). Solid 20 mm A36 bar, E = 200 GPa, Sy = 250 MPa.

| Case | Quantity | Hand calculation | Mech Lab | Test |
|---|---|---|---|---|
| Transition | (KL/r)<sub>t</sub> = √(2π²E/Sy) | 125.66 | 125.66 | `test_transition_slenderness_a36` |
| 1 m, pinned both ends, KL/r = 200 | Euler P<sub>cr</sub> = π²EI/(KL)² | 15,503 N | 15,503 N | `test_euler_long_pinned_column` |
| 0.4 m, pinned, KL/r = 80 | Johnson σ<sub>cr</sub> = Sy − (Sy·KL/r / 2π)²/E | 199.34 MPa | 199.34 MPa | `test_johnson_intermediate_column` |
| | P<sub>cr</sub> = σ<sub>cr</sub> A | 62,624 N | 62,624 N | |
| At the transition | Johnson = Euler = Sy/2 | 125 MPa | 125 MPa | `test_curves_meet_at_transition` |

## Fatigue

Marin factors, notch sensitivity, the Goodman family and the S-N line (Shigley Ch. 6).

| Source | Quantity | Shigley | Mech Lab | Test |
|---|---|---|---|---|
| Example 6-3 | surface factor k<sub>a</sub>, machined, Sut = 520 MPa | 0.860 | 0.860 | `test_surface_factor_matches_shigley_example_6_3` |
| Hand calculation | size factor k<sub>b</sub>, 32 mm rotating | 0.856 | 0.856 | `test_size_factor_hand_calc` |
| Table 6-5 | reliability factor k<sub>e</sub> at 90 / 99 / 99.9 % | 0.897 / 0.814 / 0.753 | 0.897 / 0.814 / 0.753 | `test_reliability_factor_matches_table_6_5` |
| Table 6-4 | temperature factor k<sub>d</sub> at 100 / 300 / 500 °C | 1.020 / 0.975 / 0.768 | 1.024 / 0.977 / 0.772 | `test_temperature_factor_matches_table_6_4` |
| Example 6-2 | Basquin a, b for 1050 HR (f = 0.867) | 135.3 kpsi, −0.0797 | 135.3 kpsi, −0.0797 | `test_fatigue_strength_matches_shigley_example_6_2` |
| Example 6-2 | fatigue strength at 10⁴ cycles | 65.0 kpsi | 64.9 kpsi | |
| Example 7-1 | notch sensitivity q, r = 0.11 in, Sut = 105 kpsi | 0.85 | 0.851 | `test_notch_sensitivity_matches_shigley_example_7_1` |
| Example 7-1 | K<sub>f</sub> = 1 + q(K<sub>t</sub> − 1) | 1.58 | 1.579 | `test_kf_between_one_and_kt` |
| Example 6-10 | σa = σm, axially loaded 1.5 in bar | 8.38 kpsi | 8.38 kpsi | `test_shigley_example_6_10_gerber_and_asme` |
| Example 6-10 | corrected endurance limit Se | 33.9 kpsi | 33.9 kpsi | |
| Example 6-10 | Gerber / ASME-elliptic fatigue factor | 3.68 / 3.75 | 3.67 / 3.75 | |
| Example 6-10 | first-cycle yield factor | 5.01 | 5.01 | |

Table 6-4 is tabulated data and Mech Lab uses the Eq. 6-27 polynomial fit to it, which tracks the table within 1 %.

## Shafts

DE-Goodman family shaft equations and critical speeds (Shigley Ch. 7).

| Source | Quantity | Shigley | Mech Lab | Test |
|---|---|---|---|---|
| Example 7-1 | k<sub>a</sub>, k<sub>b</sub>, Se at the shoulder | 0.787, 0.870, 29.3 kpsi | 0.787, 0.870, 29.3 kpsi | `test_shigley_example_7_1_endurance_limit` |
| Example 7-1 | DE-Goodman / Soderberg / Gerber / ASME-elliptic | 1.62 / 1.56 / 1.87 / 1.88 | 1.62 / 1.55 / 1.86 / 1.87 | `test_shigley_example_7_1_fatigue` |
| Example 7-1 | yield factor (σ′<sub>max</sub> = 18.3 kpsi) | 4.48 | 4.48 | `test_shigley_example_7_1_yield` |
| Example 7-5 | first critical speed, Rayleigh / Dunkerley / bare shaft | 143.8 / 136.3 / 520 rad/s | 143.9 / 136.2 / 520.4 rad/s | `test_critical_speeds_example_7_5` |

Two closed-form checks hold the solver together: the minimum diameter returned for a target n gives exactly that n when analysed (`test_minimum_diameter_inverts_safety_factor`), and with one mass Rayleigh's method is exact (`test_single_mass_rayleigh_is_exact`).

## Springs

Helical compression springs, Zimmerli fatigue data (Shigley Ch. 10).

| Source | Quantity | Shigley | Mech Lab | Test |
|---|---|---|---|---|
| Example 10-1 | music-wire spring: yield load, rate | 6.46 lbf, 4.13 lbf/in | 6.43 lbf, 4.12 lbf/in | `test_example_10_1_strength_and_yield_load`, `test_example_10_1_rate_lengths_and_buckling` |
| Example 10-4 | fatigue factor, Gerber-Zimmerli / Sines / Goodman | 1.21 / 1.18 / 1.23 | 1.20 / 1.18 / 1.23 | `test_example_10_4_fatigue` |
| Example 10-4 | surge frequency | 281 Hz | 281 Hz | `test_example_10_4_surge_frequency` |
| Table 10-1 | total coils, solid and free length for all four end types | table | match | `test_end_types_table_10_1` |

**A known disagreement.** Example 10-1 calls its spring stable using the 2.63 D/α shortcut, which assumes E = 30 Mpsi and G = 11.5 Mpsi. With the music-wire moduli of Table 10-5, the exact criterion gives a limit of 2.03 in, so the 2.06 in spring would buckle after about 1.45 in of travel, just before it closes solid. Mech Lab reports the exact result; the test records both numbers.

## Bolted joints

Joint stiffness, preload and the joint diagram (Shigley Ch. 8).

| Source | Quantity | Reference | Mech Lab | Test |
|---|---|---|---|---|
| Example 8-2 joint, hand calculation | member stiffness by frusta / Wileman | 15.97 / 15.73 Mlbf/in | 15.97 / 15.73 Mlbf/in | `test_member_stiffness_example_8_2_setup` |
| Eq. 8-22 | equal plates, closed form | exact | within 0.01 % | `test_equal_plates_match_closed_form_eq_8_22` |
| Eq. 8-14 | thread length for preferred bolt lengths | table | match | `test_thread_length_eq_8_14` |
| Preload and torque | M12 class 8.8: F<sub>i</sub> = 0.75 A<sub>t</sub> S<sub>p</sub>, T = K F<sub>i</sub> d (K = 0.2) | 37.9 kN, 91.0 N·m | 37.9 kN, 91.0 N·m | `test_preload_and_torque_m12_class_8_8` |
| Goodman line for bolts | fatigue factor, simplified form | closed form | match | `test_joint_fatigue_matches_simplified_goodman` |

## Units

Conversions use exact definitions (1 in = 25.4 mm, 1 lbf = 4.448 221 615 N, 1 psi = 6 894.757 Pa), so round trips return the starting value to machine precision (`test_convert_length_round_trip`). Temperatures are checked at water's freezing and boiling points and at absolute zero, and anything colder is rejected (`test_convert_temperature_below_absolute_zero_raises`). The `mech` command's unit parser has its own tests in `tests/test_quantities.py`.

## Reproduce

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

Every row above is one or more assertions in that run. If you find a case where Mech Lab disagrees with a textbook, open an issue with the example number: either the code is wrong or, as with Example 10-1, the disagreement is worth documenting.

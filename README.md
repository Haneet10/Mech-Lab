<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/readme/hero-light.svg">
  <img alt="Mech Lab: a cantilever beam deflecting under a 400 N load. Max deflection 11.85 mm, max stress 53.3 MPa, factor of safety 4.7, safe." src="assets/readme/hero-light.svg" width="100%">
</picture>

<br>

[![tests](https://github.com/Haneet10/Mech-Lab/actions/workflows/tests.yml/badge.svg)](https://github.com/Haneet10/Mech-Lab/actions/workflows/tests.yml)
![Python 3.10–3.13](https://img.shields.io/badge/python-3.10%E2%80%933.13-3d5a78?labelColor=1f2328)
![License: MIT](https://img.shields.io/badge/license-MIT-3d5a78?labelColor=1f2328)

<a href="https://haneet10.github.io/Mech-Lab/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/cta-dark.svg"><img alt="Open the live playground" src="assets/readme/cta-light.svg" width="300"></picture></a>

**[Live playground](https://haneet10.github.io/Mech-Lab/)** &nbsp;·&nbsp; **[Quick start](#quick-start)** &nbsp;·&nbsp; **[What it does](#what-it-does)** &nbsp;·&nbsp; **[See it run](#see-it-run)** &nbsp;·&nbsp; **[Plots](#plots-it-makes)** &nbsp;·&nbsp; **[Formulas](docs/theory.md)** &nbsp;·&nbsp; **[Validation](docs/validation.md)**

</div>

<br>

Mech Lab does the calculations you would normally grind through by hand in a mechanics or machine design course. Give it a beam, a gear train, a column, a bearing, a spinning shaft, a coil spring or a bolted flange, and it tells you how much it bends, how stressed it is, how long it will last, and whether it is safe. Every answer is checked against a textbook formula in the test suite.

```python
from mech_toolkit import beam_calculator

I, c = beam_calculator.rectangular_section(width=0.025, height=0.060)   # 25 × 60 mm steel bar
beam = beam_calculator.cantilever_point_load(length=2.0, load=400, moment_of_inertia=I,
                                             section_modulus_c=c, material="Structural Steel A36")

beam.is_safe              # True
beam.factor_of_safety     # 4.69
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/divider-dark.svg">
  <img alt="" src="assets/readme/divider-light.svg" width="100%">
</picture>

## What it does

Twelve modules, one job each. They share a materials database, so you can name a material like `"Aluminum 6061-T6"` instead of typing in its properties.

**Click any module to run it live in your browser.** The [playground](https://haneet10.github.io/Mech-Lab/) runs this exact Python package through WebAssembly, with sliders, diagrams, undo/redo and a plain-language reading of every result.

<p align="center"><a href="https://haneet10.github.io/Mech-Lab/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/playground/landing-dark.png"><img alt="The playground's landing page: a simply supported beam whose point load you drag along the span, with the reactions, deflected shape and bending moment diagram following, and the results computed by mech_toolkit in the browser." src="assets/playground/landing-light.png" width="100%"></picture></a></p>

The landing page opens on a beam you can drag: move the load and the reactions, the deflected shape and the moment diagram follow, computed by `mech_toolkit` in the page. Any tab also prints as a calculation sheet (**Print sheet**, the <kbd>Ctrl</kbd>+<kbd>K</kbd> palette, or <kbd>Ctrl</kbd>+<kbd>P</kbd>) with a title block, the inputs, the diagram, the results with their verdicts, the method, the source, and the Python and `mech` commands that reproduce it.

<p align="center"><img alt="A printed calculation sheet for a simply supported beam with the load at 30 % of the span: title block, inputs table, diagram, results, method, source and the code that reproduces it." src="assets/playground/calculation-sheet.png" width="62%"></p>

The machine-design tabs draw the hardware to scale and put the design check next to it: a Haigh diagram with the load line to failure and the S-N life, a shaft's safety factor against diameter for every criterion with its whirl speed, a spring at each of its working lengths beside its force-deflection line, and a bolted joint's section with its pressure cones, joint diagram and safety factors.

<p align="center"><a href="https://haneet10.github.io/Mech-Lab/#fatigue"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/playground/tab-fatigue-dark.png"><img alt="Fatigue tab: Haigh diagram with Goodman, Gerber, ASME-elliptic and Soderberg lines, this part's operating point and the load line to failure at 1.26 times the load, above the S-N line showing infinite life." src="assets/playground/tab-fatigue-light.png" width="49%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#shafts"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/playground/tab-shafts-dark.png"><img alt="Shafts tab: shaft elevation between bearings with the gear and torque, safety factor against diameter for each criterion with the 32.5 mm minimum for n = 2, and running speed against the first critical speed." src="assets/playground/tab-shafts-light.png" width="49%"></picture></a><br><a href="https://haneet10.github.io/Mech-Lab/#springs"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/playground/tab-springs-dark.png"><img alt="Springs tab: a music-wire spring drawn to scale at free, installed, working and solid length, and its force against deflection with the stroke, the wire-yield force and the shear-stress axis." src="assets/playground/tab-springs-light.png" width="49%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#joints"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/playground/tab-joints-dark.png"><img alt="Bolted joints tab: an M12 class 8.8 joint in section with the 30 degree pressure cones, the joint diagram with preload and separating load, and safety factors for proof, load, separation and fatigue." src="assets/playground/tab-joints-light.png" width="49%"></picture></a></p>

On a phone every tab redraws its diagram for the narrow screen instead of shrinking the desktop one: panels stack, labels stay full size and inside the frame, and tables take over where a row of numbers would collide.

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/playground/phone-diagrams-dark.png"><img alt="Three phone screens: the gear train with its stage ratios above and a speed and torque table below, the spring at its four lengths with the force chart under it, and the bolted joint with its section, joint diagram and safety factors stacked." src="assets/playground/phone-diagrams-light.png" width="88%"></picture></p>

Each tab links to its formulas in [`docs/theory.md`](docs/theory.md) and to its textbook checks in [`docs/validation.md`](docs/validation.md).

<p align="center"><a href="https://haneet10.github.io/Mech-Lab/#beams"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/01-beams-dark.svg"><img alt="Beams: open the beams calculator" src="assets/readme/tiles/01-beams-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#stress"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/02-stress-dark.svg"><img alt="Stress: open the stress calculator" src="assets/readme/tiles/02-stress-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#gears"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/03-gears-dark.svg"><img alt="Gears: open the gears calculator" src="assets/readme/tiles/03-gears-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#thermal"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/04-thermal-dark.svg"><img alt="Thermal: open the thermal calculator" src="assets/readme/tiles/04-thermal-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#bearings"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/05-bearings-dark.svg"><img alt="Bearings: open the bearings calculator" src="assets/readme/tiles/05-bearings-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#buckling"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/06-buckling-dark.svg"><img alt="Buckling: open the buckling calculator" src="assets/readme/tiles/06-buckling-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#materials"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/07-materials-dark.svg"><img alt="Materials: open the materials calculator" src="assets/readme/tiles/07-materials-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#units"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/08-units-dark.svg"><img alt="Units: open the units calculator" src="assets/readme/tiles/08-units-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#fatigue"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/09-fatigue-dark.svg"><img alt="Fatigue: open the fatigue calculator" src="assets/readme/tiles/09-fatigue-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#shafts"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/10-shafts-dark.svg"><img alt="Shafts: open the shafts calculator" src="assets/readme/tiles/10-shafts-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#springs"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/11-springs-dark.svg"><img alt="Springs: open the springs calculator" src="assets/readme/tiles/11-springs-light.svg" width="24.5%"></picture></a><a href="https://haneet10.github.io/Mech-Lab/#joints"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/readme/tiles/12-joints-dark.svg"><img alt="Bolted joints: open the bolted joints calculator" src="assets/readme/tiles/12-joints-light.svg" width="24.5%"></picture></a></p>

On top of those, `plotting` draws deflection curves, shear and moment diagrams, stress-strain curves and gear schematics, and `gui` wraps the beam calculator, gear calculator and unit converter in a small desktop app.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/divider-dark.svg">
  <img alt="" src="assets/readme/divider-light.svg" width="100%">
</picture>

## See it run

This is the real output of [`examples/example_beam_analysis.py`](examples/example_beam_analysis.py). The numbers in every graphic on this page are generated by the toolkit itself, so they always match what the code returns.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/terminal-dark.svg">
  <img alt="Terminal output of the beam example: length 2.00 m, load 400 N, max stress 53.3 MPa, max deflection 11.85 mm, safety factor 4.7, status SAFE, with the deflection curve plotted alongside." src="assets/readme/terminal-light.svg" width="100%">
</picture>

## Quick start

```bash
git clone https://github.com/Haneet10/Mech-Lab.git
cd Mech-Lab
pip install -e .
```

### From the terminal

Installing adds a `mech` command with one subcommand per module. Type values with their units and it converts them; the answer comes back as a table with units and a pass/fail line.

```console
$ mech shaft --ma 150Nm --tm 120Nm --kf 1.7 --kfs 1.5 --n 2 --reliability 0.99

  Shaft design for n = 2, DE-Goodman
  ────────────────────────────────────────────────────────
  Inputs
    Alternating moment Ma        150.0  N·m
    Mean torque Tm               120.0  N·m
    Kf / Kfs                  1.7 / 1.5
    Material                  AISI 1045 Steel (normalized)

  Section
    Minimum diameter             32.48  mm
    Se (corrected)               178.0  MPa
    von Mises σa′                75.79  MPa
    von Mises σm′                46.33  MPa
    Fatigue safety factor         2.00
    First-cycle yield factor      4.22

  PASS  use at least 32.48 mm; safety factor 2.00, governed by fatigue
```

| Command | What it answers |
|---|---|
| `mech beam` | deflection, bending stress and safety factor for five support/load cases, including a point load anywhere on a simply supported span (`--case simple-point --at 1m`) |
| `mech stress` | principal stresses, Mohr's circle, von Mises and Tresca safety factors |
| `mech gears` | ratio, output speed, torque and power through a multi-stage train |
| `mech thermal` | free expansion and the stress if the ends are held |
| `mech bearing` | L10 life, or the catalogue rating a target life needs |
| `mech buckling` | Euler or Johnson critical load and safety factor |
| `mech fatigue` | Marin-corrected endurance limit, Goodman-family safety, S-N life |
| `mech shaft` | DE-Goodman check of a diameter, or the smallest diameter for a target n |
| `mech spring` | rate, solid and buckling checks, Zimmerli fatigue, Shigley's guidelines |
| `mech joint` | bolt and member stiffness, preload and torque, yield, separation and fatigue factors |
| `mech convert`, `mech materials` | unit conversion and the material table |

Every command takes `--json` for scripts (SI values, `null` for infinite) and `--help` for its options and an example. Values accept `2kN`, `300mm`, `36ksi`, `45Nm`, `1750rpm`, `100F` and so on; a bare number is SI (in zsh write `Nm` rather than `N*m`, or quote it, so the shell doesn't treat `*` as a wildcard). The exit status is 0 when the design passes, 1 when it fails a check and 2 when the input is wrong, so `mech` can gate a design script. Every tab of the live playground also shows the matching `mech` command under **Terminal**.

### Examples and the desktop app

Try any of the examples, or open the desktop app:

```bash
python examples/example_beam_analysis.py
python examples/example_gear_train.py
python examples/example_thermal_expansion.py
python examples/example_shaft_design.py
python examples/example_spring_and_bolt.py

python -m mech_toolkit.gui
```

Needs Python 3.10 or newer, numpy and matplotlib. The desktop app also needs Tkinter, which comes with the standard Python installer on Windows and macOS.

<details>
<summary><b>More examples</b>: gears, buckling, bearings, stress, fatigue, shafts, springs, bolted joints</summary>

<br>

```python
from mech_toolkit import column_buckling, bearing_life, stress_analysis
from mech_toolkit.gear_ratio import GearStage, GearTrain

# Two-stage gear reducer driven by a 1750 rpm motor
train = GearTrain([GearStage(18, 54), GearStage(16, 48)])
train.overall_ratio                 # 9.0
train.output_speed(1750)            # 194.4 rpm

# Will a 30 mm steel rod, 1.5 m long and pinned at both ends, carry 20 kN?
rod = column_buckling.column_critical_load(
    length=1.5, area=7.07e-4, moment_of_inertia=3.98e-8,
    material="Structural Steel A36", end_condition="pinned-pinned", applied_load=20e3)
rod.method                          # 'euler' (it's slender, so Euler applies)
rod.factor_of_safety                # 1.75

# How long will a ball bearing last? C = 14 kN, load = 2 kN, 1800 rpm
bearing_life.bearing_l10_life(14_000, 2_000, speed_rpm=1800).l10_hours   # ~3176 h

# Combined bending + shear at a point, in Pa
stress_analysis.von_mises_stress(sigma_x=80e6, sigma_y=0, tau_xy=30e6)   # 95.4 MPa

# Will a notched 1045 steel part cycling between -30 and 150 MPa ever crack?
from mech_toolkit import fatigue, shafts
r = fatigue.fatigue_analysis(150e6, -30e6, material="AISI 1045 Steel",
                             diameter=0.025, kf=1.6, criterion="goodman")
r.factor_of_safety                  # 1.26, so it never cracks
r.cycles_to_failure                 # inf

# Smallest shaft for 150 N*m rotating bending + 120 N*m torque at n = 2
shafts.design_shaft(Ma=150, Tm=120, n=2, material="AISI 1045 Steel",
                    Kf=1.7, Kfs=1.5, reliability=0.99).diameter          # 0.0325 m

# A music-wire spring (2 mm wire, 16 mm OD, 8 coils, 48 mm long) cycling 40-100 N
from mech_toolkit import springs, bolted_joints
s = springs.spring_analysis(0.002, 0.016, 8, 0.048, outside_diameter=True,
                            F_min=40, F_max=100, wire="a228")
s.rate                              # 7380 N/m, i.e. 7.38 N/mm
s.fatigue_factor_of_safety          # 1.39 (Gerber with Zimmerli's data)

# Four M12 class 8.8 bolts clamping 20 mm steel onto 20 mm cast iron, 60 kN
j = bolted_joints.joint_analysis("M12", [(0.020, 207e9), (0.020, 110e9)],
                                 P_max=60e3, bolts=4, grade="8.8")
j.C, j.torque                       # 0.251, 91 N*m at 75 % of proof load
j.fatigue_factor                    # 2.29 (Goodman, rolled threads)
```

Every function has a docstring with its units. `help(module)` lists them all.

</details>

## Plots it makes

<table>
  <tr>
    <td width="50%"><img alt="Cantilever beam deflection curve" src="assets/cantilever_deflection.png"></td>
    <td width="50%"><img alt="Shear force and bending moment diagram" src="assets/shear_moment_diagram.png"></td>
  </tr>
  <tr>
    <td align="center"><sub>Beam deflection curve</sub></td>
    <td align="center"><sub>Shear and moment diagram</sub></td>
  </tr>
  <tr>
    <td width="50%"><img alt="Stress-strain curve for steel" src="assets/stress_strain_steel.png"></td>
    <td width="50%"><img alt="Two-stage gear train schematic" src="assets/gear_train_schematic.png"></td>
  </tr>
  <tr>
    <td align="center"><sub>Stress-strain curve</sub></td>
    <td align="center"><sub>Gear train schematic</sub></td>
  </tr>
</table>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/divider-dark.svg">
  <img alt="" src="assets/readme/divider-light.svg" width="100%">
</picture>

## For engineers

<details>
<summary><b>Module reference</b></summary>

<br>

| Module | What it covers |
|---|---|
| `beam_calculator` | Cantilever and simply supported beams under point loads and UDLs: deflection, bending moment, bending stress, factor of safety |
| `stress_analysis` | Bending, transverse shear, torsion, principal stresses (Mohr's circle), von Mises equivalent stress |
| `gear_ratio` | Single and compound gear trains, speed and torque output, center distance |
| `thermodynamics` | Linear, area and volumetric expansion, thermal stress in constrained members, ideal gas law, conduction and convection |
| `bearing_life` | L10 basic rating life per ISO 281 for ball and roller bearings, solved in either direction |
| `column_buckling` | Critical load for four end conditions, Euler for slender columns and J.B. Johnson for intermediate ones, switching at the transition slenderness ratio |
| `fatigue` | Endurance limit with all five Marin factors, notch sensitivity (Kt to Kf), Goodman, Soderberg, Gerber and ASME-elliptic safety factors, Langer first-cycle yield, Basquin S-N life with Goodman mean-stress correction |
| `shafts` | DE-Goodman family shaft equations: safety factor, exact minimum diameter, design iteration with the size factor, first-cycle yield, twist, and first critical speed by Rayleigh, Dunkerley and the bare-shaft formula |
| `springs` | Helical compression springs: rate, Bergsträsser and Wahl factors, end types, wire strength for six ASTM spring wires, solid-length and overrun checks, buckling (absolute stability and critical deflection), surge frequency, Zimmerli fatigue by Gerber, Goodman or Sines |
| `bolted_joints` | ISO metric coarse threads and property classes 8.8 to 12.9, bolt stiffness, member stiffness by conical frusta through any stack of plates and washers (and Wileman's fit), torque-preload, joint constant, yield, load, separation and Goodman fatigue factors |
| `materials_database` | E, yield and ultimate strength, density, Poisson's ratio and thermal expansion coefficient for common steels, aluminums, titanium and more |
| `unit_converter` | Length, force, stress and pressure, torque, temperature, power |
| `plotting` | Deflection curves, shear and moment diagrams, stress-strain curves, gear schematics (matplotlib) |
| `gui` | Tkinter desktop app for the beam calculator, gear calculator and unit converter |

Derivations and references for every formula are in [`docs/theory.md`](docs/theory.md).

</details>

<details>
<summary><b>Assumptions and limitations</b></summary>

<br>

- Beam formulas use Euler-Bernoulli theory: linear-elastic material, small deflections, and beams that are long compared to their cross section.
- Buckling assumes a straight, concentrically loaded, prismatic column. Real columns are never perfectly straight, so use a generous factor of safety and the recommended design K values listed in the theory doc.
- The fatigue endurance-limit estimate (`0.5 * Sut`) is for steels. Aluminum and other non-ferrous metals have no true endurance limit, so pass a measured fatigue strength for them.
- Shaft equations assume a solid round steel shaft between simple supports for the critical speed. The endurance-limit correlations scatter by about ±15 %, so keep some margin.
- Spring fatigue uses Zimmerli's data, which holds for spring steels under 10 mm wire; stainless and non-ferrous wire need their own data. Buckling assumes the spring is unguided.
- Bolted joints are in tension only (no shear or prying), with the members treated as frusta of 30° half-angle. Torque-preload scatter is ±25 % or more with a plain torque wrench.
- Material properties are typical handbook values. For a real design, confirm them against a certified material data sheet.
- The stress-strain curve in `plotting.py` is a simplified elastic-perfectly-plastic model for illustration, not real tensile test data.

</details>

<details>
<summary><b>Tests</b></summary>

<br>

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

Each formula-based function is checked against a hand-calculated value, not just run to see that it doesn't crash. [`docs/validation.md`](docs/validation.md) lists every comparison, module by module, with the test that enforces it. The headline ones are the worked examples from Shigley's *Mechanical Engineering Design* (10th ed.):

| Example | Quantity | Shigley | Mech Lab |
|---|---|---|---|
| 6-10 | Gerber / ASME-elliptic fatigue factor, axially loaded bar | 3.68 / 3.75 | 3.67 / 3.75 |
| 6-10 | First-cycle yield factor | 5.01 | 5.01 |
| 7-1 | DE-Goodman / Soderberg / Gerber / ASME-elliptic, shaft shoulder | 1.62 / 1.56 / 1.87 / 1.88 | 1.62 / 1.55 / 1.86 / 1.87 |
| 7-1 | Shaft yield factor | 4.48 | 4.48 |
| 7-5 | First critical speed, Rayleigh / Dunkerley / bare shaft | 143.8 / 136.3 / 520 rad/s | 143.9 / 136.2 / 520.4 rad/s |
| 8-2 | Member stiffness, frusta / Wileman (hand calculation, same joint) | 15.97 / 15.73 Mlbf/in | 15.97 / 15.73 Mlbf/in |
| 10-1 | Music-wire spring: yield load, rate | 6.46 lbf, 4.13 lbf/in | 6.43 lbf, 4.12 lbf/in |
| 10-4 | Fatigue factor, Gerber-Zimmerli / Sines / Goodman | 1.21 / 1.18 / 1.23 | 1.20 / 1.18 / 1.23 |
| 10-4 | Surge frequency | 281 Hz | 281 Hz |

Example 10-1 calls its spring stable using the 2.63 D/α shortcut, which assumes E = 30 Mpsi, G = 11.5 Mpsi. With the music-wire moduli of Table 10-5 the exact criterion gives 2.03 in, so the 2.06 in spring would buckle after about 1.45 in of travel, just before it closes solid. The test records both.

 CI runs the suite and every example on Python 3.10 through 3.13 for each push and pull request.

</details>

<details>
<summary><b>Project structure</b></summary>

<br>

```
Mech-Lab/
├── mech_toolkit/            the installable package
│   ├── beam_calculator.py   deflection, bending stress, factor of safety
│   ├── stress_analysis.py   bending, shear, torsion, principal and von Mises stress
│   ├── gear_ratio.py        gear ratio, speed and torque, compound trains
│   ├── thermodynamics.py    thermal expansion, ideal gas law, heat transfer
│   ├── bearing_life.py      L10 bearing life (ISO 281)
│   ├── column_buckling.py   Euler and Johnson column buckling
│   ├── fatigue.py           Marin factors, Goodman family, S-N life
│   ├── shafts.py            DE-Goodman shaft sizing, critical speed
│   ├── springs.py           helical compression springs, Zimmerli fatigue
│   ├── bolted_joints.py     preload, joint stiffness, bolt fatigue
│   ├── materials_database.py
│   ├── unit_converter.py
│   ├── plotting.py          matplotlib figures
│   └── gui.py               Tkinter desktop app
├── examples/                runnable demo scripts
├── tests/                   pytest suite
├── docs/theory.md           formula reference
├── docs/validation.md       every hand calculation and textbook example the tests reproduce
├── playground/              the live web playground (HTML/CSS/JS + py/bridge.py)
├── scripts/                 build_playground.py assembles the site for GitHub Pages
└── assets/
    ├── *.png                plots generated by the examples
    └── readme/              animated SVGs and module tiles on this page + generate.py
```

</details>

<details>
<summary><b>How the live playground works</b></summary>

<br>

The [playground](https://haneet10.github.io/Mech-Lab/) is a static site in [`playground/`](playground/). A web worker loads [Pyodide](https://pyodide.org) (CPython compiled to WebAssembly), copies in the `mech_toolkit` source files and runs every calculation with the real package. Nothing is sent to a server.

- [`playground/py/bridge.py`](playground/py/bridge.py) turns one JSON request into one toolkit call and one JSON response. It's covered by `tests/test_playground_bridge.py`.
- [`playground/js/modules.js`](playground/js/modules.js) declares each module's inputs, results, diagram and equivalent Python. The machine-element tabs that draw hardware to scale (springs, bolted joints) live in [`playground/js/machine.js`](playground/js/machine.js).
- [`playground/js/home.js`](playground/js/home.js) is the landing page and its draggable beam (drawn at the figure's real pixel width, eased, numbers refreshed a few times a second); [`playground/js/sheet.js`](playground/js/sheet.js) lays out the printable calculation sheet.
- On phones, every module redraws its diagram for a 400-unit width (`ctx.compact` in each `viz`) rather than shrinking the desktop drawing, so text keeps its size.
- [`playground/js/content.js`](playground/js/content.js) holds all the writing (purpose, approach, how to read the result, the About page), so the text can be edited without touching code.
- Every change is undoable with <kbd>Ctrl</kbd>+<kbd>Z</kbd> and redoable with <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Z</kbd>, and the URL always holds the current inputs, so any result can be shared as a link.

Each push to `main` rebuilds and redeploys the site through GitHub Actions, so the playground always runs the latest code. To run it locally:

```bash
python scripts/build_playground.py --serve     # then open http://localhost:8000
```

</details>

<details>
<summary><b>About the graphics on this page</b></summary>

<br>

GitHub doesn't run JavaScript in READMEs, so every animation here is a plain SVG using SMIL, drawn in a light and a dark version and picked with `<picture>` to match your GitHub theme. They're generated from code, and the numbers come straight from `mech_toolkit`:

```bash
python assets/readme/generate.py
```

</details>

<br>

<div align="center">
<sub>Built by <a href="https://github.com/Haneet10">Haneet Singh</a> · also see <a href="https://haneet10.github.io/Truss-Lab/">Truss Lab</a>, a truss solver that runs in your browser · MIT licensed</sub>
</div>

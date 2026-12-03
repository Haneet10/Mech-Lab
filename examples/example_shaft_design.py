"""
example_shaft_design.py

Size the output shaft of a gear reducer, then check it for fatigue,
first-cycle yield and whirl.

The shaft carries a 9 kg gear 240 mm from the left bearing on a 600 mm
span, transmits 120 N*m of steady torque at 1750 rpm, and sees a 150 N*m
bending moment at the shoulder next to the gear. Because the shaft spins,
that bending stress flips from tension to compression every revolution.
"""

import math

from mech_toolkit import fatigue, shafts

MATERIAL = "AISI 1045 Steel"
MA, TM = 150.0, 120.0          # N*m: rotating bending moment, steady torque
SPAN, GEAR_AT, GEAR_KG = 0.600, 0.240, 9.0
SPEED_RPM = 1750
TARGET_N = 2.0


def main():
    # Shoulder fillet r = 1.5 mm with Kt = 1.9 (bending) and 1.5 (torsion), from a
    # Peterson chart, softened by notch sensitivity into fatigue factors Kf, Kfs.
    sut = 625e6
    kf = fatigue.fatigue_stress_concentration(1.9, 0.0015, sut, "bending")
    kfs = fatigue.fatigue_stress_concentration(1.5, 0.0015, sut, "torsion")
    print(f"Notch factors        Kf = {kf:.2f}, Kfs = {kfs:.2f}\n")

    kw = dict(material=MATERIAL, Kf=kf, Kfs=kfs, finish="machined", reliability=0.99)
    print(f"{'criterion':<15}{'min diameter':>14}")
    for c in fatigue.CRITERIA:
        d = shafts.design_shaft(Ma=MA, Tm=TM, n=TARGET_N, criterion=c, **kw).diameter
        print(f"{c:<15}{d * 1e3:>11.1f} mm")

    best = shafts.design_shaft(Ma=MA, Tm=TM, n=TARGET_N, **kw)
    d = math.ceil(best.diameter * 1e3) / 1e3   # round up to the next whole millimetre
    print(f"\nChosen diameter      {d * 1e3:.0f} mm (DE-Goodman needs {best.diameter * 1e3:.1f} mm)\n")

    print(shafts.shaft_analysis(d, Ma=MA, Tm=TM, **kw).report())

    cs = shafts.critical_speed(SPAN, d, MATERIAL, positions=[GEAR_AT], masses=[GEAR_KG])
    twist = math.degrees(shafts.angle_of_twist(TM, SPAN, d, MATERIAL))
    print(f"\nFirst critical speed {cs.rpm:,.0f} rpm (Rayleigh {cs.rayleigh * 60 / (2 * math.pi):,.0f}, "
          f"bare shaft {cs.shaft * 60 / (2 * math.pi):,.0f})")
    print(f"Running speed        {SPEED_RPM} rpm = {SPEED_RPM / cs.rpm:.0%} of critical")
    print(f"Twist over the span  {twist:.2f} deg")


if __name__ == "__main__":
    main()

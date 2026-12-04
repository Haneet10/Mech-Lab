"""
example_spring_and_bolt.py

Two machine elements from one small mechanism: the return spring of a
cam-driven valve, and the bolts that hold its cylinder head down.

1. The spring sits at 40 N with the valve shut and is pushed to 100 N when
   the cam opens it, about 25 times a second. We check its rate, how close
   it gets to closing solid, buckling, surge and fatigue, then compare an
   as-wound spring with a shot-peened one.
2. The head sees a pressure force that cycles from 0 to 60 kN, shared by
   four M12 bolts through a 20 mm steel head and a 20 mm cast-iron block.
   We check how the load splits and sweep the preload: tighter bolts keep
   the joint closed but leave less margin for yield and fatigue.
"""

from mech_toolkit import bolted_joints, springs


def spring_part():
    common = dict(d=0.002, D=0.016, outside_diameter=True, Na=8, free_length=0.048,
                  F_min=40.0, F_max=100.0, wire="a228", end_type="squared-ground")
    s = springs.spring_analysis(**common)
    print(s.report())
    print("\nShigley's design guidelines:")
    for check, ok in s.checks().items():
        print(f"  {'ok' if ok else '--'}  {check}")
    cam_hz = 25
    print(f"\nSurge at {s.surge_hz:.0f} Hz is {s.surge_hz / cam_hz:.0f}x the {cam_hz} Hz cam rate "
          "(Shigley suggests at least 15 to 20x).")
    peened = springs.spring_analysis(**common, peened=True)
    print(f"Shot peening lifts the fatigue factor from {s.fatigue_factor_of_safety:.2f} "
          f"to {peened.fatigue_factor_of_safety:.2f}.")


def bolt_part():
    layers = [(0.0025, 207e9), (0.020, 207e9), (0.020, 110e9), (0.0025, 207e9)]  # washer, steel, cast iron, washer
    j = bolted_joints.joint_analysis("M12", layers, P_max=60e3, bolts=4, grade="8.8")
    print(j.report())
    print("\nPreload sweep (same joint):")
    print(f"  {'preload':>9}  {'torque':>8}  {'separation':>10}  {'fatigue':>7}  {'yield':>6}")
    for pct in (0.3, 0.5, 0.75, 0.9):
        th, pc = bolted_joints.thread("M12"), bolted_joints.property_class("8.8")
        r = bolted_joints.joint_analysis("M12", layers, P_max=60e3, bolts=4, grade="8.8",
                                         preload=pct * th.At * pc["Sp"])
        print(f"  {pct*100:>8.0f}%  {r.torque:>6.0f} Nm  {r.separation_factor:>10.2f}  "
              f"{r.fatigue_factor:>7.2f}  {r.yield_factor:>6.2f}")


def main():
    spring_part()
    print("\n")
    bolt_part()


if __name__ == "__main__":
    main()

"""
Mechanical Engineering Toolkit
===============================

A Python package for common mechanical engineering hand calculations:
beam deflection and stress, torsion and shear, gear trains, thermal
expansion and heat transfer, bearing life, column buckling, fatigue, shaft
design, helical springs, bolted joints, unit conversion, and a material
property database.

Quick start:

    from mech_toolkit import beam_calculator

    I, c = beam_calculator.circular_section(diameter=0.03)
    result = beam_calculator.cantilever_point_load(
        length=2.0, load=400, moment_of_inertia=I, section_modulus_c=c,
        material="Structural Steel A36",
    )
    print(result.report())
"""

__version__ = "1.1.0"

from mech_toolkit import (
    beam_calculator,
    stress_analysis,
    gear_ratio,
    thermodynamics,
    unit_converter,
    materials_database,
    bearing_life,
    column_buckling,
    fatigue,
    shafts,
    springs,
    bolted_joints,
)


def __getattr__(name):
    # plotting pulls in matplotlib, which is slow to import and isn't needed
    # for the calculations themselves (the browser playground runs without
    # it). Load it only when someone actually asks for mech_toolkit.plotting.
    if name == "plotting":
        import importlib
        return importlib.import_module("mech_toolkit.plotting")
    raise AttributeError(f"module 'mech_toolkit' has no attribute {name!r}")


__all__ = [
    "beam_calculator",
    "stress_analysis",
    "gear_ratio",
    "thermodynamics",
    "unit_converter",
    "materials_database",
    "bearing_life",
    "column_buckling",
    "fatigue",
    "shafts",
    "springs",
    "bolted_joints",
    "plotting",
]

"""
thermodynamics.py

Thermal expansion, thermal stress, ideal gas law, and basic
conduction/convection heat transfer calculations commonly needed for
mechanical design (fits, clearances, thermal loading on constrained
parts, simple heat transfer estimates).
"""

import math


def _require_size_and_finite(size_name: str, size: float, **values: float) -> None:
    """Raise ValueError unless the original size is positive and every other
    value is finite.

    The expansion coefficient and temperature change may be negative (a few
    materials shrink when heated, and parts cool as well as warm), but the
    starting length, area or volume of a part must be greater than zero.
    """
    if not math.isfinite(size) or size <= 0:
        raise ValueError(f"{size_name} must be a positive, finite number, got {size!r}.")
    for name, value in values.items():
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number, got {value!r}.")


# ---------------------------------------------------------------------
# Thermal expansion
# ---------------------------------------------------------------------

def linear_thermal_expansion(original_length: float, expansion_coeff: float,
                              delta_t: float) -> float:
    """
    Change in length due to a temperature change: dL = alpha * L0 * dT

    original_length: m
    expansion_coeff: linear thermal expansion coefficient (1/K)
    delta_t: temperature change (K or C, same magnitude either way)
    """
    _require_size_and_finite("original_length", original_length,
                             expansion_coeff=expansion_coeff, delta_t=delta_t)
    return expansion_coeff * original_length * delta_t


def area_thermal_expansion(original_area: float, expansion_coeff: float,
                            delta_t: float) -> float:
    """
    Change in area due to a temperature change: dA = 2*alpha * A0 * dT
    (area expansion coefficient is approximately 2x the linear one)
    """
    _require_size_and_finite("original_area", original_area,
                             expansion_coeff=expansion_coeff, delta_t=delta_t)
    return 2 * expansion_coeff * original_area * delta_t


def volumetric_thermal_expansion(original_volume: float, expansion_coeff: float,
                                  delta_t: float) -> float:
    """
    Change in volume due to a temperature change: dV = 3*alpha * V0 * dT
    (volumetric expansion coefficient is approximately 3x the linear one)
    """
    _require_size_and_finite("original_volume", original_volume,
                             expansion_coeff=expansion_coeff, delta_t=delta_t)
    return 3 * expansion_coeff * original_volume * delta_t


def thermal_stress(expansion_coeff: float, elastic_modulus: float, delta_t: float) -> float:
    """
    Stress induced in a fully constrained member (both ends fixed, so
    it cannot expand or contract freely) due to a temperature change:
    sigma = E * alpha * dT

    Positive delta_t (heating a constrained member) gives a positive
    (compressive, by convention here) stress magnitude.

    The elastic modulus must be positive; the coefficient and temperature
    change may be negative but must be finite.
    """
    _require_size_and_finite("elastic_modulus", elastic_modulus,
                             expansion_coeff=expansion_coeff, delta_t=delta_t)
    return elastic_modulus * expansion_coeff * delta_t


# ---------------------------------------------------------------------
# Ideal gas law: P*V = n*R*T
# ---------------------------------------------------------------------

R_UNIVERSAL = 8.314462618  # J / (mol*K)


def _require_positive(**values: float) -> None:
    """Raise ValueError unless every value is a finite number greater than zero.

    Absolute pressure, volume, amount of gas and absolute temperature are all
    strictly positive, so a zero or negative input (often a temperature left
    in degrees Celsius) is a mistake, not a valid state.
    """
    for name, value in values.items():
        if not math.isfinite(value) or value <= 0:
            hint = ""
            if name == "temperature_k":
                hint = " Convert Celsius to kelvin first (T + 273.15)."
            raise ValueError(f"{name} must be a positive, finite number, got {value!r}.{hint}")


def ideal_gas_pressure(volume: float, moles: float, temperature_k: float) -> float:
    """Solve for pressure (Pa) given volume (m^3), moles (mol), T (K)."""
    _require_positive(volume=volume, moles=moles, temperature_k=temperature_k)
    return moles * R_UNIVERSAL * temperature_k / volume


def ideal_gas_volume(pressure: float, moles: float, temperature_k: float) -> float:
    """Solve for volume (m^3) given pressure (Pa), moles (mol), T (K)."""
    _require_positive(pressure=pressure, moles=moles, temperature_k=temperature_k)
    return moles * R_UNIVERSAL * temperature_k / pressure


def ideal_gas_temperature(pressure: float, volume: float, moles: float) -> float:
    """Solve for temperature (K) given pressure (Pa), volume (m^3), moles (mol)."""
    _require_positive(pressure=pressure, volume=volume, moles=moles)
    return pressure * volume / (moles * R_UNIVERSAL)


def ideal_gas_moles(pressure: float, volume: float, temperature_k: float) -> float:
    """Solve for moles given pressure (Pa), volume (m^3), T (K)."""
    _require_positive(pressure=pressure, volume=volume, temperature_k=temperature_k)
    return pressure * volume / (R_UNIVERSAL * temperature_k)


# ---------------------------------------------------------------------
# Heat transfer (steady state, simple 1D cases)
# ---------------------------------------------------------------------

def _require_finite_delta_t(delta_t: float) -> None:
    """Raise ValueError if the temperature difference is NaN or infinite.

    A negative difference is fine (heat flows the other way), but a NaN
    would otherwise come back as a NaN heat rate with no hint why.
    """
    if not math.isfinite(delta_t):
        raise ValueError(f"delta_t must be a finite number, got {delta_t!r}.")


def conduction_heat_transfer(thermal_conductivity: float, area: float,
                              delta_t: float, thickness: float) -> float:
    """
    Steady-state 1D conduction (Fourier's law):
    Q = k * A * dT / L

    thermal_conductivity: W/(m*K)
    area: cross sectional area normal to heat flow (m^2)
    delta_t: temperature difference across the thickness (K)
    thickness: material thickness in the direction of heat flow (m)
    Returns heat transfer rate Q in watts.
    """
    _require_positive(thermal_conductivity=thermal_conductivity, area=area,
                      thickness=thickness)
    _require_finite_delta_t(delta_t)
    return thermal_conductivity * area * delta_t / thickness


def convection_heat_transfer(convection_coeff: float, area: float, delta_t: float) -> float:
    """
    Newton's law of cooling: Q = h * A * dT

    convection_coeff: convective heat transfer coefficient (W/(m^2*K))
    area: surface area exposed to the fluid (m^2)
    delta_t: temperature difference between surface and fluid (K)
    Returns heat transfer rate Q in watts.
    """
    _require_positive(convection_coeff=convection_coeff, area=area)
    _require_finite_delta_t(delta_t)
    return convection_coeff * area * delta_t


def thermal_resistance_conduction(thickness: float, thermal_conductivity: float, area: float) -> float:
    """Conduction thermal resistance, R = L / (k * A), in K/W."""
    _require_positive(thickness=thickness, thermal_conductivity=thermal_conductivity, area=area)
    return thickness / (thermal_conductivity * area)


def thermal_resistance_convection(convection_coeff: float, area: float) -> float:
    """Convection thermal resistance, R = 1 / (h * A), in K/W."""
    _require_positive(convection_coeff=convection_coeff, area=area)
    return 1.0 / (convection_coeff * area)

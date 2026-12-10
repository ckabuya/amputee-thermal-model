"""
Core thermal model package.

This package contains the physics-based ODE model for residual limb
temperature dynamics in prosthetic sockets.
"""

from .model import SubjectSpec, ThermalSimulator, create_default_simulator
from .parameters import (
                         DEFAULT_ACTIVITY,
                         LINER_LIBRARY,
                         MATERIAL_PROPERTIES,
                         ActivityProfile,
                         Geometry,
                         LinerSpec,
                         ThermalParameters,
)
from .solver import (
                         SimulationResult,
                         ThermalConductances,
                         ThermalState,
                         compute_conductances,
                         create_ode_system,
                         simulate_subject,
)

__all__ = [
    # Parameters
    "ThermalParameters",
    "Geometry",
    "LinerSpec",
    "LINER_LIBRARY",
    "MATERIAL_PROPERTIES",
    "ActivityProfile",
    "DEFAULT_ACTIVITY",
    # Solver
    "SimulationResult",
    "ThermalState",
    "ThermalConductances",
    "simulate_subject",
    "compute_conductances",
    "create_ode_system",
    # Model
    "ThermalSimulator",
    "SubjectSpec",
    "create_default_simulator",
]

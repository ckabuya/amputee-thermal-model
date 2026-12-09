"""
Core thermal model package.

This package contains the physics-based ODE model for residual limb
temperature dynamics in prosthetic sockets.
"""

from .parameters import (
    ThermalParameters,
    Geometry,
    LinerSpec,
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    DEFAULT_ACTIVITY,
)
from .solver import (
    SimulationResult,
    ThermalState,
    ThermalConductances,
    simulate_subject,
    compute_conductances,
    create_ode_system,
)
from .model import (
    ThermalSimulator,
    SubjectSpec,
    create_default_simulator,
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
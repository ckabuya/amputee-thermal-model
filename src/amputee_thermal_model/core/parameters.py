"""
Core thermal model parameters and data classes.

This module defines the physical parameters for the lumped-parameter thermal model
of a transtibial residual limb in a prosthetic socket.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional
import numpy as np


@dataclass(frozen=True)
class LinerSpec:
    """Specification for a prosthetic liner material."""
    name: str
    k: float                    # Thermal conductivity (W/m·K)
    rho: float                  # Density (kg/m³)
    cp: float                   # Specific heat (J/kg·K)
    thickness_m: float          # Nominal liner wall thickness (m)
    moisture_escape_factor: float  # [0, 1] how readily moisture escapes/evaporates


LINER_LIBRARY: Dict[str, LinerSpec] = {
    "silicone_standard": LinerSpec(
        name="silicone_standard",
        k=0.16,
        rho=1120.0,
        cp=1350.0,
        thickness_m=0.006,
        moisture_escape_factor=0.10,
    ),
    "polyurethane_gel": LinerSpec(
        name="polyurethane_gel",
        k=0.14,
        rho=1080.0,
        cp=1450.0,
        thickness_m=0.007,
        moisture_escape_factor=0.12,
    ),
    "tpe_cushion": LinerSpec(
        name="tpe_cushion",
        k=0.18,
        rho=960.0,
        cp=1600.0,
        thickness_m=0.008,
        moisture_escape_factor=0.14,
    ),
    "pelite_foam_fabric": LinerSpec(
        name="pelite_foam_fabric",
        k=0.085,
        rho=350.0,
        cp=1300.0,
        thickness_m=0.009,
        moisture_escape_factor=0.30,
    ),
}


@dataclass
class MaterialProperties:
    """Thermal properties of a material layer."""
    k: float        # Thermal conductivity (W/m·K)
    rho: float      # Density (kg/m³)
    cp: float       # Specific heat (J/kg·K)


# Standard tissue/material properties from literature
MATERIAL_PROPERTIES = {
    "muscle": MaterialProperties(k=0.50, rho=1060.0, cp=3600.0),
    "skin": MaterialProperties(k=0.42, rho=1100.0, cp=3500.0),
    "socket": MaterialProperties(k=0.15, rho=1500.0, cp=1200.0),
    "blood": MaterialProperties(k=0.50, rho=1050.0, cp=3600.0),
}


@dataclass
class Geometry:
    """Geometric parameters for the residual limb model."""
    length: float = 0.14              # Residual limb segment length (m)
    r_muscle_out: float = 0.040       # Outer radius of muscle layer at proximal end (m)
    skin_thickness: float = 0.005     # Skin/subcutaneous thickness (m)
    socket_thickness: float = 0.004   # Socket wall thickness (m)
    r_liner_out: float = 0.046        # Outer radius of liner at proximal end (m) - default 6mm liner
    # Frustum/tapered geometry
    distal_taper_ratio: float = 1.0   # Ratio of distal/proximal radius (1.0 = cylinder, <1.0 = tapered)
    # For 2-segment axial model
    use_axial_segments: bool = False  # If True, split into proximal/distal segments

    @property
    def r_skin_out(self) -> float:
        return self.r_muscle_out + self.skin_thickness

    @property
    def r_socket_out(self) -> float:
        return self.r_liner_out + self.socket_thickness

    @property
    def r_muscle_out_distal(self) -> float:
        return self.r_muscle_out * self.distal_taper_ratio

    @property
    def r_skin_out_distal(self) -> float:
        return self.r_skin_out * self.distal_taper_ratio

    @property
    def r_liner_out_distal(self) -> float:
        return self.r_liner_out * self.distal_taper_ratio

    @property
    def r_socket_out_distal(self) -> float:
        return self.r_socket_out * self.distal_taper_ratio


@dataclass
class ThermalParameters:
    """Thermal and physiological parameters for simulation."""
    # Heat generation (W/m³)
    q_basal_muscle_vol: float = 700.0
    q_walk_muscle_vol: float = 2800.0
    q_basal_skin_vol: float = 360.0

    # Blood perfusion (1/s)
    perfusion_muscle: float = 0.0005
    perfusion_skin: float = 0.0004
    perfusion_scale: float = 1.0      # <1.0 for diabetic/vascular reduced perfusion
    t_core: float = 37.0              # Core arterial blood temperature (°C)
    t_arterial: float = 35.0          # Peripheral arterial temperature after counter-current cooling (°C)

    # Localized pathology
    hotspot_heat_w: float = 0.0       # Extra localized heat (W)
    localized_fraction: float = 0.15  # Fraction of circumference in localized zone
    loc_gap_resistance: float = 0.0   # Extra interface resistance at localized zone (K/W)
    loc_moisture_boost: float = 1.0   # >1.0 for wound exudate / altered local moisture
    k_skin_loc: float = 0.36          # Localized skin conductivity (W/m·K)
    lateral_conductance_s: float = 0.04  # W/K lateral coupling between zones

    # Interface
    interface_gap_resistance: float = 0.0  # Liner-socket air-gap resistance for poor fit (m^2*K/W, = gap_m / k_air)

    # Ambient & moisture
    t_ambient: float = 25.0           # Ambient temperature (°C)
    rh: float = 0.50                  # Relative humidity [0, 1]
    h_base: float = 6.0               # Base convective coefficient (W/m²·K)
    h_walk_scale: float = 2.0         # Multiplier during walking
    emissivity: float = 0.88          # Surface emissivity
    sweat_onset_skin_c: float = 35.0  # Skin temp threshold for sweating (°C)
    max_sweat_flux_w_m2: float = 200.0  # Max evaporative flux (W/m²)
    liner_seal_factor: float = 0.05   # Moisture escape factor for sealed liner

    # Socket doffing
    doffing_active: bool = False      # Whether socket is doffed
    doffing_start_min: float = 20.0   # When doffing starts
    doffing_duration_min: float = 5.0 # How long socket is off

    # Numerical
    rtol: float = 1e-6
    atol: float = 1e-8
    max_step: float = 30.0            # Max solver step (s)


@dataclass
class ActivityProfile:
    """Defines the activity schedule for simulation."""
    # Time points (minutes) and activity levels [0, 1]
    times_min: np.ndarray = field(default_factory=lambda: np.array([0, 10, 20, 35]))
    activities: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0, 1.0, 0.0]))

    def __post_init__(self):
        self.times_sec = self.times_min * 60.0

    def activity_at(self, t_sec: float) -> float:
        """Get activity level at time t (seconds) via linear interpolation."""
        return float(np.interp(t_sec, self.times_sec, self.activities))

    @classmethod
    def rest_walk_rest(cls, rest1_min: float = 10, walk_min: float = 10, rest2_min: float = 15) -> "ActivityProfile":
        """Create standard rest-walk-rest protocol."""
        times = np.array([0, rest1_min, rest1_min + walk_min, rest1_min + walk_min + rest2_min])
        activities = np.array([0.0, 0.0, 1.0, 0.0])
        return cls(times_min=times, activities=activities)

    @classmethod
    def continuous_walk(cls, duration_min: float = 30) -> "ActivityProfile":
        """Continuous walking protocol."""
        times = np.array([0, duration_min])
        activities = np.array([1.0, 1.0])
        return cls(times_min=times, activities=activities)

    @classmethod
    def intermittent(cls, n_bouts: int = 3, walk_min: float = 5, rest_min: float = 5) -> "ActivityProfile":
        """Intermittent walk-rest protocol."""
        times = [0.0]
        activities = [0.0]
        t = 0.0
        for i in range(n_bouts):
            t += rest_min
            times.append(t)
            activities.append(0.0)
            t += walk_min
            times.append(t)
            activities.append(1.0)
        return cls(times_min=np.array(times), activities=np.array(activities))

    @classmethod
    def socket_doffing(cls, walk_min: float = 10, doff_min: float = 5, 
                       post_doff_min: float = 10) -> "ActivityProfile":
        """Protocol with socket doffing: walk -> doff (rest) -> walk.
        
        Args:
            walk_min: Initial walking duration
            doff_min: Duration of socket doffing (rest with enhanced cooling)
            post_doff_min: Walking after re-donning
        """
        times = np.array([0, walk_min, walk_min + doff_min, walk_min + doff_min + post_doff_min])
        activities = np.array([0.0, 1.0, 0.0, 1.0])  # rest -> walk -> doff -> walk
        return cls(times_min=times, activities=activities)


DEFAULT_ACTIVITY = ActivityProfile.rest_walk_rest()
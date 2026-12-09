"""
ODE solver for the thermal model.

Implements the 4-node (or 6-node with localized pathology) concentric cylinder
thermal model using scipy.integrate.solve_ivp.
"""

import numpy as np
from dataclasses import dataclass
from typing import Tuple, Optional, Callable
from scipy.integrate import solve_ivp

from .parameters import (
    ThermalParameters,
    Geometry,
    LinerSpec,
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    DEFAULT_ACTIVITY,
)


@dataclass
class ThermalState:
    """Temperature state of all nodes."""
    T_muscle: float
    T_skin_intact: float
    T_liner_intact: float
    T_socket: float
    T_skin_localized: Optional[float] = None
    T_liner_localized: Optional[float] = None

    def to_array(self) -> np.ndarray:
        """Convert to array for ODE solver."""
        if self.T_skin_localized is not None:
            return np.array([
                self.T_muscle,
                self.T_skin_intact,
                self.T_skin_localized,
                self.T_liner_intact,
                self.T_liner_localized,
                self.T_socket,
            ])
        else:
            return np.array([
                self.T_muscle,
                self.T_skin_intact,
                self.T_liner_intact,
                self.T_socket,
            ])

    @classmethod
    def from_array(cls, arr: np.ndarray, has_localized: bool = False) -> "ThermalState":
        """Create from array."""
        if has_localized:
            return cls(
                T_muscle=arr[0],
                T_skin_intact=arr[1],
                T_skin_localized=arr[2],
                T_liner_intact=arr[3],
                T_liner_localized=arr[4],
                T_socket=arr[5],
            )
        else:
            return cls(
                T_muscle=arr[0],
                T_skin_intact=arr[1],
                T_liner_intact=arr[2],
                T_socket=arr[3],
            )

    @property
    def has_localized(self) -> bool:
        return self.T_skin_localized is not None


@dataclass
class ThermalConductances:
    """Precomputed thermal conductances between nodes."""
    G_ms: float          # Muscle -> Skin (intact)
    G_ms_loc: float      # Muscle -> Skin (localized)
    G_sl_intact: float   # Skin intact -> Liner intact
    G_sl_loc: float      # Skin localized -> Liner localized
    G_lk_intact: float   # Liner intact -> Socket
    G_lk_loc: float      # Liner localized -> Socket
    G_lat_s: float       # Lateral skin (intact <-> localized)
    G_lat_l: float       # Lateral liner (intact <-> localized)
    A_out: float         # Outer socket surface area (m²)
    V_muscle: float      # Muscle volume (m³)
    V_skin_intact: float # Skin intact volume (m³)
    V_skin_loc: float    # Skin localized volume (m³)
    V_liner_intact: float
    V_liner_loc: float
    V_socket: float

    @property
    def C_muscle(self) -> float:
        return self.V_muscle * MATERIAL_PROPERTIES["muscle"].rho * MATERIAL_PROPERTIES["muscle"].cp

    @property
    def C_skin_intact(self) -> float:
        return self.V_skin_intact * MATERIAL_PROPERTIES["skin"].rho * MATERIAL_PROPERTIES["skin"].cp

    @property
    def C_skin_loc(self) -> float:
        return self.V_skin_loc * MATERIAL_PROPERTIES["skin"].rho * MATERIAL_PROPERTIES["skin"].cp

    @property
    def C_liner_intact(self) -> float:
        # Liner properties will be set per simulation
        return self.V_liner_intact * 1120.0 * 1350.0  # Default silicone

    @property
    def C_liner_loc(self) -> float:
        return self.V_liner_loc * 1120.0 * 1350.0

    @property
    def C_socket(self) -> float:
        return self.V_socket * MATERIAL_PROPERTIES["socket"].rho * MATERIAL_PROPERTIES["socket"].cp


def compute_conductances(
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
) -> ThermalConductances:
    """Compute all thermal conductances and capacitances for the model."""
    L = geometry.length
    alpha = params.localized_fraction

    # Radii
    r_m = geometry.r_muscle_out
    r_s = geometry.r_skin_out
    r_l = geometry.r_liner_out
    r_k = geometry.r_socket_out

    # Volumes
    V_muscle = np.pi * r_m**2 * L
    V_skin_total = np.pi * (r_s**2 - r_m**2) * L
    V_liner_total = np.pi * (r_l**2 - r_s**2) * L
    V_socket = np.pi * (r_k**2 - r_l**2) * L

    V_skin_intact = (1 - alpha) * V_skin_total
    V_skin_loc = alpha * V_skin_total
    V_liner_intact = (1 - alpha) * V_liner_total
    V_liner_loc = alpha * V_liner_total

    # Conductances (radial, cylindrical)
    # G = 2πkL / ln(r_out/r_in)
    k_muscle = MATERIAL_PROPERTIES["muscle"].k
    k_skin_intact = MATERIAL_PROPERTIES["skin"].k
    k_skin_loc = params.k_skin_loc
    k_liner = liner.k
    k_socket = MATERIAL_PROPERTIES["socket"].k

    # Muscle -> Skin (shared muscle, split skin)
    G_ms = 2 * np.pi * k_muscle * L / np.log(r_s / r_m) * (1 - alpha)
    G_ms_loc = 2 * np.pi * k_muscle * L / np.log(r_s / r_m) * alpha

    # Skin -> Liner
    R_sl_intact = np.log(r_l / r_s) / (2 * np.pi * k_skin_intact * L * (1 - alpha))
    R_sl_loc = np.log(r_l / r_s) / (2 * np.pi * k_skin_loc * L * alpha)
    if params.loc_gap_resistance > 0:
        R_sl_loc += params.loc_gap_resistance / (alpha * 2 * np.pi * r_s * L)
    G_sl_intact = 1 / R_sl_intact if R_sl_intact > 0 else 1e10
    G_sl_loc = 1 / R_sl_loc if R_sl_loc > 0 else 1e10

    # Liner -> Socket
    R_lk_intact = np.log(r_k / r_l) / (2 * np.pi * k_liner * L * (1 - alpha))
    R_lk_loc = np.log(r_k / r_l) / (2 * np.pi * k_liner * L * alpha)
    G_lk_intact = 1 / R_lk_intact if R_lk_intact > 0 else 1e10
    G_lk_loc = 1 / R_lk_loc if R_lk_loc > 0 else 1e10

    # Lateral conductances (between intact and localized zones)
    # Approximate as conductance across interface area
    # Cross-sectional area at skin-liner interface
    A_lat_s = alpha * (1 - alpha) * 2 * np.pi * r_s * L  # Approximate interface area
    ell_lat = np.pi * r_s * alpha  # Characteristic distance
    k_eff_lat = (k_skin_intact + k_skin_loc) / 2
    G_lat_s = k_eff_lat * A_lat_s / ell_lat if ell_lat > 0 else 0.0

    # Scale by parameter
    G_lat_s *= params.lateral_conductance_s / 0.04  # Normalize to default

    # Liner lateral (similar)
    A_lat_l = alpha * (1 - alpha) * 2 * np.pi * r_l * L
    ell_lat_l = np.pi * r_l * alpha
    k_eff_lat_l = liner.k
    G_lat_l = k_eff_lat_l * A_lat_l / ell_lat_l if ell_lat_l > 0 else 0.0
    G_lat_l *= params.lateral_conductance_s / 0.04

    # Outer surface area
    A_out = 2 * np.pi * r_k * L

    return ThermalConductances(
        G_ms=G_ms,
        G_ms_loc=G_ms_loc,
        G_sl_intact=G_sl_intact,
        G_sl_loc=G_sl_loc,
        G_lk_intact=G_lk_intact,
        G_lk_loc=G_lk_loc,
        G_lat_s=G_lat_s,
        G_lat_l=G_lat_l,
        A_out=A_out,
        V_muscle=V_muscle,
        V_skin_intact=V_skin_intact,
        V_skin_loc=V_skin_loc,
        V_liner_intact=V_liner_intact,
        V_liner_loc=V_liner_loc,
        V_socket=V_socket,
    )


def perfusion_heat_rate(
    T_tissue: float,
    perfusion: float,
    V: float,
    params: ThermalParameters,
) -> float:
    """Pennes perfusion heat transfer rate (W)."""
    rho_b = MATERIAL_PROPERTIES["blood"].rho
    cp_b = MATERIAL_PROPERTIES["blood"].cp
    omega = perfusion * params.perfusion_scale
    return omega * rho_b * cp_b * V * (params.t_core - T_tissue)


def metabolic_heat_rate(
    activity: float,
    params: ThermalParameters,
    V_muscle: float,
    V_skin: float,
) -> Tuple[float, float]:
    """Metabolic heat generation rates for muscle and skin (W)."""
    q_muscle = params.q_basal_muscle_vol + activity * params.q_walk_muscle_vol
    q_skin = params.q_basal_skin_vol
    return q_muscle * V_muscle, q_skin * V_skin


def evaporative_cooling(
    T_skin: float,
    activity: float,
    params: ThermalParameters,
    A_skin: float,
    moisture_factor: float = 1.0,
) -> float:
    """Evaporative cooling rate (W) with humidity attenuation."""
    if T_skin < params.sweat_onset_skin_c:
        return 0.0

    # Sweat generation increases with temperature and activity
    temp_drive = (T_skin - params.sweat_onset_skin_c) / 5.0  # Normalized
    activity_drive = 0.5 + 0.5 * activity
    sweat_rate = params.max_sweat_flux_w_m2 * temp_drive * activity_drive

    # Humidity attenuation: (1 - RH) * seal_factor
    humidity_attenuation = (1.0 - params.rh) * params.liner_seal_factor * moisture_factor

    return sweat_rate * A_skin * humidity_attenuation


def ambient_heat_loss(
    T_socket: float,
    params: ThermalParameters,
    A_out: float,
    activity: float,
) -> float:
    """Total ambient heat loss (convection + radiation) from socket (W)."""
    h = params.h_base * (1.0 + activity * (params.h_walk_scale - 1.0))

    # Convective
    Q_conv = h * A_out * (T_socket - params.t_ambient)

    # Radiative (temperatures in Kelvin)
    T_k = T_socket + 273.15
    T_inf = params.t_ambient + 273.15
    sigma = 5.670374419e-8
    Q_rad = params.emissivity * sigma * A_out * (T_k**4 - T_inf**4)

    return Q_conv + Q_rad


def create_ode_system(
    conductances: ThermalConductances,
    liner: LinerSpec,
    params: ThermalParameters,
    activity_fn: Callable[[float], float],
    has_localized: bool = True,
):
    """Create the ODE system function for solve_ivp."""

    # Update capacitances with actual liner properties
    C_liner_intact = conductances.V_liner_intact * liner.rho * liner.cp
    C_liner_loc = conductances.V_liner_loc * liner.rho * liner.cp
    C_socket = conductances.V_socket * MATERIAL_PROPERTIES["socket"].rho * MATERIAL_PROPERTIES["socket"].cp
    C_muscle = conductances.V_muscle * MATERIAL_PROPERTIES["muscle"].rho * MATERIAL_PROPERTIES["muscle"].cp
    C_skin_intact = conductances.V_skin_intact * MATERIAL_PROPERTIES["skin"].rho * MATERIAL_PROPERTIES["skin"].cp
    C_skin_loc = conductances.V_skin_loc * MATERIAL_PROPERTIES["skin"].rho * MATERIAL_PROPERTIES["skin"].cp

    # Extract length from conductances (approximate from muscle volume and radius)
    L = conductances.V_muscle / (np.pi * 0.04**2)  # Approximate using default r_muscle_out

    # Skin surface areas for evaporation (cylindrical surface area at r_skin_out)
    r_skin_out = 0.04 + 0.005  # Approximate default
    A_skin_total = 2 * np.pi * r_skin_out * L
    A_skin_intact = (1 - params.localized_fraction) * A_skin_total
    A_skin_loc = params.localized_fraction * A_skin_total

    def ode_system(t: float, y: np.ndarray) -> np.ndarray:
        activity = activity_fn(t)

        if has_localized:
            T_m, T_si, T_sl, T_li, T_ll, T_k = y
        else:
            T_m, T_si, T_li, T_k = y
            T_sl = T_si
            T_ll = T_li

        # Metabolic heat
        Q_muscle, Q_skin = metabolic_heat_rate(
            activity, params, conductances.V_muscle, conductances.V_skin_intact + conductances.V_skin_loc
        )
        Q_muscle_loc = Q_muscle * params.localized_fraction
        Q_muscle_intact = Q_muscle * (1 - params.localized_fraction)
        Q_skin_intact = Q_skin * (1 - params.localized_fraction)
        Q_skin_loc = Q_skin * params.localized_fraction + params.hotspot_heat_w

        # Perfusion
        Q_perf_m = perfusion_heat_rate(T_m, params.perfusion_muscle, conductances.V_muscle, params)
        Q_perf_si = perfusion_heat_rate(T_si, params.perfusion_skin, conductances.V_skin_intact, params)
        Q_perf_sl = perfusion_heat_rate(T_sl, params.perfusion_skin, conductances.V_skin_loc, params)

        # Evaporative cooling (only on skin)
        A_skin_total = 2 * np.pi * r_skin_out * L  # Use precomputed r_skin_out
        A_skin_intact = (1 - params.localized_fraction) * A_skin_total
        A_skin_loc = params.localized_fraction * A_skin_total

        Q_evap_si = evaporative_cooling(T_si, activity, params, A_skin_intact, moisture_factor=1.0)
        Q_evap_sl = evaporative_cooling(T_sl, activity, params, A_skin_loc, moisture_factor=params.loc_moisture_boost)

        # Ambient loss
        Q_amb = ambient_heat_loss(T_k, params, conductances.A_out, activity)

        # ODEs
        dT_m = (Q_muscle + Q_perf_m + conductances.G_ms * (T_si - T_m) + conductances.G_ms_loc * (T_sl - T_m)) / C_muscle

        dT_si = (Q_skin_intact + Q_perf_si + conductances.G_ms * (T_m - T_si) + conductances.G_sl_intact * (T_li - T_si) - Q_evap_si + conductances.G_lat_s * (T_sl - T_si)) / C_skin_intact

        dT_sl = (Q_skin_loc + Q_perf_sl + conductances.G_ms_loc * (T_m - T_sl) + conductances.G_sl_loc * (T_ll - T_sl) - Q_evap_sl + conductances.G_lat_s * (T_si - T_sl)) / C_skin_loc

        dT_li = (conductances.G_sl_intact * (T_si - T_li) + conductances.G_lk_intact * (T_k - T_li) + conductances.G_lat_l * (T_ll - T_li)) / C_liner_intact

        dT_ll = (conductances.G_sl_loc * (T_sl - T_ll) + conductances.G_lk_loc * (T_k - T_ll) + conductances.G_lat_l * (T_li - T_ll)) / C_liner_loc

        dT_k = (conductances.G_lk_intact * (T_li - T_k) + conductances.G_lk_loc * (T_ll - T_k) - Q_amb) / C_socket

        if has_localized:
            return np.array([dT_m, dT_si, dT_sl, dT_li, dT_ll, dT_k])
        else:
            return np.array([dT_m, dT_si, dT_li, dT_k])

    return ode_system


@dataclass
class SimulationResult:
    """Results from a thermal simulation."""
    time_sec: np.ndarray
    time_min: np.ndarray
    T_muscle: np.ndarray
    T_skin_intact: np.ndarray
    T_skin_localized: np.ndarray
    T_liner_intact: np.ndarray
    T_liner_localized: np.ndarray
    T_socket: np.ndarray
    activity: np.ndarray
    has_localized: bool

    def mean_skin(self) -> np.ndarray:
        """Area-weighted mean skin temperature."""
        if self.has_localized:
            alpha = 0.15  # Default, should be passed
            return (1 - alpha) * self.T_skin_intact + alpha * self.T_skin_localized
        return self.T_skin_intact

    def mean_liner(self) -> np.ndarray:
        """Area-weighted mean liner temperature."""
        if self.has_localized:
            alpha = 0.15
            return (1 - alpha) * self.T_liner_intact + alpha * self.T_liner_localized
        return self.T_liner_intact

    def hotspot_diff(self) -> np.ndarray:
        """Localized minus intact skin temperature difference."""
        if self.has_localized:
            return self.T_skin_localized - self.T_skin_intact
        return np.zeros_like(self.T_skin_intact)

    def skin_liner_grad(self) -> np.ndarray:
        """Mean skin minus mean liner temperature."""
        return self.mean_skin() - self.mean_liner()


def simulate_subject(
    subject_id: str,
    condition: str,
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
    activity: ActivityProfile = DEFAULT_ACTIVITY,
    t_span: Tuple[float, float] = (0, 35 * 60),
    t_eval: Optional[np.ndarray] = None,
    initial_temp: float = 32.5,
    has_localized: bool = True,
) -> SimulationResult:
    """Run thermal simulation for a single subject."""
    # Update geometry with liner thickness
    geometry.r_liner_out = geometry.r_skin_out + liner.thickness_m
    # r_socket_out is a computed property based on r_liner_out + socket_thickness

    # Compute conductances
    conductances = compute_conductances(geometry, liner, params)

    # Create ODE system
    ode_fn = create_ode_system(conductances, liner, params, activity.activity_at, has_localized)

    # Initial conditions
    if has_localized:
        y0 = np.array([initial_temp] * 6)
    else:
        y0 = np.array([initial_temp] * 4)

    # Time evaluation points
    if t_eval is None:
        t_eval = np.linspace(t_span[0], t_span[1], 200)

    # Solve
    sol = solve_ivp(
        ode_fn,
        t_span,
        y0,
        t_eval=t_eval,
        method='RK45',
        rtol=params.rtol,
        atol=params.atol,
        max_step=params.max_step,
    )

    if not sol.success:
        raise RuntimeError(f"Integration failed for {subject_id}: {sol.message}")

    # Extract results
    if has_localized:
        T_m, T_si, T_sl, T_li, T_ll, T_k = sol.y
    else:
        T_m, T_si, T_li, T_k = sol.y
        T_sl = T_si
        T_ll = T_li

    # Activity at each time point
    act = np.array([activity.activity_at(t) for t in sol.t])

    return SimulationResult(
        time_sec=sol.t,
        time_min=sol.t / 60.0,
        T_muscle=T_m,
        T_skin_intact=T_si,
        T_skin_localized=T_sl,
        T_liner_intact=T_li,
        T_liner_localized=T_ll,
        T_socket=T_k,
        activity=act,
        has_localized=has_localized,
    )
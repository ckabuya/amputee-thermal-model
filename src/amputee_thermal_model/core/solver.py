"""
ODE solver for the thermal model.

Implements the 4-node (or 6-node with localized pathology) concentric cylinder
thermal model using scipy.integrate.solve_ivp.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.integrate import solve_ivp

from .parameters import (
    DEFAULT_ACTIVITY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    LinerSpec,
    ThermalParameters,
)


@dataclass
class ThermalState:
    """Temperature state of all nodes."""

    T_muscle: float
    T_skin_intact: float
    T_liner_intact: float
    T_socket: float
    T_skin_localized: float | None = None
    T_liner_localized: float | None = None

    def to_array(self) -> np.ndarray:
        """Convert to array for ODE solver."""
        if self.T_skin_localized is not None:
            return np.array(
                [
                    self.T_muscle,
                    self.T_skin_intact,
                    self.T_skin_localized,
                    self.T_liner_intact,
                    self.T_liner_localized,
                    self.T_socket,
                ]
            )
        else:
            return np.array(
                [
                    self.T_muscle,
                    self.T_skin_intact,
                    self.T_liner_intact,
                    self.T_socket,
                ]
            )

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

    G_ms: float  # Muscle -> Skin (intact)
    G_ms_loc: float  # Muscle -> Skin (localized)
    G_sl_intact: float  # Skin intact -> Liner intact
    G_sl_loc: float  # Skin localized -> Liner localized
    G_lk_intact: float  # Liner intact -> Socket
    G_lk_loc: float  # Liner localized -> Socket
    G_lat_s: float  # Lateral skin (intact <-> localized)
    G_lat_l: float  # Lateral liner (intact <-> localized)
    A_out: float  # Outer socket surface area (m²)
    V_muscle: float  # Muscle volume (m³)
    V_skin_intact: float  # Skin intact volume (m³)
    V_skin_loc: float  # Skin localized volume (m³)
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
    taper = geometry.distal_taper_ratio if hasattr(geometry, "distal_taper_ratio") else 1.0

    # Radii (proximal)
    r_m_p = geometry.r_muscle_out
    r_s_p = geometry.r_skin_out
    r_l_p = geometry.r_liner_out
    r_k_p = geometry.r_socket_out

    # Radii (distal)
    r_m_d = r_m_p * taper
    r_s_d = r_s_p * taper
    r_l_d = r_l_p * taper
    r_k_d = r_k_p * taper

    # Average radii for frustum calculations
    r_m = (r_m_p + r_m_d) / 2
    r_s = (r_s_p + r_s_d) / 2
    r_l = (r_l_p + r_l_d) / 2
    r_k = (r_k_p + r_k_d) / 2

    # Volumes (frustum formula: V = πh/3 * (R² + Rr + r²))
    V_muscle = np.pi * L / 3 * (r_m_p**2 + r_m_p * r_m_d + r_m_d**2)
    V_skin_total = (
        np.pi
        * L
        / 3
        * ((r_s_p**2 - r_m_p**2) + (r_s_p * r_s_d - r_m_p * r_m_d) + (r_s_d**2 - r_m_d**2))
    )
    V_liner_total = (
        np.pi
        * L
        / 3
        * ((r_l_p**2 - r_s_p**2) + (r_l_p * r_l_d - r_s_p * r_s_d) + (r_l_d**2 - r_s_d**2))
    )
    V_socket = (
        np.pi
        * L
        / 3
        * ((r_k_p**2 - r_l_p**2) + (r_k_p * r_k_d - r_l_p * r_l_d) + (r_k_d**2 - r_l_d**2))
    )

    V_skin_intact = (1 - alpha) * V_skin_total
    V_skin_loc = alpha * V_skin_total
    V_liner_intact = (1 - alpha) * V_liner_total
    V_liner_loc = alpha * V_liner_total

    # Conductances (radial, frustum)
    # G = 2πkL / ln(r_out/r_in) for cylinder, adjusted for taper
    k_muscle = MATERIAL_PROPERTIES["muscle"].k
    k_skin_intact = MATERIAL_PROPERTIES["skin"].k
    k_skin_loc = params.k_skin_loc
    k_liner = liner.k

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
    # Socket fit: an air gap between liner and socket adds an area-specific
    # contact resistance (m^2*K/W), e.g. gap_thickness / k_air.
    gap_r = getattr(params, "interface_gap_resistance", 0.0)
    if gap_r > 0:
        R_lk_intact += gap_r / ((1 - alpha) * 2 * np.pi * r_l * L)
        R_lk_loc += gap_r / (alpha * 2 * np.pi * r_l * L)
    G_lk_intact = 1 / R_lk_intact if R_lk_intact > 0 else 1e10
    G_lk_loc = 1 / R_lk_loc if R_lk_loc > 0 else 1e10

    # Lateral conductances (between intact and localized zones)
    A_lat_s = alpha * (1 - alpha) * 2 * np.pi * r_s * L
    ell_lat = np.pi * r_s * alpha
    k_eff_lat = (k_skin_intact + k_skin_loc) / 2
    G_lat_s = k_eff_lat * A_lat_s / ell_lat if ell_lat > 0 else 0.0
    G_lat_s *= params.lateral_conductance_s / 0.04

    # Liner lateral
    A_lat_l = alpha * (1 - alpha) * 2 * np.pi * r_l * L
    ell_lat_l = np.pi * r_l * alpha
    k_eff_lat_l = liner.k
    G_lat_l = k_eff_lat_l * A_lat_l / ell_lat_l if ell_lat_l > 0 else 0.0
    G_lat_l *= params.lateral_conductance_s / 0.04

    # Outer surface area (frustum lateral area)
    A_out = np.pi * (r_k_p + r_k_d) * np.sqrt((r_k_p - r_k_d) ** 2 + L**2)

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
    """Pennes perfusion heat transfer rate (W).

    Uses t_arterial (peripheral arterial temp ~35°C) instead of t_core (37°C)
    to account for counter-current heat exchange in the leg.
    When T_tissue < t_arterial, perfusion WARMS the tissue.
    When T_tissue > t_arterial, perfusion COOLS the tissue.
    """
    rho_b = MATERIAL_PROPERTIES["blood"].rho
    cp_b = MATERIAL_PROPERTIES["blood"].cp
    omega = perfusion * params.perfusion_scale
    return omega * rho_b * cp_b * V * (params.t_arterial - T_tissue)


def metabolic_heat_rate(
    activity: float,
    params: ThermalParameters,
    V_muscle: float,
    V_skin: float,
) -> tuple[float, float]:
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
    C_socket = (
        conductances.V_socket * MATERIAL_PROPERTIES["socket"].rho * MATERIAL_PROPERTIES["socket"].cp
    )
    C_muscle = (
        conductances.V_muscle * MATERIAL_PROPERTIES["muscle"].rho * MATERIAL_PROPERTIES["muscle"].cp
    )
    C_skin_intact = (
        conductances.V_skin_intact
        * MATERIAL_PROPERTIES["skin"].rho
        * MATERIAL_PROPERTIES["skin"].cp
    )
    C_skin_loc = (
        conductances.V_skin_loc * MATERIAL_PROPERTIES["skin"].rho * MATERIAL_PROPERTIES["skin"].cp
    )

    # Extract length from conductances (approximate from muscle volume and radius)
    L = conductances.V_muscle / (np.pi * 0.04**2)  # Approximate using default r_muscle_out

    # Skin surface areas for evaporation (cylindrical surface area at r_skin_out)
    r_skin_out = 0.04 + 0.005  # Approximate default
    A_skin_total = 2 * np.pi * r_skin_out * L
    (1 - params.localized_fraction) * A_skin_total
    params.localized_fraction * A_skin_total

    # Socket doffing time window (in seconds)
    doffing_active = getattr(params, "doffing_active", False)
    doffing_start_sec = getattr(params, "doffing_start_min", 20.0) * 60.0
    doffing_duration_sec = getattr(params, "doffing_duration_min", 5.0) * 60.0
    doffing_end_sec = doffing_start_sec + doffing_duration_sec

    # Moisture accumulation state
    moisture_accumulation = getattr(params, "moisture_accumulation", True)
    max_moisture_film_kg_m2 = 0.5  # Max sweat film before saturation (~0.5 mm water)

    def is_doffing(t: float) -> bool:
        return doffing_active and (doffing_start_sec <= t <= doffing_end_sec)

    def get_doffing_conductances(t: float):
        """Return modified conductances during socket doffing."""
        if is_doffing(t):
            # During doffing: socket and liner resistances -> 0, enhanced convection
            G_sl_intact = 1e10  # Very high conductance (no liner barrier)
            G_sl_loc = 1e10
            G_lk_intact = 1e10  # No socket barrier
            G_lk_loc = 1e10
            A_out_eff = conductances.A_out * 2.0  # Increased surface area for cooling
            h_mult = 3.0  # Enhanced convection during doffing
        else:
            G_sl_intact = conductances.G_sl_intact
            G_sl_loc = conductances.G_sl_loc
            G_lk_intact = conductances.G_lk_intact
            G_lk_loc = conductances.G_lk_loc
            A_out_eff = conductances.A_out
            h_mult = 1.0
        return G_sl_intact, G_sl_loc, G_lk_intact, G_lk_loc, A_out_eff, h_mult

    # Moisture film state (kg/m²) - initialized to zero
    M_film_intact = 0.0
    M_film_loc = 0.0

    def ode_system(t: float, y: np.ndarray) -> np.ndarray:
        nonlocal M_film_intact, M_film_loc
        activity = activity_fn(t)

        # Get doffing-modified conductances
        G_sl_intact, G_sl_loc, G_lk_intact, G_lk_loc, A_out_eff, h_mult = get_doffing_conductances(
            t
        )

        if has_localized:
            T_m, T_si, T_sl, T_li, T_ll, T_k = y
        else:
            T_m, T_si, T_li, T_k = y
            T_sl = T_si
            T_ll = T_li

        # Metabolic heat
        Q_muscle, Q_skin = metabolic_heat_rate(
            activity,
            params,
            conductances.V_muscle,
            conductances.V_skin_intact + conductances.V_skin_loc,
        )
        Q_muscle * params.localized_fraction
        Q_muscle * (1 - params.localized_fraction)
        Q_skin_intact = Q_skin * (1 - params.localized_fraction)
        Q_skin_loc = Q_skin * params.localized_fraction + params.hotspot_heat_w

        # Perfusion
        Q_perf_m = perfusion_heat_rate(T_m, params.perfusion_muscle, conductances.V_muscle, params)
        Q_perf_si = perfusion_heat_rate(
            T_si, params.perfusion_skin, conductances.V_skin_intact, params
        )
        Q_perf_sl = perfusion_heat_rate(
            T_sl, params.perfusion_skin, conductances.V_skin_loc, params
        )

        # Evaporative cooling with moisture accumulation
        A_skin_total = 2 * np.pi * r_skin_out * L
        A_skin_intact = (1 - params.localized_fraction) * A_skin_total
        A_skin_loc = params.localized_fraction * A_skin_total

        # Sweat generation rate (kg/m²/s)
        if T_si >= params.sweat_onset_skin_c:
            temp_drive = (T_si - params.sweat_onset_skin_c) / 5.0
            activity_drive = 0.5 + 0.5 * activity
            sweat_gen_rate = (
                params.max_sweat_flux_w_m2 * temp_drive * activity_drive / 2430000.0
            )  # Convert W to kg/s (latent heat ~2430 kJ/kg)
        else:
            sweat_gen_rate = 0.0

        # Moisture accumulation for intact zone
        if moisture_accumulation:
            # Sweat accumulates in liner microclimate
            sweat_gen_intact = sweat_gen_rate * A_skin_intact
            # Evaporation limited by humidity and film thickness
            evap_drive = max(
                0.0,
                (1.0 - params.rh)
                * params.liner_seal_factor
                * (1.0 - M_film_intact / max_moisture_film_kg_m2),
            )
            sweat_evap_intact = min(
                M_film_intact / 60.0, sweat_gen_intact * evap_drive
            )  # Max evap rate

            # Update moisture film
            M_film_intact += (sweat_gen_intact - sweat_evap_intact) * params.max_step
            M_film_intact = np.clip(M_film_intact, 0.0, max_moisture_film_kg_m2)

            # Evaporative cooling based on actual evaporation
            Q_evap_si = sweat_evap_intact * 2430000.0  # Convert kg/s to W
        else:
            Q_evap_si = evaporative_cooling(
                T_si, activity, params, A_skin_intact, moisture_factor=1.0
            )

        # Moisture accumulation for localized zone
        if moisture_accumulation:
            sweat_gen_loc = sweat_gen_rate * A_skin_loc * params.loc_moisture_boost
            evap_drive_loc = max(
                0.0,
                (1.0 - params.rh)
                * params.liner_seal_factor
                * (1.0 - M_film_loc / max_moisture_film_kg_m2),
            )
            sweat_evap_loc = min(M_film_loc / 60.0, sweat_gen_loc * evap_drive_loc)

            M_film_loc += (sweat_gen_loc - sweat_evap_loc) * params.max_step
            M_film_loc = np.clip(M_film_loc, 0.0, max_moisture_film_kg_m2)

            Q_evap_sl = sweat_evap_loc * 2430000.0
        else:
            Q_evap_sl = evaporative_cooling(
                T_sl, activity, params, A_skin_loc, moisture_factor=params.loc_moisture_boost
            )

        # Ambient loss (with doffing enhancement)
        if is_doffing(t):
            h_base_doff = params.h_base * h_mult * (1.0 + activity * (params.h_walk_scale - 1.0))
            T_k_kelvin = T_k + 273.15
            T_inf = params.t_ambient + 273.15
            sigma = 5.670374419e-8
            Q_conv = h_base_doff * A_out_eff * (T_k - params.t_ambient)
            Q_rad = params.emissivity * sigma * A_out_eff * (T_k_kelvin**4 - T_inf**4)
            Q_amb = Q_conv + Q_rad
        else:
            Q_amb = ambient_heat_loss(T_k, params, conductances.A_out, activity)

        # ODEs
        dT_m = (
            Q_muscle
            + Q_perf_m
            + conductances.G_ms * (T_si - T_m)
            + conductances.G_ms_loc * (T_sl - T_m)
        ) / C_muscle

        dT_si = (
            Q_skin_intact
            + Q_perf_si
            + conductances.G_ms * (T_m - T_si)
            + G_sl_intact * (T_li - T_si)
            - Q_evap_si
            + conductances.G_lat_s * (T_sl - T_si)
        ) / C_skin_intact

        dT_sl = (
            Q_skin_loc
            + Q_perf_sl
            + conductances.G_ms_loc * (T_m - T_sl)
            + G_sl_loc * (T_ll - T_sl)
            - Q_evap_sl
            + conductances.G_lat_s * (T_si - T_sl)
        ) / C_skin_loc

        dT_li = (
            G_sl_intact * (T_si - T_li)
            + G_lk_intact * (T_k - T_li)
            + conductances.G_lat_l * (T_ll - T_li)
        ) / C_liner_intact

        dT_ll = (
            G_sl_loc * (T_sl - T_ll)
            + G_lk_loc * (T_k - T_ll)
            + conductances.G_lat_l * (T_li - T_ll)
        ) / C_liner_loc

        dT_k = (G_lk_intact * (T_li - T_k) + G_lk_loc * (T_ll - T_k) - Q_amb) / C_socket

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
    t_span: tuple[float, float] = (0, 35 * 60),
    t_eval: np.ndarray | None = None,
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
        method="RK45",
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

"""
Core thermal model parameters and data classes.

This module defines the physical parameters for the lumped-parameter thermal model
of a transtibial residual limb in a prosthetic socket.
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class LinerSpec:
    """Specification for a prosthetic liner material."""

    name: str
    k: float  # Thermal conductivity (W/m·K)
    rho: float  # Density (kg/m³)
    cp: float  # Specific heat (J/kg·K)
    thickness_m: float  # Nominal liner wall thickness (m)
    # Vapour escape as a fraction of bare-skin evaporative conductance (v0.2.0
    # P1.1). Gel liners are near-impermeable; values are order-of-magnitude
    # estimates (see docs/changes/v0.2.0_physics_revision.md#p11).
    moisture_escape_factor: float


LINER_LIBRARY: dict[str, LinerSpec] = {
    "silicone_standard": LinerSpec(
        name="silicone_standard",
        k=0.16,
        rho=1120.0,
        cp=1350.0,
        thickness_m=0.006,
        moisture_escape_factor=0.002,
    ),
    "polyurethane_gel": LinerSpec(
        name="polyurethane_gel",
        k=0.14,
        rho=1080.0,
        cp=1450.0,
        thickness_m=0.007,
        moisture_escape_factor=0.002,
    ),
    "tpe_cushion": LinerSpec(
        name="tpe_cushion",
        k=0.18,
        rho=960.0,
        cp=1600.0,
        thickness_m=0.008,
        moisture_escape_factor=0.001,
    ),
    "pelite_foam_fabric": LinerSpec(
        name="pelite_foam_fabric",
        k=0.085,
        rho=350.0,
        cp=1300.0,
        thickness_m=0.009,
        moisture_escape_factor=0.05,
    ),
}


@dataclass
class MaterialProperties:
    """Thermal properties of a material layer."""

    k: float  # Thermal conductivity (W/m·K)
    rho: float  # Density (kg/m³)
    cp: float  # Specific heat (J/kg·K)


# Standard tissue/material properties from literature
MATERIAL_PROPERTIES = {
    "muscle": MaterialProperties(k=0.50, rho=1060.0, cp=3600.0),
    "skin": MaterialProperties(k=0.42, rho=1100.0, cp=3500.0),
    # Subcutaneous fat, used only when Geometry.fat_thickness > 0 (roadmap 2.1).
    # IT'IS Tissue Properties Database V5.0 means.
    "fat": MaterialProperties(k=0.211, rho=911.0, cp=2348.0),
    "socket": MaterialProperties(k=0.15, rho=1500.0, cp=1200.0),
    "blood": MaterialProperties(k=0.50, rho=1050.0, cp=3600.0),
}


DEFAULT_LINER_THICKNESS_M = 0.006


@dataclass
class Geometry:
    """Geometric parameters for the residual limb model."""

    length: float = 0.14  # Residual limb segment length (m)
    r_muscle_out: float = 0.040  # Outer radius of muscle layer at proximal end (m)
    skin_thickness: float = 0.005  # Skin/subcutaneous thickness (m)
    socket_thickness: float = 0.004  # Socket wall thickness (m)
    # Outer radius of liner at proximal end (m). None (default) derives it from
    # the skin radius plus a 6 mm liner. simulate_subject always recomputes it
    # from the LinerSpec actually used, on a copy of the geometry.
    # v0.1.x used a fixed 0.046 m, i.e. a 1 mm liner for the default skin radius.
    r_liner_out: float | None = None
    # Frustum/tapered geometry
    distal_taper_ratio: float = (
        1.0  # Ratio of distal/proximal radius (1.0 = cylinder, <1.0 = tapered)
    )
    # Reserved for a 2-segment axial model. Not implemented: True raises.
    use_axial_segments: bool = False
    # Subcutaneous fat layer between muscle and skin (m), roadmap 2.1. 0 (default)
    # keeps the five-layer network; > 0 adds a fat node, and the skin layer
    # moves out by this thickness (r_skin_out = r_muscle_out + fat + skin).
    fat_thickness: float = 0.0

    def __post_init__(self):
        if self.r_liner_out is None:
            self.r_liner_out = self.r_skin_out + DEFAULT_LINER_THICKNESS_M
        if self.use_axial_segments:
            raise NotImplementedError(
                "use_axial_segments=True is reserved for a 2-segment axial model that is "
                "not implemented; v0.1.x silently ignored it."
            )

    def with_liner(self, liner: "LinerSpec") -> "Geometry":
        """Copy of this geometry with the liner radius set from ``liner.thickness_m``."""
        from dataclasses import replace

        return replace(self, r_liner_out=self.r_skin_out + liner.thickness_m)

    @property
    def r_fat_out(self) -> float:
        return self.r_muscle_out + self.fat_thickness

    @property
    def r_skin_out(self) -> float:
        return self.r_muscle_out + self.fat_thickness + self.skin_thickness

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
    # Fat node (only with Geometry.fat_thickness > 0; roadmap 2.1): resting
    # perfusion (1/s) and basal heat generation (W/m³), IT'IS V5.0 means.
    # Scaled by perfusion_scale like the other tissues; no exercise hyperaemia.
    perfusion_fat: float = 4.97e-4
    q_basal_fat_vol: float = 461.0
    perfusion_scale: float = 1.0  # <1.0 for diabetic/vascular reduced perfusion
    t_core: float = 37.0  # Core arterial blood temperature (°C)
    # Peripheral arterial temperature at RESTING flow, after counter-current
    # cooling (°C). Since v0.2.0 the arterial temperature rises toward t_core
    # as limb blood flow increases (see arterial_flow_exponent).
    t_arterial: float = 35.0

    # Exercise hyperemia (v0.2.0, P0.5). Muscle perfusion during full activity
    # is hyperemia_factor x resting perfusion, approached with a first-order lag
    # of time constant hyperemia_tau_s. hyperemia_factor = 1 disables it.
    # Evidence (docs/changes/v0.2.0_physics_revision.md, "Parameter evidence"):
    # - H: leg blood flow 0.32 -> 2.55 l/min (~8x) during light one-leg knee
    #   extension (doi:10.1113/jphysiol.2006.127423). H = 4 assumes about half
    #   that response for slow walking with an atrophic residual limb.
    # - tau: femoral flow mean response time 17.3 s upright, 27.6 s supine at
    #   exercise onset (doi:10.1152/jappl.1998.85.5.1622).
    hyperemia_factor: float = 4.0
    hyperemia_tau_s: float = 20.0
    # Counter-current exchange is less effective at high flow:
    # T_art = t_core - (t_core - t_arterial) / F**n, where F is the muscle
    # flow multiplier. n = 0 keeps T_art fixed at t_arterial (v0.1.x).
    # n = 1 is the low-NTU limit of a counter-current exchanger with fixed
    # exchange conductance: the arterial temperature deficit scales as
    # UA / (m_dot c_p), i.e. as 1/flow.
    arterial_flow_exponent: float = 1.0
    # A1 (opt-in): in a room colder than the pre-session room, the resting
    # arterial inflow cools with time towards
    # t_arterial - arterial_cold_coeff * (pre_ambient_c - t_ambient), with time
    # constant arterial_cold_tau_s (Bazett et al. 1948). 0 = off.
    arterial_cold_coeff: float = 0.0
    arterial_cold_tau_s: float = 1800.0

    # Exercise rise of core / central blood temperature (v0.2.0 P1.6).
    # core_model = "exercise": T_core = t_core + delta, with
    #   d delta/dt = (core_rise_walk_c * activity - delta) / core_tau_s,
    # and the arterial temperature shifts with it (counter-current deficit
    # t_core - t_arterial unchanged). "fixed" keeps T_core = t_core (v0.1.x to
    # P2.1a behaviour). Evidence (docs/changes/v0.2.0_physics_revision.md#p16):
    # - central (pulmonary artery) blood temperature rises at the same rate as
    #   femoral venous blood during leg exercise, and limb venous blood
    #   temperature rises ~0.9 °C per l/min of limb VO2 at steady state
    #   (González-Alonso et al. 2015, doi:10.1113/ep085383);
    # - core temperature rises in proportion to metabolic rate and reaches a new
    #   steady state at constant intensity, independent of ambient over a wide
    #   range (Nielsen 1938 and Saltin & Hermansen 1966, as cited by Tan et al.
    #   2015, doi:10.1111/sms.12366, and Dougherty et al. 2009,
    #   doi:10.1007/s00421-009-1290-4).
    # core_rise_walk_c = 0.3 °C and core_tau_s = 15 min are ASSUMPTIONS for
    # slow walking (~0.6 m/s), not measured in amputees.
    core_model: str = "exercise"
    core_rise_walk_c: float = 0.3
    core_tau_s: float = 900.0

    # Temperature-dependent skin perfusion, hypothesis H2.2a (roadmap 2.2,
    # docs/hypotheses/H2.2_skin_vasomotor.md). "off" (default) keeps the
    # constant skin perfusion of v0.3.0. "local": skin perfusion is
    # perfusion_skin * v, where v relaxes with vasomotor_tau_s towards
    # 2**((T_skin - vasomotor_t_ref_c) / vasomotor_doubling_c), clipped to
    # [vasomotor_min, vasomotor_max]. Doubling per 4.5 °C and the 12 min lag
    # are from Charny et al. 1987 (doi:10.1109/TBME.1987.325969), eqs. 28-29;
    # the lag was fitted to vasodilation, so its use for cooling is assumed.
    # Heat generated by liner-socket friction during walking, hypothesis 2.4
    # (docs/hypotheses/H2.4_interface_friction.md), W per m² of skin at full
    # activity; scaled by activity and deposited in the liner nodes, since with
    # elastomer liners the slipping interface is liner-socket (Cagle et al.
    # 2018, doi:10.1007/s11517-017-1758-z). 0 (default) = off, as in v0.3.0.
    interface_friction_w_m2: float = 0.0

    # Hypothesis 2.2b: skin perfusion at full activity relative to rest,
    # 1 + (E - 1) * a_perf with the same lagged activity state as muscle
    # hyperemia. Bounded by about 1.4x early in exercise (Tew et al. 2010,
    # doi:10.1007/s00421-010-1596-2) and calf reactive hyperaemia 3.9x
    # (Hoffmann et al. 1995, doi:10.1159/000178950). 1 (default) = off, as
    # in v0.3.0.
    skin_exercise_factor: float = 1.0

    # VC1 (opt-in): reflex skin vasoconstriction over a session in a room
    # colder than the pre-session room (docs/hypotheses/VC1_cold_vasoconstriction.md).
    # Skin perfusion is multiplied by max(skin_reflex_min, 1 - g * dTsk(t)),
    # where dTsk(t) is the whole-body mean skin temperature fall of Inoue et al.
    # 1992 (12 °C after 28 °C, doi:10.1007/BF00602354, digitised from Gulati
    # et al. 2022 Fig. 5C) scaled by (pre_ambient_c - t_ambient) / 16. The gain
    # g (1/°C) is the reflex CVC slope of Yamazaki 2015 (calf 0.181,
    # doi:10.1007/s12576-015-0378-3). 0 (default) = off.
    skin_reflex_gain_per_c: float = 0.0
    skin_reflex_min: float = 0.1

    # Gap G3: room temperature (°C) before the session. When set, the
    # "steady_state" and "donning" initial states are computed at this ambient
    # instead of t_ambient, so a session can start warm in a cold chamber
    # (Mathur et al. 2016: liner at 28-30 °C at t0 in a 10 °C chamber).
    # None (default) = the initial state uses t_ambient, as in v0.3.0.
    pre_ambient_c: float | None = None

    skin_vasomotor: str = "off"
    vasomotor_doubling_c: float = 4.5
    vasomotor_tau_s: float = 720.0
    vasomotor_t_ref_c: float = 34.0
    vasomotor_min: float = 0.1
    vasomotor_max: float = 5.0

    # Muscle mean-to-surface resistance (v0.2.0 P2.3). "perfused": exact for a
    # perfused cylinder (modified Bessel profile), so it falls as perfusion
    # rises; "uniform": 1/(8 pi k L), exact only without perfusion (P0.2 to
    # P2.2 behaviour). The 1-D finite-volume reference showed that "uniform"
    # under-predicts the walking rise (docs/changes/...#p23).
    muscle_core_model: str = "perfused"
    # Fat ring (roadmap 2.1; F1, S1). "perfused" (default since S1): exact
    # steady-state T-network of a perfused annulus (modified Bessel solution).
    # "half_annulus" (opt-in, the V1 behaviour): conduction-only half-layer
    # resistances, which leave a level offset of up to 0.74 °C when fat
    # perfusion is on (docs/hypotheses/V1_fat_lumping_error.md,
    # docs/hypotheses/F1_perfused_fat_ring.md).
    fat_ring_model: str = "perfused"
    # Fat nodes (S1): 2 (default) splits the fat ring at mid-thickness into
    # inner and outer sub-rings, each modelled with fat_ring_model; 1 is the
    # single node of roadmap 2.1 (opt-in). With the perfused ring, 2 nodes met
    # the F1 verification bar against the resolved reference (walking error
    # 0.029 °C, error after 10 min 0.084 °C;
    # docs/hypotheses/S1_split_fat_node.md). Only used when fat_thickness > 0.
    fat_nodes: int = 2

    # Localized pathology
    hotspot_heat_w: float = 0.0  # Extra localized heat (W)
    localized_fraction: float = 0.15  # Fraction of circumference in localized zone
    # Area-specific extra skin–liner resistance (m²·K/W), divided by the
    # localized interface area to obtain K/W. For an air gap: gap_m / k_air.
    loc_gap_resistance: float = 0.0
    loc_moisture_boost: float = 1.0  # >1.0 for wound exudate / altered local moisture
    k_skin_loc: float = 0.36  # Localized skin conductivity (W/m·K)
    # Inflammation / wound-bed hyperemia (v0.2.0 P1.2): skin perfusion in the
    # localized zone is perfusion_skin x loc_perfusion_scale. Warming is then
    # bounded by the arterial temperature, unlike a fixed heat source.
    loc_perfusion_scale: float = 1.0
    # Circumferential conduction between zones (v0.2.0 P1.2) uses each layer's
    # own cross-section (thickness x length); this dimensionless factor scales it.
    lateral_coupling_scale: float = 1.0
    # "layer_cross_section" (v0.2.0) or "legacy" (v0.1.x formula, which used
    # lateral_conductance_s / 0.04 as a multiplier and ignored layer thickness).
    # "sector_edge" (LC1, opt-in): exact resistance from each sector's mean to
    # its edge, with resting exchange with the neighbouring layers
    # (docs/hypotheses/LC1_lesion_contrast.md).
    lateral_model: str = "layer_cross_section"
    lateral_conductance_s: float = 0.04  # legacy only (lateral_model="legacy")
    # Socket nodes (LS1, docs/hypotheses/LS1_liner_socket_film.md). 1 (default):
    # one socket node shared by the intact and localized zones, i.e. a socket
    # that conducts perfectly sideways. 2 (opt-in): one node per zone, joined by
    # circumferential conduction through the socket wall as in skin and liner.
    # Ignored without a localized zone.
    socket_nodes: int = 1
    # Scales the socket's circumferential conductance (socket_nodes = 2 only);
    # very large values reproduce the shared node.
    socket_lateral_scale: float = 1.0

    # Interface
    interface_gap_resistance: float = (
        0.0  # Liner-socket air-gap resistance for poor fit (m^2*K/W, = gap_m / k_air)
    )

    # Ambient & moisture
    t_ambient: float = 25.0  # Ambient temperature (°C)
    rh: float = 0.50  # Relative humidity [0, 1]
    h_base: float = 6.0  # Base convective coefficient (W/m²·K)
    h_walk_scale: float = 2.0  # Multiplier during walking
    # Convective coefficient at rest for the socket outer surface only (W/m²·K):
    # still-air value (de Dear et al. 1997; hypothesis O2, default since O3).
    # Exposed skin keeps h_base. None = use h_base (pre-O3 behaviour).
    h_socket_base: float | None = 3.4
    emissivity: float = 0.88  # Surface emissivity
    # Mean radiant (wall) temperature minus air temperature (K); 0 = walls at air
    # temperature. Opt-in (hypothesis O4).
    radiant_offset_c: float = 0.0
    # Moisture (v0.2.0 P1.1; see docs/changes/v0.2.0_physics_revision.md#p11)
    # Local sweating starts when skin under the liner exceeds this temperature
    # (thermoregulatory sweating requires mean skin above ~33 °C; Benzinger).
    sweat_onset_skin_c: float = 33.0
    # Peak local sweat production, expressed as latent-heat equivalent (W/m²).
    # Calibrated so that the Klute 2014 rest/walk/rest protocol produces ~1 g of
    # sweat on the residual limb (Klute 2016, doi:10.1682/jrrd.2015.06.0121:
    # 0.97 ± 0.75 g accumulated in a suction socket).
    max_sweat_flux_w_m2: float = 200.0
    # Vapour escape through liner + socket as a fraction of the evaporative
    # conductance of bare skin to the same air (Lewis relation). Sealed
    # silicone: ~0.002 (polymer permeation + brim leak, order of magnitude).
    liner_seal_factor: float = 0.002
    # Liquid sweat the skin holds before it drips (kg/m²). Order-of-magnitude
    # assumption; v0.1.x used 0.5 kg/m² (a 0.5 mm water layer).
    skin_film_capacity_kg_m2: float = 0.03
    # Vapour conductance of dry skin (stratum corneum diffusion), kg/(m² s Pa).
    # Transepidermal water loss 4-10 g/m²/h (doi:10.1111/pai.70376): 8 g/m²/h at
    # 32 °C skin into 23 °C / 50 % air (deficit 3.35 kPa) gives 6.6e-10.
    skin_dry_vapour_conductance: float = 6.6e-10
    # "vapour" (v0.2.0) or "legacy_film" (v0.1.x moisture film, for comparison).
    moisture_model: str = "vapour"

    # Socket doffing
    doffing_active: bool = False  # Whether socket is doffed
    doffing_start_min: float = 20.0  # When doffing starts
    doffing_duration_min: float = 5.0  # How long socket is off
    # v0.2.0 P1.4: "bare_limb" removes liner and socket from the limb while
    # doffed (skin exposed to room air; liner and socket cool separately and
    # are reattached at re-donning). "legacy" is the v0.1.x model (liner and
    # socket conductances set to 1e10 W/K, socket area x2, h x3), which is
    # stiff and needs solver_method="LSODA"/"BDF"/"Radau".
    doffing_model: str = "bare_limb"

    # Numerical
    # scipy.integrate.solve_ivp method (v0.2.0 P1.4). "RK45" (default) suits
    # the physical model; stiff methods ("LSODA", "BDF", "Radau") are available
    # for stiff configurations such as doffing_model="legacy".
    solver_method: str = "RK45"
    rtol: float = 1e-6
    atol: float = 1e-8
    max_step: float = 30.0  # Max solver step (s)


ACTIVITY_INTERPOLATIONS = ("step", "linear")


@dataclass
class ActivityProfile:
    """Activity schedule for a simulation.

    Two interpretations of ``(times_min, activities)`` are supported:

    ``interpolation="step"`` (default since v0.2.0)
        Zero-order hold. ``activities[i]`` is the level on the interval
        ``[times_min[i], times_min[i+1])``; the last level holds after the last
        breakpoint. This represents protocols built from discrete bouts
        (rest, walk, rest), which is how the benchmark experiments were run.

    ``interpolation="linear"`` (legacy, v0.1.x behaviour)
        ``activities[i]`` is the level *at* ``times_min[i]`` and the level is
        linearly interpolated in between. With the v0.1.x rest-walk-rest arrays
        this produced a triangular ramp that peaks at 20 min instead of a
        10-min walking bout; it is kept only to reproduce v0.1.x results.
    """

    # Breakpoints (minutes) and activity levels [0, 1]. Default: rest 0-10 min,
    # walk 10-20 min, rest 20-35 min (step semantics).
    times_min: np.ndarray = field(default_factory=lambda: np.array([0.0, 10.0, 20.0, 35.0]))
    activities: np.ndarray = field(default_factory=lambda: np.array([0.0, 1.0, 0.0, 0.0]))
    interpolation: str = "step"

    def __post_init__(self):
        self.times_min = np.asarray(self.times_min, dtype=float)
        self.activities = np.asarray(self.activities, dtype=float)
        if self.interpolation not in ACTIVITY_INTERPOLATIONS:
            raise ValueError(
                f"interpolation must be one of {ACTIVITY_INTERPOLATIONS}, got {self.interpolation!r}"
            )
        if self.times_min.shape != self.activities.shape or self.times_min.ndim != 1:
            raise ValueError("times_min and activities must be 1-D arrays of equal length")
        if len(self.times_min) == 0:
            raise ValueError("ActivityProfile needs at least one breakpoint")
        if np.any(np.diff(self.times_min) < 0):
            raise ValueError("times_min must be non-decreasing")
        self.times_sec = self.times_min * 60.0

    def activity_at(self, t_sec: float) -> float:
        """Activity level at time ``t_sec`` (seconds)."""
        if self.interpolation == "linear":
            return float(np.interp(t_sec, self.times_sec, self.activities))
        idx = int(np.searchsorted(self.times_sec, t_sec, side="right")) - 1
        idx = min(max(idx, 0), len(self.activities) - 1)
        return float(self.activities[idx])

    def breakpoints_sec(self, t_start: float, t_end: float) -> list[float]:
        """Interior times (s) where activity is discontinuous, within (t_start, t_end).

        The solver integrates piecewise between these points so that an
        adaptive step never straddles a jump in the heat source. Linear
        profiles are continuous and have no such points.
        """
        if self.interpolation != "step":
            return []
        points = []
        for i in range(1, len(self.times_sec)):
            if self.activities[i] != self.activities[i - 1]:
                t = float(self.times_sec[i])
                if t_start < t < t_end:
                    points.append(t)
        return sorted(set(points))

    @classmethod
    def rest_walk_rest(
        cls,
        rest1_min: float = 10,
        walk_min: float = 10,
        rest2_min: float = 15,
        interpolation: str = "step",
    ) -> "ActivityProfile":
        """Rest, walk, rest protocol (default 10 / 10 / 15 min)."""
        times = np.array([0, rest1_min, rest1_min + walk_min, rest1_min + walk_min + rest2_min])
        if interpolation == "linear":
            activities = np.array([0.0, 0.0, 1.0, 0.0])  # v0.1.x arrays (triangular ramp)
        else:
            activities = np.array([0.0, 1.0, 0.0, 0.0])
        return cls(times_min=times, activities=activities, interpolation=interpolation)

    @classmethod
    def continuous_walk(
        cls, duration_min: float = 30, interpolation: str = "step"
    ) -> "ActivityProfile":
        """Continuous walking protocol."""
        times = np.array([0, duration_min])
        activities = np.array([1.0, 1.0])
        return cls(times_min=times, activities=activities, interpolation=interpolation)

    @classmethod
    def intermittent(
        cls,
        n_bouts: int = 3,
        walk_min: float = 5,
        rest_min: float = 5,
        interpolation: str = "step",
    ) -> "ActivityProfile":
        """Intermittent protocol: ``n_bouts`` x (rest ``rest_min``, walk ``walk_min``).

        Step semantics: rest [0, r), walk [r, r+w), rest [r+w, 2r+w), ...; the
        profile ends with the last walking bout and activity returns to 0 after it.
        """
        times = [0.0]
        t = 0.0
        if interpolation == "linear":
            activities = [0.0]
            for _i in range(n_bouts):
                t += rest_min
                times.append(t)
                activities.append(0.0)
                t += walk_min
                times.append(t)
                activities.append(1.0)
        else:
            activities = []
            for _i in range(n_bouts):
                activities.append(0.0)  # rest bout starting at times[-1]
                t += rest_min
                times.append(t)
                activities.append(1.0)  # walk bout
                t += walk_min
                times.append(t)
            activities.append(0.0)  # after the last bout
        return cls(
            times_min=np.array(times), activities=np.array(activities), interpolation=interpolation
        )

    @classmethod
    def socket_doffing(
        cls,
        walk_min: float = 10,
        doff_min: float = 5,
        post_doff_min: float = 10,
        interpolation: str = "step",
    ) -> "ActivityProfile":
        """Walk, doff (seated rest, socket off), walk again.

        Args:
            walk_min: Initial walking duration
            doff_min: Duration of socket doffing (rest)
            post_doff_min: Walking after re-donning

        Pair with ``ThermalParameters(doffing_active=True,
        doffing_start_min=walk_min, doffing_duration_min=doff_min)``.
        """
        times = np.array([0, walk_min, walk_min + doff_min, walk_min + doff_min + post_doff_min])
        if interpolation == "linear":
            activities = np.array([0.0, 1.0, 0.0, 1.0])  # v0.1.x arrays
        else:
            activities = np.array([1.0, 0.0, 1.0, 1.0])
        return cls(times_min=times, activities=activities, interpolation=interpolation)


DEFAULT_ACTIVITY = ActivityProfile.rest_walk_rest()

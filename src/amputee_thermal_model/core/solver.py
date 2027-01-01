"""
ODE solver for the thermal model.

Implements the 4-node (or 6-node with localized pathology) concentric cylinder
thermal model using scipy.integrate.solve_ivp.
"""

import warnings
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np
from scipy.integrate import solve_ivp, trapezoid
from scipy.optimize import root
from scipy.special import i0, i0e, i1, i1e, k0, k1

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
    # Conduction resistance from the socket node to its outer surface (outer
    # half of the socket wall, K/W). In series with the surface convection and
    # radiation resistance. 0.0 reproduces a surface-temperature socket node.
    R_socket_out: float = 0.0
    # Volumetric heat capacity of the liner actually simulated (J/m³·K).
    # v0.1.x hardcoded silicone (1120 x 1350) in the C_liner properties.
    rho_cp_liner: float = 1120.0 * 1350.0
    # Skin-liner interface temperature = T_skin + w (T_liner - T_skin), with
    # w = R(skin node -> interface) / R(skin node -> liner node) (v0.2.0 P1.3).
    # This is what a sensor on the skin surface inside the liner measures.
    iface_weight_intact: float = 0.0
    iface_weight_loc: float = 0.0
    # Liner-socket interface temperature = T_liner + w (T_socket - T_liner), with
    # w = R(liner node -> interface) / R(liner node -> socket node). This is what
    # a sensor between liner and socket measures (e.g. Mathur et al. 2016, whose
    # "liner" thermocouples were in-socket on the liner). The sector factor
    # cancels, so one weight serves both zones.
    liner_socket_weight: float = 0.0
    # Exposed-limb resistances, zone values in K/W (v0.2.0 P1.4): skin node ->
    # skin surface, the ulcer dressing layer (localized only), and liner node ->
    # liner inner surface. A_skin_* are the zone skin surface areas (m²).
    R_skin_surf_intact: float = 0.0
    R_skin_surf_loc: float = 0.0
    R_dressing_loc: float = 0.0
    R_liner_in_intact: float = 0.0
    R_liner_in_loc: float = 0.0
    A_skin_intact: float = 0.0
    A_skin_loc: float = 0.0
    # Pieces of the muscle -> skin resistance (v0.2.0 P2.3), so that it can be
    # recomputed as muscle perfusion changes.
    R_skin_half_intact: float = 0.0
    R_skin_half_loc: float = 0.0
    r_muscle_mean: float = 0.0
    length: float = 0.0
    # Fat node (roadmap 2.1; only when Geometry.fat_thickness > 0). V_fat = 0
    # keeps the network without fat. R_fat_half is the conduction-only
    # half-layer resistance of the full fat ring (K/W). R_fat_in / R_fat_out
    # are the inner and outer legs used in the network, and fat_shunt_factor
    # f scales the fat perfusion conductance (F1; "half_annulus": R_fat_half,
    # R_fat_half and 1).
    V_fat: float = 0.0
    R_fat_half: float = 0.0
    R_fat_in: float = 0.0
    R_fat_out: float = 0.0
    fat_shunt_factor: float = 1.0
    # Split fat (S1, ``fat_nodes = 2``): an inner fat node next to the muscle
    # holds the inner half of the ring (volume V_fat_in, shunt factor
    # fat_shunt_factor_in); the outer node (T_f) holds the rest. R_ff links
    # them. With one node V_fat_in = 0 and the outer node is the whole ring.
    V_fat_in: float = 0.0
    R_ff: float = 0.0
    fat_shunt_factor_in: float = 1.0
    # Split socket (LS1, ``socket_nodes = 2``): one socket node per zone, with
    # the capacity and outer area shared as (1 - α) and α, joined by G_lat_k.
    split_socket: bool = False
    G_lat_k: float = 0.0  # Lateral socket (intact <-> localized)

    @property
    def has_fat(self) -> bool:
        return self.V_fat > 0.0

    @property
    def split_fat(self) -> bool:
        return self.V_fat_in > 0.0

    @property
    def C_fat(self) -> float:
        """Heat capacity of the outer (or only) fat node."""
        return (
            (self.V_fat - self.V_fat_in)
            * MATERIAL_PROPERTIES["fat"].rho
            * MATERIAL_PROPERTIES["fat"].cp
        )

    @property
    def C_fat_in(self) -> float:
        return self.V_fat_in * MATERIAL_PROPERTIES["fat"].rho * MATERIAL_PROPERTIES["fat"].cp

    @property
    def G_ff(self) -> float:
        return 1.0 / self.R_ff if self.split_fat else 0.0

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
        return self.V_liner_intact * self.rho_cp_liner

    @property
    def C_liner_loc(self) -> float:
        return self.V_liner_loc * self.rho_cp_liner

    @property
    def C_socket(self) -> float:
        return self.V_socket * MATERIAL_PROPERTIES["socket"].rho * MATERIAL_PROPERTIES["socket"].cp


MUSCLE_CORE_MODELS = ("perfused", "uniform")


def muscle_core_resistance(
    r_muscle: float, length: float, params: ThermalParameters, flow_multiplier: float = 1.0
) -> float:
    """Resistance (K/W) from the muscle mean temperature to its surface (P2.3).

    For a solid cylinder with uniform heat generation and Pennes perfusion
    ``β = ω F s ρ_b c_b``, the steady excess temperature is ``A·I0(m r)`` with
    ``m = sqrt(β/k)``. Equating the surface flux to ``G (T_mean − T_surface)``
    gives, with ``x = m R``:

        G = 2π k L · x I1(x) / (I0(x) − 2 I1(x)/x)

    which tends to ``8π k L`` (the uniform-generation, unperfused value used
    since P0.2) as x → 0. Resting muscle has x ≈ 2.5 and walking x ≈ 4.9, so
    the parabolic-profile value under-estimates the conductance by 23-72 %.
    ``params.muscle_core_model = "uniform"`` keeps ``1/(8π k L)``.
    """
    k = MATERIAL_PROPERTIES["muscle"].k
    model = getattr(params, "muscle_core_model", "perfused")
    if model not in MUSCLE_CORE_MODELS:
        raise ValueError(f"muscle_core_model must be one of {MUSCLE_CORE_MODELS}, got {model!r}")
    beta = (
        params.perfusion_muscle
        * params.perfusion_scale
        * max(flow_multiplier, 0.0)
        * MATERIAL_PROPERTIES["blood"].rho
        * MATERIAL_PROPERTIES["blood"].cp
    )
    x = r_muscle * np.sqrt(max(beta, 0.0) / k)
    if model == "uniform" or x < 1e-3:
        return 1.0 / (8 * np.pi * k * length)
    rho = i1e(x) / i0e(x)  # I1/I0 without overflow
    return (1.0 - 2.0 * rho / x) / (2 * np.pi * k * length * x * rho)


def muscle_skin_conductances(
    c: "ThermalConductances", params: ThermalParameters, flow_multiplier: float
) -> tuple[float, float]:
    """(G_ms, G_ms_loc) at the given muscle flow multiplier (P2.3).

    With a fat node the muscle does not touch the skin: both are 0, and the
    muscle couples through ``fat_conductances``.
    """
    if c.has_fat:
        return 0.0, 0.0
    if c.length <= 0.0:  # conductances built by hand: keep the stored values
        return c.G_ms, c.G_ms_loc
    alpha = params.localized_fraction
    R_core = muscle_core_resistance(c.r_muscle_mean, c.length, params, flow_multiplier)
    G_ms = (1 - alpha) / (R_core + c.R_skin_half_intact)
    G_ms_loc = alpha / (R_core + c.R_skin_half_loc) if alpha > 0 else 0.0
    return G_ms, G_ms_loc


def fat_conductances(
    c: "ThermalConductances", params: ThermalParameters, flow_multiplier: float
) -> tuple[float, float, float]:
    """(G_mf, G_fs, G_fs_loc): muscle -> fat and fat -> skin zones (roadmap 2.1).

    Muscle mean -> fat node: muscle core resistance (perfusion-dependent, P2.3)
    plus the inner half of the fat ring. Fat node -> skin zone: outer half of
    the fat ring plus inner half of the skin layer, as sectors of fraction
    1 - α and α. All 0 without fat.
    """
    if not c.has_fat:
        return 0.0, 0.0, 0.0
    alpha = params.localized_fraction
    R_core = muscle_core_resistance(c.r_muscle_mean, c.length, params, flow_multiplier)
    G_mf = 1.0 / (R_core + c.R_fat_in)
    G_fs = (1 - alpha) / (c.R_fat_out + c.R_skin_half_intact)
    G_fs_loc = alpha / (c.R_fat_out + c.R_skin_half_loc) if alpha > 0 else 0.0
    return G_mf, G_fs, G_fs_loc


FAT_RING_MODELS = ("perfused", "half_annulus")


def perfused_annulus_network(
    r_in: float, r_out: float, length: float, k: float, omega_rho_c: float
) -> tuple[float, float, float]:
    """Exact steady-state T-network of a perfused annulus (F1).

    With θ = T − T∞ and T∞ = T_art + q/(ωρ_b c_b), the Pennes equation
    k(θ'' + θ'/r) = ωρ_b c_b θ has θ = A I0(mr) + B K0(mr), m = √(ωρ_b c_b/k).
    The face fluxes are a reciprocal two-port; its impedance matrix Z gives a
    T-network with inner resistance Z11 − Z12, outer resistance Z22 − Z12 and
    shunt Z12 from the node to T∞. Returns (R_in, R_out, f) with
    f = 1/(Z12·ωρ_b c_b·V) the factor on the perfusion conductance of the
    annulus volume V. In the conduction limit (m(r_out − r_in) < 1e-4) the
    closed form is used: node at the volume mean of the logarithmic profile,
    f = 1. All three elements are positive.
    """
    ln = np.log(r_out / r_in)
    R_tot = ln / (2 * np.pi * k * length)
    m = np.sqrt(max(omega_rho_c, 0.0) / k)
    if m * (r_out - r_in) < 1e-4:
        mean_ln = r_out**2 * ln / (r_out**2 - r_in**2) - 0.5
        frac = mean_ln / ln
        return frac * R_tot, (1.0 - frac) * R_tot, 1.0

    def faces(t1: float, t2: float) -> tuple[float, float]:
        M = np.array([[i0(m * r_in), k0(m * r_in)], [i0(m * r_out), k0(m * r_out)]])
        A, B = np.linalg.solve(M, [t1, t2])

        def dth(r: float) -> float:
            return m * (A * i1(m * r) - B * k1(m * r))

        # Heat flowing into the annulus through the inner and the outer face.
        return (
            -k * 2 * np.pi * r_in * length * dth(r_in),
            k * 2 * np.pi * r_out * length * dth(r_out),
        )

    a, b = faces(1.0, 0.0), faces(0.0, 1.0)
    Y = np.array([[a[0], b[0]], [a[1], b[1]]])
    Z = np.linalg.inv(Y)
    R_s = 0.5 * (Z[0, 1] + Z[1, 0])
    V = np.pi * (r_out**2 - r_in**2) * length
    return Z[0, 0] - R_s, Z[1, 1] - R_s, 1.0 / (R_s * omega_rho_c * V)


def fat_heat_terms(
    T_f: float,
    c: "ThermalConductances",
    params: ThermalParameters,
    T_art: float,
    inner: bool = False,
) -> tuple[float, float]:
    """(Q_met, Q_perf) of the fat node (W), roadmap 2.1 and F1.

    Metabolic heat is the physical q·V. The perfusion term carries the shunt of
    the ring's T-network, f·ωρ_b c_b V (T_art − T_f) + (f − 1)·q·V, which in
    steady state equals the exact ∫ωρ_b c_b (T_art − T) dV (f = 1 for
    "half_annulus" and in the conduction limit). ``inner=True`` gives the inner
    node of a split fat ring (S1); otherwise the outer (or only) node.
    """
    if not c.has_fat or (inner and not c.split_fat):
        return 0.0, 0.0
    if inner:
        f, V = c.fat_shunt_factor_in, c.V_fat_in
    else:
        f, V = c.fat_shunt_factor, c.V_fat - c.V_fat_in
    Q_met = params.q_basal_fat_vol * V
    Q_perf = f * perfusion_heat_rate(T_f, params.perfusion_fat, V, params, T_art)
    return Q_met, Q_perf + (f - 1.0) * Q_met


LATERAL_MODELS = ("layer_cross_section", "sector_edge", "legacy")


def sector_edge_resistance(K: float, U: float, w: float) -> float:
    """Resistance (m K/W, per metre of limb) from a sector's mean to its edge (LC1).

    A thin layer with sheet conductance ``K = k t`` (W/K) exchanges heat with
    uniform neighbours at ``U`` (W/(m² K)). Its edge carries a flux; the other
    end of the half arc ``w`` (m) is a symmetry line. With λ = √(K/U) the
    temperature follows cosh(x/λ), and

        R = (λ/K) [coth(w/λ) − λ/w],

    which tends to w/(3K) for weak exchange and to λ/K for a wide sector.
    """
    x = w * np.sqrt(U / K)
    if x < 1e-3:
        return w / (3.0 * K)
    return w / (K * x) * (1.0 / np.tanh(x) - 1.0 / x)


def compute_conductances(
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
) -> ThermalConductances:
    """Compute all thermal conductances and capacitances for the model."""
    L = geometry.length
    alpha = params.localized_fraction
    taper = geometry.distal_taper_ratio if hasattr(geometry, "distal_taper_ratio") else 1.0

    # Radii (proximal). r_f is the fat outer radius; it equals r_m without fat.
    r_m_p = geometry.r_muscle_out
    r_f_p = r_m_p + getattr(geometry, "fat_thickness", 0.0)
    r_s_p = geometry.r_skin_out
    r_l_p = geometry.r_liner_out
    r_k_p = geometry.r_socket_out

    # Radii (distal)
    r_m_d = r_m_p * taper
    r_f_d = r_f_p * taper
    r_s_d = r_s_p * taper
    r_l_d = r_l_p * taper
    r_k_d = r_k_p * taper

    # Average radii for frustum calculations
    r_m = (r_m_p + r_m_d) / 2
    r_f = (r_f_p + r_f_d) / 2
    r_s = (r_s_p + r_s_d) / 2
    r_l = (r_l_p + r_l_d) / 2
    r_k = (r_k_p + r_k_d) / 2

    # Volumes (frustum formula: V = πh/3 * (R² + Rr + r²))
    V_muscle = np.pi * L / 3 * (r_m_p**2 + r_m_p * r_m_d + r_m_d**2)
    V_fat = (
        np.pi
        * L
        / 3
        * ((r_f_p**2 - r_m_p**2) + (r_f_p * r_f_d - r_m_p * r_m_d) + (r_f_d**2 - r_m_d**2))
    )
    V_skin_total = (
        np.pi
        * L
        / 3
        * ((r_s_p**2 - r_f_p**2) + (r_s_p * r_s_d - r_f_p * r_f_d) + (r_s_d**2 - r_f_d**2))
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

    # Radial conductances: half-layer series resistances (v0.2.0, P0.2).
    #
    # Each node represents the mean temperature of its own layer, so the
    # resistance between adjacent nodes is the resistance from the inner node
    # to the shared interface (outer half of layer i, conductivity k_i) plus
    # the resistance from that interface to the outer node (inner half of
    # layer j, conductivity k_j). Annular nodes sit at the log-mean radius
    # sqrt(r_in * r_out), which splits the layer's resistance ln(r_out/r_in)/(2πkL)
    # into two equal halves of ln(r_out/r_in)/(4πkL). The muscle node is a solid
    # cylinder with distributed heat generation; its mean-to-surface resistance
    # is 1/(8πkL) (from T_mean - T_surface = q r²/(8k)).
    #
    # v0.1.x used ln(r_s/r_m)/(2π k_muscle L) for muscle->skin,
    # ln(r_l/r_s)/(2π k_skin L) for skin->liner and ln(r_k/r_l)/(2π k_liner L)
    # for liner->socket, i.e. each conductivity was applied to the next layer
    # out. The liner (the main insulator) was ~2.6x too conductive, the
    # socket conductivity was never used, and k_skin_loc changed the liner.
    k_skin_intact = MATERIAL_PROPERTIES["skin"].k
    k_skin_loc = params.k_skin_loc
    k_liner = liner.k
    k_socket = MATERIAL_PROPERTIES["socket"].k

    def half_annulus(k: float, r_in: float, r_out: float) -> float:
        """Resistance (K/W) of half of an annular layer, full circumference."""
        return np.log(r_out / r_in) / (4 * np.pi * k * L)

    # Resting value; recomputed with perfusion in the ODE (P2.3).
    R_muscle_core = muscle_core_resistance(r_m, L, params, 1.0)
    R_skin_half_int = half_annulus(k_skin_intact, r_f, r_s)
    R_skin_half_loc = half_annulus(k_skin_loc, r_f, r_s)
    has_fat = r_f > r_m
    R_fat_half = half_annulus(MATERIAL_PROPERTIES["fat"].k, r_m, r_f) if has_fat else 0.0
    R_fat_in = R_fat_out = R_fat_half
    fat_shunt_factor = fat_shunt_factor_in = 1.0
    V_fat_in = R_ff = 0.0
    if has_fat:
        model = getattr(params, "fat_ring_model", "half_annulus")
        if model not in FAT_RING_MODELS:
            raise ValueError(f"fat_ring_model must be one of {FAT_RING_MODELS}, got {model!r}")
        n_fat = int(getattr(params, "fat_nodes", 1))
        if n_fat not in (1, 2):
            raise ValueError(f"fat_nodes must be 1 or 2, got {n_fat!r}")
        omega_rc = (
            params.perfusion_fat
            * params.perfusion_scale
            * MATERIAL_PROPERTIES["blood"].rho
            * MATERIAL_PROPERTIES["blood"].cp
        )

        def ring(a: float, b: float) -> tuple[float, float, float]:
            """(R_in, R_out, f) of the fat annulus a..b for the chosen ring model."""
            if model == "perfused":
                return perfused_annulus_network(a, b, L, MATERIAL_PROPERTIES["fat"].k, omega_rc)
            h = half_annulus(MATERIAL_PROPERTIES["fat"].k, a, b)
            return h, h, 1.0

        if n_fat == 1:
            R_fat_in, R_fat_out, fat_shunt_factor = ring(r_m, r_f)
        else:
            # S1: split at mid-thickness. The two sub-rings meet at a surface
            # without capacity, so chaining their networks is exact in steady
            # state when each one is.
            r_mid = 0.5 * (r_m + r_f)
            R_fat_in, R_a, fat_shunt_factor_in = ring(r_m, r_mid)
            R_b, R_fat_out, fat_shunt_factor = ring(r_mid, r_f)
            R_ff = R_a + R_b
            r_mid_p, r_mid_d = 0.5 * (r_m_p + r_f_p), 0.5 * (r_m_d + r_f_d)
            V_fat_in = (
                np.pi
                * L
                / 3
                * (
                    (r_mid_p**2 - r_m_p**2)
                    + (r_mid_p * r_mid_d - r_m_p * r_m_d)
                    + (r_mid_d**2 - r_m_d**2)
                )
            )
    R_liner_half = half_annulus(k_liner, r_s, r_l)
    R_socket_half = half_annulus(k_socket, r_l, r_k)

    # Sector resistances: a sector of angular fraction f has resistance R_full / f.
    # Muscle -> Skin (shared muscle node, split skin)
    R_ms_intact = (R_muscle_core + R_skin_half_int) / (1 - alpha)
    R_ms_loc = (R_muscle_core + R_skin_half_loc) / alpha
    G_ms = 0.0 if has_fat else 1.0 / R_ms_intact
    G_ms_loc = 0.0 if has_fat else 1.0 / R_ms_loc

    # Skin -> Liner (outer half of skin + inner half of liner + optional gap)
    R_sl_intact = (R_skin_half_int + R_liner_half) / (1 - alpha)
    R_sl_loc = (R_skin_half_loc + R_liner_half) / alpha
    if params.loc_gap_resistance > 0:
        R_sl_loc += params.loc_gap_resistance / (alpha * 2 * np.pi * r_s * L)
    G_sl_intact = 1.0 / R_sl_intact
    G_sl_loc = 1.0 / R_sl_loc

    # Liner -> Socket (outer half of liner + inner half of socket + optional gap)
    R_lk_intact = (R_liner_half + R_socket_half) / (1 - alpha)
    R_lk_loc = (R_liner_half + R_socket_half) / alpha
    # Socket fit: an air gap between liner and socket adds an area-specific
    # contact resistance (m^2*K/W), e.g. gap_thickness / k_air.
    gap_r = getattr(params, "interface_gap_resistance", 0.0)
    if gap_r > 0:
        R_lk_intact += gap_r / ((1 - alpha) * 2 * np.pi * r_l * L)
        R_lk_loc += gap_r / (alpha * 2 * np.pi * r_l * L)
    G_lk_intact = 1.0 / R_lk_intact
    G_lk_loc = 1.0 / R_lk_loc

    # v0.2.0 P1.2: circumferential conduction within each layer. The localized
    # sector (angle 2*pi*alpha) meets the intact sector at two boundaries. Each
    # path runs from the localized node (mid-arc) to the boundary, arc
    # pi*alpha*r, then on to the intact node, arc pi*(1-alpha)*r, through the
    # layer cross-section thickness x L.
    def lateral_G(k_loc: float, k_int: float, r_in: float, r_out: float) -> float:
        if alpha <= 0.0 or alpha >= 1.0:
            return 0.0
        area = (r_out - r_in) * L
        r_mid = 0.5 * (r_in + r_out)
        R_boundary = np.pi * r_mid * (alpha / k_loc + (1 - alpha) / k_int) / area
        return 2.0 / R_boundary

    # LC1 (opt-in): exact mean-to-edge resistance of each sector, with resting
    # exchange. ``G_radial`` holds the zones' conductances (localized, intact) to
    # everything the layer exchanges heat with, W/K.
    def sector_edge_G(k: tuple, r_in: float, r_out: float, G_radial: tuple) -> float:
        if alpha <= 0.0 or alpha >= 1.0:
            return 0.0
        r_mid = 0.5 * (r_in + r_out)
        R = 0.0
        for k_z, G_z, f in zip(k, G_radial, (alpha, 1.0 - alpha), strict=True):
            w = np.pi * r_mid * f  # half the sector's arc
            R += sector_edge_resistance(k_z * (r_out - r_in), G_z / (2.0 * w * L), w)
        return 2.0 * L / R

    lateral_scale = getattr(params, "lateral_coupling_scale", 1.0)
    lateral_model = getattr(params, "lateral_model", "layer_cross_section")
    if lateral_model not in LATERAL_MODELS:
        raise ValueError(f"lateral_model must be one of {LATERAL_MODELS}, got {lateral_model!r}")

    # Lateral conductances between intact and localized zones.
    if lateral_model == "legacy":
        # v0.1.x: area alpha(1-alpha)*2*pi*r*L over arc pi*r*alpha, ignoring layer
        # thickness, scaled by lateral_conductance_s / 0.04 (documented as W/K).
        A_lat_s = alpha * (1 - alpha) * 2 * np.pi * r_s * L
        ell_lat = np.pi * r_s * alpha
        k_eff_lat = (k_skin_intact + k_skin_loc) / 2
        G_lat_s = k_eff_lat * A_lat_s / ell_lat if ell_lat > 0 else 0.0
        G_lat_s *= params.lateral_conductance_s / 0.04
        A_lat_l = alpha * (1 - alpha) * 2 * np.pi * r_l * L
        ell_lat_l = np.pi * r_l * alpha
        G_lat_l = liner.k * A_lat_l / ell_lat_l if ell_lat_l > 0 else 0.0
        G_lat_l *= params.lateral_conductance_s / 0.04
    elif lateral_model == "sector_edge":
        blood = MATERIAL_PROPERTIES["blood"]
        G_perf = params.perfusion_skin * params.perfusion_scale * blood.rho * blood.cp
        R_in = R_fat_out if has_fat else R_muscle_core  # inner neighbour's node
        G_skin = (
            alpha / (R_in + R_skin_half_loc)
            + G_sl_loc
            + G_perf * params.loc_perfusion_scale * V_skin_loc,
            (1 - alpha) / (R_in + R_skin_half_int) + G_sl_intact + G_perf * V_skin_intact,
        )
        G_liner = (G_sl_loc + G_lk_loc, G_sl_intact + G_lk_intact)
        G_lat_s = lateral_scale * sector_edge_G((k_skin_loc, k_skin_intact), r_f, r_s, G_skin)
        G_lat_l = lateral_scale * sector_edge_G((k_liner, k_liner), r_s, r_l, G_liner)
    else:
        G_lat_s = lateral_scale * lateral_G(k_skin_loc, k_skin_intact, r_f, r_s)
        G_lat_l = lateral_scale * lateral_G(liner.k, liner.k, r_s, r_l)

    # Split socket (LS1): the same path through the socket wall.
    n_socket = getattr(params, "socket_nodes", 1)
    if n_socket not in (1, 2):
        raise ValueError(f"socket_nodes must be 1 or 2, got {n_socket!r}")
    split_socket = n_socket == 2
    if split_socket and not 0.0 < alpha < 1.0:
        raise ValueError("socket_nodes=2 needs 0 < localized_fraction < 1")
    if params.socket_lateral_scale < 0.0:
        raise ValueError("socket_lateral_scale must be >= 0")
    G_lat_k = 0.0
    if split_socket:
        if lateral_model == "sector_edge":
            # The room is a neighbour too: resting convection, and radiation
            # linearised at the wall temperature.
            T_wall = params.t_ambient + params.radiant_offset_c + 273.15
            h_out = socket_convective_coefficient(params, 0.0)
            h_out += 4.0 * params.emissivity * STEFAN_BOLTZMANN * T_wall**3
            G_out = 1.0 / (R_socket_half + 1.0 / (h_out * 2 * np.pi * r_k * L))
            G_socket = (G_lk_loc + alpha * G_out, G_lk_intact + (1 - alpha) * G_out)
            G_wall = sector_edge_G((k_socket, k_socket), r_l, r_k, G_socket)
        else:
            G_wall = lateral_G(k_socket, k_socket, r_l, r_k)
        G_lat_k = lateral_scale * params.socket_lateral_scale * G_wall

    # Outer surface area (frustum lateral area)
    A_out = np.pi * (r_k_p + r_k_d) * np.sqrt((r_k_p - r_k_d) ** 2 + L**2)
    # Skin surface area (frustum lateral area), used when the limb is exposed.
    A_skin = np.pi * (r_s_p + r_s_d) * np.sqrt((r_s_p - r_s_d) ** 2 + L**2)
    a_safe = min(max(alpha, 1e-12), 1 - 1e-12)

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
        R_socket_out=R_socket_half,
        iface_weight_intact=R_skin_half_int / (R_skin_half_int + R_liner_half),
        iface_weight_loc=(R_skin_half_loc / alpha) / R_sl_loc if alpha > 0 else 0.0,
        liner_socket_weight=R_liner_half / (R_liner_half + R_socket_half),
        rho_cp_liner=liner.rho * liner.cp,
        R_skin_surf_intact=R_skin_half_int / (1 - a_safe),
        R_skin_surf_loc=R_skin_half_loc / a_safe,
        R_dressing_loc=params.loc_gap_resistance / (a_safe * 2 * np.pi * r_s * L),
        R_liner_in_intact=R_liner_half / (1 - a_safe),
        R_liner_in_loc=R_liner_half / a_safe,
        A_skin_intact=(1 - alpha) * A_skin,
        A_skin_loc=alpha * A_skin,
        R_skin_half_intact=R_skin_half_int,
        R_skin_half_loc=R_skin_half_loc,
        r_muscle_mean=r_m,
        length=L,
        V_fat=V_fat if has_fat else 0.0,
        R_fat_half=R_fat_half,
        R_fat_in=R_fat_in,
        R_fat_out=R_fat_out,
        fat_shunt_factor=fat_shunt_factor,
        V_fat_in=V_fat_in,
        R_ff=R_ff,
        fat_shunt_factor_in=fat_shunt_factor_in,
        split_socket=split_socket,
        G_lat_k=G_lat_k,
    )


# Gap-resistance units:
# loc_gap_resistance is divided by the localized skin-liner area (α·2π·r_s·L).
# interface_gap_resistance is divided by each liner-socket zone area
# (α·2π·r_l·L or (1-α)·2π·r_l·L). Both inputs are therefore in m²·K/W;
# the resulting resistances in the ODE network are in K/W.


def perfusion_heat_rate(
    T_tissue: float,
    perfusion: float,
    V: float,
    params: ThermalParameters,
    t_arterial: float | None = None,
    flow_multiplier: float = 1.0,
) -> float:
    """Pennes perfusion heat transfer rate (W).

    ``Q = ω·F·s·ρ_b·c_b·V·(T_art − T_tissue)``, with ω the resting perfusion,
    F the flow multiplier (exercise hyperemia), s = ``params.perfusion_scale``
    and T_art the arterial temperature. When T_tissue < T_art, perfusion
    warms the tissue; above T_art it cools it.

    ``t_arterial`` defaults to ``params.t_arterial`` (resting value).
    """
    rho_b = MATERIAL_PROPERTIES["blood"].rho
    cp_b = MATERIAL_PROPERTIES["blood"].cp
    omega = perfusion * params.perfusion_scale * flow_multiplier
    T_art = params.t_arterial if t_arterial is None else t_arterial
    return omega * rho_b * cp_b * V * (T_art - T_tissue)


SKIN_VASOMOTOR_MODES = ("off", "local")


def vasomotor_equilibrium(T_skin: float, params: ThermalParameters) -> float:
    """Equilibrium skin-perfusion multiplier of hypothesis H2.2a.

    ``2**((T_skin - T_ref) / D)`` clipped to ``[vasomotor_min, vasomotor_max]``:
    perfusion doubles for every D above T_ref and halves for every D below
    (Charny et al. 1987, eq. 28). Returns 1 when ``skin_vasomotor == "off"``.
    """
    if params.skin_vasomotor == "off":
        return 1.0
    v = 2.0 ** ((T_skin - params.vasomotor_t_ref_c) / params.vasomotor_doubling_c)
    return min(max(v, params.vasomotor_min), params.vasomotor_max)


def muscle_flow_multiplier(a_perf: float, params: ThermalParameters) -> float:
    """Muscle perfusion relative to rest: ``1 + (H − 1)·a_perf`` (P0.5).

    ``a_perf`` is the lagged activity state in [0, 1]; H is
    ``params.hyperemia_factor``.
    """
    return 1.0 + (params.hyperemia_factor - 1.0) * min(max(a_perf, 0.0), 1.0)


def skin_exercise_multiplier(a_perf: float, params: ThermalParameters) -> float:
    """Skin perfusion relative to rest during activity: ``1 + (E − 1)·a_perf`` (H2.2b).

    E is ``params.skin_exercise_factor`` (1 = off); ``a_perf`` is the same
    lagged activity state that drives muscle hyperemia.
    """
    return 1.0 + (params.skin_exercise_factor - 1.0) * min(max(a_perf, 0.0), 1.0)


# VC1: whole-body mean skin temperature fall (°C) after a step from 28 to 12 °C
# room, young men in trunks, sitting (Inoue et al. 1992, doi:10.1007/BF00602354),
# digitised from Gulati et al. 2022 Fig. 5C (doi:10.1152/japplphysiol.00089.2022).
# Times in min; held at the 60-min value beyond 60 min.
SKIN_REFLEX_TIMES_MIN = (0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60)
SKIN_REFLEX_DROP_C = (0.0, 2.53, 3.40, 3.93, 4.38, 4.80, 5.11, 5.46, 5.73, 5.99, 6.23, 6.45, 6.68)
SKIN_REFLEX_STEP_C = 16.0  # 28 - 12 °C, the step of the tabulated drop


def skin_reflex_multiplier(params: ThermalParameters, t: float | None = None) -> float:
    """Reflex skin vasoconstriction factor at time ``t`` (s) (VC1, opt-in).

    ``max(skin_reflex_min, 1 − g·ΔT̄sk(t))`` with ΔT̄sk the tabulated mean skin
    temperature fall scaled by ``(pre_ambient_c − t_ambient) / 16``. Returns 1
    when ``skin_reflex_gain_per_c`` is 0, in steady state (``t`` None), without
    a pre-session room, or when the room is not colder than the pre-session room.
    """
    g = params.skin_reflex_gain_per_c
    if t is None or g == 0.0 or params.pre_ambient_c is None:
        return 1.0
    step = params.pre_ambient_c - params.t_ambient
    if step <= 0.0:
        return 1.0
    drop = (step / SKIN_REFLEX_STEP_C) * float(
        np.interp(max(t, 0.0) / 60.0, SKIN_REFLEX_TIMES_MIN, SKIN_REFLEX_DROP_C)
    )
    return max(params.skin_reflex_min, 1.0 - g * drop)


CORE_MODELS = ("exercise", "fixed")


def core_temperature_offset_steady(activity: float, params: ThermalParameters) -> float:
    """Steady core-temperature rise (°C) at a constant activity level (P1.6)."""
    if getattr(params, "core_model", "exercise") == "fixed":
        return 0.0
    return float(params.core_rise_walk_c) * float(activity)


def resting_arterial_temperature(params: ThermalParameters, t: float | None = None) -> float:
    """Resting arterial inflow temperature (°C) at time ``t`` (s).

    ``t_arterial`` unless the A1 option is on (``arterial_cold_coeff`` > 0) and
    the session room differs from the pre-session room. The inflow then relaxes
    from ``t_arterial`` towards ``t_arterial − k·(T_pre − T_room)`` with time
    constant ``arterial_cold_tau_s``: counter-current pre-cooling grows with the
    time spent in a cold room (Bazett et al. 1948).
    """
    k = params.arterial_cold_coeff
    if t is None or k == 0.0 or params.pre_ambient_c is None:
        return params.t_arterial
    shift = k * (params.pre_ambient_c - params.t_ambient)
    tau = max(params.arterial_cold_tau_s, 1e-9)
    return params.t_arterial - shift * (1.0 - np.exp(-max(t, 0.0) / tau))


def arterial_temperature(
    flow_multiplier: float,
    params: ThermalParameters,
    core_offset: float = 0.0,
    t: float | None = None,
) -> float:
    """Arterial blood temperature reaching the residual limb (°C) (P0.5).

    Counter-current heat exchange between the main artery and its venae
    comitantes cools arterial blood on its way down the limb. The exchanger's
    effectiveness falls as flow rises, because residence time shortens and the
    exchanger becomes capacity-limited. With ``ΔT_rest = t_core − t_arterial``:

        T_art = t_core − ΔT_rest / F**n

    F = 1 gives the resting value ``t_arterial``. As F grows, T_art approaches
    ``t_core``. n = 0 keeps T_art constant (v0.1.x behaviour).

    ``core_offset`` (v0.2.0 P1.6) is the exercise rise of core temperature:
    the whole curve shifts by it, ``T_art = t_core + δ − ΔT_rest / F**n``.
    With ``t`` given, the resting value may cool with time in a cold room (A1;
    see ``resting_arterial_temperature``).
    """
    dT_rest = params.t_core - resting_arterial_temperature(params, t)
    F = max(flow_multiplier, 1e-9)
    return params.t_core + core_offset - dT_rest / F**params.arterial_flow_exponent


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


LATENT_HEAT_VAPORIZATION_J_KG = 2.43e6
# Legacy (v0.1.x) film model constants, used only with moisture_model="legacy_film".
MAX_MOISTURE_FILM_KG_M2 = 0.5
MOISTURE_FILM_TIME_CONSTANT_S = 60.0

# v0.2.0 P1.1 vapour model constants
LEWIS_RATIO_K_PER_PA = 16.5e-3  # h_e = LR * h_c, LR = 16.5 K/kPa (ASHRAE Fundamentals)
SWEAT_TEMP_SPAN_C = 5.0  # sweat drive rises linearly over this span above onset
SKIN_FILM_DRIP_TIME_S = 60.0  # first-order removal of film above capacity
# Skin -> microclimate vapour conductance across the ~0.1 mm skin-liner contact
# gap: D_v / (R_v T delta) = 2.5e-5 / (461.5 * 306 * 1e-4) kg/(m^2 s Pa). It is
# 3-4 orders of magnitude larger than any liner escape conductance, so the
# result is insensitive to its exact value.
SKIN_INTERFACE_VAPOUR_CONDUCTANCE = 1.77e-6


def saturation_vapour_pressure_pa(T_c: float) -> float:
    """Saturation vapour pressure over water (Pa), Magnus form (Alduchov & Eskridge 1996)."""
    return 610.94 * np.exp(17.625 * T_c / (T_c + 243.04))


def sweat_generation_rate(
    T_skin: float,
    activity: float,
    params: ThermalParameters,
) -> float:
    """Local sweat production per unit skin area (kg/m²/s).

    Drive = activity factor (0.5 at rest, 1 walking) x temperature factor
    (0 below ``sweat_onset_skin_c``, rising linearly to 1 over 5 °C). Since
    v0.2.0 the temperature factor saturates at 1 (v0.1.x was unbounded).
    """
    if T_skin < params.sweat_onset_skin_c:
        return 0.0
    temp_drive = min(1.0, (T_skin - params.sweat_onset_skin_c) / SWEAT_TEMP_SPAN_C)
    activity_drive = 0.5 + 0.5 * activity
    return params.max_sweat_flux_w_m2 * temp_drive * activity_drive / LATENT_HEAT_VAPORIZATION_J_KG


def skin_wetted_fraction(M_film: float, params: ThermalParameters) -> float:
    """Fraction of skin covered by liquid film, ``min(1, M / capacity)``.

    A thicker film wets more skin and evaporates *more* (v0.1.x had it reversed).
    """
    cap = max(params.skin_film_capacity_kg_m2, 1e-12)
    return min(1.0, max(0.0, M_film) / cap)


def vapour_escape_conductance(activity: float, params: ThermalParameters) -> float:
    """Liner + socket vapour escape conductance to ambient (kg/(m² s Pa)).

    A fraction ``liner_seal_factor`` of the bare-skin evaporative conductance
    h_e / L_v, where h_e = LR * h_c by the Lewis relation.
    """
    h_c = params.h_base * (1.0 + activity * (params.h_walk_scale - 1.0))
    g_free = LEWIS_RATIO_K_PER_PA * h_c / LATENT_HEAT_VAPORIZATION_J_KG
    return max(0.0, params.liner_seal_factor) * g_free


def microclimate_moisture(
    T_skin: float,
    activity: float,
    M_film: float,
    params: ThermalParameters,
    moisture_boost: float = 1.0,
) -> dict:
    """Quasi-steady vapour balance of the skin-liner microclimate (v0.2.0 P1.1).

    Vapour path, driven by ``p_sat(T_skin) - RH * p_sat(T_ambient)``:

        skin --[ w_film*g_wet + (1 - w_film)*g_dry ]--> microclimate --[ g_x ]--> ambient

    Wet skin (film fraction ``w_film``) evaporates through the thin contact gap
    (``g_wet``, large); dry skin only by stratum-corneum diffusion (``g_dry``,
    transepidermal water loss). ``g_x`` is the liner/socket escape conductance.
    The microclimate vapour pressure relaxes in milliseconds (delta^2 / D_v), so
    it is algebraic, not a state.

    Vapour that does not escape stays in the liner: it condenses at the
    skin-liner interface, which is at skin temperature at this resolution, and
    returns its latent heat there. The net latent heat removed from the limb is
    therefore ``L_v * E`` with ``E`` the escaping flux (v0.1.x removed the
    latent heat of all evaporated sweat, even under a sealed liner).

    Returns kg/m²/s fluxes ``E`` (net vapour escape), ``sweat``, ``dM_dt``,
    ``runoff``; ``p_mc`` (Pa); ``rh_mc`` (microclimate RH relative to
    saturation at skin temperature); ``w_film``.
    """
    w_film = skin_wetted_fraction(M_film, params)
    g_wet = SKIN_INTERFACE_VAPOUR_CONDUCTANCE * w_film
    g_dry = max(0.0, params.skin_dry_vapour_conductance) * (1.0 - w_film)
    g_skin = g_wet + g_dry
    g_x = vapour_escape_conductance(activity, params)
    p_s = saturation_vapour_pressure_pa(T_skin)
    p_a = params.rh * saturation_vapour_pressure_pa(params.t_ambient)
    g_series = g_skin * g_x / (g_skin + g_x) if (g_skin + g_x) > 0.0 else 0.0
    # Ambient vapour entering a warmer sealed liner is neglected (E >= 0).
    E = max(0.0, g_series * (p_s - p_a))
    p_mc = p_s - E / g_skin if g_skin > 0.0 else p_a
    # The film supplies the wet-area share of E; the body supplies the dry share.
    E_film = E * g_wet / g_skin if g_skin > 0.0 else 0.0
    sweat = sweat_generation_rate(T_skin, activity, params) * moisture_boost
    runoff = max(0.0, M_film - params.skin_film_capacity_kg_m2) / SKIN_FILM_DRIP_TIME_S
    dM_dt = sweat - E_film - runoff
    if M_film <= 0.0 and dM_dt < 0.0:
        dM_dt = 0.0
    return {
        "E": E,
        "sweat": sweat,
        "dM_dt": dM_dt,
        "runoff": runoff,
        "p_mc": p_mc,
        "rh_mc": p_mc / p_s,
        "w_film": w_film,
    }


def moisture_film_derivative(
    T_skin: float,
    activity: float,
    M_film: float,
    params: ThermalParameters,
    moisture_boost: float = 1.0,
) -> tuple[float, float]:
    """Return (film mass derivative, net evaporation), both in kg/m²/s.

    Dispatches on ``params.moisture_model``: "vapour" (default, v0.2.0) or
    "legacy_film" (v0.1.x).
    """
    if getattr(params, "moisture_model", "vapour") == "legacy_film":
        return legacy_moisture_film_derivative(T_skin, activity, M_film, params, moisture_boost)
    m = microclimate_moisture(T_skin, activity, M_film, params, moisture_boost)
    return m["dM_dt"], m["E"]


def legacy_moisture_film_derivative(
    T_skin: float,
    activity: float,
    M_film: float,
    params: ThermalParameters,
    moisture_boost: float = 1.0,
) -> tuple[float, float]:
    """v0.1.x film model, kept for comparison (``moisture_model="legacy_film"``).

    Known defects (fixed in the vapour model): (1 - RH) instead of a vapour
    pressure deficit, evaporation falls as the film grows, a 0.5 kg/m² film
    capacity, unbounded temperature drive, and all evaporated latent heat
    leaves the limb even under a sealed liner.
    """
    M_available = max(0.0, M_film)
    temp_drive = max(0.0, (T_skin - params.sweat_onset_skin_c) / 5.0)
    sweat_gen = (
        params.max_sweat_flux_w_m2
        * temp_drive
        * (0.5 + 0.5 * activity)
        / LATENT_HEAT_VAPORIZATION_J_KG
        * moisture_boost
    )
    film_factor = max(0.0, 1.0 - M_available / MAX_MOISTURE_FILM_KG_M2)
    evap_drive = max(0.0, (1.0 - params.rh) * params.liner_seal_factor * film_factor)
    max_evap = params.max_sweat_flux_w_m2 / LATENT_HEAT_VAPORIZATION_J_KG * evap_drive
    sweat_evap = min(M_available / MOISTURE_FILM_TIME_CONSTANT_S, max_evap)
    runoff = max(0.0, M_film - MAX_MOISTURE_FILM_KG_M2) / MOISTURE_FILM_TIME_CONSTANT_S
    dM_dt = sweat_gen - sweat_evap - runoff
    if M_film <= 0.0 and dM_dt < 0.0:
        dM_dt = 0.0
    return dM_dt, sweat_evap


STEFAN_BOLTZMANN = 5.670374419e-8


def ambient_heat_loss(
    T_socket: float,
    params: ThermalParameters,
    A_out: float,
    activity: float,
    R_series: float = 0.0,
) -> float:
    """Total ambient heat loss (convection + radiation) from the socket (W).

    The surface exchange is written as a combined coefficient
    ``h_tot = h_conv + h_rad`` with the exact radiative coefficient
    ``h_rad = εσ(T_s² + T_∞²)(T_s + T_∞)`` (kelvin), so that
    ``h_rad·A·(T_s − T_∞)`` equals ``εσA(T_s⁴ − T_∞⁴)``.

    ``R_series`` (K/W) is the conduction resistance between the socket node and
    its outer surface (outer half of the socket wall). The loss is then
    ``(T_socket − T_∞) / (R_series + 1/(h_tot·A))``. With ``R_series = 0`` this
    reduces exactly to the v0.1.x surface-node formula. With ``R_series > 0``,
    ``h_rad`` is evaluated at the node temperature rather than the (slightly
    cooler) surface temperature; for a 4 mm socket the error in ``h_rad`` is
    below 0.5 %.

    Radiation exchanges with walls at ``t_ambient + radiant_offset_c`` (O4). The
    surface then sees one effective sink temperature, the h-weighted mean
    ``(h_conv·T_air + h_rad·T_wall) / h_tot``; with zero offset this is T_air.
    """
    h_conv = socket_convective_coefficient(params, activity)
    T_wall = params.t_ambient + params.radiant_offset_c
    T_s = T_socket + 273.15
    T_r = T_wall + 273.15
    h_rad = params.emissivity * STEFAN_BOLTZMANN * (T_s**2 + T_r**2) * (T_s + T_r)
    h_tot = h_conv + h_rad
    if h_tot <= 0.0 or A_out <= 0.0:
        return 0.0
    T_sink = (h_conv * params.t_ambient + h_rad * T_wall) / h_tot
    return (T_socket - T_sink) / (R_series + 1.0 / (h_tot * A_out))


def convective_coefficient(params: ThermalParameters, activity: float) -> float:
    """Convective coefficient (W/m²K) at the given activity level."""
    return params.h_base * (1.0 + activity * (params.h_walk_scale - 1.0))


def socket_convective_coefficient(params: ThermalParameters, activity: float) -> float:
    """Convective coefficient (W/m²K) of the socket outer surface.

    ``h_socket_base`` when set (hypothesis O2), otherwise ``h_base``; scaled by
    ``h_walk_scale`` while walking, like the exposed-skin coefficient.
    """
    h0 = params.h_base if params.h_socket_base is None else params.h_socket_base
    return h0 * (1.0 + activity * (params.h_walk_scale - 1.0))


def exposed_surface_loss(
    T_node: float,
    R_inner: float,
    area: float,
    h_conv: float,
    params: ThermalParameters,
    emissivity: float = 0.0,
) -> tuple[float, float]:
    """Heat loss (W) from a node through ``R_inner`` (K/W) to a surface exposed
    to room air, and the surface temperature (°C) (v0.2.0 P1.3/P1.4).

    Surface exchange is convection plus linearised radiation,
    ``h = h_conv + 4 ε σ T̄³`` with T̄ the mean of surface and air (K),
    approximated by the mean of node and air temperature. Radiation exchanges
    with walls at ``t_ambient + radiant_offset_c`` (O4), giving the h-weighted
    sink temperature as in ``ambient_heat_loss``.
    """
    T_wall = params.t_ambient + params.radiant_offset_c
    T_mean_k = 0.5 * (T_node + T_wall) + 273.15
    h_rad = 4.0 * emissivity * STEFAN_BOLTZMANN * T_mean_k**3
    h = h_conv + h_rad
    if area <= 0.0 or h <= 0.0:
        return 0.0, T_node
    T_sink = (h_conv * params.t_ambient + h_rad * T_wall) / h
    Q = (T_node - T_sink) / (R_inner + 1.0 / (h * area))
    return Q, T_node - Q * R_inner


def doffing_window(params: ThermalParameters) -> tuple[float, float] | None:
    """(start, end) of the doffed interval in seconds, or None."""
    if not getattr(params, "doffing_active", False):
        return None
    start = params.doffing_start_min * 60.0
    return start, start + params.doffing_duration_min * 60.0


def temperature_state_size(conductances: ThermalConductances, has_localized: bool = True) -> int:
    """Number of temperatures in the state: the base nodes, then the fat node(s)
    (roadmap 2.1, S1), then the localized socket node (LS1)."""
    c = conductances
    n = 6 if has_localized else 4
    n += (1 + int(c.split_fat)) if c.has_fat else 0
    return n + int(c.split_socket and has_localized)


def create_ode_system(
    conductances: ThermalConductances,
    liner: LinerSpec,
    params: ThermalParameters,
    activity_fn: Callable[[float], float],
    has_localized: bool = True,
    geometry: Geometry | None = None,
    doffed_fn: Callable[[float], bool] | None = None,
):
    """Create the ODE system function for solve_ivp.

    Supplying ``geometry`` ensures that evaporative area uses the same tapered
    limb geometry as conduction and thermal capacitance. The fallback preserves
    compatibility for direct callers using the legacy conductances-only API.

    ``doffed_fn(t)`` says whether the prosthesis is off at time t. By default
    it is the half-open window [start, end) from the doffing parameters; the
    piecewise integrator passes a constant per segment so that the topology
    never changes inside a solver step (v0.2.0 P1.4).

    With ``params.skin_vasomotor == "local"`` (H2.2a) the state may carry two
    more entries after ``core_offset``: the vasomotor multipliers of the intact
    and localized skin. Without them the multipliers take their equilibrium
    values, which is what the algebraic steady state uses.

    With a split socket (LS1) the socket entry is the intact zone, and the
    localized socket node is the last entry of the temperature block.
    """
    if params.skin_vasomotor not in SKIN_VASOMOTOR_MODES:
        raise ValueError(
            f"skin_vasomotor must be one of {SKIN_VASOMOTOR_MODES}, got {params.skin_vasomotor!r}"
        )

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

    if geometry is None:
        # Legacy fallback for direct calls without geometry.
        L = conductances.V_muscle / (np.pi * 0.04**2)
        A_skin_total = 2 * np.pi * 0.045 * L
    else:
        L = geometry.length
        slant_length = np.sqrt((geometry.r_skin_out - geometry.r_skin_out_distal) ** 2 + L**2)
        A_skin_total = np.pi * (geometry.r_skin_out + geometry.r_skin_out_distal) * slant_length

    # Socket doffing (v0.2.0 P1.4: half-open window, topology change by default)
    window = doffing_window(params)
    doffing_model = getattr(params, "doffing_model", "bare_limb")
    if doffing_model not in ("bare_limb", "legacy"):
        raise ValueError(f"doffing_model must be 'bare_limb' or 'legacy', got {doffing_model!r}")
    if doffed_fn is None:

        def doffed_fn(t: float) -> bool:
            return window is not None and window[0] <= t < window[1]

    # Moisture escapes freely from exposed skin.
    params_open = replace(params, liner_seal_factor=1.0)

    # Optional legacy instantaneous-evaporation mode; films are ODE states by default.
    moisture_accumulation = getattr(params, "moisture_accumulation", True)

    def legacy_doffing_conductances(doffed: bool):
        """v0.1.x doffing: liner and socket short-circuited, enhanced cooling."""
        if doffed:
            return 1e10, 1e10, 1e10, 1e10, conductances.A_out * 2.0, 3.0
        return (
            conductances.G_sl_intact,
            conductances.G_sl_loc,
            conductances.G_lk_intact,
            conductances.G_lk_loc,
            conductances.A_out,
            1.0,
        )

    # Fat node (roadmap 2.1): its temperature is the last entry of the
    # temperature block, so every other index is unchanged.
    # S1: a split fat ring appends the inner fat node after the outer one.
    has_fat = conductances.has_fat
    split = has_fat and conductances.split_fat
    C_fat = conductances.C_fat
    G_ff = conductances.G_ff
    # LS1: a split socket appends the localized socket node after the fat nodes.
    split_socket = conductances.split_socket and has_localized
    f_loc = params.localized_fraction
    n_temp = temperature_state_size(conductances, has_localized)
    C_socket_zone = ((1.0 - f_loc) * C_socket, f_loc * C_socket)
    core_model = getattr(params, "core_model", "exercise")
    if core_model not in CORE_MODELS:
        raise ValueError(f"core_model must be one of {CORE_MODELS}, got {core_model!r}")

    def evaluate(t: float, y: np.ndarray) -> tuple[np.ndarray, dict]:
        """Right-hand side plus the individual heat terms (W).

        State layout: temperatures, then [M_film_intact, M_film_loc, a_perf,
        core_offset]. ``a_perf`` (v0.2.0) is the lagged activity that drives
        exercise hyperemia; ``core_offset`` (P1.6) is the exercise rise of core
        temperature. For backward compatibility, a state vector without
        a_perf (length n_temp + 2) treats it as equal to the current activity,
        and one without core_offset (length n_temp + 3) uses 0.
        """
        activity = activity_fn(t)
        doffed = bool(doffed_fn(t))
        bare = doffed and doffing_model == "bare_limb"
        legacy_doffed = doffed and doffing_model == "legacy"
        G_sl_intact, G_sl_loc, G_lk_intact, G_lk_loc, A_out_eff, h_mult = (
            legacy_doffing_conductances(legacy_doffed)
        )
        # Bare limb: no skin-liner contact.
        if bare:
            G_sl_intact = G_sl_loc = 0.0

        M_film_intact, M_film_loc = y[n_temp], y[n_temp + 1]
        has_perf_state = len(y) > n_temp + 2
        a_perf = y[n_temp + 2] if has_perf_state else activity
        has_core_state = len(y) > n_temp + 3
        core_offset = y[n_temp + 3] if has_core_state else 0.0
        has_vaso_state = len(y) > n_temp + 4

        n_base = 6 if has_localized else 4
        T_f = y[n_base] if has_fat else 0.0
        # The muscle couples to the inner fat node (the only one unless split).
        T_fi = y[n_base + 1] if split else T_f
        if has_localized:
            T_m, T_si, T_sl, T_li, T_ll, T_k = y[:n_base]
        else:
            T_m, T_si, T_li, T_k = y[:n_base]
            T_sl = T_si
            T_ll = T_li
        # Socket zones: (temperature, share of the socket); one zone unless split.
        T_kl = y[n_temp - 1] if split_socket else T_k
        socket_zones = ((T_k, 1.0 - f_loc), (T_kl, f_loc)) if split_socket else ((T_k, 1.0),)

        # Metabolic heat
        Q_muscle, Q_skin = metabolic_heat_rate(
            activity,
            params,
            conductances.V_muscle,
            conductances.V_skin_intact + conductances.V_skin_loc,
        )
        Q_skin_intact = Q_skin * (1 - params.localized_fraction)
        Q_skin_loc = Q_skin * params.localized_fraction + params.hotspot_heat_w

        # Perfusion with exercise hyperemia and flow-dependent arterial temperature
        F_m = muscle_flow_multiplier(a_perf, params)
        T_art = arterial_temperature(F_m, params, core_offset, t)
        G_ms, G_ms_loc = muscle_skin_conductances(conductances, params, F_m)
        G_mf, G_fs, G_fs_loc = fat_conductances(conductances, params, F_m)
        Q_perf_m = perfusion_heat_rate(
            T_m, params.perfusion_muscle, conductances.V_muscle, params, T_art, F_m
        )
        # Fat node: basal heat and resting perfusion only (no hyperaemia).
        # F1: the perfusion term carries the shunt of the fat ring's T-network.
        Q_fat, Q_perf_f = fat_heat_terms(T_f, conductances, params, T_art)
        Q_fat_in, Q_perf_fi = fat_heat_terms(T_fi, conductances, params, T_art, inner=True)
        # Skin vasomotor multipliers (H2.2a); 1 when skin_vasomotor is "off".
        v_eq_i = vasomotor_equilibrium(T_si, params)
        v_eq_l = vasomotor_equilibrium(T_sl, params)
        if has_vaso_state:
            v_i, v_l = y[n_temp + 4], y[n_temp + 5]
        else:
            v_i, v_l = v_eq_i, v_eq_l
        # Exercise skin perfusion (H2.2b); 1 when skin_exercise_factor is 1.
        F_s = skin_exercise_multiplier(a_perf, params)
        # Reflex vasoconstriction in a cold session (VC1); 1 when off.
        R_s = skin_reflex_multiplier(params, t)
        s_i, s_l = v_i * F_s * R_s, v_l * F_s * R_s
        Q_perf_si = perfusion_heat_rate(
            T_si, params.perfusion_skin * s_i, conductances.V_skin_intact, params, T_art
        )
        # Localized inflammation / wound-bed hyperemia (P1.2)
        Q_perf_sl = perfusion_heat_rate(
            T_sl,
            params.perfusion_skin * getattr(params, "loc_perfusion_scale", 1.0) * s_l,
            conductances.V_skin_loc,
            params,
            T_art,
        )

        # Evaporative cooling with moisture accumulation
        A_skin_intact = (1 - params.localized_fraction) * A_skin_total
        A_skin_loc = params.localized_fraction * A_skin_total

        moist_params = params_open if bare else params
        if moisture_accumulation:
            dM_intact, sweat_evap_intact = moisture_film_derivative(
                T_si, activity, M_film_intact, moist_params
            )
            dM_loc, sweat_evap_loc = moisture_film_derivative(
                T_sl,
                activity,
                M_film_loc,
                moist_params,
                moisture_boost=params.loc_moisture_boost,
            )
            Q_evap_si = sweat_evap_intact * LATENT_HEAT_VAPORIZATION_J_KG * A_skin_intact
            Q_evap_sl = sweat_evap_loc * LATENT_HEAT_VAPORIZATION_J_KG * A_skin_loc
        else:
            dM_intact = 0.0
            dM_loc = 0.0
            Q_evap_si = evaporative_cooling(
                T_si, activity, params, A_skin_intact, moisture_factor=1.0
            )
            Q_evap_sl = evaporative_cooling(
                T_sl, activity, params, A_skin_loc, moisture_factor=params.loc_moisture_boost
            )

        # Exposed surfaces when the prosthesis is off (v0.2.0 P1.4): skin to
        # room air (convection + radiation); each liner zone's inner face to
        # still air (convection only, inside a cavity). Liner and socket are
        # off the body, so their convection uses the resting coefficient.
        Q_skin_out_i = Q_skin_out_l = Q_liner_in_i = Q_liner_in_l = 0.0
        # Liner-socket friction heat while walking (hypothesis 2.4); none doffed.
        q_fric = 0.0 if bare else params.interface_friction_w_m2 * activity
        Q_fric_i, Q_fric_l = q_fric * A_skin_intact, q_fric * A_skin_loc
        if bare:
            h_skin = convective_coefficient(params, activity)
            Q_skin_out_i, T_surf_i = exposed_surface_loss(
                T_si,
                conductances.R_skin_surf_intact,
                conductances.A_skin_intact,
                h_skin,
                params,
                SKIN_EMISSIVITY,
            )
            Q_skin_out_l, _ = exposed_surface_loss(
                T_sl,
                conductances.R_skin_surf_loc + conductances.R_dressing_loc,
                conductances.A_skin_loc,
                h_skin,
                params,
                SKIN_EMISSIVITY,
            )
            T_surf_l = T_sl - Q_skin_out_l * conductances.R_skin_surf_loc
            Q_liner_in_i, _ = exposed_surface_loss(
                T_li,
                conductances.R_liner_in_intact,
                conductances.A_skin_intact,
                params.h_base,
                params,
            )
            Q_liner_in_l, _ = exposed_surface_loss(
                T_ll, conductances.R_liner_in_loc, conductances.A_skin_loc, params.h_base, params
            )
        else:
            T_surf_i = T_si + conductances.iface_weight_intact * (T_li - T_si)
            T_surf_l = T_sl + conductances.iface_weight_loc * (T_ll - T_sl)
        if not has_localized:
            T_surf_l = T_surf_i

        # Ambient loss from the socket outer surface
        def socket_loss(T: float, share: float) -> float:
            if legacy_doffed:
                h_base_doff = (
                    params.h_base * h_mult * (1.0 + activity * (params.h_walk_scale - 1.0))
                )
                A = A_out_eff * share
                T_kelvin = T + 273.15
                T_inf = params.t_ambient + 273.15
                Q_conv = h_base_doff * A * (T - params.t_ambient)
                Q_rad = params.emissivity * STEFAN_BOLTZMANN * A * (T_kelvin**4 - T_inf**4)
                return Q_conv + Q_rad
            return ambient_heat_loss(
                T,
                params,
                conductances.A_out * share,
                0.0 if bare else activity,
                R_series=conductances.R_socket_out / share,
            )

        Q_amb_zone = [socket_loss(T, share) for T, share in socket_zones]
        Q_amb = sum(Q_amb_zone[1:], Q_amb_zone[0])

        # ODEs
        dT_m = (
            Q_muscle
            + Q_perf_m
            + G_ms * (T_si - T_m)
            + G_ms_loc * (T_sl - T_m)
            + G_mf * (T_fi - T_m)
        ) / C_muscle

        dT_si = (
            Q_skin_intact
            + Q_perf_si
            + G_ms * (T_m - T_si)
            + G_fs * (T_f - T_si)
            + G_sl_intact * (T_li - T_si)
            - Q_evap_si
            - Q_skin_out_i
            + conductances.G_lat_s * (T_sl - T_si)
        ) / C_skin_intact

        dT_sl = (
            Q_skin_loc
            + Q_perf_sl
            + G_ms_loc * (T_m - T_sl)
            + G_fs_loc * (T_f - T_sl)
            + G_sl_loc * (T_ll - T_sl)
            - Q_evap_sl
            - Q_skin_out_l
            + conductances.G_lat_s * (T_si - T_sl)
        ) / C_skin_loc

        dT_li = (
            G_sl_intact * (T_si - T_li)
            + G_lk_intact * (T_k - T_li)
            + conductances.G_lat_l * (T_ll - T_li)
            - Q_liner_in_i
            + Q_fric_i
        ) / C_liner_intact

        dT_ll = (
            G_sl_loc * (T_sl - T_ll)
            + G_lk_loc * (T_kl - T_ll)
            + conductances.G_lat_l * (T_li - T_ll)
            - Q_liner_in_l
            + Q_fric_l
        ) / C_liner_loc

        if split_socket:
            Q_lat_k = conductances.G_lat_k * (T_kl - T_k)  # localized -> intact
            dT_k = (G_lk_intact * (T_li - T_k) + Q_lat_k - Q_amb_zone[0]) / C_socket_zone[0]
            dT_kl = (G_lk_loc * (T_ll - T_kl) - Q_lat_k - Q_amb_zone[1]) / C_socket_zone[1]
        else:
            dT_k = (G_lk_intact * (T_li - T_k) + G_lk_loc * (T_ll - T_k) - Q_amb) / C_socket

        if has_fat:
            if split:
                dT_f = (
                    Q_fat
                    + Q_perf_f
                    + G_ff * (T_fi - T_f)
                    + G_fs * (T_si - T_f)
                    + G_fs_loc * (T_sl - T_f)
                ) / C_fat
                dT_fi = (
                    Q_fat_in + Q_perf_fi + G_mf * (T_m - T_fi) + G_ff * (T_f - T_fi)
                ) / conductances.C_fat_in
            else:
                dT_f = (
                    Q_fat
                    + Q_perf_f
                    + G_mf * (T_m - T_f)
                    + G_fs * (T_si - T_f)
                    + G_fs_loc * (T_sl - T_f)
                ) / C_fat

        # Lagged activity driving hyperemia: da/dt = (activity - a) / tau
        tau = max(params.hyperemia_tau_s, 1e-9)
        da_perf = (activity - a_perf) / tau

        if has_localized:
            dydt = [dT_m, dT_si, dT_sl, dT_li, dT_ll, dT_k]
        else:
            dydt = [dT_m, dT_si, dT_li, dT_k]
        if has_fat:
            dydt.append(dT_f)
        if split:
            dydt.append(dT_fi)
        if split_socket:
            dydt.append(dT_kl)
        dydt += [dM_intact, dM_loc]
        if has_perf_state:
            dydt.append(da_perf)
        if has_core_state:
            # Core rise driven by whole-body activity (P1.6). One-way coupling:
            # the residual limb is too small to affect core temperature.
            d_core = (core_temperature_offset_steady(activity, params) - core_offset) / max(
                params.core_tau_s, 1e-9
            )
            dydt.append(d_core)
        if has_vaso_state:
            tau_v = max(params.vasomotor_tau_s, 1e-9)
            dydt.extend([(v_eq_i - v_i) / tau_v, (v_eq_l - v_l) / tau_v])

        if has_localized:
            q_skin_met, q_perf_skin, q_evap = (
                Q_skin_intact + Q_skin_loc,
                Q_perf_si + Q_perf_sl,
                Q_evap_si + Q_evap_sl,
            )
            q_exposed = Q_skin_out_i + Q_skin_out_l + Q_liner_in_i + Q_liner_in_l
            q_fric_total = Q_fric_i + Q_fric_l
        else:
            # 4-node model: the single skin node is the intact-zone equation,
            # whose terms scale with (1 - α); the full-ring values are /(1 - α).
            # Exact only when both zones are identical, which simulate_subject
            # enforces for has_localized=False.
            f = 1.0 / (1.0 - params.localized_fraction)
            q_skin_met, q_perf_skin, q_evap = Q_skin_intact * f, Q_perf_si * f, Q_evap_si * f
            q_exposed = (Q_skin_out_i + Q_liner_in_i) * f
            q_fric_total = Q_fric_i * f
        terms = {
            "Q_metabolic": Q_muscle + q_skin_met + Q_fat + Q_fat_in,
            "Q_perfusion": Q_perf_m + q_perf_skin + Q_perf_f + Q_perf_fi,
            "Q_evaporation": q_evap,
            # Socket surface, plus exposed skin and liner faces while doffed (P1.4)
            "Q_ambient": Q_amb + q_exposed,
            # Liner-socket friction heat (hypothesis 2.4; 0 by default)
            "Q_friction": q_fric_total,
            "T_arterial": T_art,
            "core_offset": core_offset,
            "skin_vasomotor_intact": v_i,
            "skin_vasomotor_loc": v_l,
            "muscle_flow_multiplier": F_m,
            "skin_exercise_multiplier": F_s,
            "skin_reflex_multiplier": R_s,
            # Skin-liner interface while worn; skin surface while doffed (P1.3/P1.4)
            "T_interface_intact": T_surf_i,
            "T_interface_loc": T_surf_l,
            "T_fat": T_f if has_fat else float("nan"),
            "T_fat_inner": T_fi if split else float("nan"),
            "doffed": doffed,
        }
        return np.array(dydt), terms

    def ode_system(t: float, y: np.ndarray) -> np.ndarray:
        return evaluate(t, y)[0]

    def heat_terms(t: float, y: np.ndarray) -> dict:
        """Heat terms (W) at state ``y``: sources, sinks and arterial temperature.

        Internal conduction cancels in the total energy balance, so
        ``sum_i C_i dT_i/dt = Q_metabolic + Q_perfusion + Q_friction − Q_evaporation − Q_ambient``.
        """
        return evaluate(t, y)[1]

    if has_localized:
        caps = [C_muscle, C_skin_intact, C_skin_loc, C_liner_intact, C_liner_loc, C_socket]
    else:
        # 4-node model: one skin and one liner node carry the full layer capacity
        caps = [
            C_muscle,
            C_skin_intact + C_skin_loc,
            C_liner_intact + C_liner_loc,
            C_socket,
        ]
    if has_fat:
        caps.append(C_fat)
    if split:
        caps.append(conductances.C_fat_in)
    if split_socket:
        caps[5] = C_socket_zone[0]
        caps.append(C_socket_zone[1])

    def moisture_diagnostics(t: float, y: np.ndarray) -> dict:
        """Microclimate RH (fraction) per zone and area-integrated sweat and escape (kg/s).

        Vapour model only; NaN RH for ``moisture_model="legacy_film"``.
        """
        activity = activity_fn(t)
        T_si = y[1]
        T_sl = y[2] if has_localized else y[1]
        M_i, M_l = y[n_temp], y[n_temp + 1]
        A_i = (1 - params.localized_fraction) * A_skin_total
        A_l = params.localized_fraction * A_skin_total
        if not has_localized:
            A_i, A_l = A_skin_total, 0.0
        if getattr(params, "moisture_model", "vapour") != "vapour":
            nan = float("nan")
            return {"rh_mc_intact": nan, "rh_mc_loc": nan, "sweat_kg_s": nan, "escape_kg_s": nan}
        bare = bool(doffed_fn(t)) and doffing_model == "bare_limb"
        mp = params_open if bare else params
        mi = microclimate_moisture(T_si, activity, M_i, mp)
        ml = microclimate_moisture(T_sl, activity, M_l, mp, params.loc_moisture_boost)
        return {
            "rh_mc_intact": mi["rh_mc"],
            "rh_mc_loc": ml["rh_mc"],
            "sweat_kg_s": mi["sweat"] * A_i + ml["sweat"] * A_l,
            "escape_kg_s": mi["E"] * A_i + ml["E"] * A_l,
        }

    ode_system.heat_terms = heat_terms
    ode_system.moisture_diagnostics = moisture_diagnostics
    ode_system.capacitances = np.array(caps)
    ode_system.params = params
    ode_system.n_temp = n_temp
    ode_system.skin_area_m2 = A_skin_total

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
    M_film_intact: np.ndarray
    M_film_loc: np.ndarray
    activity: np.ndarray
    has_localized: bool
    # Provenance, set by simulate_subject (v0.2.0). localized_fraction is the
    # α actually simulated; v0.1.x hardcoded 0.15 in mean_skin/mean_liner.
    subject_id: str = ""
    condition: str = ""
    localized_fraction: float = 0.15
    # Lagged activity driving exercise hyperemia (v0.2.0, P0.5), in [0, 1].
    perfusion_activity: np.ndarray | None = None
    # Exercise rise of core temperature (°C) above t_core (v0.2.0 P1.6)
    core_temperature_offset: np.ndarray | None = None
    # v0.2.0 P1.1 moisture outputs (vapour model; None/NaN for legacy_film)
    microclimate_rh_intact: np.ndarray | None = None
    microclimate_rh_loc: np.ndarray | None = None
    sweat_produced_g: float | None = None  # sweat secreted over the run (both zones)
    vapour_escaped_g: float | None = None  # vapour that left through liner/socket
    # v0.2.0 P1.3: skin-surface (skin-liner interface) temperature, i.e. what
    # an in-socket skin sensor measures. T_skin_* are skin-layer means.
    T_interface_intact: np.ndarray | None = None
    T_interface_loc: np.ndarray | None = None
    # Liner-socket interface temperature, i.e. what a sensor between liner and
    # socket measures. T_liner_* are liner mid-thickness node temperatures.
    T_liner_socket_intact: np.ndarray | None = None
    T_liner_socket_loc: np.ndarray | None = None
    initial_state: str = "uniform"
    # v0.2.0 P1.4: True where the prosthesis is off (T_interface_* is then the
    # exposed skin surface temperature).
    doffed: np.ndarray | None = None
    # Fat node temperature (roadmap 2.1); None without a fat layer. With a
    # split fat ring (S1) this is the outer node.
    T_fat: np.ndarray | None = None
    # Inner fat node of a split fat ring (S1); None unless fat_nodes = 2.
    T_fat_inner: np.ndarray | None = None
    # Socket zones of a split socket (LS1); None unless socket_nodes = 2.
    # T_socket is then their area-weighted mean.
    T_socket_intact: np.ndarray | None = None
    T_socket_localized: np.ndarray | None = None

    def mean_skin(self) -> np.ndarray:
        """Area-weighted mean skin temperature."""
        if self.has_localized:
            alpha = self.localized_fraction
            return (1 - alpha) * self.T_skin_intact + alpha * self.T_skin_localized
        return self.T_skin_intact

    def mean_liner(self) -> np.ndarray:
        """Area-weighted mean liner temperature."""
        if self.has_localized:
            alpha = self.localized_fraction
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


def _segment_boundaries(
    activity: ActivityProfile, params: ThermalParameters, t_span: tuple[float, float]
) -> list[float]:
    """Times at which the right-hand side is discontinuous, plus the span ends."""
    t0, t1 = float(t_span[0]), float(t_span[1])
    points = set(activity.breakpoints_sec(t0, t1))
    window = doffing_window(params)
    if window is not None:
        points.update(t for t in window if t0 < t < t1)
    return [t0, *sorted(points), t1]


def _integrate_piecewise(
    make_ode: Callable[[Callable[[float], float], Callable[[float], bool]], Callable],
    activity: ActivityProfile,
    params: ThermalParameters,
    t_span: tuple[float, float],
    y0: np.ndarray,
    t_eval: np.ndarray,
    subject_id: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Integrate across right-hand-side discontinuities one segment at a time.

    An adaptive Runge-Kutta step that straddles a jump in the heat source loses
    its error-control guarantee. Splitting the span at every activity (and
    doffing) breakpoint keeps each segment smooth. For step profiles the
    activity is held at the segment's own level, so the solver's evaluations at
    a segment's end point do not see the next segment's value. The same holds
    for the prosthesis topology (worn or doffed, v0.2.0 P1.4): it is fixed per
    segment from the segment midpoint. ``params.solver_method`` selects the
    solve_ivp method.
    """
    bounds = _segment_boundaries(activity, params, t_span)
    window = doffing_window(params)
    t_out: list[np.ndarray] = []
    y_out: list[np.ndarray] = []
    y = np.asarray(y0, dtype=float)
    n_seg = len(bounds) - 1
    for i in range(n_seg):
        a, b = bounds[i], bounds[i + 1]
        if b <= a:
            continue
        last = i == n_seg - 1
        mask = (t_eval >= a) & ((t_eval <= b) if last else (t_eval < b))
        seg_eval = t_eval[mask]
        if activity.interpolation == "step":
            level = activity.activity_at(a)

            def activity_fn(_t: float, _level: float = level) -> float:
                return _level

        else:
            activity_fn = activity.activity_at
        mid = 0.5 * (a + b)
        seg_doffed = window is not None and window[0] <= mid < window[1]

        def doffed_fn(_t: float, _d: bool = seg_doffed) -> bool:
            return _d

        # Always request the segment end so the state can be carried forward.
        req = np.unique(np.append(seg_eval, b))
        sol = solve_ivp(
            make_ode(activity_fn, doffed_fn),
            (a, b),
            y,
            t_eval=req,
            method=getattr(params, "solver_method", "RK45"),
            rtol=params.rtol,
            atol=params.atol,
            max_step=params.max_step,
        )
        if not sol.success:
            raise RuntimeError(f"Integration failed for {subject_id}: {sol.message}")
        keep = np.isin(sol.t, seg_eval)
        t_out.append(sol.t[keep])
        y_out.append(sol.y[:, keep])
        y = sol.y[:, -1]
    return np.concatenate(t_out), np.concatenate(y_out, axis=1)


SKIN_EMISSIVITY = 0.98  # human skin, long-wave infrared
INITIAL_STATES = ("steady_state", "donning", "uniform")


def bare_limb_heat_balance(
    T: np.ndarray,
    geometry: Geometry,
    conductances: ThermalConductances,
    params: ThermalParameters,
    activity: float = 0.0,
) -> np.ndarray:
    """Net heat (W) into muscle, intact skin and localized skin of a bare limb.

    "Bare limb" = no liner or socket (before donning / after doffing,
    v0.2.0 P1.3). Each skin zone loses heat through the outer half of the skin
    layer and then by convection (``h_base``) plus linearised radiation
    (emissivity 0.98) from the skin surface, and by transepidermal diffusion
    to the room air (dry skin; sweating is not included). The ulcer dressing
    layer stays on the localized zone (v0.2.0 P1.4). Uses the same exposed-
    surface law as the doffed phase of the ODE.

    With a fat node (roadmap 2.1) ``T`` has a fourth entry, the fat
    temperature, and a fourth balance is returned; the muscle then couples to
    the skin zones only through the fat. A split fat ring (S1) adds a fifth
    entry, the inner fat node, to which the muscle couples.
    """
    c = conductances
    T_m, T_si, T_sl = T[:3]
    T_f = T[3] if c.has_fat else 0.0
    split = c.has_fat and c.split_fat
    T_fi = T[4] if split else T_f
    open_air = replace(params, liner_seal_factor=1.0)
    Q_m, Q_s = metabolic_heat_rate(activity, params, c.V_muscle, c.V_skin_intact + c.V_skin_loc)
    F_m = muscle_flow_multiplier(activity, params)
    T_art = arterial_temperature(F_m, params, core_temperature_offset_steady(activity, params))
    h_conv = convective_coefficient(params, activity)
    G_ms, G_ms_loc = muscle_skin_conductances(c, params, F_m)
    G_mf, G_fs, G_fs_loc = fat_conductances(c, params, F_m)
    alpha = params.localized_fraction
    out = [
        Q_m
        + perfusion_heat_rate(T_m, params.perfusion_muscle, c.V_muscle, params, T_art, F_m)
        + G_ms * (T_si - T_m)
        + G_ms_loc * (T_sl - T_m)
        + G_mf * (T_fi - T_m)
    ]
    zones = (
        (
            T_si,
            T_sl,
            1 - alpha,
            c.R_skin_surf_intact,
            c.A_skin_intact,
            c.V_skin_intact,
            1.0,
            0.0,
            G_ms,
            1.0,
            G_fs,
        ),
        (
            T_sl,
            T_si,
            alpha,
            c.R_skin_surf_loc + c.R_dressing_loc,
            c.A_skin_loc,
            c.V_skin_loc,
            params.loc_perfusion_scale,
            params.hotspot_heat_w,
            G_ms_loc,
            params.loc_moisture_boost,
            G_fs_loc,
        ),
    )
    for T_z, T_other, frac, R_in, A_z, V_z, perf_scale, extra, G_mz, boost, G_fz in zones:
        Q_out, _ = exposed_surface_loss(T_z, R_in, A_z, h_conv, params, SKIN_EMISSIVITY)
        E = microclimate_moisture(T_z, activity, 0.0, open_air, boost)["E"]
        out.append(
            Q_s * frac
            + extra
            + perfusion_heat_rate(
                T_z,
                params.perfusion_skin * perf_scale * vasomotor_equilibrium(T_z, params),
                V_z,
                params,
                T_art,
            )
            + G_mz * (T_m - T_z)
            + G_fz * (T_f - T_z)
            + c.G_lat_s * (T_other - T_z)
            - Q_out
            - E * LATENT_HEAT_VAPORIZATION_J_KG * A_z
        )
    if split:
        out.append(
            sum(fat_heat_terms(T_f, c, params, T_art))
            + c.G_ff * (T_fi - T_f)
            + G_fs * (T_si - T_f)
            + G_fs_loc * (T_sl - T_f)
        )
        out.append(
            sum(fat_heat_terms(T_fi, c, params, T_art, inner=True))
            + G_mf * (T_m - T_fi)
            + c.G_ff * (T_f - T_fi)
        )
    elif c.has_fat:
        out.append(
            sum(fat_heat_terms(T_f, c, params, T_art))
            + G_mf * (T_m - T_f)
            + G_fs * (T_si - T_f)
            + G_fs_loc * (T_sl - T_f)
        )
    return np.array(out)


def bare_limb_steady_state(
    geometry: Geometry,
    conductances: ThermalConductances,
    params: ThermalParameters,
    activity: float = 0.0,
) -> np.ndarray:
    """Steady [T_muscle, T_skin_intact, T_skin_loc] of the bare limb (°C),
    followed by T_fat when the geometry has a fat layer (roadmap 2.1), and by
    the inner fat node when the fat ring is split (S1)."""
    x0 = (
        [35.0, 32.0, 32.0]
        + ([33.5] if conductances.has_fat else [])
        + ([34.2] if conductances.has_fat and conductances.split_fat else [])
    )
    sol = root(
        bare_limb_heat_balance,
        x0=np.array(x0),
        args=(geometry, conductances, params, activity),
        tol=1e-10,
    )
    if not sol.success:
        raise RuntimeError(f"Bare-limb steady state did not converge: {sol.message}")
    return sol.x


def prosthesis_steady_state(
    ode_system,
    n_temp: int,
    t0: float,
    a0: float,
    guess: float = 32.5,
) -> np.ndarray:
    """Steady nodal temperatures with the prosthesis on, at activity level ``a0``.

    Moisture films are held at zero, the hyperemia state at ``a0`` and the
    core rise at its steady value for ``a0`` (P1.6). Under a sealed liner the
    latent term is negligible, so the film does not affect the thermal steady
    state appreciably.
    """
    core0 = core_temperature_offset_steady(a0, ode_system.params)

    def f(T: np.ndarray) -> np.ndarray:
        y = np.concatenate([T, [0.0, 0.0, a0, core0]])
        return ode_system(t0, y)[:n_temp] * ode_system.capacitances

    sol = root(f, x0=np.full(n_temp, guess), tol=1e-10)
    if not sol.success:
        raise RuntimeError(f"Prosthesis steady state did not converge: {sol.message}")
    return sol.x


def simulate_subject(
    subject_id: str,
    condition: str,
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
    activity: ActivityProfile = DEFAULT_ACTIVITY,
    t_span: tuple[float, float] = (0, 35 * 60),
    t_eval: np.ndarray | None = None,
    initial_temp: float | None = None,
    has_localized: bool = True,
    initial_state: str | None = None,
) -> SimulationResult:
    """Run thermal simulation for a single subject.

    The caller's ``geometry`` is not modified: the liner radius is set from
    ``liner.thickness_m`` on a copy (v0.1.x mutated the argument).

    Initial state (v0.2.0 P1.3):
        "steady_state": resting equilibrium with the prosthesis on, at the
            initial activity level (default when ``initial_temp`` is None).
        "donning": tissue at the bare-limb resting equilibrium; liner and
            socket at ambient temperature (prosthesis just put on).
        "uniform": every node at ``initial_temp`` (v0.1.x; default when
            ``initial_temp`` is given; 32.5 °C if it is None).
    """
    if initial_state is None:
        initial_state = "uniform" if initial_temp is not None else "steady_state"
    if initial_state not in INITIAL_STATES:
        raise ValueError(f"initial_state must be one of {INITIAL_STATES}, got {initial_state!r}")
    geometry = geometry.with_liner(liner)
    if (
        getattr(params, "doffing_active", False)
        and getattr(params, "doffing_model", "bare_limb") == "legacy"
        and getattr(params, "solver_method", "RK45") == "RK45"
    ):
        # v0.2.0 P1.4: the legacy doffing model (1e10 W/K conductances) is
        # stiff; the explicit solver stalls (more than 120 s for one run).
        warnings.warn(
            "doffing_model='legacy' is stiff; using solver_method='LSODA'",
            RuntimeWarning,
            stacklevel=2,
        )
        params = replace(params, solver_method="LSODA")
    if not has_localized:
        # The 4-node model represents a uniform limb: both zones must be
        # identical for the single skin/liner node to be consistent. v0.1.x let
        # k_skin_loc (default 0.36 vs 0.42) alter the muscle coupling and
        # silently ignored hotspot_heat_w here.
        params = replace(
            params,
            k_skin_loc=MATERIAL_PROPERTIES["skin"].k,
            hotspot_heat_w=0.0,
            loc_gap_resistance=0.0,
            loc_moisture_boost=1.0,
            loc_perfusion_scale=1.0,
        )

    # Compute conductances
    conductances = compute_conductances(geometry, liner, params)

    # Initial conditions: temperatures, two film states (kg/m², initially dry)
    # and the lagged hyperemia activity (starts at the initial activity level).
    a0 = activity.activity_at(float(t_span[0]))
    split_fat = conductances.has_fat and conductances.split_fat
    split_socket = conductances.split_socket and has_localized
    n_temp = temperature_state_size(conductances, has_localized)
    # G3: a warm start in a cold room computes the initial state at the
    # pre-session ambient (``params.pre_ambient_c``); None keeps t_ambient.
    params0 = (
        params
        if params.pre_ambient_c is None
        else replace(params, t_ambient=float(params.pre_ambient_c))
    )
    if initial_state == "uniform":
        T0 = np.full(n_temp, 32.5 if initial_temp is None else float(initial_temp))
    elif initial_state == "steady_state":
        ode0 = create_ode_system(
            conductances, liner, params0, lambda _t: a0, has_localized, geometry=geometry
        )
        T0 = prosthesis_steady_state(ode0, n_temp, float(t_span[0]), a0)
    else:  # donning
        bare = bare_limb_steady_state(geometry, conductances, params0, a0)
        T_m0, T_si0, T_sl0 = bare[:3]
        ta = params0.t_ambient
        T0 = (
            np.array([T_m0, T_si0, T_sl0, ta, ta, ta])
            if has_localized
            else np.array([T_m0, T_si0, ta, ta])
        )
        if conductances.has_fat:
            T0 = np.append(T0, bare[3:])
        if split_socket:
            T0 = np.append(T0, ta)
    # Core rise (P1.6): at its equilibrium for the initial activity, like the
    # tissue in the steady-state and donning starts; 0 for the v0.1 uniform start.
    core0 = 0.0 if initial_state == "uniform" else core_temperature_offset_steady(a0, params)
    y0 = np.concatenate([T0, [0.0, 0.0, a0, core0]])
    if params.skin_vasomotor != "off":
        # H2.2a: vasomotor states start at equilibrium with the initial skin.
        T_si0 = T0[1]
        T_sl0 = T0[2] if has_localized else T0[1]
        y0 = np.concatenate(
            [y0, [vasomotor_equilibrium(T_si0, params), vasomotor_equilibrium(T_sl0, params)]]
        )

    # Time evaluation points
    if t_eval is None:
        t_eval = np.linspace(t_span[0], t_span[1], 200)
    t_eval = np.asarray(t_eval, dtype=float)

    sol_t, sol_y = _integrate_piecewise(
        lambda activity_fn, doffed_fn: create_ode_system(
            conductances,
            liner,
            params,
            activity_fn,
            has_localized,
            geometry=geometry,
            doffed_fn=doffed_fn,
        ),
        activity,
        params,
        t_span,
        y0,
        t_eval,
        subject_id,
    )

    # Extract temperatures and area-specific moisture film states.
    n_base = 6 if has_localized else 4
    T_fat = sol_y[n_base] if conductances.has_fat else None
    T_fat_inner = sol_y[n_base + 1] if split_fat else None
    if has_localized:
        T_m, T_si, T_sl, T_li, T_ll, T_k = sol_y[:n_base]
    else:
        T_m, T_si, T_li, T_k = sol_y[:n_base]
        T_sl = T_si
        T_ll = T_li
    T_ki, T_kl = T_k, T_k  # the socket seen by each zone
    if split_socket:
        T_kl = sol_y[n_temp - 1]
        T_k = (1 - params.localized_fraction) * T_ki + params.localized_fraction * T_kl
    M_film_intact = sol_y[n_temp]
    M_film_loc = sol_y[n_temp + 1]
    a_perf = sol_y[n_temp + 2]
    core_offset = sol_y[n_temp + 3]

    # Activity at each time point
    act = np.array([activity.activity_at(t) for t in sol_t])

    # Moisture diagnostics (v0.2.0 P1.1), evaluated on the output grid
    diag_ode = create_ode_system(
        conductances,
        liner,
        params,
        lambda t: activity.activity_at(t),
        has_localized,
        geometry=geometry,
    )
    diags = [diag_ode.moisture_diagnostics(t, sol_y[:, k]) for k, t in enumerate(sol_t)]
    rh_i = np.array([d["rh_mc_intact"] for d in diags])
    rh_l = np.array([d["rh_mc_loc"] for d in diags])
    sweat_kg_s = np.array([d["sweat_kg_s"] for d in diags])
    escape_kg_s = np.array([d["escape_kg_s"] for d in diags])
    if len(sol_t) > 1 and np.all(np.isfinite(sweat_kg_s)):
        sweat_g = float(trapezoid(sweat_kg_s, sol_t) * 1e3)
        escape_g = float(trapezoid(escape_kg_s, sol_t) * 1e3)
    else:
        sweat_g = escape_g = None
    # Sensor observable and topology on the output grid (P1.3/P1.4)
    terms = [diag_ode.heat_terms(t, sol_y[:, k]) for k, t in enumerate(sol_t)]
    T_if_i = np.array([d["T_interface_intact"] for d in terms])
    T_if_l = np.array([d["T_interface_loc"] for d in terms])
    doffed = np.array([bool(d["doffed"]) for d in terms])

    return SimulationResult(
        time_sec=sol_t,
        time_min=sol_t / 60.0,
        T_muscle=T_m,
        T_skin_intact=T_si,
        T_skin_localized=T_sl,
        T_liner_intact=T_li,
        T_liner_localized=T_ll,
        T_socket=T_k,
        M_film_intact=M_film_intact,
        M_film_loc=M_film_loc,
        activity=act,
        has_localized=has_localized,
        subject_id=subject_id,
        condition=condition,
        localized_fraction=params.localized_fraction if has_localized else 0.0,
        perfusion_activity=a_perf,
        core_temperature_offset=core_offset,
        microclimate_rh_intact=rh_i,
        microclimate_rh_loc=rh_l,
        sweat_produced_g=sweat_g,
        vapour_escaped_g=escape_g,
        T_interface_intact=T_if_i,
        T_interface_loc=T_if_l,
        T_liner_socket_intact=T_li + conductances.liner_socket_weight * (T_ki - T_li),
        T_liner_socket_loc=T_ll + conductances.liner_socket_weight * (T_kl - T_ll),
        initial_state=initial_state,
        doffed=doffed,
        T_fat=T_fat,
        T_fat_inner=T_fat_inner,
        T_socket_intact=T_ki if split_socket else None,
        T_socket_localized=T_kl if split_socket else None,
    )

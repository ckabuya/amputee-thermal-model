"""1-D radial finite-volume reference model (v0.2.0 P2.3).

The production model lumps each layer (muscle, skin, liner, socket) into one
temperature. This module solves the same physics with the radial temperature
profile resolved, to measure the error that lumping introduces:

    ρc ∂T/∂t = (1/r) ∂/∂r (k r ∂T/∂r) + q_met + ω ρ_b c_b (T_art − T)

on an axisymmetric cylinder (length L, ends adiabatic, as in the lumped
model). Everything except the spatial discretisation is shared with
``core.solver``: metabolic heat, perfusion with exercise hyperemia and its lag
``a_perf``, the flow-dependent arterial temperature with the exercise core rise
δ (P0.5, P1.6), the sweat-film/vapour model (P1.1) and the socket surface loss
(convection + radiation, P0.2). Differences, by construction:

* the latent heat of evaporation is removed **at the skin-liner interface**
  (where it physically occurs); the lumped model removes it from the skin node;
* the interface temperature (the sensor observable, P1.3) is the actual
  temperature at r = r_skin, from flux continuity, instead of the lumped
  weighted average of the skin and liner nodes.

Discretisation: finite volumes with uniform cells within each layer; cell
centres at the log-mean radius; conductance between cells from the exact
annular resistances ``ln(r_b/r_a)/(2πkL)``; the central cell uses the
solid-cylinder mean-to-surface resistance ``1/(8πkL)``. The scheme is
conservative and second order in the cell size; grid convergence is checked
in tests/test_reference_fd.py.

Scope: the 4-node configuration (no localized zone), worn prosthesis (no
doffing), cylinder geometry (``distal_taper_ratio = 1``).

Subcutaneous fat (roadmap 2.1, V1): when ``Geometry.fat_thickness`` > 0 a fat
layer of ``FDGrid.fat`` cells lies between muscle and skin, with the same
physics as the lumped fat node (IT'IS fat properties, basal heat
``q_basal_fat_vol``, resting perfusion ``perfusion_fat`` at the arterial
temperature, no hyperaemia). With no fat the layer has no cells and the model
is the previous one. The A1 arterial inflow (time-dependent resting arterial
temperature) and the H2.2b exercise skin perfusion act as in the lumped model;
both are off at the defaults. Liner-socket friction (H2.4) is not represented.

Bone core (B1, bound only): ``build_model(..., bone=BoneSpec(...))`` replaces
the inner part of the muscle cylinder (radius ``BoneSpec.radius_m``, outer
muscle radius unchanged) with a bone core of its own properties, heat
generation and resting perfusion at the arterial temperature (no hyperaemia;
scaled by ``perfusion_scale`` like every tissue). ``BONE_TISSUES`` holds the
IT'IS V5.0 values for cortical bone and yellow marrow. Without ``bone`` the
model is unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import root
from scipy.sparse import lil_matrix

from ..core.parameters import (
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    LinerSpec,
    ThermalParameters,
)
from ..core.solver import (
    LATENT_HEAT_VAPORIZATION_J_KG,
    SKIN_EMISSIVITY,
    _segment_boundaries,
    ambient_heat_loss,
    arterial_temperature,
    convective_coefficient,
    core_temperature_offset_steady,
    exposed_surface_loss,
    microclimate_moisture,
    moisture_film_derivative,
    muscle_flow_multiplier,
    skin_exercise_multiplier,
    skin_reflex_multiplier,
)

# Layer indices. "bone" (B1) is listed last so that the other indices are
# unchanged; radially it is the innermost layer.
LAYERS = ("muscle", "fat", "skin", "liner", "socket", "bone")
MUSCLE, FAT, SKIN, LINER, SOCKET, BONE = range(len(LAYERS))
RADIAL_ORDER = ("bone", "muscle", "fat", "skin", "liner", "socket")
TISSUE_LAYERS = (BONE, MUSCLE, FAT, SKIN)


@dataclass(frozen=True)
class BoneSpec:
    """Central bone core (B1): radius (m), k (W/m·K), ρc (J/m³K), resting
    perfusion (1/s, before ``perfusion_scale``) and heat generation (W/m³)."""

    radius_m: float
    k: float
    rho_c: float
    perfusion: float
    q_vol: float


# IT'IS V5.0 (local database): perfusion ml/min/kg × ρ / 6e7 -> 1/s; heat
# W/kg × ρ -> W/m³. Whole-body tissue averages.
BONE_TISSUES = {
    "cortical": {"k": 0.32, "rho_c": 1908.0 * 1312.833, "perfusion": 10 * 1908.0 / 6e7,
                 "q_vol": 0.154868932 * 1908.0},
    "yellow_marrow": {"k": 0.192135101, "rho_c": 980.0 * 2065.0, "perfusion": 30 * 980.0 / 6e7,
                      "q_vol": 0.464606796 * 980.0},
}  # fmt: skip


def bone_spec(tissue: str, radius_m: float) -> BoneSpec:
    return BoneSpec(radius_m=radius_m, **BONE_TISSUES[tissue])


@dataclass(frozen=True)
class FDGrid:
    """Cells per layer; ``scale`` multiplies all of them (convergence studies)."""

    muscle: int = 16
    fat: int = 12  # used only when Geometry.fat_thickness > 0
    skin: int = 8
    liner: int = 10
    socket: int = 6
    bone: int = 8  # used only with a bone core (B1)
    scale: int = 1

    def cells(self, has_fat: bool = False, has_bone: bool = False) -> dict[str, int]:
        c = {n: getattr(self, n) * self.scale for n in LAYERS}
        if not has_fat:
            c["fat"] = 0
        if not has_bone:
            c["bone"] = 0
        return c


@dataclass
class FDModel:
    r_faces: np.ndarray  # (N+1,) cell faces, r_faces[0] = 0
    layer: np.ndarray  # (N,) layer index into LAYERS
    k: np.ndarray
    C: np.ndarray  # J/K per cell
    V: np.ndarray  # m^3 per cell
    G: np.ndarray  # (N-1,) conductance between cell i and i+1 (W/K)
    i_skin_out: int  # last skin cell
    R_skin_side: float  # skin cell centre -> interface (K/W)
    R_liner_side: float  # interface -> first liner cell centre (K/W)
    R_out: float  # last socket cell centre -> outer surface (K/W)
    A_out: float
    A_skin: float
    params: ThermalParameters
    bone: BoneSpec | None = None
    i_liner_out: int = -1  # last liner cell
    R_liner_out: float = 0.0  # last liner cell centre -> liner outer face (K/W)

    @property
    def n(self) -> int:
        return len(self.C)

    def layer_mean(self, T: np.ndarray, name: str) -> np.ndarray:
        m = self.layer == LAYERS.index(name)
        return (self.C[m] @ T[m]) / self.C[m].sum()


def build_model(
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
    grid: FDGrid = FDGrid(),
    bone: BoneSpec | None = None,
) -> FDModel:
    if getattr(geometry, "distal_taper_ratio", 1.0) != 1.0:
        raise ValueError("the finite-volume reference is a cylinder: distal_taper_ratio must be 1")
    if getattr(params, "interface_friction_w_m2", 0.0) > 0.0:
        raise NotImplementedError("the finite-volume reference has no friction source")
    g = geometry.with_liner(liner)
    L = g.length
    has_fat = g.fat_thickness > 0.0
    has_bone = bone is not None and bone.radius_m > 0.0
    if has_bone and not 0.0 < bone.radius_m < g.r_muscle_out:
        raise ValueError("bone radius must lie inside the muscle cylinder")
    r_b = bone.radius_m if has_bone else 0.0
    bounds = [0.0, r_b, g.r_muscle_out, g.r_fat_out, g.r_skin_out, g.r_liner_out, g.r_socket_out]
    props = {
        "bone": (bone.k, bone.rho_c) if has_bone else (1.0, 1.0),
        "muscle": (MATERIAL_PROPERTIES["muscle"].k, MATERIAL_PROPERTIES["muscle"].rho * MATERIAL_PROPERTIES["muscle"].cp),
        "fat": (MATERIAL_PROPERTIES["fat"].k, MATERIAL_PROPERTIES["fat"].rho * MATERIAL_PROPERTIES["fat"].cp),
        "skin": (MATERIAL_PROPERTIES["skin"].k, MATERIAL_PROPERTIES["skin"].rho * MATERIAL_PROPERTIES["skin"].cp),
        "liner": (liner.k, liner.rho * liner.cp),
        "socket": (MATERIAL_PROPERTIES["socket"].k, MATERIAL_PROPERTIES["socket"].rho * MATERIAL_PROPERTIES["socket"].cp),
    }  # fmt: skip
    faces, layer, k, rc = [0.0], [], [], []
    for ri, name in enumerate(RADIAL_ORDER):
        n = grid.cells(has_fat, has_bone)[name]
        f = np.linspace(bounds[ri], bounds[ri + 1], n + 1)[1:]
        faces.extend(f.tolist())
        layer.extend([LAYERS.index(name)] * n)
        k.extend([props[name][0]] * n)
        rc.extend([props[name][1]] * n)
    r = np.array(faces)
    layer = np.array(layer)
    k = np.array(k)
    V = np.pi * (r[1:] ** 2 - r[:-1] ** 2) * L
    C = V * np.array(rc)
    centre = np.sqrt(r[:-1] * r[1:])  # log-mean radius (0 for the central cell)

    def R_in(i):  # centre of cell i -> its inner face
        return np.log(centre[i] / r[i]) / (2 * np.pi * k[i] * L)

    def R_out_(i):  # centre of cell i -> its outer face
        if i == 0:
            return 1.0 / (8 * np.pi * k[0] * L)  # solid cylinder, uniform source
        return np.log(r[i + 1] / centre[i]) / (2 * np.pi * k[i] * L)

    gap = params.interface_gap_resistance
    i_liner_last = int(np.where(layer == LINER)[0][-1])
    G = []
    for i in range(len(C) - 1):
        R = R_out_(i) + R_in(i + 1)
        if i == i_liner_last and gap > 0:
            R += gap / (2 * np.pi * r[i + 1] * L)
        G.append(1.0 / R)
    i_skin_out = int(np.where(layer == SKIN)[0][-1])
    return FDModel(
        r_faces=r,
        layer=layer,
        k=k,
        C=C,
        V=V,
        G=np.array(G),
        i_skin_out=i_skin_out,
        R_skin_side=R_out_(i_skin_out),
        R_liner_side=R_in(i_skin_out + 1),
        R_out=R_out_(len(C) - 1),
        A_out=2 * np.pi * r[-1] * L,
        A_skin=2 * np.pi * g.r_skin_out * L,
        params=params,
        bone=bone if has_bone else None,
        i_liner_out=i_liner_last,
        R_liner_out=R_out_(i_liner_last),
    )


def _sources(m: FDModel, T, activity, a_perf, core_offset, t=None):
    """Metabolic + perfusion heat per cell (W)."""
    p = m.params
    F = muscle_flow_multiplier(a_perf, p)
    F_s = skin_exercise_multiplier(a_perf, p) * skin_reflex_multiplier(p, t)  # H2.2b, VC1
    T_art = arterial_temperature(F, p, core_offset, t)
    rho_cb = MATERIAL_PROPERTIES["blood"].rho * MATERIAL_PROPERTIES["blood"].cp
    q = np.zeros_like(T)
    mus = m.layer == MUSCLE
    fat = m.layer == FAT
    skn = m.layer == SKIN
    q[mus] = (p.q_basal_muscle_vol + activity * p.q_walk_muscle_vol) * m.V[mus]
    q[mus] += p.perfusion_muscle * p.perfusion_scale * F * rho_cb * m.V[mus] * (T_art - T[mus])
    q[fat] = p.q_basal_fat_vol * m.V[fat]
    q[fat] += p.perfusion_fat * p.perfusion_scale * rho_cb * m.V[fat] * (T_art - T[fat])
    q[skn] = p.q_basal_skin_vol * m.V[skn]
    q[skn] += p.perfusion_skin * p.perfusion_scale * F_s * rho_cb * m.V[skn] * (T_art - T[skn])
    if m.bone is not None:
        b = m.layer == BONE
        q[b] = m.bone.q_vol * m.V[b]
        q[b] += m.bone.perfusion * p.perfusion_scale * rho_cb * m.V[b] * (T_art - T[b])
    return q


def _rhs(m: FDModel, t, y, activity, bare=False):
    """State: N cell temperatures, M_film, a_perf, core_offset."""
    p = m.params
    N = m.n
    T = y[:N]
    M_film, a_perf, core_offset = y[N], y[N + 1], y[N + 2]
    dQ = _sources(m, T, activity, a_perf, core_offset, t)
    flux = m.G * (T[1:] - T[:-1])  # into cell i from i+1
    dQ[:-1] += flux
    dQ[1:] -= flux
    i, j = m.i_skin_out, m.i_skin_out + 1
    T_skin_mean = m.layer_mean(T, "skin")
    if bare:
        # Exposed skin (donning initial state only): surface loss and transepidermal
        # vapour from the outer skin face; liner/socket are not in contact.
        dQ[i] -= flux[i]
        dQ[j] += flux[i]
        Q_out, _ = exposed_surface_loss(
            T[i], m.R_skin_side, m.A_skin, convective_coefficient(p, activity), p, SKIN_EMISSIVITY
        )
        E = microclimate_moisture(T_skin_mean, activity, 0.0, replace(p, liner_seal_factor=1.0))[
            "E"
        ]
        dQ[i] -= Q_out + E * LATENT_HEAT_VAPORIZATION_J_KG * m.A_skin
        dM = 0.0
    else:
        # Skin-liner interface node (no capacity) with the latent sink on it.
        dM, evap = moisture_film_derivative(T_skin_mean, activity, M_film, p)
        Q_lat = evap * LATENT_HEAT_VAPORIZATION_J_KG * m.A_skin
        Ga, Gb = 1.0 / m.R_skin_side, 1.0 / m.R_liner_side
        T_if = (Ga * T[i] + Gb * T[j] - Q_lat) / (Ga + Gb)
        dQ[i] += Ga * (T_if - T[i]) - flux[i]
        dQ[j] += Gb * (T_if - T[j]) + flux[i]
        dQ[-1] -= ambient_heat_loss(T[-1], p, m.A_out, activity, R_series=m.R_out)
    da = (activity - a_perf) / max(p.hyperemia_tau_s, 1e-9)
    dc = (core_temperature_offset_steady(activity, p) - core_offset) / max(p.core_tau_s, 1e-9)
    return np.concatenate([dQ / m.C, [dM, da, dc]])


def _t_iface(m: FDModel, y, activity) -> float:
    N = m.n
    T = y[:N]
    i, j = m.i_skin_out, m.i_skin_out + 1
    _, evap = moisture_film_derivative(m.layer_mean(T, "skin"), activity, y[N], m.params)
    Q_lat = evap * LATENT_HEAT_VAPORIZATION_J_KG * m.A_skin
    Ga, Gb = 1.0 / m.R_skin_side, 1.0 / m.R_liner_side
    return float((Ga * T[i] + Gb * T[j] - Q_lat) / (Ga + Gb))


def _jac_sparsity(N: int):
    S = lil_matrix((N + 3, N + 3))
    for i in range(N):
        for j in (i - 1, i, i + 1):
            if 0 <= j < N:
                S[i, j] = 1
    S[:, N:] = 1  # film, a_perf, core offset act on every cell
    S[N:, :] = 1  # the film depends on the skin mean
    return S.tocsr()


def initial_state(m: FDModel, a0: float, kind: str, t0: float = 0.0) -> np.ndarray:
    """Steady or bare-limb (donning) start, as in ``core.solver.simulate_subject``.

    G3 convention: when ``params.pre_ambient_c`` is set, the initial state is
    computed in the pre-session room (``t_ambient = pre_ambient_c``); a donned
    liner and socket then start at that room temperature.
    """
    if m.params.pre_ambient_c is not None:
        m = replace(m, params=replace(m.params, t_ambient=float(m.params.pre_ambient_c)))
    N = m.n
    p = m.params
    core0 = core_temperature_offset_steady(a0, p)
    if kind == "steady_state":

        def f(T):
            return _rhs(m, t0, np.concatenate([T, [0.0, a0, core0]]), a0)[:N] * m.C

        sol = root(f, np.full(N, 32.5), tol=1e-10)
        T0 = sol.x
    elif kind == "donning":
        tissue = np.isin(m.layer, TISSUE_LAYERS)
        nt = int(tissue.sum())
        assert tissue[:nt].all(), "tissue cells must come first"

        def f(Tt):
            T = np.full(N, p.t_ambient)
            T[:nt] = Tt
            return (_rhs(m, t0, np.concatenate([T, [0.0, a0, core0]]), a0, bare=True)[:N] * m.C)[
                :nt
            ]

        sol = root(f, np.full(nt, 33.0), tol=1e-10)
        T0 = np.full(N, p.t_ambient)
        T0[:nt] = sol.x
    else:
        raise ValueError("initial state must be 'steady_state' or 'donning'")
    if not sol.success:
        raise RuntimeError(f"FD initial state did not converge: {sol.message}")
    return np.concatenate([T0, [0.0, a0, core0]])


@dataclass
class FDResult:
    time_min: np.ndarray
    T_interface: np.ndarray
    T_muscle: np.ndarray  # layer means (capacity-weighted)
    T_skin: np.ndarray
    T_liner: np.ndarray
    T_socket: np.ndarray
    profiles: np.ndarray  # (n_t, N) cell temperatures
    r_centres: np.ndarray
    T_fat: np.ndarray | None = None  # layer mean; None without fat
    T_liner_socket: np.ndarray | None = None  # outer face of the liner (LS1)


def simulate_fd(
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
    activity: ActivityProfile,
    t_span: tuple[float, float],
    t_eval: np.ndarray,
    initial: str = "steady_state",
    grid: FDGrid = FDGrid(),
    rtol: float = 1e-8,
    atol: float = 1e-10,
    bone: BoneSpec | None = None,
) -> FDResult:
    """Integrate the reference model piecewise over activity breakpoints (BDF)."""
    m = build_model(geometry, liner, params, grid, bone)
    a0 = activity.activity_at(float(t_span[0]))
    y = initial_state(m, a0, initial, float(t_span[0]))
    t_eval = np.asarray(t_eval, float)
    bounds = _segment_boundaries(activity, params, t_span)
    S = _jac_sparsity(m.n)
    ts, ys = [], []
    for s in range(len(bounds) - 1):
        a, b = bounds[s], bounds[s + 1]
        if b <= a:
            continue
        last = s == len(bounds) - 2
        mask = (t_eval >= a) & ((t_eval <= b) if last else (t_eval < b))
        level = activity.activity_at(a)
        req = np.unique(np.append(t_eval[mask], b))
        sol = solve_ivp(
            lambda t, yy, lv=level: _rhs(m, t, yy, lv),
            (a, b), y, t_eval=req, method="BDF", jac_sparsity=S, rtol=rtol, atol=atol,
        )  # fmt: skip
        if not sol.success:
            raise RuntimeError(sol.message)
        keep = np.isin(sol.t, t_eval[mask])
        ts.append(sol.t[keep])
        ys.append(sol.y[:, keep])
        y = sol.y[:, -1]
    t = np.concatenate(ts)
    Y = np.concatenate(ys, axis=1)
    acts = [activity.activity_at(tt) for tt in t]
    N = m.n
    j = m.i_liner_out
    q_out = m.G[j] * (Y[j] - Y[j + 1])  # W, liner to socket
    return FDResult(
        time_min=t / 60.0,
        T_interface=np.array([_t_iface(m, Y[:, k], acts[k]) for k in range(len(t))]),
        T_muscle=np.array([m.layer_mean(Y[:N, k], "muscle") for k in range(len(t))]),
        T_skin=np.array([m.layer_mean(Y[:N, k], "skin") for k in range(len(t))]),
        T_liner=np.array([m.layer_mean(Y[:N, k], "liner") for k in range(len(t))]),
        T_socket=np.array([m.layer_mean(Y[:N, k], "socket") for k in range(len(t))]),
        profiles=Y[:N].T,
        r_centres=np.sqrt(m.r_faces[:-1] * m.r_faces[1:]),
        T_fat=(
            np.array([m.layer_mean(Y[:N, k], "fat") for k in range(len(t))])
            if (m.layer == FAT).any()
            else None
        ),
        T_liner_socket=Y[j] - q_out * m.R_liner_out,
    )


def bare_limb_surface_temperature(
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
    activity: float = 0.0,
    grid: FDGrid = FDGrid(),
    bone: BoneSpec | None = None,
) -> float:
    """Steady bare-limb skin surface temperature (°C), as the donning initial
    state computes it (G3 convention: in the pre-session room if set)."""
    m = build_model(geometry, liner, params, grid, bone)
    y = initial_state(m, activity, "donning")
    p = (
        m.params
        if m.params.pre_ambient_c is None
        else replace(m.params, t_ambient=float(m.params.pre_ambient_c))
    )
    i = m.i_skin_out
    _, T_surf = exposed_surface_loss(
        y[i], m.R_skin_side, m.A_skin, convective_coefficient(p, activity), p, SKIN_EMISSIVITY
    )
    return float(T_surf)

"""Steady 2-D axisymmetric (r, z) bare-limb reference with a distal end (DE1).

The lumped model and the 1-D reference (``reference_fd``) treat the residual
limb as a cylinder with adiabatic ends. This module resolves the axial
direction as well, for the bare limb at steady state:

    0 = (1/r) ∂/∂r (k r ∂T/∂r) + ∂/∂z (k ∂T/∂z) + q_met + ω ρ_b c_b (T_art − T)

on 0 ≤ z ≤ L. The knee end (z = 0) is adiabatic. The distal end (z = L) is a
flat face with the same layers as the side wall: skin outside, fat inside the
skin, and the muscle core (no bone; B1). Both the side wall and the distal face
lose heat as in ``reference_fd.bare_limb_surface_temperature``: convection plus
linearised radiation (``core.solver.exposed_surface_loss``) and transepidermal
evaporation (``core.solver.microclimate_moisture``), the latter evaluated at
the local mean of the skin layer under each face.

Radial discretisation is the 1-D reference's: uniform cells within each layer,
centres at the log-mean radius, exact annular resistances, and the solid-cylinder
resistance ``1/(8πk dz)`` for the central cell. Axially, the muscle core is
graded towards the distal end and the end layers are uniform. With
``insulated_end=True`` the distal face loses no heat; away from the end
layers every axial slice is then identical, and the model reproduces the 1-D
reference there (tested).

``end_area_factor`` multiplies the exchange area of the distal face (DE1 cell
ER: a hemisphere exposes twice the area of a flat disk of the same radius).

See docs/hypotheses/DE1_distal_end_reference.md.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from ..core.parameters import MATERIAL_PROPERTIES, Geometry, ThermalParameters
from ..core.solver import (
    LATENT_HEAT_VAPORIZATION_J_KG,
    SKIN_EMISSIVITY,
    STEFAN_BOLTZMANN,
    arterial_temperature,
    convective_coefficient,
    exposed_surface_loss,
    microclimate_moisture,
)

MATERIALS = ("muscle", "fat", "skin")
MUSCLE, FAT, SKIN = range(3)


@dataclass(frozen=True)
class Grid2D:
    """Cells per layer (radial, and axial for the end layers); the muscle core is
    graded axially with ``core_z`` cells whose size grows by ``ratio`` away from
    the distal end. ``scale`` multiplies all counts (convergence studies)."""

    muscle: int = 16
    fat: int = 12
    skin: int = 8
    core_z: int = 60
    ratio: float = 1.06
    scale: int = 1


@dataclass
class Model2D:
    r: np.ndarray  # radial faces (nr + 1)
    z: np.ndarray  # axial faces (nz + 1)
    mat: np.ndarray  # (nr, nz) material index
    k: np.ndarray
    V: np.ndarray
    params: ThermalParameters
    geometry: Geometry
    length: float
    insulated_end: bool
    end_area_factor: float

    @property
    def shape(self) -> tuple[int, int]:
        return self.mat.shape


def _faces(bounds: list[float], counts: list[int]) -> np.ndarray:
    out = [bounds[0]]
    for a, b, n in zip(bounds[:-1], bounds[1:], counts, strict=True):
        if b > a and n > 0:
            out.extend(np.linspace(a, b, n + 1)[1:].tolist())
    return np.array(out)


def _graded(length: float, n: int, ratio: float) -> np.ndarray:
    """Faces on [0, length], cells growing by ``ratio`` away from ``length``."""
    w = ratio ** np.arange(n)[::-1]  # largest first (at z = 0)
    return np.concatenate([[0.0], np.cumsum(w / w.sum() * length)])


def build_model(
    geometry: Geometry,
    params: ThermalParameters,
    length: float,
    grid: Grid2D = Grid2D(),
    insulated_end: bool = False,
    end_area_factor: float = 1.0,
) -> Model2D:
    g = geometry
    if getattr(g, "distal_taper_ratio", 1.0) != 1.0:
        raise ValueError("the 2-D reference is a cylinder: distal_taper_ratio must be 1")
    s, f = g.skin_thickness, g.fat_thickness
    r_m = g.r_muscle_out
    r_f = r_m + f
    r_s = r_f + s
    z_core = length - s - f
    if z_core <= 0.0:
        raise ValueError("length must exceed the end layers (skin + fat)")
    sc = grid.scale
    r = _faces([0.0, r_m, r_f, r_s], [grid.muscle * sc, grid.fat * sc, grid.skin * sc])
    z = np.concatenate(
        [
            _graded(z_core, grid.core_z * sc, grid.ratio ** (1.0 / sc)),
            _faces([z_core, z_core + f, length], [grid.fat * sc, grid.skin * sc])[1:],
        ]
    )
    rc = 0.5 * (r[:-1] + r[1:])
    zc = 0.5 * (z[:-1] + z[1:])
    R, Z = np.meshgrid(rc, zc, indexing="ij")
    mat = np.full(R.shape, MUSCLE)
    mat[(R > r_m) | (Z > z_core)] = FAT
    mat[(R > r_f) | (Z > z_core + f)] = SKIN
    k = np.array([MATERIAL_PROPERTIES[m].k for m in MATERIALS])[mat]
    A = np.pi * (r[1:] ** 2 - r[:-1] ** 2)
    V = A[:, None] * np.diff(z)[None, :]
    return Model2D(r, z, mat, k, V, params, g, length, insulated_end, end_area_factor)


def _room(m: Model2D) -> ThermalParameters:
    """G3 convention, as the 1-D bare limb: the pre-session room if set."""
    p = m.params
    return p if p.pre_ambient_c is None else replace(p, t_ambient=float(p.pre_ambient_c))


def _centres(r: np.ndarray) -> np.ndarray:
    return np.sqrt(r[:-1] * r[1:])  # log-mean radius (0 for the central cell)


def _radial_half(m: Model2D, i: int, j: int, outer: bool) -> float:
    """Resistance (K/W) from the centre of cell (i, j) to its inner or outer face."""
    r, c, dz, k = m.r, _centres(m.r), m.z[j + 1] - m.z[j], m.k[i, j]
    if outer:
        if i == 0:
            return 1.0 / (8 * np.pi * k * dz)
        return np.log(r[i + 1] / c[i]) / (2 * np.pi * k * dz)
    return np.log(c[i] / r[i]) / (2 * np.pi * k * dz)


def _surface(T_node, R_in, area, h_conv, p, eps=SKIN_EMISSIVITY):
    """Linear form of ``exposed_surface_loss`` at the current node temperature:
    returns (conductance node -> sink, sink temperature)."""
    T_wall = p.t_ambient + p.radiant_offset_c
    T_mean_k = 0.5 * (T_node + T_wall) + 273.15
    h_rad = 4.0 * eps * STEFAN_BOLTZMANN * T_mean_k**3
    h = h_conv + h_rad
    sink = (h_conv * p.t_ambient + h_rad * T_wall) / h
    return 1.0 / (R_in + 1.0 / (h * area)), sink


def _skin_means(m: Model2D, T: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Capacity-weighted mean of the skin layer under each side face (per j) and
    each distal face (per i)."""
    side = m.mat == SKIN
    side_layer = side & (m.r[1:, None] > m.geometry.r_muscle_out + m.geometry.fat_thickness)
    end_layer = side & (m.z[None, 1:] > m.length - m.geometry.skin_thickness)
    w = m.V
    with np.errstate(invalid="ignore", divide="ignore"):
        per_j = (w * T * side_layer).sum(0) / (w * side_layer).sum(0)
        per_i = (w * T * end_layer).sum(1) / (w * end_layer).sum(1)
    return per_j, per_i


def solve_steady(m: Model2D, tol: float = 1e-10, max_iter: int = 60) -> dict:
    """Steady bare-limb temperatures. Returns the cell field and the skin surface
    temperatures along the side wall (per axial cell) and over the distal face."""
    p = _room(m)
    nr, nz = m.shape
    idx = np.arange(nr * nz).reshape(nr, nz)
    rho_cb = MATERIAL_PROPERTIES["blood"].rho * MATERIAL_PROPERTIES["blood"].cp
    T_art = arterial_temperature(1.0, p, 0.0, None)
    perf = np.array([p.perfusion_muscle, p.perfusion_fat, p.perfusion_skin]) * p.perfusion_scale
    q_vol = np.array([p.q_basal_muscle_vol, p.q_basal_fat_vol, p.q_basal_skin_vol])
    g_perf = (perf * rho_cb)[m.mat] * m.V  # W/K to arterial blood
    q_src = q_vol[m.mat] * m.V + g_perf * T_art

    rows, cols, vals = [], [], []

    def link(a, b, G):
        rows.extend([a, b, a, b])
        cols.extend([a, b, b, a])
        vals.extend([G, G, -G, -G])

    for j in range(nz):
        for i in range(nr - 1):
            R = _radial_half(m, i, j, True) + _radial_half(m, i + 1, j, False)
            link(idx[i, j], idx[i + 1, j], 1.0 / R)
    A = np.pi * (m.r[1:] ** 2 - m.r[:-1] ** 2)
    dz = np.diff(m.z)
    for i in range(nr):
        for j in range(nz - 1):
            R = 0.5 * dz[j] / (m.k[i, j] * A[i]) + 0.5 * dz[j + 1] / (m.k[i, j + 1] * A[i])
            link(idx[i, j], idx[i, j + 1], 1.0 / R)
    K_cond = coo_matrix((vals, (rows, cols)), shape=(nr * nz, nr * nz)).tocsr()

    h_conv = convective_coefficient(p, 0.0)
    side_R = np.array([_radial_half(m, nr - 1, j, True) for j in range(nz)])
    side_A = 2 * np.pi * m.r[-1] * dz
    end_R = 0.5 * dz[-1] / (m.k[:, -1] * A)
    end_A = A * m.end_area_factor
    p_evap = replace(p, liner_seal_factor=1.0)

    T = np.full((nr, nz), 33.0)
    for _ in range(max_iter):
        diag = g_perf.copy()
        rhs = q_src.copy()
        sk_j, sk_i = _skin_means(m, T)
        for j in range(nz):
            G, sink = _surface(T[-1, j], side_R[j], side_A[j], h_conv, p)
            diag[-1, j] += G
            E = microclimate_moisture(sk_j[j], 0.0, 0.0, p_evap)["E"]
            rhs[-1, j] += G * sink - E * LATENT_HEAT_VAPORIZATION_J_KG * side_A[j]
        if not m.insulated_end:
            for i in range(nr):
                G, sink = _surface(T[i, -1], end_R[i], end_A[i], h_conv, p)
                diag[i, -1] += G
                E = microclimate_moisture(sk_i[i], 0.0, 0.0, p_evap)["E"]
                rhs[i, -1] += G * sink - E * LATENT_HEAT_VAPORIZATION_J_KG * end_A[i]
        K = K_cond + coo_matrix((diag.ravel(), (idx.ravel(), idx.ravel())), shape=K_cond.shape)
        T_new = spsolve(K.tocsc(), rhs.ravel()).reshape(nr, nz)
        change = float(np.max(np.abs(T_new - T)))
        T = T_new
        if change < tol:
            break
    else:
        raise RuntimeError("2-D steady state did not converge")

    side = [exposed_surface_loss(T[-1, j], side_R[j], side_A[j], h_conv, p, SKIN_EMISSIVITY)
            for j in range(nz)]  # fmt: skip
    sk_j, sk_i = _skin_means(m, T)
    evap = sum(microclimate_moisture(sk_j[j], 0.0, 0.0, p_evap)["E"] * side_A[j] for j in range(nz))
    if m.insulated_end:
        end = [(0.0, T[i, -1]) for i in range(nr)]
    else:
        end = [exposed_surface_loss(T[i, -1], end_R[i], end_A[i], h_conv, p, SKIN_EMISSIVITY)
               for i in range(nr)]  # fmt: skip
        evap += sum(
            microclimate_moisture(sk_i[i], 0.0, 0.0, p_evap)["E"] * end_A[i] for i in range(nr)
        )
    side_surf = np.array([s[1] for s in side])
    end_surf = np.array([e[1] for e in end])
    q_tissue = float((q_vol[m.mat] * m.V + g_perf * (T_art - T)).sum())
    q_out = sum(s[0] for s in side) + sum(e[0] for e in end)
    q_out += evap * LATENT_HEAT_VAPORIZATION_J_KG
    return {
        "T": T,
        "z_centres": 0.5 * (m.z[:-1] + m.z[1:]),
        "r_centres": 0.5 * (m.r[:-1] + m.r[1:]),
        "side_surface_c": side_surf,
        "end_surface_c": end_surf,
        "Q_tissue_w": q_tissue,  # metabolic + perfusion, into the tissue
        "Q_surface_w": float(q_out),  # surface exchange + evaporation, out
    }


def side_surface_at(result: dict, z: float) -> float:
    """Side-wall skin surface temperature (°C) at axial position ``z`` (m)."""
    return float(np.interp(z, result["z_centres"], result["side_surface_c"]))

"""Resolved (r, θ) cross-section of the limb with a lesion strip (LC1, #101).

The lumped model gives a lesion one node per layer, one muscle node shared with
the intact region, and one sideways conductance per layer. This module resolves
the same cross-section at steady state: solid muscle core, fat if present, skin,
liner, socket, room. The lesion is a full-length strip of the skin with its own
conductivity, perfusion and dressing (contact resistance between skin and
liner). There is no fixed temperature under the tissue.

    (1/r) ∂/∂r (k r ∂T/∂r) + (1/r²) ∂/∂θ (k ∂T/∂θ) + q + β (T_art − T) = 0

Two simplifications of the lumped model can be switched on separately:

- ``tissue="shared"``: one muscle temperature, coupled to every angle of the
  skin through the lumped model's core resistance;
- ``outer="sectors"``: skin, liner and socket as two uniform sectors, joined in
  each layer by the lumped model's lateral conductance. A sector exchanges a
  uniform heat flux with the tissue, set by the mean tissue temperature under it,
  as a lumped node does. (Uniform temperatures would meet the resolved tissue in
  a step at the lesion's edge, where the flux has no finite limit: the result
  would then depend on the grid.)

The layers stay resolved through their thickness in every case. The outer
coefficient (convection plus linearised radiation) comes from the ring's own
undisturbed solution and is the same in all of them.

Method: cell-centred finite volumes on a graded polar grid over half the limb
(the lesion's centre line is a symmetry line), with exact annular resistances
and a face on every layer boundary and on the lesion's edge. ``exact_harmonic``
gives the exact solution for layers without angular structure and for a smooth
cos(nθ) heat source, to check it.

Not included: bone, evaporation, axial conduction.
See docs/hypotheses/LC1_lesion_contrast.md.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np
from scipy.integrate import quad
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu
from scipy.special import ive, kve

from ..core.parameters import MATERIAL_PROPERTIES, Geometry, LinerSpec, ThermalParameters
from ..core.solver import (
    STEFAN_BOLTZMANN,
    arterial_temperature,
    compute_conductances,
    core_temperature_offset_steady,
    muscle_core_resistance,
    muscle_flow_multiplier,
    skin_exercise_multiplier,
    socket_convective_coefficient,
)
from .sensor_patch import PatchGrid, _faces

POSITIONS = ("interface", "liner", "liner_socket")
TISSUES = ("resolved", "shared")
OUTERS = ("resolved", "sectors")
OUTER_LAYERS = ("skin", "liner", "socket")
EDGE_CELL_M = 0.1e-3  # cell at the lesion's edge and at the skin-liner interface
CORE_DEPTH_M = 0.15  # deeper than this below the skin the limb is one cell
RING_GRID = PatchGrid(growth=0.2, max_cell=0.3e-3)  # largest cell across the layers
LATERAL_CELLS = 3.0  # largest cell around the limb, in units of the above


@dataclass(frozen=True)
class RingLayer:
    """One annulus of the limb (the first one is a solid cylinder)."""

    name: str
    r_in: float  # m
    r_out: float  # m
    k: float  # W/(m K)
    beta: float = 0.0  # perfusion ω ρ_b c_b, W/(m³ K)
    q: float = 0.0  # W/m³


@dataclass(frozen=True)
class Ring:
    """Layers from the inside out, the lesion and the two boundary conditions."""

    layers: tuple[RingLayer, ...]
    alpha: float  # share of the circumference under the lesion
    k_lesion: float  # W/(m K)
    perfusion_lesion: float  # factor on the skin's perfusion
    dressing: float  # m²K/W, between skin and liner
    T_arterial: float  # °C
    T_ambient: float  # °C
    h: float  # W/(m² K), convection + linearised radiation
    lateral: dict[str, float]  # the lumped model's, W/(m K) per metre of limb
    core_resistance: Callable[[float], float]  # radius -> mean-to-surface, m K/W

    def layer(self, name: str) -> RingLayer:
        return next(x for x in self.layers if x.name == name)

    @property
    def width(self) -> float:
        """Arc of the lesion at the skin surface (m)."""
        return 2 * math.pi * self.alpha * self.layer("skin").r_out

    def with_lesion_everywhere(self) -> tuple[RingLayer, ...]:
        """Layers of a limb whose whole skin is lesion (without the dressing)."""
        return tuple(
            (
                replace(x, k=self.k_lesion, beta=x.beta * self.perfusion_lesion)
                if x.name == "skin"
                else x
            )
            for x in self.layers
        )


def build_ring(
    geometry: Geometry, liner: LinerSpec, params: ThermalParameters, activity: float = 0.0
) -> Ring:
    """The cross-section of a subject at the steady state of ``activity``."""
    unsupported = {
        "distal_taper_ratio": geometry.distal_taper_ratio != 1.0,
        "hotspot_heat_w": params.hotspot_heat_w != 0.0,
        "interface_gap_resistance": params.interface_gap_resistance != 0.0,
        "interface_friction_w_m2": params.interface_friction_w_m2 != 0.0,
        "radiant_offset_c": params.radiant_offset_c != 0.0,
        "skin_vasomotor": params.skin_vasomotor != "off",
        "skin_reflex_gain_per_c": params.skin_reflex_gain_per_c != 0.0,
        "pre_ambient_c": params.pre_ambient_c is not None,
        "localized_fraction": not 0.0 < params.localized_fraction < 1.0,
    }
    if any(unsupported.values()):
        raise ValueError(f"the ring does not include {[k for k, v in unsupported.items() if v]}")
    g = geometry.with_liner(liner)
    blood = MATERIAL_PROPERTIES["blood"]
    F = muscle_flow_multiplier(activity, params)
    w = params.perfusion_scale * blood.rho * blood.cp

    def tissue(name, r_in, r_out, omega, q):
        return RingLayer(name, r_in, r_out, MATERIAL_PROPERTIES[name].k, omega * w, q)

    q_muscle = params.q_basal_muscle_vol + activity * params.q_walk_muscle_vol
    layers = [tissue("muscle", 0.0, g.r_muscle_out, params.perfusion_muscle * F, q_muscle)]
    if g.fat_thickness > 0:
        layers.append(
            tissue("fat", g.r_muscle_out, g.r_fat_out, params.perfusion_fat, params.q_basal_fat_vol)
        )
    omega_skin = params.perfusion_skin * skin_exercise_multiplier(activity, params)
    layers += [
        tissue("skin", g.r_fat_out, g.r_skin_out, omega_skin, params.q_basal_skin_vol),
        RingLayer("liner", g.r_skin_out, g.r_liner_out, liner.k),
        RingLayer("socket", g.r_liner_out, g.r_socket_out, MATERIAL_PROPERTIES["socket"].k),
    ]
    c = compute_conductances(
        g, liner, replace(params, socket_nodes=2, lateral_model="layer_cross_section")
    )
    ring = Ring(
        layers=tuple(layers),
        alpha=params.localized_fraction,
        k_lesion=params.k_skin_loc,
        perfusion_lesion=params.loc_perfusion_scale,
        dressing=params.loc_gap_resistance,
        T_arterial=arterial_temperature(
            F, params, core_temperature_offset_steady(activity, params)
        ),
        T_ambient=params.t_ambient,
        h=1.0,
        lateral={
            "skin": c.G_lat_s / g.length,
            "liner": c.G_lat_l / g.length,
            "socket": c.G_lat_k / g.length,
        },
        core_resistance=lambda r: muscle_core_resistance(r, 1.0, params, F),
    )
    # Radiation linearised at the undisturbed outer surface (fixed point).
    h_conv = socket_convective_coefficient(params, activity)
    T_inf = params.t_ambient + 273.15
    T_s = T_inf + 2.0
    for _ in range(50):
        h_rad = params.emissivity * STEFAN_BOLTZMANN * (T_s**2 + T_inf**2) * (T_s + T_inf)
        ring = replace(ring, h=h_conv + h_rad)
        T_new = exact_harmonic(ring).temperature(layers[-1].r_out) + 273.15
        if abs(T_new - T_s) < 1e-10:
            break
        T_s = T_new
    return ring


# --- exact solutions ---------------------------------------------------------


class ExactHarmonic:
    """Radial amplitude of the cos(nθ) part of the exact layered solution."""

    def __init__(self, ring: Ring, layers: tuple, n: int, contact: float, source: float):
        self.ring, self.layers, self.n, self.source = ring, layers, n, source
        m = len(layers)
        # Unknowns: the regular solution in the core, two solutions elsewhere.
        col = lambda i: [0] if i == 0 else [2 * i - 1, 2 * i]  # noqa: E731
        A, b = np.zeros((2 * m - 1, 2 * m - 1)), np.zeros(2 * m - 1)
        self.c = np.zeros(2 * m - 1)
        row = 0
        for i, x in enumerate(layers):
            v, d, p, dp = self._at(i, x.r_out)
            if i == m - 1:  # -k T' = h (T - T_ambient)
                A[row, col(i)] = x.k * d + ring.h * v
                b[row] = -x.k * dp - ring.h * p + ring.h * (ring.T_ambient if n == 0 else 0.0)
                break
            y = layers[i + 1]
            R = contact if x.name == "skin" else 0.0
            v2, d2, p2, dp2 = self._at(i + 1, x.r_out)
            A[row, col(i)], A[row, col(i + 1)] = v + R * x.k * d, -v2
            b[row] = p2 - p - R * x.k * dp
            A[row + 1, col(i)], A[row + 1, col(i + 1)] = x.k * d, -y.k * d2
            b[row + 1] = y.k * dp2 - x.k * dp
            row += 2
        self.c = np.linalg.solve(A, b)
        self.col = col

    def _basis(self, i: int, r: float) -> tuple[np.ndarray, np.ndarray]:
        """Homogeneous solutions of layer ``i`` and their derivatives at ``r``."""
        x, n = self.layers[i], self.n
        if x.beta > 0:
            m = math.sqrt(x.beta / x.k)
            z = m * r
            grow = math.exp(m * (r - x.r_out))
            v = [ive(n, z) * grow]
            d = [m * (ive(n + 1, z) + (n / z * ive(n, z) if n else 0.0)) * grow]
            if i:
                fall = math.exp(-m * (r - x.r_in))
                v.append(kve(n, z) * fall)
                d.append(m * (-kve(n + 1, z) + n / z * kve(n, z)) * fall)
        elif n == 0:
            v, d = [1.0], [0.0]
            if i:
                v.append(math.log(r / x.r_in))
                d.append(1.0 / r)
        else:
            v, d = [(r / x.r_out) ** n], [n / r * (r / x.r_out) ** n]
            if i:
                v.append((r / x.r_in) ** -n)
                d.append(-n / r * (r / x.r_in) ** -n)
        return np.array(v), np.array(d)

    def _at(self, i: int, r: float) -> tuple:
        """Basis, its derivative, particular solution and its derivative at ``r``."""
        x = self.layers[i]
        v, d = self._basis(i, r)
        if self.n == 0:
            if x.beta > 0:
                return v, d, self.ring.T_arterial + x.q / x.beta, 0.0
            return v, d, -x.q * r**2 / (4 * x.k), -x.q * r / (2 * x.k)
        if x.name != "skin" or self.source == 0.0:
            return v, d, 0.0, 0.0
        # Variation of parameters. r (v0 v1' - v0' v1) does not depend on r.
        wronskian = r * (v[0] * d[1] - d[0] * v[1])

        def moment(j, a, b):
            return quad(lambda s: s * self._basis(i, s)[0][j], a, b, epsabs=0, epsrel=1e-11)[0]

        inner = moment(0, x.r_in, r) if r > x.r_in else 0.0
        outer = moment(1, r, x.r_out) if r < x.r_out else 0.0
        f = -self.source / (x.k * wronskian)
        return v, d, f * (v[1] * inner + v[0] * outer), f * (d[1] * inner + d[0] * outer)

    def temperature(self, r: float, layer: str | None = None) -> float:
        """Amplitude at ``r``; at a boundary on the inner side unless ``layer`` is given."""
        i = next(
            j
            for j, x in enumerate(self.layers)
            if (x.name == layer if layer else r <= x.r_out * (1 + 1e-12))
        )
        v, _, p, _ = self._at(i, r)
        return float(self.c[self.col(i)] @ v + p)

    def positions(self) -> dict[str, float]:
        """Amplitudes at the three positions, and at the liner's mid-thickness."""
        x = next(z for z in self.layers if z.name == "liner")
        u, w = np.polynomial.legendre.leggauss(12)
        r = 0.5 * (x.r_in + x.r_out) + 0.5 * (x.r_out - x.r_in) * u
        T = np.array([self.temperature(v, "liner") for v in r])
        return {
            "interface": self.temperature(x.r_in, "skin"),
            "liner": float((w * r) @ T / (w @ r)),
            "liner_mid": self.temperature(0.5 * (x.r_in + x.r_out), "liner"),
            "liner_socket": self.temperature(x.r_out, "liner"),
        }


def exact_harmonic(
    ring: Ring, n: int = 0, lesion: bool = False, source: float = 0.0
) -> ExactHarmonic:
    """n = 0: the undisturbed limb, or one whose whole skin is lesion.

    n ≥ 1: the response to a heat source ``source·cos(nθ)`` (W/m³) in the skin.
    """
    if n > 0 and lesion:
        raise ValueError("a harmonic source is solved without a lesion")
    layers = ring.with_lesion_everywhere() if lesion else ring.layers
    return ExactHarmonic(ring, layers, n, ring.dressing if lesion else 0.0, source)


# --- finite volumes ----------------------------------------------------------


class LesionRing:
    """One grid for a cross-section with and without its lesion."""

    def __init__(
        self,
        ring: Ring,
        tissue: str = "resolved",
        outer: str = "resolved",
        grid: PatchGrid = RING_GRID,
    ):
        if tissue not in TISSUES or outer not in OUTERS:
            raise ValueError(f"tissue must be one of {TISSUES} and outer one of {OUTERS}")
        if tissue == "shared" and any(x.name == "fat" for x in ring.layers):
            raise ValueError("shared tissue is defined without fat only")
        self.ring = ring
        self.sectors = outer == "sectors"
        layers, r_m, r_s = ring.layers, ring.layers[0].r_out, ring.layer("skin").r_out
        liner = ring.layer("liner")
        self.r_mid = 0.5 * (liner.r_in + liner.r_out)

        # Radial faces. The first cell is solid; shared tissue is that cell alone.
        core = r_m if tissue == "shared" else max(r_m / 20, r_m - CORE_DEPTH_M) / grid.refine
        breaks = [core, *[x.r_out for x in layers], self.r_mid]
        r = _faces(breaks, [(r_s, EDGE_CELL_M), (liner.r_out, EDGE_CELL_M)], grid)
        self.r = np.r_[0.0, r]
        # Angular faces, graded by arc length at the skin.
        edge, end = math.pi * ring.alpha * r_s, math.pi * r_s
        around = replace(grid, max_cell=LATERAL_CELLS * grid.max_cell)
        self.theta = _faces([0.0, edge, end], [(edge, EDGE_CELL_M)], around) / r_s
        self.dtheta = np.diff(self.theta)
        nr, nt = len(self.r) - 1, len(self.dtheta)
        self.shape = (nr, nt)
        self.in_lesion = 0.5 * (self.theta[1:] + self.theta[:-1]) < math.pi * ring.alpha
        self.j_edge = int(np.count_nonzero(self.in_lesion))  # first intact column

        mid = 0.5 * (self.r[1:] + self.r[:-1])
        self.layer_of = np.searchsorted([x.r_out for x in layers], mid)
        self.is_skin = np.array([layers[i].name == "skin" for i in self.layer_of])
        self.is_liner = np.array([layers[i].name == "liner" for i in self.layer_of])
        self.section = 0.5 * np.diff(self.r**2)  # area per radian

        # Unknown of each cell: the core is one, and so is each sector of an
        # outer layer if these are uniform.
        index = np.arange(nr * nt).reshape(nr, nt)
        index[0] = 0
        if self.sectors:
            outer_cells = np.array([layers[i].name in OUTER_LAYERS for i in self.layer_of])
            zone = np.where(self.in_lesion, 0, self.j_edge)
            index[outer_cells] = index[outer_cells][:, zone]
        self.index = np.unique(index, return_inverse=True)[1].reshape(nr, nt)
        self.n = int(self.index.max()) + 1

    def _solve(self, lesion, everywhere=False, source=None):
        ring, layers, (nr, nt) = self.ring, self.ring.layers, self.shape
        ones = np.ones((1, nt))
        k, beta, q = (
            np.array([getattr(layers[i], f) for i in self.layer_of])[:, None] * ones
            for f in ("k", "beta", "q")
        )
        ill = np.full(nt, everywhere) | self.in_lesion if lesion else np.zeros(nt, bool)
        m = np.outer(self.is_skin, ill)
        k[m] = ring.k_lesion
        beta[m] *= ring.perfusion_lesion

        # Radial resistances from a cell's centre to its faces, times radians.
        log = np.log(self.r[2:] / self.r[1:-1])
        half = np.empty(self.shape)
        half[1:] = log[:, None] / (2 * k[1:])
        half[0] = 2 * math.pi * ring.core_resistance(self.r[1])
        contact = np.zeros((nr - 1, nt))
        j_skin = int(np.flatnonzero(self.is_skin)[-1])
        contact[j_skin, ill] = ring.dressing / self.r[j_skin + 1]
        inner = half[1:].copy()
        G_r = self.dtheta / (half[:-1] + contact + inner)
        if self.sectors:  # tissue to skin: uniform flux in each sector, added below
            j_in = int(np.flatnonzero(self.is_skin)[0]) - 1
            R_in = half[j_in] + inner[j_in]
            G_r[j_in] = 0.0
            zones = [z for z in (self.in_lesion, ~self.in_lesion) if z.any()]
        # Around the limb, and across the lesion's edge by the lumped conductance.
        d = self.dtheta / k[1:]
        G_t = 2 * log[:, None] / (d[:, 1:] + d[:, :-1])
        if self.sectors and 0 < self.j_edge < nt:
            for name, G in ring.lateral.items():
                x = ring.layer(name)
                cells = np.array([layers[i].name == name for i in self.layer_of])[1:]
                share = np.diff(self.r)[1:][cells] / (x.r_out - x.r_in)
                G_t[cells, self.j_edge - 1] = 0.5 * G * share  # one of the two edges

        volume = self.section[:, None] * self.dtheta
        G_out = self.dtheta / (half[-1] + 1.0 / (ring.h * self.r[-1]))
        diagonal = beta * volume
        diagonal[-1] += G_out
        if source is None:
            b = (beta * ring.T_arterial + q) * volume
            b[-1] += G_out * ring.T_ambient
        else:  # response to a source S cos(nθ) in the skin alone
            n, S = source
            b = np.zeros(self.shape)
            b[self.is_skin] = np.outer(
                S * self.section[self.is_skin], np.diff(np.sin(n * self.theta)) / n
            )
        ix = self.index
        i = np.r_[ix[:-1].ravel(), ix[1:, :-1].ravel()]
        j = np.r_[ix[1:].ravel(), ix[1:, 1:].ravel()]
        G = np.r_[G_r.ravel(), G_t.ravel()]
        rows, cols = np.r_[i, j, i, j, ix.ravel()], np.r_[i, j, j, i, ix.ravel()]
        values = np.r_[G, G, -G, -G, diagonal.ravel()]
        if self.sectors:
            blocks = [self._sector_block(z, ix, j_in, R_in) for z in zones]
            rows = np.concatenate([rows, *[x[0] for x in blocks]])
            cols = np.concatenate([cols, *[x[1] for x in blocks]])
            values = np.concatenate([values, *[x[2] for x in blocks]])
        K = coo_matrix((values, (rows, cols)), shape=(self.n,) * 2)
        lu = splu(K.tocsc(), permc_spec="MMD_AT_PLUS_A", options={"SymmetricMode": True})
        T = lu.solve(np.bincount(ix.ravel(), b.ravel(), self.n))[ix]

        flux = (T[:-1] - T[1:]) * G_r / self.dtheta  # outward, W/m per radian
        T_ref, T_art = (0.0, 0.0) if source else (ring.T_ambient, ring.T_arterial)
        out = float((G_out * (T[-1] - T_ref)).sum())
        made = b.sum() if source else ((q + beta * T_art) * volume).sum()
        error = abs(float(made - (beta * volume * T).sum()) - out)
        return T, half, flux, error / max(abs(out), 1e-300)

    def _sector_block(self, zone, ix, i, R) -> tuple:
        """Matrix entries of the uniform flux (mean tissue − skin) / R of a sector.

        ``i`` is the outermost tissue cell; the skin cell ``i + 1`` is one unknown.
        """
        w = self.dtheta[zone]
        a = np.r_[w, -w.sum()]  # heat = a (a·T) / (R Σw), symmetric
        nodes = np.r_[ix[i, zone], ix[i + 1, zone][0]]
        block = np.outer(a, a) / (R[zone][0] * w.sum())
        n = len(nodes)
        return np.repeat(nodes, n), np.tile(nodes, n), block.ravel()

    def _profiles(self, T, half, flux) -> dict[str, np.ndarray]:
        """Temperature at every angle at the three positions (inner side of a face)."""

        def face(r):
            i = int(np.argmin(np.abs(self.r - r))) - 1  # the cell inside it
            return T[i] - flux[i] * half[i]

        liner = self.ring.layer("liner")
        w = self.section * self.is_liner
        return {
            "interface": face(liner.r_in),
            "liner": w @ T / w.sum(),
            "liner_mid": face(self.r_mid),
            "liner_socket": face(liner.r_out),
        }

    def solve(self, lesion: bool = True, everywhere: bool = False) -> dict:
        """Sector means at each position.

        ``everywhere`` extends the lesion around the whole limb (a check).
        """
        T, half, flux, error = self._solve(lesion, everywhere)
        p = self._profiles(T, half, flux)
        a, b = self.dtheta * self.in_lesion, self.dtheta * ~self.in_lesion
        return {
            "lesion": {k: float(a @ v / a.sum()) for k, v in p.items()},
            "intact": {k: float(b @ v / b.sum()) for k, v in p.items()},
            "profiles": p,
            "balance_error": error,
        }

    def response(self, n: int, source: float) -> dict[str, float]:
        """cos(nθ) amplitude at each position for a source ``source·cos(nθ)`` in the skin."""
        T, half, flux, _ = self._solve(False, source=(n, source))
        w = np.diff(np.sin(n * self.theta)) / n
        return {k: float(2 / math.pi * w @ v) for k, v in self._profiles(T, half, flux).items()}


def ring_contrast(
    ring: Ring, tissue: str = "resolved", outer: str = "resolved", grid: PatchGrid = RING_GRID
) -> dict:
    """Contrast at each position: lesion minus intact sector in one solution, and
    lesion sector minus the same sector without a lesion."""
    model = LesionRing(ring, tissue, outer, grid)
    ill, healthy = model.solve(True), model.solve(False)
    keys = ill["lesion"]
    return {
        "minus_intact": {k: ill["lesion"][k] - ill["intact"][k] for k in keys},
        "minus_no_lesion": {k: ill["lesion"][k] - healthy["lesion"][k] for k in keys},
        "balance_error": max(ill["balance_error"], healthy["balance_error"]),
    }


__all__ = [
    "OUTERS",
    "POSITIONS",
    "RING_GRID",
    "TISSUES",
    "ExactHarmonic",
    "LesionRing",
    "Ring",
    "RingLayer",
    "build_ring",
    "exact_harmonic",
    "ring_contrast",
]

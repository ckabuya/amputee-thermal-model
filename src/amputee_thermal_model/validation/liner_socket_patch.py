"""Resolved patch with a skin lesion and a film between liner and socket
(roadmap 4.2, LS1, #98).

The lumped model cannot say how much of a lesion's contrast reaches the
liner-socket interface, because the lesion's size and the sideways conduction
are lumped too. This module solves the flat ST1 patch (``sensor_patch``: muscle,
optional fat, skin, liner, socket, room; steady, at rest) with

- a **lesion**: a round patch (disc) or a long strip of the skin layer, with its
  own conductivity and perfusion, and a dressing as a contact resistance
  between skin and liner;
- a **film** (any ``sensor_patch.Sensor``) at the liner-socket interface. Its
  layers run from the skin outward. The socket is rigid, so the film takes its
  thickness from the liner;
- an **air gap** between liner and socket, at the film and all around it. The
  socket moves out by the gap. The film sits on the ``"liner"`` or the
  ``"socket"`` side; on the socket side the liner follows its outline, so the
  gap under the film is as wide as beside it.

``y`` is 0 at the skin surface and positive outward. A disc is centred on
x = 0; a strip is solved over its full width, so the film may be displaced from
the lesion by ``offset``. The skin-liner interface is the skin's own surface,
under any dressing, as in the lumped model.

All configurations of one ``LinerSocketPatch`` (with and without lesion, with
and without film) share one grid, so their differences are not affected by it.
See docs/hypotheses/LS1_liner_socket_film.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.sparse.linalg import splu

from .sensor_patch import (
    K_AIR,
    RHO_C_AIR,
    SHAPES,
    Field,
    Layer,
    Patch,
    PatchGrid,
    Sensor,
    SensorLayer,
    _faces,
    one_dimensional,
)

MARGIN_M = 80e-3  # tissue beyond the lesion and the film, about 5 decay lengths
LATERAL_CELL_M = 1e-3  # largest cell along the skin
EDGE_CELL_M = 0.1e-3  # cell at the edge of the lesion and under the dressing
SIDES = ("liner", "socket")
FILM_GRID = PatchGrid(cells=4)


@dataclass(frozen=True)
class Lesion:
    """A lesion of the skin layer. ``size`` is the diameter (disc) or the width
    (strip) in m; ``math.inf`` covers the whole patch."""

    size: float
    k_skin: float  # W/(m K)
    perfusion_scale: float = 1.0
    dressing: float = 0.0  # m²K/W, between skin and liner

    def __post_init__(self):
        if not (self.size > 0 and self.k_skin > 0):
            raise ValueError("a lesion needs a positive size and k_skin")
        if self.perfusion_scale < 0 or self.dressing < 0:
            raise ValueError("perfusion_scale and dressing must be >= 0")


def make_film(
    diameter: float,
    substrate: SensorLayer,
    silver: tuple[float, float] | None = None,
    silver_faces: str = "liner",
    silver_rho_c: float = 2.47e6,
) -> Sensor:
    """A round film: a substrate and an optional silver layer (thickness, k).

    It is read in the middle of the silver, or without silver on the face where
    the silver would be. ``silver_rho_c`` (bulk silver) has no effect at steady
    state.
    """
    if silver_faces not in SIDES:
        raise ValueError(f"silver_faces must be one of {SIDES}, got {silver_faces!r}")
    area = math.pi * diameter**2 / 4
    inner = silver_faces == "liner"
    if silver is None:
        depth = 0.0 if inner else substrate.thickness
        return Sensor((substrate,), area, diameter, sensing_depth=depth)
    layer = SensorLayer(silver[0], silver[1], silver_rho_c)
    layers = (layer, substrate) if inner else (substrate, layer)
    depth = silver[0] / 2 + (0.0 if inner else substrate.thickness)
    return Sensor(layers, area, diameter, sensing_depth=depth)


def patch_layers(patch: Patch, gap: float = 0.0, lesion: Lesion | None = None) -> tuple:
    """Layers from the inside out, for ``one_dimensional``: with an air gap, and
    with a lesion that covers the whole patch."""
    tissue = patch.tissue
    if lesion is not None:
        tissue = tuple(
            (
                replace(x, k=lesion.k_skin, perfusion=x.perfusion * lesion.perfusion_scale)
                if x.name == "skin"
                else x
            )
            for x in tissue
        )
        if lesion.dressing > 0:
            tissue = (*tissue, Layer("dressing", 1e-3, 1e-3 / lesion.dressing, 1e6))
    air = (Layer("air", gap, K_AIR, RHO_C_AIR),) if gap > 0 else ()
    return (*tissue, patch.liner, *air, patch.socket)


def exact_liner_socket(patch: Patch, gap: float = 0.0, lesion: Lesion | None = None) -> tuple:
    """Exact (temperature, outward flux) on the liner's outer face, without
    lateral variation."""
    layers = patch_layers(patch, gap, lesion)
    s = one_dimensional(patch, layers)
    i = [x.name for x in layers].index("liner") + 1
    return float(s["T"][i]), float(s["q"][i])


class LinerSocketPatch(Field):
    """One grid for a lesion, a film and a gap; ``solve`` picks what is present."""

    def __init__(
        self,
        patch: Patch,
        lesion: Lesion | None = None,
        film: Sensor | None = None,
        shape: str = "disc",
        gap: float = 0.0,
        side: str = "liner",
        offset: float = 0.0,
        grid: PatchGrid = FILM_GRID,
        widen: float = 1.0,
    ):
        if shape not in SHAPES:
            raise ValueError(f"shape must be one of {SHAPES}, got {shape!r}")
        if side not in SIDES:
            raise ValueError(f"side must be one of {SIDES}, got {side!r}")
        if gap < 0 or widen <= 0:
            raise ValueError("need gap >= 0 and widen > 0")
        if offset != 0.0 and shape == "disc":
            raise ValueError("a displaced film can only be solved in the strip shape")
        L = patch.liner.thickness
        t = film.thickness if film is not None else 0.0
        if t >= L:
            raise ValueError("the film must be thinner than the liner")
        self.lesion, self.film, self.gap = lesion, film, gap
        a = film.half_width(shape) if film is not None else 0.0
        b = 0.5 * lesion.size if lesion is not None and math.isfinite(lesion.size) else 0.0
        X = widen * (max(b, abs(offset) + a) + MARGIN_M)

        layers = patch_layers(patch, gap)
        bounds = np.cumsum([-patch.tissue_depth, *[x.thickness for x in layers]])
        # The film from the inside out; on the socket side a recess of air is under it.
        bottom = L - t + (gap if side == "socket" else 0.0)
        stack = []
        if film is not None:
            if side == "socket" and gap > 0:
                stack.append((L - t, L - t + gap, K_AIR))
            y0 = bottom
            for x in film.layers:
                stack.append((y0, y0 + x.thickness, x.k))
                y0 += x.thickness
        self.sense_y = bottom + film.depth if film is not None else L
        self.liner_y = L
        feats = [(0.0, EDGE_CELL_M), (L, EDGE_CELL_M)]
        for lo, hi, _ in stack:
            feats += [(lo, (hi - lo) / grid.cells), (hi, (hi - lo) / grid.cells)]
        ybreaks = [*bounds, 0.0, 0.5 * L, self.sense_y]
        ybreaks += [v for lo, hi, _ in stack for v in (lo, hi)]
        y = _faces(ybreaks, feats, grid)

        # Along the skin: the film's edges, the lesion's edges and both centres.
        edges = []
        if film is not None:
            fx = min(t, a) / grid.cells
            edges += [(offset - a, fx), (offset + a, fx)]
        if b > 0:
            edges += [(-b, EDGE_CELL_M), (b, EDGE_CELL_M)]
        lo = 0.0 if shape == "disc" else -X
        edges = [(p, f) for p, f in edges if p > lo]
        centres = [0.0, offset]
        wide = replace(grid, max_cell=LATERAL_CELL_M)
        x = _faces(
            [lo, X, *centres, *[p for p, _ in edges]], edges or [(0.0, LATERAL_CELL_M)], wide
        )
        self.set_mesh(patch, layers, x, y, shape, one_sided=False)
        self.X = X

        xc, yc = self.xc, self.yc
        self.in_film = np.abs(xc - offset) < a
        whole = lesion is not None and math.isinf(lesion.size)
        self.in_lesion = np.full(len(xc), True) if whole else np.abs(xc) < b
        self.centre = self._nearest(0.0)
        self.film_centre = self._nearest(offset)
        self.k_film = self.k0.copy()
        if film is not None:
            # The liner's outline: air fills what neither liner nor film takes.
            under = np.outer(self.in_film, (yc > L - t) & (yc < L + gap))
            self.k_film[under] = K_AIR
            for lo_y, hi_y, k in stack:
                self.k_film[np.outer(self.in_film, (yc > lo_y) & (yc < hi_y))] = k
        self.perf_healthy = self.perf
        self.j_contact = self._face(0.0)

    def _nearest(self, x: float) -> np.ndarray:
        """Weights of the cells that touch ``x`` (a face, or the disc's axis)."""
        w = np.zeros(len(self.xc))
        i = int(np.argmin(np.abs(self.x - x)))
        w[max(i - 1, 0) if i else 0] += 0.5
        w[min(i, len(w) - 1)] += 0.5
        return w

    def _face(self, y: float) -> int:
        j = int(np.argmin(np.abs(self.y - y)))
        if abs(self.y[j] - y) > 2e-9:
            raise ValueError(f"no grid face at y = {y}")
        return j

    def solve(self, film: bool, lesion: bool) -> Solution:
        """Steady temperatures with or without the film and the lesion."""
        if (film and self.film is None) or (lesion and self.lesion is None):
            raise ValueError("this patch was built without that film or lesion")
        k = (self.k_film if film else self.k0).copy()
        self.perf, self.R_contact = self.perf_healthy, None
        if lesion:
            m = self.is_skin & self.in_lesion[:, None]
            k[m] = self.lesion.k_skin
            self.perf = np.where(m, self.perf * self.lesion.perfusion_scale, self.perf)
            self.R_contact = np.where(self.in_lesion, self.lesion.dressing, 0.0)
        K, gb, gt = self.matrix(k)
        lu = splu(K, permc_spec="MMD_AT_PLUS_A", options={"SymmetricMode": True})
        T = lu.solve(self.rhs(gb, gt)).reshape(k.shape)
        return Solution(self, T, k, self.R_contact, self.balance(T, gb, gt))


@dataclass(frozen=True)
class Solution:
    """Temperatures of one configuration."""

    model: LinerSocketPatch
    T: np.ndarray
    k: np.ndarray
    R_contact: np.ndarray | None
    balance_error: float

    def face(self, y: float) -> tuple[np.ndarray, np.ndarray]:
        """(temperature, outward flux) of every column on the inner side of the face at y."""
        m = self.model
        j = m._face(y)
        r1, r2 = 0.5 * m.dy[j - 1] / self.k[:, j - 1], 0.5 * m.dy[j] / self.k[:, j]
        R = r1 + r2
        if j == m.j_contact and self.R_contact is not None:
            R = R + self.R_contact
        q = (self.T[:, j - 1] - self.T[:, j]) / R
        return self.T[:, j - 1] - q * r1, q

    def depth_profiles(self) -> dict[str, np.ndarray]:
        """Temperature along the skin at the three depths of LS1."""
        L = self.model.liner_y
        depths = {"interface": 0.0, "liner_mid": 0.5 * L, "liner_socket": L}
        return {name: self.face(y)[0] for name, y in depths.items()}

    def reading(self) -> float:
        """Mean temperature over the film's area at its sensing depth."""
        m = self.model
        w = m.A * m.in_film
        return float(w @ self.face(m.sense_y)[0] / w.sum())


# --- what the study asks of the patch ----------------------------------------


def lesion_signal(
    patch: Patch,
    lesion: Lesion,
    shape: str = "disc",
    grid: PatchGrid = FILM_GRID,
    widen: float = 1.0,
) -> dict:
    """Contrast (lesion minus no lesion) without a film.

    At the lesion's centre and as the mean over the lesion, for the skin-liner
    interface, the liner mid-thickness and the liner-socket interface; and the
    profile of the liner-socket contrast along the skin.
    """
    m = LinerSocketPatch(patch, lesion, shape=shape, grid=grid, widen=widen)
    healthy, ill = m.solve(False, False), m.solve(False, True)
    p0, p1 = healthy.depth_profiles(), ill.depth_profiles()
    d = {name: p1[name] - p0[name] for name in p0}
    w = m.A * m.in_lesion
    return {
        "centre": {name: float(m.centre @ v) for name, v in d.items()},
        "mean": {name: float(w @ v / w.sum()) for name, v in d.items()},
        "x": m.xc,
        "profile": d["liner_socket"],
        "guard_undisturbed_c": float(
            np.max(np.abs(p0["liner_socket"] - exact_liner_socket(patch)[0]))
        ),
        "balance_error": max(healthy.balance_error, ill.balance_error),
    }


def film_contrast(
    patch: Patch,
    film: Sensor,
    lesion: Lesion,
    shape: str = "disc",
    offset: float = 0.0,
    grid: PatchGrid = FILM_GRID,
    widen: float = 1.0,
) -> dict:
    """Contrast read by a film that is in place, and what the film does to the skin."""
    m = LinerSocketPatch(patch, lesion, film, shape, offset=offset, grid=grid, widen=widen)
    bare, healthy, ill = m.solve(False, False), m.solve(True, False), m.solve(True, True)
    skin = healthy.face(0.0)[0] - bare.face(0.0)[0]
    return {
        "contrast": ill.reading() - healthy.reading(),
        "skin_change_c": float(m.film_centre @ skin),
        "guard_undisturbed_c": float(np.max(np.abs(bare.face(0.0)[0] - _exact_interface(patch)))),
        "balance_error": max(s.balance_error for s in (bare, healthy, ill)),
    }


def _exact_interface(patch: Patch) -> float:
    return float(one_dimensional(patch)["T"][len(patch.tissue)])


def film_resistance(
    patch: Patch,
    film: Sensor,
    shape: str = "disc",
    gap: float = 0.0,
    side: str = "liner",
    grid: PatchGrid = FILM_GRID,
    widen: float = 1.0,
) -> dict:
    """R_eff of a film or sensor here, against the undisturbed liner-socket
    temperature: no film and no gap. ``error_c`` is the reading minus that
    temperature, ``-R_eff q''``."""
    m = LinerSocketPatch(patch, None, film, shape, gap, side, grid=grid, widen=widen)
    bare, with_film = m.solve(False, False), m.solve(True, False)
    T_ref, q = exact_liner_socket(patch)
    if abs(q) < 1e-6:
        raise ValueError("no undisturbed heat flux: R_eff is undefined at this ambient")
    # The gap's own effect is exact; the film's comes from two fields on one grid.
    T_gap = exact_liner_socket(patch, gap)[0]
    T_num = float(bare.face(m.liner_y)[0][0])
    e = with_film.reading() - T_num + (T_gap - T_ref)
    return {
        "R_eff": -e / q,
        "error_c": e,
        "q_undisturbed": q,
        "guard_undisturbed_c": abs(T_num - T_gap),
        "balance_error": max(bare.balance_error, with_film.balance_error),
    }


def mean_over_film(
    x: np.ndarray, profile: np.ndarray, half_width: float, offset: float, shape: str
) -> float:
    """Mean of a lesion's profile over a film whose centre lies ``offset`` away.

    ``x`` and ``profile`` are those of ``lesion_signal``. The film itself does
    not disturb the profile, which represents a film without silver.
    """
    if shape == "disc":  # symmetric: mirror the profile about the axis
        x, profile = np.r_[-x[::-1], x], np.r_[profile[::-1], profile]
    f = CubicSpline(x, profile)
    if abs(offset) + half_width > x[-1]:
        raise ValueError("the film reaches beyond the patch")
    u, w = np.polynomial.legendre.leggauss(60)
    if shape == "strip":
        return float(w @ f(offset + half_width * u) / 2)
    rho = half_width * np.sqrt(0.5 * (u + 1))  # equal areas
    theta = (np.arange(180) + 0.5) * np.pi / 180
    r = np.sqrt(offset**2 + rho[:, None] ** 2 + 2 * offset * rho[:, None] * np.cos(theta))
    return float(w @ f(r).mean(axis=1) / 2)


def detection_probability(
    distance: np.ndarray, contrast: np.ndarray, error_radius: float, floor: float
) -> float:
    """Fraction of placements whose contrast exceeds ``floor`` in size.

    The film's centre is uniform over a disc of ``error_radius`` around the
    lesion's centre; ``contrast`` is given at each ``distance`` between them.
    """
    if error_radius < 0 or error_radius > distance[-1] * (1 + 1e-9):
        raise ValueError("error_radius must lie within the given distances")
    if error_radius == 0:
        return float(abs(np.interp(0.0, distance, contrast)) > floor)
    n = 20000
    d = error_radius * np.sqrt((np.arange(n) + 0.5) / n)  # equal areas
    return float(np.mean(np.abs(np.interp(d, distance, contrast)) > floor))


__all__ = [
    "FILM_GRID",
    "Lesion",
    "LinerSocketPatch",
    "Solution",
    "detection_probability",
    "exact_liner_socket",
    "film_contrast",
    "film_resistance",
    "lesion_signal",
    "make_film",
    "mean_over_film",
    "patch_layers",
]

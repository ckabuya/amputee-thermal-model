"""Local patch around one skin-liner sensor (roadmap 4.2, ST1, #91).

A sensor between skin and liner changes the temperature it measures. This
module resolves a small flat patch around it, with and without the sensor on
the same grid, and returns the two numbers of the ST1 error model

    e = T_sensor - T_undisturbed = -R_eff * q'' + P * S

with ``q''`` the undisturbed skin-to-liner heat flux (W/m², positive outward),
``R_eff`` the effective measurement resistance (m²K/W) and ``S`` the
self-heating per watt (K/W).

Geometry
--------
Depth ``y`` is 0 at the undisturbed skin surface and positive outward. The
layers are muscle (fixed temperature at the bottom), fat if the geometry has
it, skin, liner, socket, then the room (convection plus linearised radiation).
The sensor is a flat stack of layers inside the liner volume; the outer face of
the liner stays flat. ``x`` is the radius (``shape="disc"``, footprint area
kept) or the distance from the centre line (``shape="strip"``, infinitely long,
sensor width kept). All layers of the stack share the footprint.

Contact cases: ``K0`` the liner follows the sensor; ``K1`` an air gap around
the edge, height t and width 2t (t = stack thickness); ``K2`` K0 with an air
film under the sensor, 0.05 mm unless ``lift_film`` says otherwise.

The reading is the mean temperature over the footprint at the sensing depth.
Self-heating is uniform over the volume of the layers marked ``heated``.

Method: cell-centred finite volumes on a graded tensor grid, with a face on
every material boundary and on the sensing plane; BDF2 in time. Properties do
not depend on temperature and the radiation coefficient is held at its
undisturbed resting value, so the problem is linear.

Not included: limb curvature, evaporation, liner stretch and pressure.
See docs/hypotheses/ST1_sensor_thermal_effect.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu

from ..core.parameters import MATERIAL_PROPERTIES, Geometry, LinerSpec, ThermalParameters
from ..core.solver import STEFAN_BOLTZMANN, arterial_temperature, socket_convective_coefficient

K_AIR = 0.026  # W/(m K), still air, 300 K (Incropera 7th ed., Table A.4)
RHO_C_AIR = 1.1614 * 1007.0  # J/(m³ K), same table
LIFT_FILM_M = 0.05e-3  # K2 air film, default
MIN_LATERAL_M = 30e-3
LATERAL_RADII = 10.0
CONTACTS = ("K0", "K1", "K2")
SHAPES = ("disc", "strip")


@dataclass(frozen=True)
class Layer:
    """One plane layer of the undisturbed patch."""

    name: str
    thickness: float  # m
    k: float  # W/(m K)
    rho_c: float  # J/(m³ K)
    perfusion: float = 0.0  # ω ρ_b c_b, W/(m³ K)
    q_vol: float = 0.0  # W/m³


@dataclass(frozen=True)
class Patch:
    """Undisturbed layers from the inside out, and the two boundary conditions."""

    tissue: tuple[Layer, ...]
    liner: Layer
    socket: Layer
    T_bottom: float  # °C, fixed
    T_arterial: float  # °C
    T_ambient: float  # °C
    h: float  # W/(m² K), convection + linearised radiation

    @property
    def layers(self) -> tuple[Layer, ...]:
        return (*self.tissue, self.liner, self.socket)

    @property
    def tissue_depth(self) -> float:
        return sum(x.thickness for x in self.tissue)


@dataclass(frozen=True)
class SensorLayer:
    thickness: float  # m
    k: float  # W/(m K)
    rho_c: float  # J/(m³ K)
    heated: bool = True  # shares the dissipated power


@dataclass(frozen=True)
class Sensor:
    """A flat sensor. ``layers`` run from the skin outward; ``sensing_depth`` is
    measured from the skin side of the stack (None = mid-thickness)."""

    layers: tuple[SensorLayer, ...]
    footprint_m2: float
    width: float  # m, width of the strip shape
    sensing_depth: float | None = None

    def __post_init__(self):
        if not self.layers or any(min(x.thickness, x.k, x.rho_c) <= 0 for x in self.layers):
            raise ValueError("sensor layers need positive thickness, k and rho_c")
        if self.footprint_m2 <= 0 or self.width <= 0:
            raise ValueError("footprint_m2 and width must be positive")
        if not 0.0 <= self.depth <= self.thickness * (1 + 1e-9):
            raise ValueError("sensing_depth must lie within the sensor")

    @property
    def thickness(self) -> float:
        return sum(x.thickness for x in self.layers)

    @property
    def depth(self) -> float:
        return 0.5 * self.thickness if self.sensing_depth is None else self.sensing_depth

    def half_width(self, shape: str) -> float:
        """Disc radius (same footprint area) or half the strip width (m)."""
        return math.sqrt(self.footprint_m2 / math.pi) if shape == "disc" else 0.5 * self.width


@dataclass(frozen=True)
class PatchGrid:
    """``cells`` per sensor thickness at the sensor faces; cell size then grows
    by ``growth`` per unit distance up to ``max_cell``. ``refine`` divides every
    cell (2 = half the spacing everywhere)."""

    cells: int = 12
    growth: float = 0.2
    max_cell: float = 0.5e-3
    refine: int = 1


@dataclass(frozen=True)
class PatchResult:
    shape: str
    contact: str
    R_eff: float  # m²K/W
    S: float  # K/W
    q_undisturbed: float  # W/m²
    T_undisturbed: float  # °C, skin-liner interface
    balance_error: float  # |in - out| / in, worst of the solves
    n_cells: int


def build_patch(
    liner: LinerSpec,
    geometry: Geometry | None = None,
    params: ThermalParameters | None = None,
    muscle_depth: float = 20e-3,
) -> Patch:
    """The patch for a liner on a model basis, at rest in ``params.t_ambient``.

    The bottom is held at the temperature perfused resting muscle would reach
    without conduction, ``T_art + q / (ω ρ_b c_b)``.
    """
    g = geometry if geometry is not None else Geometry()
    p = params if params is not None else ThermalParameters()
    blood = MATERIAL_PROPERTIES["blood"]

    def tissue(name: str, thickness: float, omega: float, q: float) -> Layer:
        m = MATERIAL_PROPERTIES[name]
        w = omega * p.perfusion_scale * blood.rho * blood.cp
        return Layer(name, thickness, m.k, m.rho * m.cp, w, q)

    layers = [tissue("muscle", muscle_depth, p.perfusion_muscle, p.q_basal_muscle_vol)]
    if g.fat_thickness > 0:
        layers.append(tissue("fat", g.fat_thickness, p.perfusion_fat, p.q_basal_fat_vol))
    layers.append(tissue("skin", g.skin_thickness, p.perfusion_skin, p.q_basal_skin_vol))
    T_art = arterial_temperature(1.0, p, 0.0, None)
    muscle = layers[0]
    if muscle.perfusion <= 0:
        raise ValueError("the patch needs perfused muscle to set its bottom temperature")
    m = MATERIAL_PROPERTIES["socket"]
    patch = Patch(
        tissue=tuple(layers),
        liner=Layer("liner", liner.thickness_m, liner.k, liner.rho * liner.cp),
        socket=Layer("socket", g.socket_thickness, m.k, m.rho * m.cp),
        T_bottom=T_art + muscle.q_vol / muscle.perfusion,
        T_arterial=T_art,
        T_ambient=p.t_ambient,
        h=1.0,
    )
    # Radiation linearised at the undisturbed outer surface (fixed point).
    h_conv = socket_convective_coefficient(p, 0.0)
    T_inf = p.t_ambient + 273.15
    T_s = T_inf + 2.0
    for _ in range(50):
        h_rad = p.emissivity * STEFAN_BOLTZMANN * (T_s**2 + T_inf**2) * (T_s + T_inf)
        patch = replace(patch, h=h_conv + h_rad)
        T_new = one_dimensional(patch)["T"][-1] + 273.15
        if abs(T_new - T_s) < 1e-10:
            break
        T_s = T_new
    return patch


def one_dimensional(patch: Patch, layers: tuple[Layer, ...] | None = None) -> dict:
    """Exact steady solution without lateral variation.

    ``layers`` replaces the patch's own (e.g. with a sensor layer inserted).
    Returns the temperature ``T`` and outward flux ``q`` at every layer
    boundary, from the bottom to the outer surface.
    """
    layers = patch.layers if layers is None else layers
    # Each layer maps (T, q) at its inner face to its outer face: affine in both.
    maps = []
    for x in layers:
        L, k, w = x.thickness, x.k, x.perfusion
        if w > 0:
            lam = math.sqrt(w / k)
            c, s = math.cosh(lam * L), math.sinh(lam * L)
            T_eq = patch.T_arterial + x.q_vol / w
            M = np.array([[c, -s / (k * lam)], [-k * lam * s, c]])
            b = np.array([T_eq, 0.0]) - M @ np.array([T_eq, 0.0])
        else:
            M = np.array([[1.0, -L / k], [0.0, 1.0]])
            b = np.array([-x.q_vol * L**2 / (2 * k), x.q_vol * L])
        maps.append((M, b))
    # (T, q) at the top = A * q0 + B; close with q = h (T - T_ambient).
    A, B = np.array([0.0, 1.0]), np.array([patch.T_bottom, 0.0])
    for M, b in maps:
        A, B = M @ A, M @ B + b
    q0 = (patch.h * (B[0] - patch.T_ambient) - B[1]) / (A[1] - patch.h * A[0])
    state = [np.array([patch.T_bottom, q0])]
    for M, b in maps:
        state.append(M @ state[-1] + b)
    out = np.array(state)
    return {"T": out[:, 0], "q": out[:, 1]}


def undisturbed_interface(patch: Patch) -> tuple[float, float]:
    """Exact (temperature, outward flux) at the skin-liner interface."""
    s = one_dimensional(patch)
    n = len(patch.tissue)
    return float(s["T"][n]), float(s["q"][n])


def _faces(breaks, features, grid: PatchGrid) -> np.ndarray:
    """Graded faces through every break; ``features`` are (position, cell size)."""
    b = sorted(breaks)
    pts = [b[0]]
    for v in b[1:]:
        if v - pts[-1] > 1e-9:
            pts.append(v)
    out = [np.array([pts[0]])]
    for lo, hi in zip(pts[:-1], pts[1:], strict=True):
        L = hi - lo
        d = np.concatenate([[0.0], np.geomspace(1e-5 * L, 0.5 * L, 400)])
        s = np.unique(np.concatenate([lo + d, hi - d]))
        size = np.min([f + grid.growth * np.abs(s - p) for p, f in features], axis=0)
        inv = 1.0 / np.minimum(size, grid.max_cell)
        N = np.concatenate([[0.0], np.cumsum(0.5 * (inv[1:] + inv[:-1]) * np.diff(s))])
        n = max(2, math.ceil(N[-1])) * grid.refine
        seg = np.interp(np.linspace(0.0, N[-1], n + 1), N, s)
        seg[-1] = hi
        out.append(seg[1:])
    return np.concatenate(out)


class Field:
    """Finite-volume numerics of a flat patch, whatever lies in it.

    ``set_mesh`` takes the faces, the shape and the layers from the inside out.
    ``one_sided`` strips are symmetric about x = 0 and count both sides.
    ``R_contact`` (m²K/W per column, on the face ``j_contact``) is optional.
    """

    R_contact: np.ndarray | None = None
    j_contact: int = 0

    def set_mesh(self, patch, layers, x, y, shape, one_sided=True):
        self.patch, self.shape, self.x, self.y = patch, shape, x, y
        xc = 0.5 * (x[1:] + x[:-1])
        yc = 0.5 * (y[1:] + y[:-1])
        self.xc, self.yc = xc, yc
        self.dx, self.dy = np.diff(x), np.diff(y)
        # Plan area of each column: annulus (disc) or both sides of 1 m of strip.
        sides = 2.0 if one_sided else 1.0
        self.A = np.pi * np.diff(x**2) if shape == "disc" else sides * self.dx
        self.side = 2 * np.pi * x[1:-1] if shape == "disc" else np.full(len(xc) - 1, sides)
        self.V = self.A[:, None] * self.dy[None, :]

        bounds = np.cumsum([-patch.tissue_depth, *[z.thickness for z in layers]])
        idx = np.clip(np.searchsorted(bounds, yc) - 1, 0, len(layers) - 1)
        col = lambda f: np.array([f(layers[i]) for i in idx])  # noqa: E731
        ones = np.ones((len(xc), 1))
        self.k0, self.rc0 = ones * col(lambda z: z.k), ones * col(lambda z: z.rho_c)
        self.perf, self.q_vol = ones * col(lambda z: z.perfusion), ones * col(lambda z: z.q_vol)
        self.is_muscle = ones * col(lambda z: float(z.name == "muscle"))
        self.is_skin = ones * col(lambda z: float(z.name == "skin")) > 0
        self.unit_power = np.zeros_like(self.k0)

    def matrix(self, k):
        """Conductance matrix (W/K) including perfusion and both boundaries."""
        nx, ny = k.shape
        idx = np.arange(nx * ny).reshape(nx, ny)
        ry, rx = 0.5 * self.dy[None, :] / k, 0.5 * self.dx[:, None] / k
        R_y = ry[:, :-1] + ry[:, 1:]
        if self.R_contact is not None:
            R_y[:, self.j_contact - 1] += self.R_contact
        Gy = self.A[:, None] / R_y
        Gx = self.side[:, None] * self.dy[None, :] / (rx[:-1] + rx[1:])
        i = np.concatenate([idx[:, :-1].ravel(), idx[:-1].ravel()])
        j = np.concatenate([idx[:, 1:].ravel(), idx[1:].ravel()])
        G = np.concatenate([Gy.ravel(), Gx.ravel()])
        g_bot = self.A / ry[:, 0]
        g_top = self.A / (ry[:, -1] + 1.0 / self.patch.h)
        d = self.perf * self.V
        d[:, 0] += g_bot
        d[:, -1] += g_top
        n = nx * ny
        K = coo_matrix(
            (np.concatenate([G, G, -G, -G]), (np.r_[i, j, i, j], np.r_[i, j, j, i])), shape=(n, n)
        )
        return (K + diags(d.ravel())).tocsc(), g_bot, g_top

    def rhs(self, g_bot, g_top, power=0.0, extra_muscle=0.0):
        b = (self.perf * self.patch.T_arterial + self.q_vol) * self.V
        b = b + (extra_muscle * self.is_muscle + power * self.unit_power) * self.V
        b[:, 0] += g_bot * self.patch.T_bottom
        b[:, -1] += g_top * self.patch.T_ambient
        return b.ravel()

    def balance(self, T, g_bot, g_top, power=0.0) -> float:
        """|heat in - heat out| relative to the heat leaving through the socket."""
        q_in = (g_bot * (self.patch.T_bottom - T[:, 0])).sum()
        src = self.perf * (self.patch.T_arterial - T) + self.q_vol + power * self.unit_power
        out = (g_top * (T[:, -1] - self.patch.T_ambient)).sum()
        return float(abs(q_in + (src * self.V).sum() - out) / abs(out))


class _Model(Field):
    """Assembled patch for one sensor, shape and contact case."""

    def __init__(self, patch, sensor, shape, contact, grid, lateral, lift_film=LIFT_FILM_M):
        if shape not in SHAPES:
            raise ValueError(f"shape must be one of {SHAPES}, got {shape!r}")
        if contact not in CONTACTS:
            raise ValueError(f"contact must be one of {CONTACTS}, got {contact!r}")
        t, a = sensor.thickness, sensor.half_width(shape)
        if not lift_film > 0:
            raise ValueError("lift_film must be positive")
        film = lift_film if contact == "K2" else 0.0
        if film + t >= patch.liner.thickness:
            raise ValueError("the sensor must be thinner than the liner")
        X = max(MIN_LATERAL_M, LATERAL_RADII * a) if lateral is None else lateral
        edge = a + 2 * t if contact == "K1" else a
        if X <= edge:
            raise ValueError("the patch must be wider than the sensor and its gap")
        self.sensor, self.a = sensor, a

        # Stack above the skin: (bottom, top, k, rho_c, heated)
        stack = [(0.0, film, K_AIR, RHO_C_AIR, False)] if film else []
        y0 = film
        for x in sensor.layers:
            stack.append((y0, y0 + x.thickness, x.k, x.rho_c, x.heated))
            y0 += x.thickness
        self.sense_y = film + sensor.depth

        bounds = np.cumsum([-patch.tissue_depth, *[x.thickness for x in patch.layers]])
        feats = []
        for lo, hi, *_ in stack:
            feats += [(lo, (hi - lo) / grid.cells), (hi, (hi - lo) / grid.cells)]
        ybreaks = [*bounds, 0.0, self.sense_y, *[s[1] for s in stack]]
        y = _faces(ybreaks, feats, grid)
        fx = min(t, a) / grid.cells
        xb = [(a, fx)] + ([(edge, fx)] if contact == "K1" else [])
        wide = replace(grid, max_cell=X / 20)
        x = _faces([0.0, X, *[p for p, _ in xb]], xb, wide)
        self.set_mesh(patch, patch.layers, x, y, shape)
        xc, yc = self.xc, self.yc

        self.k1, self.rc1 = self.k0.copy(), self.rc0.copy()
        inside = xc < a
        heated = np.zeros_like(self.k0, dtype=bool)
        for lo, hi, k, rc, hot in stack:
            m = np.outer(inside, (yc > lo) & (yc < hi))
            self.k1[m], self.rc1[m] = k, rc
            heated |= m & hot
        if contact == "K1":
            m = np.outer((xc > a) & (xc < edge), (yc > 0) & (yc < t))
            self.k1[m], self.rc1[m] = K_AIR, RHO_C_AIR
        # Power density for 1 W in the whole sensor. The strip carries that watt
        # over its length footprint / width, i.e. width / footprint per metre.
        if heated.any():
            per = 1.0 if shape == "disc" else sensor.width / sensor.footprint_m2
            self.unit_power[heated] = per / self.V[heated].sum()
        self.inside = inside

    def plane(self, T, k, y) -> tuple[float, float]:
        """Mean (temperature, outward flux) over the footprint on the face at y."""
        j = int(np.argmin(np.abs(self.y - y)))
        g1, g2 = 2 * k[:, j - 1] / self.dy[j - 1], 2 * k[:, j] / self.dy[j]
        Tf = (g1 * T[:, j - 1] + g2 * T[:, j]) / (g1 + g2)
        q = g1 * (T[:, j - 1] - Tf)
        w = self.A * self.inside / self.A[self.inside].sum()
        return float(w @ Tf), float(w @ q)


def solve_patch(
    patch: Patch,
    sensor: Sensor,
    shape: str = "disc",
    contact: str = "K0",
    grid: PatchGrid = PatchGrid(),
    lateral: float | None = None,
    lift_film: float = LIFT_FILM_M,
) -> PatchResult:
    """Steady ``R_eff`` and ``S`` of one sensor, shape and contact case.

    ``lateral`` (m) overrides the half-width of the patch (default: the larger
    of 30 mm and 10 sensor radii). ``lift_film`` (m) is the thickness of the air
    film of case K2; the other cases ignore it.
    """
    m = _Model(patch, sensor, shape, contact, grid, lateral, lift_film)
    K0, gb0, gt0 = m.matrix(m.k0)
    K1, gb1, gt1 = m.matrix(m.k1)
    T0 = splu(K0).solve(m.rhs(gb0, gt0)).reshape(m.k0.shape)
    lu = splu(K1)
    T1 = lu.solve(m.rhs(gb1, gt1)).reshape(m.k0.shape)
    dT = lu.solve((m.unit_power * m.V).ravel()).reshape(m.k0.shape)  # K per watt
    T_if, q = m.plane(T0, m.k0, 0.0)
    if abs(q) < 1e-6:
        raise ValueError("no undisturbed heat flux: R_eff is undefined at this ambient")
    e = m.plane(T1, m.k1, m.sense_y)[0] - T_if
    return PatchResult(
        shape=shape,
        contact=contact,
        R_eff=-e / q,
        S=m.plane(dT, m.k1, m.sense_y)[0],
        q_undisturbed=q,
        T_undisturbed=T_if,
        balance_error=max(m.balance(T0, gb0, gt0), m.balance(T1, gb1, gt1)),
        n_cells=T0.size,
    )


def effective_resistance(
    patch: Patch, sensor: Sensor, contact: str = "K0", grid: PatchGrid = PatchGrid()
) -> PatchResult:
    """The shape (disc or strip) with the larger ``|R_eff|``, as pre-registered."""
    return max(
        (solve_patch(patch, sensor, s, contact, grid) for s in SHAPES), key=lambda r: abs(r.R_eff)
    )


def step_response(
    patch: Patch,
    sensor: Sensor,
    shape: str = "disc",
    contact: str = "K0",
    extra_muscle_w_m3: float = 2100.0,
    power_w: float = 0.0,
    duration_s: float = 1800.0,
    dt_s: float = 5.0,
    grid: PatchGrid = PatchGrid(),
) -> dict:
    """Error of the sensor through a step in muscle heat production.

    Starts from the resting steady state; at t = 0 muscle heat production rises
    by ``extra_muscle_w_m3`` (default: the model's 700 -> 2800 W/m³), with
    resting perfusion. ``lag_error`` is the largest difference between the
    transient error and the steady error ``-R_eff q''(t) + P S``.
    """
    m = _Model(patch, sensor, shape, contact, grid, None)
    steady = solve_patch(patch, sensor, shape, contact, grid)
    n = max(2, int(round(duration_s / dt_s)))
    dt = duration_s / n

    def march(k, rc, power, y):
        K, gb, gt = m.matrix(k)
        C = (rc * m.V).ravel() / dt
        T_old = splu(K).solve(m.rhs(gb, gt, power))
        b = m.rhs(gb, gt, power, extra_muscle_w_m3)
        T = splu((K + diags(C)).tocsc()).solve(C * T_old + b)  # one Euler step
        lu = splu((K + diags(1.5 * C)).tocsc())
        out = [m.plane(v.reshape(k.shape), k, y) for v in (T_old, T)]
        for _ in range(n - 1):
            T, T_old = lu.solve(C * (2.0 * T - 0.5 * T_old) + b), T
            out.append(m.plane(T.reshape(k.shape), k, y))
        return np.array(out)

    base = march(m.k0, m.rc0, 0.0, 0.0)
    read = march(m.k1, m.rc1, power_w, m.sense_y)
    error = read[:, 0] - base[:, 0]
    lag = error - (-steady.R_eff * base[:, 1] + power_w * steady.S)
    return {
        "time_s": np.arange(n + 1) * dt,
        "T_undisturbed": base[:, 0],
        "q_undisturbed": base[:, 1],
        "error": error,
        "lag": lag,
        "lag_error": float(np.max(np.abs(lag))),
        "steady": steady,
    }


def lead_decay_length(
    k_wire: float, diameter: float, patch: Patch, n_wires: int = 2, coating: float = 0.0
) -> float:
    """Upper bound on the decay length (m) of heat conducted along the leads.

    ``ℓ = sqrt(k_w A_w / G')``. To bound ℓ from above, the wires exchange heat
    with the tissue only (the liner side is left out): half of a cylinder midway
    between two isothermal planes, ``G' = π k / ln(8 z / (π d))``, with ``k``
    the lowest tissue conductivity and ``z`` the depth of the patch bottom. The
    wires are pooled in area but keep the contact of one. ``coating`` adds the
    resistance per unit length of an insulating coat (m K/W).
    """
    if min(k_wire, diameter) <= 0 or n_wires < 1 or coating < 0:
        raise ValueError("need positive wire properties, n_wires >= 1 and coating >= 0")
    k = min(x.k for x in patch.tissue)
    R = math.log(8 * patch.tissue_depth / (math.pi * diameter)) / (math.pi * k) + coating
    return math.sqrt(k_wire * n_wires * math.pi * diameter**2 / 4 * R)


__all__ = [
    "Layer",
    "Patch",
    "PatchGrid",
    "PatchResult",
    "Sensor",
    "SensorLayer",
    "build_patch",
    "effective_resistance",
    "lead_decay_length",
    "one_dimensional",
    "solve_patch",
    "step_response",
    "undisturbed_interface",
]

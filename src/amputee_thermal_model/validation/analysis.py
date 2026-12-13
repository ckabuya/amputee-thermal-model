"""Analytical references and dimensionless groups (v0.2.0 P1.5).

``linear_network`` assembles the thermal network ``C dT/dt = -K T + b``
directly from the conductances, independently of the ODE code in
``core/solver.py``. With metabolism, perfusion, evaporation and radiation
switched off the model is exactly this linear system, whose solution is known
in closed form (``analytic_linear_response``). That gives a verification
reference for the right-hand-side assembly and the integrator together.

``dimensionless_groups`` reports, per layer, the numbers that say whether a
single lumped node per layer is a reasonable description:

- Fourier number of the walking bout, ``Fo = α t / L²``: Fo >> 1 means the
  layer's internal profile is quasi-steady on the protocol time scale.
- Layer Biot number, ``Bi = R_layer / R_downstream``: the layer's own radial
  resistance against the resistance from its outer face to ambient. Bi << 1
  means the layer is nearly isothermal compared with the overall drop.
- Perfusion number, ``Pf = ω ρ_b c_b L² / k``, and the perfusion penetration
  depth ``δ = sqrt(k / (ω ρ_b c_b))``: Pf >> 1 means blood exchange, not
  conduction, sets the tissue temperature away from a boundary layer of
  depth δ.

These are diagnostics. P2.3 quantifies the lumping error against a 1-D
radial finite-difference model.
"""

from __future__ import annotations

import numpy as np
from scipy.linalg import expm

from ..core.parameters import MATERIAL_PROPERTIES, Geometry, LinerSpec, ThermalParameters
from ..core.solver import (
    STEFAN_BOLTZMANN,
    ThermalConductances,
    compute_conductances,
    socket_convective_coefficient,
)

NODE_NAMES_6 = ("muscle", "skin_intact", "skin_loc", "liner_intact", "liner_loc", "socket")
NODE_NAMES_4 = ("muscle", "skin", "liner", "socket")


def _ambient_conductance(
    c: ThermalConductances, params: ThermalParameters, activity: float
) -> float:
    """Socket node -> ambient (W/K), radiation linearised about ambient."""
    T_inf = params.t_ambient + 273.15
    h = (
        socket_convective_coefficient(params, activity)
        + 4 * params.emissivity * STEFAN_BOLTZMANN * T_inf**3
    )
    if h <= 0.0:
        return 0.0
    return 1.0 / (c.R_socket_out + 1.0 / (h * c.A_out))


def linear_network(
    conductances: ThermalConductances,
    liner: LinerSpec,
    params: ThermalParameters,
    has_localized: bool = True,
    activity: float = 0.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Capacities C (J/K), conductance matrix K (W/K) and source b (W).

    The model reduces exactly to ``C dT/dt = -K T + b`` when metabolism,
    perfusion, evaporation and radiation are off (``emissivity = 0``). With
    radiation on, it is linearised about ambient.
    """
    c = conductances
    if getattr(c, "has_fat", False):
        raise NotImplementedError(
            "the linearised network has no fat node (fat_thickness must be 0)"
        )
    rho_cp = {
        n: MATERIAL_PROPERTIES[n].rho * MATERIAL_PROPERTIES[n].cp
        for n in ("muscle", "skin", "socket")
    }
    rc_liner = liner.rho * liner.cp
    G_amb = _ambient_conductance(c, params, activity)

    if has_localized:
        C = np.array(
            [
                c.V_muscle * rho_cp["muscle"],
                c.V_skin_intact * rho_cp["skin"],
                c.V_skin_loc * rho_cp["skin"],
                c.V_liner_intact * rc_liner,
                c.V_liner_loc * rc_liner,
                c.V_socket * rho_cp["socket"],
            ]
        )
        links = [
            (0, 1, c.G_ms),
            (0, 2, c.G_ms_loc),
            (1, 3, c.G_sl_intact),
            (2, 4, c.G_sl_loc),
            (3, 5, c.G_lk_intact),
            (4, 5, c.G_lk_loc),
            (1, 2, c.G_lat_s),
            (3, 4, c.G_lat_l),
        ]
        n, k_node = 6, 5
    else:
        # Uniform limb: both zones identical, so the ring conductance is the
        # sum of the two sector conductances.
        C = np.array(
            [
                c.V_muscle * rho_cp["muscle"],
                (c.V_skin_intact + c.V_skin_loc) * rho_cp["skin"],
                (c.V_liner_intact + c.V_liner_loc) * rc_liner,
                c.V_socket * rho_cp["socket"],
            ]
        )
        links = [
            (0, 1, c.G_ms + c.G_ms_loc),
            (1, 2, c.G_sl_intact + c.G_sl_loc),
            (2, 3, c.G_lk_intact + c.G_lk_loc),
        ]
        n, k_node = 4, 3

    K = np.zeros((n, n))
    for i, j, g in links:
        K[i, i] += g
        K[j, j] += g
        K[i, j] -= g
        K[j, i] -= g
    K[k_node, k_node] += G_amb
    b = np.zeros(n)
    b[k_node] = G_amb * params.t_ambient
    return C, K, b


def analytic_linear_response(
    C: np.ndarray, K: np.ndarray, b: np.ndarray, T0: np.ndarray, times: np.ndarray
) -> np.ndarray:
    """Exact solution of ``C dT/dt = -K T + b``: array (n_nodes, n_times).

    ``T(t) = T_ss + expm(-C⁻¹K t) (T0 - T_ss)`` with ``K T_ss = b``. If K is
    singular (isolated network), T_ss is replaced by the capacity-weighted
    mean, which the isolated network conserves.
    """
    A = -K / C[:, None]
    T0 = np.asarray(T0, dtype=float)
    isolated = not np.any(b) and np.allclose(K.sum(axis=1), 0.0, atol=1e-12 * np.abs(K).max())
    if isolated:
        T_ss = np.full_like(T0, float(C @ T0 / C.sum()))
    else:
        T_ss = np.linalg.solve(K, b)
    return np.column_stack([T_ss + expm(A * t) @ (T0 - T_ss) for t in np.asarray(times)])


def network_time_constants(
    geometry: Geometry | None = None,
    liner: LinerSpec | None = None,
    params: ThermalParameters | None = None,
    has_localized: bool = True,
    activity: float = 0.0,
) -> dict:
    """Time constants (s) of the conduction network, slowest first.

    Perfusion is not included (it adds ``ω ρ_b c_b V`` to the muscle and skin
    diagonal and shortens their time constants).
    """
    from ..core.parameters import LINER_LIBRARY

    liner = liner or LINER_LIBRARY["silicone_standard"]
    params = params or ThermalParameters()
    geometry = (geometry or Geometry()).with_liner(liner)
    c = compute_conductances(geometry, liner, params)
    C, K, _ = linear_network(c, liner, params, has_localized, activity)
    lam = np.linalg.eigvals(K / C[:, None]).real
    lam = np.sort(lam[lam > 0])
    tau = 1.0 / lam
    return {
        "time_constants_s": [float(t) for t in tau[::-1]],
        "slowest_s": float(tau.max()),
        "fastest_s": float(tau.min()),
        "stiffness_ratio": float(tau.max() / tau.min()),
    }


def dimensionless_groups(
    geometry: Geometry | None = None,
    liner: LinerSpec | None = None,
    params: ThermalParameters | None = None,
    bout_s: float = 600.0,
) -> dict:
    """Per-layer Fourier, Biot and perfusion numbers (see module docstring).

    Uses mean (mid-length) radii of the frustum and the intact zone. The
    downstream resistance of a layer includes the remaining layers and the
    surface (convection + radiation linearised about ambient, at rest).
    """
    from ..core.parameters import LINER_LIBRARY

    liner = liner or LINER_LIBRARY["silicone_standard"]
    params = params or ThermalParameters()
    g = (geometry or Geometry()).with_liner(liner)
    if getattr(g, "fat_thickness", 0.0) > 0.0:
        raise NotImplementedError(
            "the linearised analysis has no fat layer (fat_thickness must be 0)"
        )
    taper = g.distal_taper_ratio
    L = g.length
    r_m = g.r_muscle_out * (1 + taper) / 2
    r_s = g.r_skin_out * (1 + taper) / 2
    r_l = g.r_liner_out * (1 + taper) / 2
    r_k = g.r_socket_out * (1 + taper) / 2

    mp = MATERIAL_PROPERTIES
    rho_cp_b = mp["blood"].rho * mp["blood"].cp
    layers = {
        "muscle": {
            "k": mp["muscle"].k,
            "rho_cp": mp["muscle"].rho * mp["muscle"].cp,
            "L": r_m,
            "R": 1.0 / (8 * np.pi * mp["muscle"].k * L),
            "omega": params.perfusion_muscle * params.perfusion_scale,
        },
        "skin": {
            "k": mp["skin"].k,
            "rho_cp": mp["skin"].rho * mp["skin"].cp,
            "L": r_s - r_m,
            "R": np.log(r_s / r_m) / (2 * np.pi * mp["skin"].k * L),
            "omega": params.perfusion_skin * params.perfusion_scale,
        },
        "liner": {
            "k": liner.k,
            "rho_cp": liner.rho * liner.cp,
            "L": r_l - r_s,
            "R": np.log(r_l / r_s) / (2 * np.pi * liner.k * L),
            "omega": 0.0,
        },
        "socket": {
            "k": mp["socket"].k,
            "rho_cp": mp["socket"].rho * mp["socket"].cp,
            "L": r_k - r_l,
            "R": np.log(r_k / r_l) / (2 * np.pi * mp["socket"].k * L),
            "omega": 0.0,
        },
    }
    T_inf = params.t_ambient + 273.15
    h_rad = 4 * params.emissivity * STEFAN_BOLTZMANN * T_inf**3
    h_tot = socket_convective_coefficient(params, 0.0) + h_rad
    A_out = 2 * np.pi * r_k * L
    R_surface = 1.0 / (h_tot * A_out)

    names = list(layers)
    out: dict = {"bout_s": bout_s, "h_surface_w_m2k": float(h_tot), "layers": {}}
    for i, name in enumerate(names):
        d = layers[name]
        alpha = d["k"] / d["rho_cp"]
        tau_d = d["L"] ** 2 / alpha
        R_down = sum(layers[n]["R"] for n in names[i + 1 :]) + R_surface
        entry = {
            "length_m": float(d["L"]),
            "diffusivity_m2_s": float(alpha),
            "diffusion_time_s": float(tau_d),
            "fourier_bout": float(bout_s / tau_d),
            "biot_layer": float(d["R"] / R_down),
        }
        if d["omega"] > 0:
            entry["perfusion_number_rest"] = float(d["omega"] * rho_cp_b * d["L"] ** 2 / d["k"])
            entry["perfusion_depth_rest_m"] = float(np.sqrt(d["k"] / (d["omega"] * rho_cp_b)))
            if name == "muscle":
                w_ex = d["omega"] * params.hyperemia_factor
                entry["perfusion_number_walk"] = float(w_ex * rho_cp_b * d["L"] ** 2 / d["k"])
                entry["perfusion_depth_walk_m"] = float(np.sqrt(d["k"] / (w_ex * rho_cp_b)))
        out["layers"][name] = entry
    out["layers"]["socket"]["biot_surface"] = float(
        h_tot * layers["socket"]["L"] / layers["socket"]["k"]
    )
    out["network"] = network_time_constants(g, liner, params)
    return out

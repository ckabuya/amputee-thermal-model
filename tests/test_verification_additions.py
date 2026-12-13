"""Verification additions (roadmap item 1.4).

1. Decay to ambient: with every source and sink except the outer surface
   switched off, the network is a passive, cooperative RC network. From a
   uniform start above ambient every node must cool monotonically to ambient.
2. Long-time limit: a long integration at constant activity must end at the
   algebraic steady state used by ``initial_state="steady_state"``.
3. Dimensional check: every source term of the energy balance is rebuilt from
   the equations of docs/model_formulation.md with SI units attached. Each must
   come out in watts and equal the code's value.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import (
    LATENT_HEAT_VAPORIZATION_J_KG,
    LEWIS_RATIO_K_PER_PA,
    SKIN_INTERFACE_VAPOUR_CONDUCTANCE,
    STEFAN_BOLTZMANN,
    compute_conductances,
    create_ode_system,
    simulate_subject,
)

LINER = LINER_LIBRARY["silicone_standard"]
HOUR = 3600.0


def _constant(activity: float, hours: float) -> ActivityProfile:
    return ActivityProfile(
        times_min=np.array([0.0, hours * 60.0]), activities=np.array([activity, activity])
    )


def _nodes(r, has_localized: bool) -> list[np.ndarray]:
    if has_localized:
        return [
            r.T_muscle,
            r.T_skin_intact,
            r.T_skin_localized,
            r.T_liner_intact,
            r.T_liner_localized,
            r.T_socket,
        ]
    return [r.T_muscle, r.T_skin_intact, r.T_liner_intact, r.T_socket]


# --------------------------------------------------------------------- 1. decay


PASSIVE = ThermalParameters(
    t_ambient=20.0,
    q_basal_muscle_vol=0.0,
    q_walk_muscle_vol=0.0,
    q_basal_skin_vol=0.0,
    perfusion_scale=0.0,
    max_sweat_flux_w_m2=0.0,
    skin_dry_vapour_conductance=0.0,
    hotspot_heat_w=0.0,
)


@pytest.mark.parametrize("has_localized", [True, False])
def test_passive_network_decays_monotonically_to_ambient(has_localized):
    hours = 48.0  # the slowest conduction time constant is about 4 h
    t_eval = np.linspace(0.0, hours * HOUR, 2881)
    r = simulate_subject(
        "D",
        "healthy",
        Geometry(),
        LINER,
        PASSIVE,
        activity=_constant(0.0, hours),
        t_span=(0.0, hours * HOUR),
        t_eval=t_eval,
        initial_temp=37.0,
        has_localized=has_localized,
    )
    for T in _nodes(r, has_localized):
        # Monotone cooling (tolerance for integrator round-off only).
        assert np.all(np.diff(T) <= 1e-6), float(np.max(np.diff(T)))
        # Never below ambient, and at ambient at the end.
        assert T.min() >= 20.0 - 1e-6
        assert T[-1] == pytest.approx(20.0, abs=1e-3)
    # The films stay dry and no moisture is produced.
    assert np.all(r.M_film_intact == 0.0)


def test_passive_network_has_no_heat_terms():
    g = Geometry().with_liner(LINER)
    c = compute_conductances(g, LINER, PASSIVE)
    ode = create_ode_system(c, LINER, PASSIVE, lambda _t: 1.0, True, geometry=g)
    # Dry films: an existing film would still (correctly) evaporate.
    y = np.concatenate([np.full(6, 33.0), [0.0, 0.0, 1.0, 0.3]])
    terms = ode.heat_terms(0.0, y)
    assert terms["Q_metabolic"] == 0.0
    assert terms["Q_perfusion"] == 0.0
    assert terms["Q_evaporation"] == 0.0
    assert terms["Q_ambient"] > 0.0


# -------------------------------------------------------- 2. long-time limit


@pytest.mark.parametrize(
    ("activity", "t_ambient", "has_localized"),
    [(0.0, 20.0, True), (0.0, 10.0, True), (1.0, 10.0, True), (0.0, 20.0, False)],
)
def test_long_integration_reaches_algebraic_steady_state(activity, t_ambient, has_localized):
    # The algebraic steady state holds the sweat films at zero, so this check
    # needs skin below sweat onset. With the O3 default socket coefficient (3.4),
    # continuous walking at 10 °C puts the skin at 33.28 °C, above onset; the
    # socket follows h_base here to keep every case in the dry regime.
    params = ThermalParameters(t_ambient=t_ambient, h_socket_base=None)
    hours = 24.0
    kw = {
        "activity": _constant(activity, hours),
        "t_span": (0.0, hours * HOUR),
        "has_localized": has_localized,
    }
    ss = simulate_subject(
        "S", "healthy", Geometry(), LINER, params, initial_state="steady_state", **kw
    )
    long = simulate_subject("L", "healthy", Geometry(), LINER, params, initial_temp=30.0, **kw)
    # The algebraic steady state holds the sweat films at zero; the comparison
    # is only valid where the skin stays below sweat onset.
    assert ss.T_skin_intact.max() < params.sweat_onset_skin_c
    for T_ss, T_long in zip(_nodes(ss, has_localized), _nodes(long, has_localized), strict=True):
        assert T_long[-1] == pytest.approx(T_ss[0], abs=2e-3)
        # The steady-state start does not drift.
        assert T_ss[-1] == pytest.approx(T_ss[0], abs=2e-3)


# ------------------------------------------------------- 3. dimensional check


ONE = (0, 0, 0, 0)  # dimensionless


@dataclass(frozen=True)
class Q:
    """A value with SI dimensions (exponents of kg, m, s, K)."""

    v: float
    d: tuple[int, int, int, int]

    def __mul__(self, o):
        o = o if isinstance(o, Q) else Q(o, ONE)
        return Q(self.v * o.v, tuple(a + b for a, b in zip(self.d, o.d, strict=True)))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = o if isinstance(o, Q) else Q(o, ONE)
        return Q(self.v / o.v, tuple(a - b for a, b in zip(self.d, o.d, strict=True)))

    def __rtruediv__(self, o):
        return Q(o, ONE) / self

    def _same(self, o):
        assert self.d == o.d, f"adding {self.d} to {o.d}"

    def __add__(self, o):
        self._same(o)
        return Q(self.v + o.v, self.d)

    def __sub__(self, o):
        self._same(o)
        return Q(self.v - o.v, self.d)

    def __pow__(self, n: int):
        return Q(self.v**n, tuple(a * n for a in self.d))


def u(v, kg=0, m=0, s=0, k=0) -> Q:
    return Q(float(v), (kg, m, s, k))


WATT = (1, 2, -3, 0)
J_PER_KG_K = (0, 2, -2, -1)  # J/(kg K) = m² s⁻² K⁻¹
PA = (1, -1, -2, 0)


def _p_sat(T_c: float) -> Q:
    # Magnus form (6.4): the argument of exp is dimensionless (°C / °C).
    return u(610.94 * np.exp(17.625 * T_c / (T_c + 243.04)), kg=1, m=-1, s=-2)


def test_every_source_term_is_in_watts_and_matches_the_code():
    params = ThermalParameters(
        t_ambient=15.0, liner_seal_factor=0.5, loc_perfusion_scale=3.0, rh=0.6
    )
    g = Geometry().with_liner(LINER)
    c = compute_conductances(g, LINER, params)
    A_act = 1.0
    ode = create_ode_system(c, LINER, params, lambda _t: A_act, True, geometry=g)
    T = np.array([36.0, 33.5, 34.0, 31.0, 31.5, 26.0])
    M_film = 0.01
    y = np.concatenate([T, [M_film, M_film, 0.7, 0.2]])
    terms = ode.heat_terms(600.0, y)

    alpha = params.localized_fraction
    V_m = u(c.V_muscle, m=3)
    V_si, V_sl = u(c.V_skin_intact, m=3), u(c.V_skin_loc, m=3)
    rho_b = u(MATERIAL_PROPERTIES["blood"].rho, kg=1, m=-3)
    c_b = u(MATERIAL_PROPERTIES["blood"].cp, m=2, s=-2, k=-1)
    assert c_b.d == J_PER_KG_K

    # (5.1) metabolic heat: q [W/m³] × V [m³]
    q_m = u(params.q_basal_muscle_vol + A_act * params.q_walk_muscle_vol, kg=1, m=-1, s=-3)
    q_s = u(params.q_basal_skin_vol, kg=1, m=-1, s=-3)
    Q_met = q_m * V_m + q_s * (V_si + V_sl) + u(params.hotspot_heat_w, kg=1, m=2, s=-3)
    assert Q_met.d == WATT
    assert Q_met.v == pytest.approx(terms["Q_metabolic"], rel=1e-12)

    # (5.2) perfusion: ω [1/s] F σ [-] ρ_b c_b [J/(m³ K)] V [m³] (T_a − T) [K]
    T_a = terms["T_arterial"]
    F = terms["muscle_flow_multiplier"]
    om_m = u(params.perfusion_muscle * F * params.perfusion_scale, s=-1)
    om_s = u(params.perfusion_skin * params.perfusion_scale, s=-1)
    Q_perf = (
        om_m * rho_b * c_b * V_m * u(T_a - T[0], k=1)
        + om_s * rho_b * c_b * V_si * u(T_a - T[1], k=1)
        + om_s * params.loc_perfusion_scale * rho_b * c_b * V_sl * u(T_a - T[2], k=1)
    )
    assert Q_perf.d == WATT
    assert Q_perf.v == pytest.approx(terms["Q_perfusion"], rel=1e-12)

    # (6.2)-(6.3), (6.6) evaporation: L_v [J/kg] × E [kg/(m² s)] × A [m²]
    L_v = u(LATENT_HEAT_VAPORIZATION_J_KG, m=2, s=-2)
    h_c = u(params.h_base * (1 + A_act * (params.h_walk_scale - 1)), kg=1, s=-3, k=-1)
    LR = u(LEWIS_RATIO_K_PER_PA, kg=-1, m=1, s=2, k=1)  # K/Pa
    g_x = params.liner_seal_factor * LR * h_c / L_v
    g_unit = (0, -1, 1, 0)  # kg/(m² s Pa) = s/m
    assert g_x.d == g_unit
    w = min(1.0, M_film / params.skin_film_capacity_kg_m2)
    g_skin = w * u(SKIN_INTERFACE_VAPOUR_CONDUCTANCE, m=-1, s=1) + (1 - w) * u(
        params.skin_dry_vapour_conductance, m=-1, s=1
    )
    A_skin = u(ode.skin_area_m2, m=2)
    p_a = params.rh * _p_sat(params.t_ambient)
    Q_evap = u(0.0, *WATT)
    for T_s, frac in ((T[1], 1 - alpha), (T[2], alpha)):
        dp = _p_sat(T_s) - p_a
        assert dp.d == PA
        E = (g_skin * g_x / (g_skin + g_x)) * dp
        assert E.d == (1, -2, -1, 0)  # kg/(m² s)
        Q_evap = Q_evap + L_v * E * (frac * A_skin)
    assert Q_evap.d == WATT
    assert Q_evap.v == pytest.approx(terms["Q_evaporation"], rel=1e-9)

    # (7.1) ambient loss: ΔT [K] / (R [K/W] + 1/(h A) [K/W])
    sigma = u(STEFAN_BOLTZMANN, kg=1, s=-3, k=-4)
    T_k, T_inf = u(T[5] + 273.15, k=1), u(params.t_ambient + 273.15, k=1)
    h_r = params.emissivity * sigma * (T_k**2 + T_inf**2) * (T_k + T_inf)
    assert h_r.d == h_c.d
    R_out = u(c.R_socket_out, kg=-1, m=-2, s=3, k=1)
    h_k0 = params.h_base if params.h_socket_base is None else params.h_socket_base
    h_k = u(h_k0 * (1 + A_act * (params.h_walk_scale - 1)), kg=1, s=-3, k=-1)  # socket (O2)
    Q_amb = u(T[5] - params.t_ambient, k=1) / (R_out + 1 / ((h_k + h_r) * u(c.A_out, m=2)))
    assert Q_amb.d == WATT
    assert Q_amb.v == pytest.approx(terms["Q_ambient"], rel=1e-9)


def test_dimension_algebra_rejects_inconsistent_sums():
    with pytest.raises(AssertionError):
        _ = u(1.0, k=1) + u(1.0, kg=1, m=2, s=-3)


def test_unit_helpers_are_consistent():
    # A watt is a joule per second, and J/(kg K) times kg times K is a joule.
    joule = u(1.0, kg=1, m=2, s=-2)
    assert (joule / u(1.0, s=1)).d == WATT
    assert (u(1.0, m=2, s=-2, k=-1) * u(1.0, kg=1) * u(1.0, k=1)).d == joule.d

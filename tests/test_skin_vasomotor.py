"""Temperature-dependent skin perfusion, hypothesis H2.2a (roadmap 2.2).

The option is off by default; these tests check the mechanism itself, not
whether the hypothesis is supported (that is the pre-registered comparison).
"""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import (
    compute_conductances,
    create_ode_system,
    simulate_subject,
    vasomotor_equilibrium,
)

LOCAL = ThermalParameters(skin_vasomotor="local")


def test_equilibrium_law():
    p = LOCAL
    t0, d = p.vasomotor_t_ref_c, p.vasomotor_doubling_c
    assert vasomotor_equilibrium(t0, p) == pytest.approx(1.0)
    assert vasomotor_equilibrium(t0 + d, p) == pytest.approx(2.0)
    assert vasomotor_equilibrium(t0 - d, p) == pytest.approx(0.5)
    assert vasomotor_equilibrium(t0 - 100, p) == p.vasomotor_min
    assert vasomotor_equilibrium(t0 + 100, p) == p.vasomotor_max
    assert vasomotor_equilibrium(20.0, ThermalParameters()) == 1.0


def _ode(params, has_localized):
    geom = Geometry()
    liner = LINER_LIBRARY["silicone_standard"]
    c = compute_conductances(geom.with_liner(liner), liner, params)
    return create_ode_system(
        c, liner, params, lambda _t: 1.0, has_localized, geometry=geom.with_liner(liner)
    )


def test_unknown_mode_rejected():
    with pytest.raises(ValueError, match="skin_vasomotor"):
        _ode(replace(LOCAL, skin_vasomotor="reflex"), True)


@pytest.mark.parametrize("has_localized", [True, False])
def test_energy_identity_with_vasomotor_state(has_localized):
    """sum_i C_i dT_i/dt = Q_met + Q_perf - Q_evap - Q_amb with the new states."""
    # The 4-node identity needs identical zones, as in test_solver.py.
    ode = _ode(LOCAL if has_localized else replace(LOCAL, k_skin_loc=0.42), has_localized)
    rng = np.random.default_rng(1)
    n = ode.n_temp
    for _ in range(20):
        y = np.concatenate(
            [
                rng.uniform(25, 37, n),
                rng.uniform(0, 0.02, 2),
                rng.uniform(0, 1, 1),
                [0.1],
                rng.uniform(0.2, 3.0, 2),
            ]
        )
        dy = ode(600.0, y)
        terms = ode.heat_terms(600.0, y)
        lhs = float(ode.capacitances @ dy[:n])
        rhs = (
            terms["Q_metabolic"]
            + terms["Q_perfusion"]
            - terms["Q_evaporation"]
            - terms["Q_ambient"]
        )
        assert lhs == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_vasomotor_state_relaxes_with_tau():
    ode = _ode(LOCAL, True)
    n = ode.n_temp
    T = np.full(n, 30.0)
    y = np.concatenate([T, [0.0, 0.0, 0.0, 0.0], [1.0, 1.0]])
    dy = ode(0.0, y)
    v_eq = vasomotor_equilibrium(30.0, LOCAL)
    assert dy[-2] == pytest.approx((v_eq - 1.0) / LOCAL.vasomotor_tau_s)
    assert dy[-1] == pytest.approx((v_eq - 1.0) / LOCAL.vasomotor_tau_s)


def test_perfusion_follows_the_multiplier():
    """Doubling the vasomotor state doubles the skin perfusion heat."""
    ode = _ode(replace(LOCAL, perfusion_muscle=0.0), True)
    n = ode.n_temp
    base = np.concatenate([np.full(n, 33.0), [0.0, 0.0, 0.0, 0.0]])
    q1 = ode.heat_terms(0.0, np.concatenate([base, [1.0, 1.0]]))["Q_perfusion"]
    q2 = ode.heat_terms(0.0, np.concatenate([base, [2.0, 2.0]]))["Q_perfusion"]
    assert q1 != 0.0
    assert q2 == pytest.approx(2.0 * q1, rel=1e-12)


@pytest.mark.parametrize("t_ambient", [10.0, 25.0])
def test_steady_state_start_is_stationary(t_ambient):
    """The algebraic steady state (multipliers at equilibrium) is a fixed point."""
    geom = Geometry()
    liner = LINER_LIBRARY["silicone_standard"]
    # The algebraic steady state holds the sweat films at zero. With the O3
    # default socket coefficient (3.4) the resting skin at 25 °C is 33.2 °C, just
    # above sweat onset, and the start drifts by 1.7 mK in 30 min
    # (docs/limitations.md). The socket follows h_base here to test the
    # vasomotor fixed point alone.
    params = replace(LOCAL, t_ambient=t_ambient, h_socket_base=None)
    rest = ActivityProfile(times_min=np.array([0.0, 30.0]), activities=np.array([0.0, 0.0]))
    r = simulate_subject(
        "s",
        "healthy",
        geom,
        liner,
        params,
        activity=rest,
        t_span=(0.0, 1800.0),
        initial_state="steady_state",
    )
    assert np.max(np.abs(r.T_skin_intact - r.T_skin_intact[0])) < 1e-4


def test_off_is_unchanged_by_the_new_parameters():
    """With the option off, the vasomotor constants have no effect."""
    geom = Geometry()
    liner = LINER_LIBRARY["silicone_standard"]
    a = simulate_subject("s", "healthy", geom, liner, ThermalParameters(), t_span=(0.0, 1200.0))
    b = simulate_subject(
        "s",
        "healthy",
        geom,
        liner,
        ThermalParameters(vasomotor_doubling_c=9.0, vasomotor_t_ref_c=30.0),
        t_span=(0.0, 1200.0),
    )
    np.testing.assert_array_equal(a.T_skin_intact, b.T_skin_intact)

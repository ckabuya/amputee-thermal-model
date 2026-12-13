"""Cold-room arterial inflow, arterial_cold_coeff (hypothesis A1; off by default)."""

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
    arterial_temperature,
    resting_arterial_temperature,
    simulate_subject,
)

LINER = LINER_LIBRARY["silicone_standard"]
REST = ActivityProfile(times_min=np.array([0.0, 30.0]), activities=np.array([0.0, 0.0]))
COLD = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0, arterial_cold_coeff=0.15)


def test_default_is_off():
    p = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0)
    assert p.arterial_cold_coeff == 0.0
    assert resting_arterial_temperature(p, 1800.0) == p.t_arterial


def test_no_effect_without_a_pre_session_room():
    p = replace(COLD, pre_ambient_c=None)
    assert resting_arterial_temperature(p, 3600.0) == p.t_arterial


def test_relaxes_from_t_arterial_to_the_cold_value():
    tau = COLD.arterial_cold_tau_s
    target = COLD.t_arterial - 0.15 * 13.0
    assert resting_arterial_temperature(COLD, 0.0) == pytest.approx(COLD.t_arterial)
    assert resting_arterial_temperature(COLD, tau) == pytest.approx(
        COLD.t_arterial - 0.15 * 13.0 * (1 - np.exp(-1.0))
    )
    assert resting_arterial_temperature(COLD, 50 * tau) == pytest.approx(target, abs=1e-9)
    # A warmer session room warms the inflow (25 °C after 23 °C).
    warm = replace(COLD, t_ambient=25.0)
    assert resting_arterial_temperature(warm, 50 * tau) == pytest.approx(COLD.t_arterial + 0.3)


def test_flow_still_pulls_arterial_towards_core():
    t = 3600.0
    rest = arterial_temperature(1.0, COLD, 0.0, t)
    walk = arterial_temperature(7.0, COLD, 0.0, t)
    assert rest == pytest.approx(resting_arterial_temperature(COLD, t))
    assert rest < walk < COLD.t_core


def test_cold_inflow_cools_the_limb_over_a_session():
    def run(params):
        return simulate_subject(
            "T", "healthy", Geometry(), LINER, params, activity=REST,
            t_span=(0.0, 1800.0), t_eval=np.array([0.0, 900.0, 1800.0]),
            initial_state="steady_state",
        )  # fmt: skip

    off, on = run(replace(COLD, arterial_cold_coeff=0.0)), run(COLD)
    assert on.T_muscle[0] == pytest.approx(off.T_muscle[0], abs=1e-9)  # same start
    assert np.all(on.T_muscle[1:] < off.T_muscle[1:])
    assert np.all(on.T_interface_intact[1:] < off.T_interface_intact[1:])

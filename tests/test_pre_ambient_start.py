"""Warm start in a cold room via pre_ambient_c (gap G3; off by default)."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import simulate_subject
from amputee_thermal_model.validation import calibration as cal

REST = ActivityProfile(times_min=np.array([0.0, 10.0]), activities=np.array([0.0, 0.0]))
LINER = LINER_LIBRARY["silicone_standard"]


def _run(params, initial_state, minutes=10.0):
    return simulate_subject(
        "T", "healthy", Geometry(), LINER, params, activity=REST,
        t_span=(0.0, minutes * 60.0), t_eval=np.array([0.0, minutes * 60.0]),
        initial_state=initial_state,
    )  # fmt: skip


def test_default_is_unchanged():
    assert ThermalParameters().pre_ambient_c is None
    assert cal.MATHUR_START == {"initial_state": "steady_state", "pre_ambient_c": None}


@pytest.mark.parametrize("initial_state", ["steady_state", "donning"])
def test_pre_ambient_equal_to_ambient_changes_nothing(initial_state):
    p = ThermalParameters(t_ambient=10.0)
    a = _run(p, initial_state)
    b = _run(replace(p, pre_ambient_c=10.0), initial_state)
    np.testing.assert_allclose(a.T_liner_intact, b.T_liner_intact, rtol=0, atol=1e-9)


def test_warm_arrival_starts_at_warm_room_equilibrium_and_cools():
    cold = ThermalParameters(t_ambient=10.0)
    warm_room = _run(ThermalParameters(t_ambient=23.0), "steady_state")
    arrival = _run(replace(cold, pre_ambient_c=23.0), "steady_state")
    # t0 equals the 23 °C equilibrium, then the liner cools in the 10 °C chamber.
    assert arrival.T_liner_intact[0] == pytest.approx(warm_room.T_liner_intact[0], abs=1e-9)
    assert arrival.T_liner_intact[-1] < arrival.T_liner_intact[0] - 0.5


def test_warm_donning_puts_liner_at_room_temperature():
    r = _run(ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0), "donning")
    assert r.T_liner_intact[0] == pytest.approx(23.0, abs=1e-9)


def test_uniform_start_ignores_pre_ambient():
    p = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0)
    r = simulate_subject(
        "T", "healthy", Geometry(), LINER, p, activity=REST, t_span=(0.0, 60.0),
        t_eval=np.array([0.0]), initial_temp=30.0,
    )  # fmt: skip
    assert r.T_liner_intact[0] == pytest.approx(30.0)

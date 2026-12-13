"""Separate socket-surface convection via h_socket_base (hypothesis O2; default 3.4 since O3)."""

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
    convective_coefficient,
    simulate_subject,
    socket_convective_coefficient,
)
from amputee_thermal_model.validation import analysis
from amputee_thermal_model.validation import calibration as cal

LINER = LINER_LIBRARY["silicone_standard"]
WALK = ActivityProfile(times_min=np.array([0.0, 10.0, 20.0]), activities=np.array([0.0, 1.0, 0.0]))


def _run(params, profile=WALK, minutes=30.0):
    return simulate_subject(
        "T", "healthy", Geometry(), LINER, params, activity=profile,
        t_span=(0.0, minutes * 60.0), t_eval=np.linspace(0.0, minutes * 60.0, 7),
        initial_state="steady_state",
    )  # fmt: skip


def test_default_is_sourced_still_air_value():
    assert ThermalParameters().h_socket_base == 3.4


def test_none_follows_h_base():
    p = ThermalParameters(h_socket_base=None)
    for a in (0.0, 0.5, 1.0):
        assert socket_convective_coefficient(p, a) == convective_coefficient(p, a)


def test_socket_coefficient_scales_with_walking():
    p = ThermalParameters(h_socket_base=3.4)
    assert socket_convective_coefficient(p, 0.0) == pytest.approx(3.4)
    assert socket_convective_coefficient(p, 1.0) == pytest.approx(3.4 * p.h_walk_scale)
    assert convective_coefficient(p, 0.0) == pytest.approx(p.h_base)


def test_equal_to_h_base_reproduces_default():
    p = ThermalParameters(t_ambient=10.0, h_socket_base=None)
    a = _run(p)
    b = _run(replace(p, h_socket_base=p.h_base))
    for name in ("T_interface_intact", "T_liner_socket_intact"):
        np.testing.assert_allclose(getattr(a, name), getattr(b, name), rtol=0, atol=1e-9)


def test_lower_socket_coefficient_warms_the_prosthesis():
    p = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0, h_socket_base=None)
    base = _run(p)
    low = _run(replace(p, h_socket_base=3.4))
    assert np.all(low.T_liner_socket_intact[1:] > base.T_liner_socket_intact[1:])


def test_bare_limb_observable_ignores_socket_coefficient():
    theta = {"perfusion_scale": 0.5, "hyperemia_factor": 5.0}
    a = cal._ghoseiri(cal._params(theta, "ghoseiri_2021"))
    b = cal._ghoseiri(cal._params({**theta, "h_socket_base": None}, "ghoseiri_2021"))
    assert a == b


def test_linear_network_uses_socket_coefficient():
    p = ThermalParameters(h_socket_base=None)
    c = compute_conductances(Geometry().with_liner(LINER), LINER, p)
    g_default = analysis._ambient_conductance(c, p, 0.0)
    g_low = analysis._ambient_conductance(c, replace(p, h_socket_base=3.4), 0.0)
    assert g_low < g_default

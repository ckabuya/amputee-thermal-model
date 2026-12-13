"""Liner-socket interface temperature (sensor between liner and socket)."""

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import compute_conductances, simulate_subject

LINER = LINER_LIBRARY["silicone_standard"]


def _run():
    act = ActivityProfile(times_min=np.array([0.0, 5.0, 10.0]), activities=np.array([0, 1, 0.0]))
    return simulate_subject(
        "T", "healthy", Geometry(), LINER, ThermalParameters(t_ambient=10.0), activity=act,
        t_span=(0.0, 600.0), t_eval=np.linspace(0, 600, 11), initial_state="donning",
    )  # fmt: skip


def test_weight_is_the_planar_resistance_split():
    g = Geometry().with_liner(LINER)
    c = compute_conductances(g, LINER, ThermalParameters())
    r_s = g.r_muscle_out + g.skin_thickness
    r_l, r_k = r_s + LINER.thickness_m, r_s + LINER.thickness_m + g.socket_thickness
    rl = np.log(r_l / r_s) / LINER.k
    rk = np.log(r_k / r_l) / MATERIAL_PROPERTIES["socket"].k
    assert c.liner_socket_weight == pytest.approx(rl / (rl + rk), rel=1e-9)
    assert 0.0 < c.liner_socket_weight < 1.0


def test_interface_lies_between_liner_and_socket_nodes():
    r = _run()
    lo = np.minimum(r.T_liner_intact, r.T_socket)
    hi = np.maximum(r.T_liner_intact, r.T_socket)
    assert np.all(r.T_liner_socket_intact >= lo - 1e-12)
    assert np.all(r.T_liner_socket_intact <= hi + 1e-12)
    # In a cold room the liner-socket surface is colder than the liner middle.
    assert np.all(r.T_liner_socket_intact[1:] < r.T_liner_intact[1:])

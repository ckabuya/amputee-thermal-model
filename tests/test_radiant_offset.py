"""Wall (mean radiant) temperature offset, radiant_offset_c (hypothesis O4; off by default)."""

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
    STEFAN_BOLTZMANN,
    ambient_heat_loss,
    exposed_surface_loss,
    simulate_subject,
)

LINER = LINER_LIBRARY["silicone_standard"]
REST = ActivityProfile(times_min=np.array([0.0, 20.0]), activities=np.array([0.0, 0.0]))


def test_default_is_zero():
    assert ThermalParameters().radiant_offset_c == 0.0


def test_socket_loss_is_exact_convection_plus_radiation_to_walls():
    p = ThermalParameters(t_ambient=10.0, h_socket_base=3.4, emissivity=0.9, radiant_offset_c=4.0)
    A, T = 0.05, 25.0
    exact = 3.4 * A * (T - 10.0) + 0.9 * STEFAN_BOLTZMANN * A * (
        (T + 273.15) ** 4 - (14.0 + 273.15) ** 4
    )
    assert ambient_heat_loss(T, p, A, 0.0) == pytest.approx(exact, rel=1e-12)


def test_no_radiation_when_walls_match_surface_and_no_convection():
    p = ThermalParameters(t_ambient=10.0, h_socket_base=0.0, radiant_offset_c=15.0)
    assert ambient_heat_loss(25.0, p, 0.05, 0.0, R_series=0.1) == pytest.approx(0.0, abs=1e-12)


def test_warmer_walls_reduce_socket_and_skin_loss():
    p = ThermalParameters(t_ambient=10.0)
    warm = replace(p, radiant_offset_c=5.0)
    assert ambient_heat_loss(25.0, warm, 0.05, 0.0, 0.1) < ambient_heat_loss(
        25.0, p, 0.05, 0.0, 0.1
    )
    q0, _ = exposed_surface_loss(30.0, 0.1, 0.05, 6.0, p, 0.98)
    q1, _ = exposed_surface_loss(30.0, 0.1, 0.05, 6.0, warm, 0.98)
    assert q1 < q0
    # Without radiation the offset has no effect (e.g. the doffed liner's inner face).
    assert exposed_surface_loss(30.0, 0.1, 0.05, 6.0, warm, 0.0) == exposed_surface_loss(
        30.0, 0.1, 0.05, 6.0, p, 0.0
    )


def test_warmer_walls_warm_the_prosthesis_in_a_cold_room():
    p = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0)

    def run(params):
        return simulate_subject(
            "T", "healthy", Geometry(), LINER, params, activity=REST,
            t_span=(0.0, 1200.0), t_eval=np.array([0.0, 600.0, 1200.0]),
            initial_state="steady_state",
        ).T_liner_socket_intact  # fmt: skip

    assert np.all(run(replace(p, radiant_offset_c=5.0))[1:] > run(p)[1:])

"""v0.2.0 P1.5: analytical references and dimensionless groups."""

import numpy as np
import pytest

from amputee_thermal_model import LINER_LIBRARY, Geometry, ThermalParameters, compute_conductances
from amputee_thermal_model.validation.analysis import (
    analytic_linear_response,
    dimensionless_groups,
    linear_network,
    network_time_constants,
)

LINER = LINER_LIBRARY["silicone_standard"]


def _network(has_localized=True, **kw):
    p = ThermalParameters(emissivity=0.0, **kw)
    g = Geometry().with_liner(LINER)
    return linear_network(compute_conductances(g, LINER, p), LINER, p, has_localized)


def test_single_node_rc_closed_form():
    """One node: T(t) = T_a + (T0 - T_a) exp(-t G / C)."""
    C, G, Ta = np.array([500.0]), 2.0, 20.0
    t = np.array([0.0, 100.0, 250.0, 1000.0])
    T = analytic_linear_response(C, np.array([[G]]), np.array([G * Ta]), np.array([35.0]), t)
    np.testing.assert_allclose(T[0], Ta + 15.0 * np.exp(-t * G / C[0]), rtol=1e-12)


@pytest.mark.parametrize("has_localized", [True, False])
def test_network_matrix_is_a_conductance_laplacian(has_localized):
    C, K, b = _network(has_localized)
    np.testing.assert_allclose(K, K.T, rtol=1e-14)  # reciprocity
    assert np.all(C > 0)
    assert np.all(np.linalg.eigvalsh(K) > 0)  # grounded through ambient
    row = K.sum(axis=1)
    assert np.allclose(row[:-1], 0.0, atol=1e-12)  # only the socket touches ambient
    assert row[-1] > 0 and b[-1] == pytest.approx(row[-1] * ThermalParameters().t_ambient)


def test_isolated_network_conserves_energy_exactly():
    C, K, b = _network(h_base=0.0, h_socket_base=0.0)
    assert not np.any(b)
    T0 = np.array([37.0, 34.0, 36.0, 28.0, 30.0, 22.0])
    T = analytic_linear_response(C, K, b, T0, np.array([0.0, 600.0, 3600.0, 2e5]))
    np.testing.assert_allclose(C @ T, C @ T0, rtol=1e-12)
    np.testing.assert_allclose(T[:, -1], C @ T0 / C.sum(), atol=1e-6)


def test_network_time_constants():
    tc = network_time_constants()
    assert tc["fastest_s"] > 10.0
    assert tc["slowest_s"] > 3600.0  # muscle without perfusion: hours
    assert tc["stiffness_ratio"] == pytest.approx(tc["slowest_s"] / tc["fastest_s"])


def test_dimensionless_groups_default_limb():
    d = dimensionless_groups()
    L = d["layers"]
    # Skin and liner are quasi-steady within a 10-min bout (Fo > 1) ...
    assert L["skin"]["fourier_bout"] > 1.0 and L["liner"]["fourier_bout"] > 1.0
    # ... the muscle is not by conduction (Fo << 1), but perfusion dominates it (Pf > 1).
    assert L["muscle"]["fourier_bout"] < 0.1
    assert L["muscle"]["perfusion_number_rest"] > 1.0
    assert L["muscle"]["perfusion_number_walk"] > L["muscle"]["perfusion_number_rest"]
    # Skin layer is thin compared with its downstream resistance; the liner is not.
    assert L["skin"]["biot_layer"] < 0.15
    assert L["liner"]["biot_layer"] > 0.2
    assert L["socket"]["biot_surface"] > 0


def test_dimensionless_groups_scale_with_bout():
    a = dimensionless_groups(bout_s=600.0)["layers"]["liner"]["fourier_bout"]
    b = dimensionless_groups(bout_s=1800.0)["layers"]["liner"]["fourier_bout"]
    assert b == pytest.approx(3 * a)

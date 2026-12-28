"""Split socket node, LS1 (opt-in: socket_nodes = 2).

See docs/hypotheses/LS1_liner_socket_film.md. Generic lesions only.
"""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.presets import sourced
from amputee_thermal_model.core.solver import (
    compute_conductances,
    create_ode_system,
    simulate_subject,
    temperature_state_size,
)

LINER = LINER_LIBRARY["silicone_standard"]
LESION = ThermalParameters(
    t_ambient=10.0, loc_gap_resistance=0.02, loc_perfusion_scale=2.0, localized_fraction=0.2
)
T_EVAL = np.linspace(0.0, 2100.0, 36)


def _run(params, geometry=None, **kw):
    g = Geometry() if geometry is None else geometry
    return simulate_subject("T", "x", g, LINER, params, t_eval=T_EVAL, **kw)


def _split(params, **kw):
    return replace(params, socket_nodes=2, **kw)


def test_off_by_default():
    p = ThermalParameters()
    assert p.socket_nodes == 1 and p.socket_lateral_scale == 1.0
    c = compute_conductances(Geometry().with_liner(LINER), LINER, p)
    assert not c.split_socket and c.G_lat_k == 0.0
    assert temperature_state_size(c) == 6
    r = _run(LESION)
    assert r.T_socket_intact is None and r.T_socket_localized is None


def test_lateral_conductance_is_the_wall_path():
    g = Geometry().with_liner(LINER)
    c = compute_conductances(g, LINER, _split(LESION, socket_lateral_scale=3.0))
    a, r_mid = 0.2, 0.5 * (g.r_liner_out + g.r_socket_out)
    k, area = MATERIAL_PROPERTIES["socket"].k, g.socket_thickness * g.length
    # Two boundaries; the arcs of both zones add up to half the circumference.
    assert c.G_lat_k == pytest.approx(3.0 * 2.0 * k * area / (np.pi * r_mid * (a + (1 - a))))


@pytest.mark.parametrize("basis", ["default", "sourced"])
def test_perfect_sideways_conduction_reproduces_the_shared_node(basis):
    g, p = (Geometry(), LESION)
    if basis == "sourced":
        g, p = sourced(t_ambient=10.0, loc_gap_resistance=0.02, loc_perfusion_scale=2.0)
    one = _run(p, g)
    two = _run(_split(p, socket_lateral_scale=1e6, solver_method="LSODA"), g)
    names = ["T_muscle", "T_skin_localized", "T_liner_localized", "T_socket"]
    names += ["T_interface_loc", "T_liner_socket_intact", "T_liner_socket_loc"]
    for name in names:
        np.testing.assert_allclose(getattr(two, name), getattr(one, name), atol=1e-3, err_msg=name)


def test_equal_zones_do_not_need_the_split():
    p = ThermalParameters(k_skin_loc=MATERIAL_PROPERTIES["skin"].k, t_ambient=10.0)
    one, two = _run(p), _run(_split(p))
    np.testing.assert_allclose(two.T_liner_socket_loc, one.T_liner_socket_loc, atol=1e-3)
    np.testing.assert_allclose(two.T_socket_localized, two.T_socket_intact, atol=1e-6)


def test_split_keeps_more_of_the_contrast_and_the_mean_socket():
    one, two = _run(LESION), _run(_split(LESION))
    contrast = [r.T_liner_socket_loc - r.T_liner_socket_intact for r in (one, two)]
    assert np.all(np.abs(contrast[1]) > np.abs(contrast[0]))
    mean = 0.8 * two.T_socket_intact + 0.2 * two.T_socket_localized
    np.testing.assert_allclose(two.T_socket, mean, atol=1e-12)
    w = compute_conductances(Geometry().with_liner(LINER), LINER, LESION).liner_socket_weight
    np.testing.assert_allclose(
        two.T_liner_socket_loc,
        two.T_liner_localized + w * (two.T_socket_localized - two.T_liner_localized),
    )


@pytest.mark.parametrize("basis", ["default", "sourced"])
@pytest.mark.parametrize("doffing_model", [None, "bare_limb", "legacy"])
def test_energy_balance_closes(basis, doffing_model):
    """sum C dT/dt equals sources minus sinks: the socket zones cancel inside."""
    g, p = (Geometry(), LESION) if basis == "default" else sourced(loc_perfusion_scale=2.0)
    p = _split(p, doffing_active=doffing_model is not None)
    if doffing_model:
        p = replace(p, doffing_model=doffing_model)
    g = g.with_liner(LINER)
    c = compute_conductances(g, LINER, p)
    n = temperature_state_size(c)
    ode = create_ode_system(
        c, LINER, p, lambda _t: 0.5, geometry=g, doffed_fn=lambda _t: doffing_model is not None
    )
    assert n == len(ode.capacitances) == (7 if basis == "default" else 9)
    T = np.linspace(35.0, 26.0, n)
    y = np.concatenate([T, [0.01, 0.0, 0.5, 0.1]])
    q = ode.heat_terms(0.0, y)
    total = q["Q_metabolic"] + q["Q_perfusion"] - q["Q_evaporation"] - q["Q_ambient"]
    # The legacy doffing model has conductances of 1e10 W/K: rounding only.
    tol = 1e-3 if doffing_model == "legacy" else 1e-9
    assert ode.capacitances @ ode(0.0, y)[:n] == pytest.approx(total, abs=tol)
    one = create_ode_system(compute_conductances(g, LINER, LESION), LINER, LESION, lambda _t: 0.0)
    if basis == "default":
        assert ode.capacitances.sum() == pytest.approx(one.capacitances.sum())


@pytest.mark.parametrize("initial_state", ["steady_state", "donning", "uniform"])
def test_every_initial_state_runs(initial_state):
    r = _run(_split(LESION), initial_state=initial_state)
    start = {"steady_state": None, "donning": 10.0, "uniform": 32.5}[initial_state]
    if start is None:
        assert abs(r.T_socket_localized[1] - r.T_socket_localized[0]) < 1e-3
    else:
        assert r.T_socket_localized[0] == r.T_socket_intact[0] == start


def test_ignored_without_a_localized_zone():
    a, b = _run(LESION, has_localized=False), _run(_split(LESION), has_localized=False)
    np.testing.assert_array_equal(a.T_liner_socket_intact, b.T_liner_socket_intact)
    assert b.T_socket_localized is None


@pytest.mark.parametrize(
    "kw",
    [
        {"socket_nodes": 0},
        {"socket_nodes": 3},
        {"socket_nodes": 2, "socket_lateral_scale": -1.0},
        {"socket_nodes": 2, "localized_fraction": 1.0},
    ],
)
def test_invalid_settings_raise(kw):
    with pytest.raises(ValueError, match="socket"):
        compute_conductances(Geometry().with_liner(LINER), LINER, replace(LESION, **kw))

"""Sideways exchange from the sector's edge resistance, LC1 (opt-in:
lateral_model = "sector_edge"). See docs/hypotheses/LC1_lesion_contrast.md.
"""

from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import solve_bvp

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.presets import sourced
from amputee_thermal_model.core.solver import (
    compute_conductances,
    sector_edge_resistance,
    simulate_subject,
)

LINER = LINER_LIBRARY["silicone_standard"]
LESION = ThermalParameters(
    t_ambient=10.0, loc_gap_resistance=0.02, loc_perfusion_scale=2.0, localized_fraction=0.2
)
LATERAL = ("G_lat_s", "G_lat_l", "G_lat_k")


def _c(params, geometry=None, **kw):
    g = (Geometry() if geometry is None else geometry).with_liner(LINER)
    return compute_conductances(g, LINER, replace(params, socket_nodes=2, **kw))


def test_off_by_default():
    assert ThermalParameters().lateral_model == "layer_cross_section"


@pytest.mark.parametrize("K, U, w", [(2e-3, 60.0, 0.02), (1e-3, 5.0, 0.01)])
def test_resistance_matches_a_numerical_fin(K, U, w):
    """K T'' = U T, symmetric at x = 0, unit flux into the edge at x = w."""
    x = np.linspace(0.0, w, 400)
    sol = solve_bvp(
        lambda _x, y: np.vstack([y[1], U / K * y[0]]),
        lambda a, b: np.array([a[1], K * b[1] - 1.0]),
        x,
        np.ones((2, x.size)),
        tol=1e-9,
        max_nodes=50000,
    )
    edge, mean = sol.y[0, -1], np.trapezoid(sol.sol(x)[0], x) / w
    assert sector_edge_resistance(K, U, w) == pytest.approx(edge - mean, rel=1e-4)


def test_resistance_limits():
    K, w = 2e-3, 0.02
    assert sector_edge_resistance(K, 0.0, w) == pytest.approx(w / (3 * K))
    # Continuous where the series takes over, and λ/K for a very wide sector.
    U = K * (1e-3 / w) ** 2
    a, b = (sector_edge_resistance(K, U * f, w) for f in (0.99, 1.01))
    assert a == pytest.approx(b, rel=1e-5)
    U = 1e6
    assert sector_edge_resistance(K, U, w) == pytest.approx(1 / np.sqrt(K * U), rel=0.01)


def test_conductance_is_built_from_both_sectors():
    """The liner by hand: neighbours are skin and socket."""
    c = _c(LESION, lateral_model="sector_edge")
    g = Geometry().with_liner(LINER)
    r, K = 0.5 * (g.r_skin_out + g.r_liner_out), LINER.k * LINER.thickness_m
    R = 0.0
    for f, G in ((0.2, c.G_sl_loc + c.G_lk_loc), (0.8, c.G_sl_intact + c.G_lk_intact)):
        w = np.pi * r * f
        R += sector_edge_resistance(K, G / (2 * w * g.length), w)
    assert c.G_lat_l == pytest.approx(2 * g.length / R)


@pytest.mark.parametrize("basis", ["default", "sourced"])
def test_at_least_three_times_the_present_exchange(basis):
    """R <= w/(3K) in both sectors, whatever the exchange with the neighbours."""
    g, p = (Geometry(), LESION) if basis == "default" else sourced(localized_fraction=0.2)
    old, new = _c(p, g), _c(p, g, lateral_model="sector_edge")
    for name in LATERAL:
        assert getattr(new, name) > 3.0 * getattr(old, name)
    changed = {k for k, v in vars(old).items() if v != getattr(new, k)}
    assert changed == set(LATERAL)


def test_scales_still_apply():
    base = _c(LESION, lateral_model="sector_edge")
    c = _c(LESION, lateral_model="sector_edge", lateral_coupling_scale=2, socket_lateral_scale=3)
    for name, f in zip(LATERAL, (2, 2, 6), strict=True):
        assert getattr(c, name) == pytest.approx(f * getattr(base, name))


def test_equal_regions_are_unchanged_and_contrast_falls():
    t = np.linspace(0.0, 2100.0, 15)

    def run(p):
        return simulate_subject("T", "x", Geometry(), LINER, p, t_eval=t)

    def edge(p):
        return replace(p, lateral_model="sector_edge")

    equal = ThermalParameters(k_skin_loc=MATERIAL_PROPERTIES["skin"].k, t_ambient=10.0)
    a, b = run(equal), run(edge(equal))
    np.testing.assert_allclose(b.T_interface_loc, a.T_interface_loc, atol=1e-3)
    split = replace(LESION, socket_nodes=2)
    a, b = run(split), run(edge(split))
    d = [r.T_liner_localized - r.T_liner_intact for r in (a, b)]
    assert np.all(np.abs(d[1]) < np.abs(d[0]))


def test_unknown_model_raises():
    with pytest.raises(ValueError, match="lateral_model"):
        _c(LESION, lateral_model="sector")

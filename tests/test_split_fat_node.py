"""Split fat node, S1 (the fat-node default since S1: fat_nodes = 2, perfused ring)."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import (
    ActivityProfile,
    bare_limb_steady_state,
    compute_conductances,
    create_ode_system,
    perfused_annulus_network,
    prosthesis_steady_state,
    simulate_subject,
)

LINER = LINER_LIBRARY["silicone_standard"]
# Sourced composition (G4c): 28.991 mm muscle, 13.509 mm fat, 2.5 mm skin.
FAT_GEOM = Geometry(r_muscle_out=0.028991, fat_thickness=0.013509, skin_thickness=0.0025)
# One node with the V1 ring; each test sets the representation it needs.
SOURCED = ThermalParameters(
    perfusion_scale=0.7, q_basal_skin_vol=1827.0, fat_nodes=1, fat_ring_model="half_annulus"
)
RHO_C_BLOOD = MATERIAL_PROPERTIES["blood"].rho * MATERIAL_PROPERTIES["blood"].cp


def _ode(params, has_localized=True, activity=0.5, doffed=False):
    g = FAT_GEOM.with_liner(LINER)
    c = compute_conductances(g, LINER, params)
    ode = create_ode_system(
        c, LINER, params, lambda _t: activity, has_localized, geometry=g,
        doffed_fn=lambda _t: doffed,
    )  # fmt: skip
    return ode, c


def test_defaults_are_the_perfused_split():
    p = ThermalParameters()
    assert p.fat_nodes == 2 and p.fat_ring_model == "perfused"
    _, c = _ode(replace(p, perfusion_scale=0.7))
    assert c.split_fat and c.fat_shunt_factor > 1.0 and c.fat_shunt_factor_in > 1.0


def test_one_fat_node_has_no_inner_node():
    _, c = _ode(SOURCED)
    assert not c.split_fat and c.V_fat_in == 0.0 and c.G_ff == 0.0
    assert c.C_fat == pytest.approx(
        c.V_fat * MATERIAL_PROPERTIES["fat"].rho * MATERIAL_PROPERTIES["fat"].cp
    )


@pytest.mark.parametrize("n", [0, 3])
def test_invalid_fat_nodes_raise(n):
    with pytest.raises(ValueError, match="fat_nodes"):
        _ode(replace(SOURCED, fat_nodes=n))


@pytest.mark.parametrize("ring", ["half_annulus", "perfused"])
def test_split_volumes_and_capacities(ring):
    _, c = _ode(replace(SOURCED, fat_nodes=2, fat_ring_model=ring))
    g = FAT_GEOM.with_liner(LINER)
    r_m, r_f = g.r_muscle_out, g.r_fat_out
    r_mid = 0.5 * (r_m + r_f)
    assert c.split_fat
    assert c.V_fat_in == pytest.approx(np.pi * g.length * (r_mid**2 - r_m**2))
    rc = MATERIAL_PROPERTIES["fat"].rho * MATERIAL_PROPERTIES["fat"].cp
    assert c.C_fat + c.C_fat_in == pytest.approx(c.V_fat * rc)
    ode, _ = _ode(replace(SOURCED, fat_nodes=2, fat_ring_model=ring))
    assert ode.n_temp == 8


def test_split_half_annulus_sums_to_the_whole_ring():
    """Half-annulus sub-rings: total fat resistance is unchanged by the split."""
    _, c1 = _ode(SOURCED)
    _, c2 = _ode(replace(SOURCED, fat_nodes=2))
    assert c2.R_fat_in + c2.R_ff + c2.R_fat_out == pytest.approx(c1.R_fat_in + c1.R_fat_out)


@pytest.mark.parametrize("scale", [0.3, 0.7, 2.0])
def test_chained_perfused_networks_equal_the_whole_ring(scale):
    """Two exact sub-ring T-networks joined at a capacity-free surface give the
    same face flows and total shunt heat as the whole ring's network."""
    r1, r2, L, k = 0.029, 0.0425, 0.14, MATERIAL_PROPERTIES["fat"].k
    wrc = 4.97e-4 * scale * RHO_C_BLOOD
    rm = 0.5 * (r1 + r2)
    Ri, Ro, f = perfused_annulus_network(r1, r2, L, k, wrc)
    Gs = f * wrc * np.pi * (r2**2 - r1**2) * L
    Ra_in, Ra_out, fa = perfused_annulus_network(r1, rm, L, k, wrc)
    Rb_in, Rb_out, fb = perfused_annulus_network(rm, r2, L, k, wrc)
    Ga = fa * wrc * np.pi * (rm**2 - r1**2) * L
    Gb = fb * wrc * np.pi * (r2**2 - rm**2) * L
    Rff = Ra_out + Rb_in
    for th1, th2 in ((1.0, 0.0), (0.0, 1.0), (2.3, -0.7)):
        th_n = (th1 / Ri + th2 / Ro) / (1 / Ri + 1 / Ro + Gs)
        # Chained: solve the two node balances.
        A = np.array([[1 / Ra_in + 1 / Rff + Ga, -1 / Rff], [-1 / Rff, 1 / Rb_out + 1 / Rff + Gb]])
        ta, tb = np.linalg.solve(A, [th1 / Ra_in, th2 / Rb_out])
        assert (th1 - ta) / Ra_in == pytest.approx((th1 - th_n) / Ri, rel=1e-9, abs=1e-12)
        assert (th2 - tb) / Rb_out == pytest.approx((th2 - th_n) / Ro, rel=1e-9, abs=1e-12)
        assert Ga * ta + Gb * tb == pytest.approx(Gs * th_n, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("activity", [0.0, 1.0])
def test_split_perfused_steady_state_matches_one_node(activity):
    """Both perfused representations are exact radial two-ports, so muscle and
    skin steady states agree (bare limb and worn prosthesis). Exact only for a
    uniform circumference: the sectored skin zones share the fat nodes, which
    is not exact when the zones differ (about 0.01 °C here otherwise)."""
    p1 = replace(
        SOURCED, fat_ring_model="perfused", t_ambient=15.0,
        k_skin_loc=MATERIAL_PROPERTIES["skin"].k, hotspot_heat_w=0.0, loc_gap_resistance=0.0,
        loc_moisture_boost=1.0, loc_perfusion_scale=1.0,
    )  # fmt: skip
    p2 = replace(p1, fat_nodes=2)
    g = FAT_GEOM.with_liner(LINER)
    b1 = bare_limb_steady_state(g, compute_conductances(g, LINER, p1), p1, activity)
    b2 = bare_limb_steady_state(g, compute_conductances(g, LINER, p2), p2, activity)
    assert len(b1) == 4 and len(b2) == 5
    np.testing.assert_allclose(b2[:3], b1[:3], atol=1e-7)
    # Inner node warmer than outer, both between muscle and skin
    assert b2[1] < b2[3] < b2[4] < b2[0]
    s = []
    for p in (p1, p2):
        ode, _ = _ode(p, has_localized=False, activity=activity)
        s.append(prosthesis_steady_state(ode, ode.n_temp, 0.0, activity))
    np.testing.assert_allclose(s[1][:4], s[0][:4], atol=1e-7)


@pytest.mark.parametrize("doffed", [False, True])
@pytest.mark.parametrize("has_localized", [True, False])
@pytest.mark.parametrize("ring", ["half_annulus", "perfused"])
def test_energy_identity_with_split_fat(has_localized, doffed, ring):
    params = replace(SOURCED, fat_nodes=2, fat_ring_model=ring)
    if not has_localized:
        params = replace(params, k_skin_loc=MATERIAL_PROPERTIES["skin"].k)
    ode, _ = _ode(params, has_localized, doffed=doffed)
    n = ode.n_temp
    assert n == (8 if has_localized else 6)
    rng = np.random.default_rng(11)
    for _ in range(20):
        y = np.concatenate([rng.uniform(24, 37, n), rng.uniform(0, 0.02, 2), [0.5, 0.1]])
        dy = ode(0.0, y)
        t = ode.heat_terms(0.0, y)
        rhs = t["Q_metabolic"] + t["Q_perfusion"] + t["Q_friction"]
        rhs -= t["Q_evaporation"] + t["Q_ambient"]
        assert ode.capacitances @ dy[:n] == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_split_fat_network_is_cooperative():
    ode, _ = _ode(replace(SOURCED, fat_nodes=2, fat_ring_model="perfused"), activity=0.0)
    n = ode.n_temp
    y = np.concatenate([np.full(n, 31.0), [0.0, 0.0, 0.0, 0.0]])
    h = 1e-4
    for j in range(n):
        dy = np.zeros_like(y)
        dy[j] = h
        col = (ode(0.0, y + dy)[:n] - ode(0.0, y - dy)[:n]) / (2 * h)
        for i in range(n):
            if i != j:
                assert col[i] >= -1e-9


def test_one_node_results_unchanged_by_the_split_code():
    """fat_nodes = 1 leaves the right-hand side exactly as before: the extra
    node only appears when requested."""
    ode, _ = _ode(replace(SOURCED, fat_ring_model="perfused"))
    assert ode.n_temp == 7
    t = ode.heat_terms(0.0, np.concatenate([np.full(7, 32.0), [0, 0, 0.5, 0.1]]))
    assert np.isnan(t["T_fat_inner"])


@pytest.mark.parametrize("start", ["steady_state", "donning", "uniform"])
def test_simulation_with_split_fat(start):
    act = ActivityProfile(times_min=np.array([0.0, 10.0, 20.0]), activities=np.array([0, 1, 0.0]))
    r = simulate_subject(
        "S", "healthy", FAT_GEOM, LINER, replace(SOURCED, fat_nodes=2, fat_ring_model="perfused"),
        activity=act, t_span=(0.0, 30 * 60.0), t_eval=np.arange(0.0, 30 * 60.0 + 1, 60.0),
        initial_state=start, initial_temp=32.0 if start == "uniform" else None,
    )  # fmt: skip
    assert r.T_fat_inner is not None and r.T_fat_inner.shape == r.T_muscle.shape
    assert np.all(np.isfinite(r.T_interface_intact))
    if start != "uniform":
        assert np.all(r.T_fat[1:] < r.T_fat_inner[1:])
        assert np.all(r.T_skin_intact[1:] < r.T_fat[1:])


def test_passive_split_network_decays_to_ambient():
    passive = ThermalParameters(
        t_ambient=20.0, q_basal_muscle_vol=0.0, q_walk_muscle_vol=0.0, q_basal_skin_vol=0.0,
        q_basal_fat_vol=0.0, perfusion_scale=0.0, max_sweat_flux_w_m2=0.0,
        skin_dry_vapour_conductance=0.0, hotspot_heat_w=0.0, fat_nodes=2,
    )  # fmt: skip
    hours = 72.0
    act = ActivityProfile(times_min=np.array([0.0, hours * 60]), activities=np.array([0.0, 0.0]))
    r = simulate_subject(
        "D", "healthy", FAT_GEOM, LINER, passive, activity=act, t_span=(0.0, hours * 3600),
        t_eval=np.linspace(0.0, hours * 3600, 2161), initial_temp=37.0, has_localized=True,
    )  # fmt: skip
    for T in (r.T_muscle, r.T_fat_inner, r.T_fat, r.T_skin_intact, r.T_socket):
        assert np.all(np.diff(T) <= 1e-6)
        assert T[-1] == pytest.approx(20.0, abs=1e-3)

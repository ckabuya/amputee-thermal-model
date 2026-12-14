"""Subcutaneous fat node, roadmap 2.1 (off by default: Geometry.fat_thickness = 0).

These tests cover the single fat node (``fat_nodes = 1``) with the V1
half-annulus ring unless a test sets otherwise; the split node of S1 (the
default since then) is tested in tests/test_split_fat_node.py.
"""

from dataclasses import replace

import numpy as np
import pytest
from scipy.special import i0, i1, k0, k1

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
    fat_conductances,
    perfused_annulus_network,
    simulate_subject,
)
from amputee_thermal_model.validation import analysis, reference_fd

LINER = LINER_LIBRARY["silicone_standard"]


def P(**kw) -> ThermalParameters:  # noqa: N802 - short constructor
    """ThermalParameters with the single V1 fat node unless overridden."""
    return ThermalParameters(**{"fat_ring_model": "half_annulus", "fat_nodes": 1, **kw})


# Sherk 2010 composition at a 45 mm outer radius (G4 central): 29.3 mm muscle,
# 13.7 mm fat, 2 mm skin.
FAT_GEOM = Geometry(r_muscle_out=0.0293, fat_thickness=0.0137, skin_thickness=0.002)


def _ode(geom, params, has_localized=True, activity=0.5, doffed=False):
    g = geom.with_liner(LINER)
    c = compute_conductances(g, LINER, params)
    ode = create_ode_system(
        c, LINER, params, lambda _t: activity, has_localized, geometry=g,
        doffed_fn=lambda _t: doffed,
    )  # fmt: skip
    return ode, c


def test_default_has_no_fat():
    _, c = _ode(Geometry(), P())
    assert not c.has_fat and c.V_fat == 0.0
    ode, _ = _ode(Geometry(), P())
    assert ode.n_temp == 6
    assert Geometry().r_skin_out == pytest.approx(0.045)


def test_fat_geometry_and_volumes():
    g = FAT_GEOM.with_liner(LINER)
    assert g.r_fat_out == pytest.approx(0.0430)
    assert g.r_skin_out == pytest.approx(0.0450)
    c = compute_conductances(g, LINER, P())
    L = g.length
    assert c.V_fat == pytest.approx(np.pi * L * (0.043**2 - 0.0293**2))
    assert c.V_skin_intact + c.V_skin_loc == pytest.approx(np.pi * L * (0.045**2 - 0.043**2))
    assert c.C_fat == pytest.approx(c.V_fat * 911.0 * 2348.0)
    assert MATERIAL_PROPERTIES["fat"].k == 0.211
    # Muscle touches the skin only through the fat
    assert c.G_ms == 0.0 and c.G_ms_loc == 0.0


@pytest.mark.parametrize("doffed", [False, True])
@pytest.mark.parametrize("has_localized", [True, False])
@pytest.mark.parametrize("ring", ["half_annulus", "perfused"])
def test_energy_identity_with_fat(has_localized, doffed, ring):
    params = P(fat_ring_model=ring)
    if not has_localized:
        params = replace(params, k_skin_loc=MATERIAL_PROPERTIES["skin"].k)
    ode, c = _ode(FAT_GEOM, params, has_localized, doffed=doffed)
    assert ode.n_temp == (7 if has_localized else 5)
    rng = np.random.default_rng(3)
    n = ode.n_temp
    for _ in range(20):
        y = np.concatenate([rng.uniform(24, 37, n), rng.uniform(0, 0.02, 2), [0.5, 0.1]])
        dy = ode(0.0, y)
        t = ode.heat_terms(0.0, y)
        rhs = t["Q_metabolic"] + t["Q_perfusion"] + t["Q_friction"]
        rhs -= t["Q_evaporation"] + t["Q_ambient"]
        assert ode.capacitances @ dy[:n] == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_energy_identity_with_fat_and_walking_heat_paths():
    """W1 configuration: fat node with dermis heat, exercise skin perfusion,
    friction and cooled arterial inflow all on together."""
    params = replace(
        P(),
        perfusion_scale=0.7,
        q_basal_skin_vol=1827.0,
        skin_exercise_factor=3.9,
        interface_friction_w_m2=55.0,
        arterial_cold_coeff=0.15,
        arterial_cold_tau_s=1800.0,
        pre_ambient_c=23.0,
        t_ambient=10.0,
    )
    ode, _ = _ode(FAT_GEOM, params, True, activity=0.8)
    rng = np.random.default_rng(5)
    n = ode.n_temp
    for _ in range(20):
        y = np.concatenate([rng.uniform(24, 37, n), rng.uniform(0, 0.02, 2), [0.7, 0.2]])
        dy = ode(600.0, y)
        t = ode.heat_terms(600.0, y)
        assert t["Q_friction"] > 0.0
        rhs = t["Q_metabolic"] + t["Q_perfusion"] + t["Q_friction"]
        rhs -= t["Q_evaporation"] + t["Q_ambient"]
        assert ode.capacitances @ dy[:n] == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_thin_fat_layer_tends_to_no_fat():
    """A vanishing fat layer nearly reproduces the bare limb without fat.

    Not exactly: without fat each skin zone reaches the muscle mean through its
    own sector of the core resistance (R_core/(1-α), R_core/α); with a fat ring
    the core resistance is shared and the zones meet at the ring. The zones are
    then coupled slightly more strongly, which moves the localized zone by
    about 0.02 °C at the default α.
    """
    p = P()
    base = Geometry()
    thin = Geometry(fat_thickness=1e-7)
    c0 = compute_conductances(base.with_liner(LINER), LINER, p)
    c1 = compute_conductances(thin.with_liner(LINER), LINER, p)
    b0 = bare_limb_steady_state(base, c0, p)
    b1 = bare_limb_steady_state(thin, c1, p)
    assert len(b1) == 4
    assert b1[:2] == pytest.approx(b0[:2], abs=5e-3)
    assert b1[2] == pytest.approx(b0[2], abs=0.05)


def test_fat_node_lies_between_muscle_and_skin():
    p = P()
    c = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, p)
    T_m, T_si, _, T_f = bare_limb_steady_state(FAT_GEOM, c, p)
    assert T_si < T_f < T_m


def test_fat_insulates_bare_limb():
    """Same outer radius, fat replacing part of the muscle: cooler skin, warmer core."""
    p = P()
    no_fat = Geometry(r_muscle_out=0.043, skin_thickness=0.002)
    c0 = compute_conductances(no_fat.with_liner(LINER), LINER, p)
    c1 = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, p)
    b0 = bare_limb_steady_state(no_fat, c0, p)
    b1 = bare_limb_steady_state(FAT_GEOM, c1, p)
    assert b1[1] < b0[1] - 0.5


def test_fat_conductances_series_resistance():
    p = P()
    c = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, p)
    G_mf, G_fs, G_fs_loc = fat_conductances(c, p, 1.0)
    L, k = FAT_GEOM.length, MATERIAL_PROPERTIES["fat"].k
    R_fat_half = np.log(0.043 / 0.0293) / (4 * np.pi * k * L)
    assert c.R_fat_half == pytest.approx(R_fat_half)
    a = p.localized_fraction
    # F1 option: the legs of the perfused-annulus T-network.
    pp = replace(p, fat_ring_model="perfused")
    cp = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, pp)
    _, G_fs_p, G_fs_loc_p = fat_conductances(cp, pp, 1.0)
    assert G_fs_p == pytest.approx((1 - a) / (cp.R_fat_out + cp.R_skin_half_intact))
    assert G_fs_loc_p == pytest.approx(a / (cp.R_fat_out + cp.R_skin_half_loc))
    assert cp.fat_shunt_factor > 1.0
    # Half-annulus ring (V1): both legs are the conduction-only half ring.
    assert G_fs == pytest.approx((1 - a) / (R_fat_half + c.R_skin_half_intact))
    assert G_fs_loc == pytest.approx(a / (R_fat_half + c.R_skin_half_loc))
    ph = replace(p, fat_ring_model="half_annulus")
    ch = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, ph)
    assert ch.R_fat_in == ch.R_fat_out == pytest.approx(R_fat_half)
    assert ch.fat_shunt_factor == 1.0
    _, G_fs_h, _ = fat_conductances(ch, ph, 1.0)
    assert G_fs_h == pytest.approx((1 - a) / (R_fat_half + ch.R_skin_half_intact))
    # Without fat, all three are zero
    c0 = compute_conductances(Geometry().with_liner(LINER), LINER, p)
    assert fat_conductances(c0, p, 1.0) == (0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="fat_ring_model"):
        compute_conductances(FAT_GEOM.with_liner(LINER), LINER, replace(p, fat_ring_model="x"))


# ------------------------------------------------------------ F1: fat ring
RHO_C_BLOOD = MATERIAL_PROPERTIES["blood"].rho * MATERIAL_PROPERTIES["blood"].cp


def _bessel_annulus(r1, r2, L, k, wrc, th1, th2):
    """Analytic steady perfused annulus: face inflows and ∫θ dV."""
    m = np.sqrt(wrc / k)
    A, B = np.linalg.solve(
        [[i0(m * r1), k0(m * r1)], [i0(m * r2), k0(m * r2)]], [th1, th2]
    )  # fmt: skip
    dth = lambda r: m * (A * i1(m * r) - B * k1(m * r))  # noqa: E731
    F = lambda r: A * r * i1(m * r) / m - B * r * k1(m * r) / m  # noqa: E731
    q_in = -k * 2 * np.pi * r1 * L * dth(r1)
    q_out = k * 2 * np.pi * r2 * L * dth(r2)
    return q_in, q_out, 2 * np.pi * L * (F(r2) - F(r1))


@pytest.mark.parametrize("scale", [0.3, 0.7, 2.0])
@pytest.mark.parametrize("fat_mm", [5.1, 13.5, 18.2])
def test_perfused_annulus_network_is_exact_in_steady_state(scale, fat_mm):
    r2, L, k = 0.0425, 0.14, MATERIAL_PROPERTIES["fat"].k
    r1 = r2 - fat_mm / 1000.0
    wrc = 4.97e-4 * scale * RHO_C_BLOOD
    R_in, R_out, f = perfused_annulus_network(r1, r2, L, k, wrc)
    V = np.pi * (r2**2 - r1**2) * L
    G_s = f * wrc * V
    for th1, th2 in ((1.0, 0.0), (0.0, 1.0), (2.3, -0.7)):
        # T-network node from its own balance, then face flows.
        th_n = (th1 / R_in + th2 / R_out) / (1 / R_in + 1 / R_out + G_s)
        q_in, q_out, int_th = _bessel_annulus(r1, r2, L, k, wrc, th1, th2)
        assert (th1 - th_n) / R_in == pytest.approx(q_in, rel=1e-9, abs=1e-12)
        assert (th2 - th_n) / R_out == pytest.approx(q_out, rel=1e-9, abs=1e-12)
        # The shunt carries the exact total perfusion heat.
        assert G_s * th_n == pytest.approx(wrc * int_th, rel=1e-9, abs=1e-12)


def test_perfused_annulus_network_is_continuous_at_the_conduction_limit():
    r1, r2, L, k = 0.029, 0.0425, 0.14, MATERIAL_PROPERTIES["fat"].k
    closed = perfused_annulus_network(r1, r2, L, k, 0.0)
    m = 1e-3 / (r2 - r1)
    near = perfused_annulus_network(r1, r2, L, k, k * m**2)
    np.testing.assert_allclose(near, closed, rtol=1e-3)
    # Closed form: series sum is the full ring, node at the volume mean.
    assert closed[0] + closed[1] == pytest.approx(np.log(r2 / r1) / (2 * np.pi * k * L))
    assert closed[2] == 1.0


def test_perfused_annulus_network_elements_are_positive():
    k = MATERIAL_PROPERTIES["fat"].k
    for fat_mm in (1.0, 5.0, 13.5, 25.0):
        for scale in (0.1, 0.7, 3.0):
            r2 = 0.045
            R_in, R_out, f = perfused_annulus_network(
                r2 - fat_mm / 1000.0, r2, 0.14, k, 4.97e-4 * scale * RHO_C_BLOOD
            )
            assert R_in > 0 and R_out > 0 and f >= 1.0


def test_fat_ring_network_is_cooperative():
    """Every off-diagonal temperature coupling of the ODE Jacobian is >= 0
    with the perfused fat ring (the property the decay test relies on)."""
    p = P(perfusion_scale=0.7, q_basal_skin_vol=1827.0, fat_ring_model="perfused")
    ode, _ = _ode(FAT_GEOM, p, True, activity=0.0)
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


def test_passive_fat_network_decays_monotonically_to_ambient():
    passive = P(
        t_ambient=20.0, q_basal_muscle_vol=0.0, q_walk_muscle_vol=0.0, q_basal_skin_vol=0.0,
        q_basal_fat_vol=0.0, perfusion_scale=0.0, max_sweat_flux_w_m2=0.0,
        skin_dry_vapour_conductance=0.0, hotspot_heat_w=0.0,
    )  # fmt: skip
    hours = 72.0
    act = ActivityProfile(times_min=np.array([0.0, hours * 60]), activities=np.array([0.0, 0.0]))
    r = simulate_subject(
        "D", "healthy", FAT_GEOM, LINER, passive, activity=act, t_span=(0.0, hours * 3600),
        t_eval=np.linspace(0.0, hours * 3600, 2161), initial_temp=37.0, has_localized=True,
    )  # fmt: skip
    for T in (r.T_muscle, r.T_fat, r.T_skin_intact, r.T_liner_intact, r.T_socket):
        assert np.all(np.diff(T) <= 1e-6)
        assert T.min() >= 20.0 - 1e-6
        assert T[-1] == pytest.approx(20.0, abs=1e-3)


def test_fat_long_integration_reaches_algebraic_steady_state():
    p = P(
        t_ambient=20.0,
        perfusion_scale=0.7,
        q_basal_skin_vol=1827.0,
        h_socket_base=None,
        fat_ring_model="perfused",
    )
    hours = 24.0
    act = ActivityProfile(times_min=np.array([0.0, hours * 60]), activities=np.array([0.0, 0.0]))
    kw = {"activity": act, "t_span": (0.0, hours * 3600), "has_localized": True}
    ss = simulate_subject("S", "h", FAT_GEOM, LINER, p, initial_state="steady_state", **kw)
    long = simulate_subject("L", "h", FAT_GEOM, LINER, p, initial_temp=30.0, **kw)
    assert ss.T_skin_intact.max() < p.sweat_onset_skin_c
    for a, b in ((ss.T_muscle, long.T_muscle), (ss.T_fat, long.T_fat),
                 (ss.T_skin_intact, long.T_skin_intact)):  # fmt: skip
        assert b[-1] == pytest.approx(a[0], abs=2e-3)
        assert a[-1] == pytest.approx(a[0], abs=2e-3)


@pytest.mark.parametrize("start", ["steady_state", "donning", "uniform"])
def test_simulation_with_fat(start):
    act = ActivityProfile(times_min=np.array([0.0, 10.0, 20.0]), activities=np.array([0, 1, 0.0]))
    r = simulate_subject(
        "F", "healthy", FAT_GEOM, LINER, P(), activity=act,
        t_span=(0.0, 30 * 60.0), t_eval=np.arange(0.0, 30 * 60.0 + 1, 60.0),
        initial_state=start, initial_temp=32.0 if start == "uniform" else None,
    )  # fmt: skip
    assert r.T_fat is not None and r.T_fat.shape == r.T_muscle.shape
    assert np.all(np.isfinite(r.T_interface_intact))
    if start != "uniform":
        assert np.all(r.T_skin_intact[1:] < r.T_fat[1:])


def test_default_simulation_has_no_fat_output():
    r = simulate_subject(
        "D", "healthy", Geometry(), LINER, P(), t_span=(0.0, 600.0),
        t_eval=np.array([0.0, 600.0]),
    )  # fmt: skip
    assert r.T_fat is None


def test_modules_without_fat_refuse_it():
    # The finite-volume reference supports fat since V1 (tests/test_reference_fd.py).
    m = reference_fd.build_model(FAT_GEOM.with_liner(LINER), LINER, P())
    assert (m.layer == reference_fd.FAT).any()
    with pytest.raises(NotImplementedError):
        analysis.dimensionless_groups(geometry=FAT_GEOM)
    with pytest.raises(NotImplementedError):
        analysis.network_time_constants(geometry=FAT_GEOM)

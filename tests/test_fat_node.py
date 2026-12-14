"""Subcutaneous fat node, roadmap 2.1 (off by default: Geometry.fat_thickness = 0)."""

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
    fat_conductances,
    simulate_subject,
)
from amputee_thermal_model.validation import analysis, reference_fd

LINER = LINER_LIBRARY["silicone_standard"]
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
    _, c = _ode(Geometry(), ThermalParameters())
    assert not c.has_fat and c.V_fat == 0.0
    ode, _ = _ode(Geometry(), ThermalParameters())
    assert ode.n_temp == 6
    assert Geometry().r_skin_out == pytest.approx(0.045)


def test_fat_geometry_and_volumes():
    g = FAT_GEOM.with_liner(LINER)
    assert g.r_fat_out == pytest.approx(0.0430)
    assert g.r_skin_out == pytest.approx(0.0450)
    c = compute_conductances(g, LINER, ThermalParameters())
    L = g.length
    assert c.V_fat == pytest.approx(np.pi * L * (0.043**2 - 0.0293**2))
    assert c.V_skin_intact + c.V_skin_loc == pytest.approx(np.pi * L * (0.045**2 - 0.043**2))
    assert c.C_fat == pytest.approx(c.V_fat * 911.0 * 2348.0)
    assert MATERIAL_PROPERTIES["fat"].k == 0.211
    # Muscle touches the skin only through the fat
    assert c.G_ms == 0.0 and c.G_ms_loc == 0.0


@pytest.mark.parametrize("doffed", [False, True])
@pytest.mark.parametrize("has_localized", [True, False])
def test_energy_identity_with_fat(has_localized, doffed):
    params = ThermalParameters()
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
        ThermalParameters(),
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
    p = ThermalParameters()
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
    p = ThermalParameters()
    c = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, p)
    T_m, T_si, _, T_f = bare_limb_steady_state(FAT_GEOM, c, p)
    assert T_si < T_f < T_m


def test_fat_insulates_bare_limb():
    """Same outer radius, fat replacing part of the muscle: cooler skin, warmer core."""
    p = ThermalParameters()
    no_fat = Geometry(r_muscle_out=0.043, skin_thickness=0.002)
    c0 = compute_conductances(no_fat.with_liner(LINER), LINER, p)
    c1 = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, p)
    b0 = bare_limb_steady_state(no_fat, c0, p)
    b1 = bare_limb_steady_state(FAT_GEOM, c1, p)
    assert b1[1] < b0[1] - 0.5


def test_fat_conductances_series_resistance():
    p = ThermalParameters()
    c = compute_conductances(FAT_GEOM.with_liner(LINER), LINER, p)
    G_mf, G_fs, G_fs_loc = fat_conductances(c, p, 1.0)
    L, k = FAT_GEOM.length, MATERIAL_PROPERTIES["fat"].k
    R_fat_half = np.log(0.043 / 0.0293) / (4 * np.pi * k * L)
    assert c.R_fat_half == pytest.approx(R_fat_half)
    a = p.localized_fraction
    assert G_fs == pytest.approx((1 - a) / (R_fat_half + c.R_skin_half_intact))
    assert G_fs_loc == pytest.approx(a / (R_fat_half + c.R_skin_half_loc))
    # Without fat, all three are zero
    c0 = compute_conductances(Geometry().with_liner(LINER), LINER, p)
    assert fat_conductances(c0, p, 1.0) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("start", ["steady_state", "donning", "uniform"])
def test_simulation_with_fat(start):
    act = ActivityProfile(times_min=np.array([0.0, 10.0, 20.0]), activities=np.array([0, 1, 0.0]))
    r = simulate_subject(
        "F", "healthy", FAT_GEOM, LINER, ThermalParameters(), activity=act,
        t_span=(0.0, 30 * 60.0), t_eval=np.arange(0.0, 30 * 60.0 + 1, 60.0),
        initial_state=start, initial_temp=32.0 if start == "uniform" else None,
    )  # fmt: skip
    assert r.T_fat is not None and r.T_fat.shape == r.T_muscle.shape
    assert np.all(np.isfinite(r.T_interface_intact))
    if start != "uniform":
        assert np.all(r.T_skin_intact[1:] < r.T_fat[1:])


def test_default_simulation_has_no_fat_output():
    r = simulate_subject(
        "D", "healthy", Geometry(), LINER, ThermalParameters(), t_span=(0.0, 600.0),
        t_eval=np.array([0.0, 600.0]),
    )  # fmt: skip
    assert r.T_fat is None


def test_modules_without_fat_refuse_it():
    # The finite-volume reference supports fat since V1 (tests/test_reference_fd.py).
    m = reference_fd.build_model(FAT_GEOM.with_liner(LINER), LINER, ThermalParameters())
    assert (m.layer == reference_fd.FAT).any()
    with pytest.raises(NotImplementedError):
        analysis.dimensionless_groups(geometry=FAT_GEOM)
    with pytest.raises(NotImplementedError):
        analysis.network_time_constants(geometry=FAT_GEOM)

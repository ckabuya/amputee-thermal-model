"""v0.2.0 P2.3: 1-D radial finite-volume reference and the lumping error."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    ThermalParameters,
    simulate_subject,
)
from amputee_thermal_model.core.solver import muscle_core_resistance
from amputee_thermal_model.validation.reference_fd import (
    FDGrid,
    _rhs,
    build_model,
    initial_state,
    simulate_fd,
)
from amputee_thermal_model.validation import reference_fd

GEOM = Geometry(distal_taper_ratio=1.0)
SILICONE = LINER_LIBRARY["silicone_standard"]
KLUTE = ActivityProfile(times_min=np.array([0, 60, 90, 150.0]), activities=np.array([0, 1, 0, 0.0]))
T_EVAL = np.arange(0.0, 9001.0, 60.0)
# Conduction only: no perfusion, no skin heat, no moisture.
CONDUCTION = {
    "perfusion_scale": 0.0,
    "q_basal_skin_vol": 0.0,
    "liner_seal_factor": 0.0,
    "max_sweat_flux_w_m2": 0.0,
    "skin_dry_vapour_conductance": 0.0,
}


def _lumped(p, liner=SILICONE, init="donning"):
    return simulate_subject(
        "L", "h", GEOM, liner, p, activity=KLUTE, t_span=(0, 9000), t_eval=T_EVAL,
        has_localized=False, initial_state=init,
    )  # fmt: skip


def _walk(series):
    return series[90] - series[60]  # 60 -> 90 min on the 1-min grid


class TestMuscleCoreResistance:
    def test_unperfused_limit_is_uniform_generation_value(self):
        k = MATERIAL_PROPERTIES["muscle"].k
        p = ThermalParameters(perfusion_scale=1e-12)
        assert muscle_core_resistance(0.04, 0.14, p) == pytest.approx(
            1 / (8 * np.pi * k * 0.14), rel=1e-6
        )
        # Small x: series limit, continuous with the uniform value
        p_small = ThermalParameters(perfusion_scale=1e-4)
        assert muscle_core_resistance(0.04, 0.14, p_small) == pytest.approx(
            1 / (8 * np.pi * k * 0.14), rel=1e-3
        )

    def test_resistance_falls_with_perfusion(self):
        p = ThermalParameters()
        R = [muscle_core_resistance(0.04, 0.14, p, F) for F in (1.0, 2.0, 4.0)]
        assert R[0] > R[1] > R[2]
        R_uniform = muscle_core_resistance(0.04, 0.14, replace(p, muscle_core_model="uniform"), 4.0)
        assert R_uniform / R[0] == pytest.approx(1.23, abs=0.01)  # rest, x = 2.46
        assert R_uniform / R[2] == pytest.approx(1.72, abs=0.01)  # walking, x = 4.92

    def test_unknown_model_rejected(self):
        with pytest.raises(ValueError, match="muscle_core_model"):
            muscle_core_resistance(0.04, 0.14, ThermalParameters(muscle_core_model="x"))


class TestReferenceModel:
    def test_requires_cylinder(self):
        with pytest.raises(ValueError, match="cylinder"):
            build_model(Geometry(distal_taper_ratio=0.8), SILICONE, ThermalParameters())

    def test_grid_convergence_is_second_order(self):
        p = ThermalParameters(t_ambient=23.0)
        walk = [
            _walk(
                simulate_fd(GEOM, SILICONE, p, KLUTE, (0, 9000), T_EVAL, "donning", FDGrid(scale=s))
                .T_interface
            )
            for s in (1, 2, 4)
        ]  # fmt: skip
        d1, d2 = abs(walk[1] - walk[0]), abs(walk[2] - walk[1])
        assert d2 < 0.01
        assert d1 / d2 > 2.5  # ~4 for second order

    def test_steady_state_conserves_energy(self):
        p = ThermalParameters(t_ambient=10.0)
        m = build_model(GEOM, SILICONE, p, FDGrid(scale=2))
        y = initial_state(m, 0.0, "steady_state")
        dT = _rhs(m, 0.0, y, 0.0)[: m.n]
        assert np.max(np.abs(dT)) < 1e-9

    @pytest.mark.parametrize("muscle_core_model", ["uniform", "perfused"])
    def test_conduction_steady_state_matches_lumped_exactly(self, muscle_core_model):
        """Without perfusion and skin sources the lumped network is exact in
        steady state, so both models must agree to grid accuracy."""
        p = ThermalParameters(t_ambient=15.0, muscle_core_model=muscle_core_model, **CONDUCTION)
        act = ActivityProfile(times_min=np.array([0, 5.0]), activities=np.array([0, 0.0]))
        te = np.array([0.0, 300.0])
        F = simulate_fd(GEOM, SILICONE, p, act, (0, 300), te, "steady_state", FDGrid(scale=4))
        L = simulate_subject(
            "L", "h", GEOM, SILICONE, p, activity=act, t_span=(0, 300), t_eval=te,
            has_localized=False, initial_state="steady_state",
        )  # fmt: skip
        assert F.T_muscle[0] == pytest.approx(L.T_muscle[0], abs=2e-3)
        assert F.T_interface[0] == pytest.approx(L.T_interface_intact[0], abs=2e-3)
        # Socket: the lumped node is the value at the log-mean radius, the
        # reference reports the layer mean; they differ by a few mK.
        assert F.T_socket[0] == pytest.approx(L.T_socket[0], abs=5e-3)

    def test_perfused_steady_state_matches_bessel_conductance(self):
        """Muscle perfusion only: the lumped 'perfused' core resistance gives the
        resolved steady state; the parabolic 'uniform' value does not."""
        # Socket follows h_base, as when this tolerance was set; with the O3
        # default (3.4) the lumped-vs-resolved error is 0.011 K.
        base = {**CONDUCTION, "perfusion_scale": 1.0, "perfusion_skin": 0.0, "h_socket_base": None}
        act = ActivityProfile(times_min=np.array([0, 5.0]), activities=np.array([0, 0.0]))
        te = np.array([0.0, 300.0])
        p = ThermalParameters(t_ambient=10.0, **base)
        F = simulate_fd(GEOM, SILICONE, p, act, (0, 300), te, "steady_state", FDGrid(scale=4))
        err = {}
        for model in ("perfused", "uniform"):
            L = simulate_subject(
                "L", "h", GEOM, SILICONE, replace(p, muscle_core_model=model), activity=act,
                t_span=(0, 300), t_eval=te, has_localized=False, initial_state="steady_state",
            )  # fmt: skip
            err[model] = abs(L.T_interface_intact[0] - F.T_interface[0])
        assert err["perfused"] < 0.01
        assert err["uniform"] > 10 * err["perfused"]


class TestLumpingError:
    """The P2.3 result: with the perfused core resistance, the lumped model
    reproduces the resolved walking response."""

    @pytest.mark.parametrize("liner_name", ["silicone_standard", "pelite_foam_fabric"])
    def test_klute_walk_response_matches_reference(self, liner_name):
        liner = LINER_LIBRARY[liner_name]
        p = ThermalParameters(t_ambient=23.0)
        F = simulate_fd(GEOM, liner, p, KLUTE, (0, 9000), T_EVAL, "donning", FDGrid(scale=2))
        L = _lumped(p, liner)
        assert _walk(L.T_interface_intact) == pytest.approx(_walk(F.T_interface), abs=0.03)
        late = T_EVAL >= 600
        assert np.max(np.abs(L.T_interface_intact - F.T_interface)[late]) < 0.1

    def test_uniform_core_under_predicts_walk_response(self):
        """Behaviour before P2.3, kept as an opt-in, and the size of its error."""
        p = ThermalParameters(t_ambient=23.0, muscle_core_model="uniform")
        F = simulate_fd(GEOM, SILICONE, p, KLUTE, (0, 9000), T_EVAL, "donning", FDGrid(scale=2))
        gap = _walk(F.T_interface) - _walk(_lumped(p).T_interface_intact)
        assert 0.3 < gap < 0.6

    def test_donning_transient_is_the_remaining_lumping_error(self):
        """A single liner node cannot resolve the step of a cold liner on warm
        skin: the interface error is large at donning and decays within minutes."""
        p = ThermalParameters(t_ambient=23.0)
        F = simulate_fd(GEOM, SILICONE, p, KLUTE, (0, 9000), T_EVAL, "donning", FDGrid(scale=2))
        e = np.abs(_lumped(p).T_interface_intact - F.T_interface)
        assert e[0] > 0.3
        assert e[10] < 0.1  # after 10 min


# V1: G4c sourced geometry (Sherk composition, 2.5 mm skin), as a cylinder.
FAT_GEOM = Geometry(
    distal_taper_ratio=1.0, r_muscle_out=0.0290, fat_thickness=0.0135, skin_thickness=0.0025
)


class TestFatLayer:
    """V1: the reference gains a fat layer between muscle and skin."""

    def test_no_fat_means_no_fat_cells(self):
        m = build_model(GEOM, SILICONE, ThermalParameters())
        assert not (m.layer == 1).any()  # LAYERS.index("fat")
        act = ActivityProfile(times_min=np.array([0, 5.0]), activities=np.array([0, 0.0]))
        r = simulate_fd(GEOM, SILICONE, ThermalParameters(), act, (0, 300), np.array([0.0, 300.0]))
        assert r.T_fat is None

    def test_fat_cells_and_faces(self):
        m = build_model(FAT_GEOM, SILICONE, ThermalParameters(), FDGrid())
        fat = m.layer == 1
        assert fat.sum() == FDGrid().fat
        g = FAT_GEOM.with_liner(SILICONE)
        r_in = m.r_faces[:-1][fat].min()
        r_out = m.r_faces[1:][fat].max()
        assert r_in == pytest.approx(g.r_muscle_out) and r_out == pytest.approx(g.r_fat_out)
        rc = MATERIAL_PROPERTIES["fat"].rho * MATERIAL_PROPERTIES["fat"].cp
        assert m.C[fat].sum() == pytest.approx(
            rc * np.pi * g.length * (g.r_fat_out**2 - g.r_muscle_out**2)
        )

    def test_friction_is_not_represented(self):
        with pytest.raises(NotImplementedError, match="friction"):
            build_model(GEOM, SILICONE, ThermalParameters(interface_friction_w_m2=10.0))

    def test_steady_state_conserves_energy_with_fat(self):
        p = ThermalParameters(t_ambient=10.0, perfusion_scale=0.7)
        m = build_model(FAT_GEOM, SILICONE, p, FDGrid(scale=2))
        y = initial_state(m, 0.0, "steady_state")
        assert np.max(np.abs(_rhs(m, 0.0, y, 0.0)[: m.n])) < 1e-9

    def test_grid_convergence_with_fat_is_second_order(self):
        p = ThermalParameters(t_ambient=23.0, perfusion_scale=0.7)
        walk = [
            _walk(
                simulate_fd(FAT_GEOM, SILICONE, p, KLUTE, (0, 9000), T_EVAL, "donning",
                            FDGrid(scale=s)).T_interface
            )
            for s in (1, 2, 4)
        ]  # fmt: skip
        d1, d2 = abs(walk[1] - walk[0]), abs(walk[2] - walk[1])
        assert d2 < 0.01
        assert d1 / d2 > 2.5

    def test_conduction_steady_state_with_fat_matches_lumped(self):
        """Pure conduction: the lumped network (half-layer resistances through
        the fat ring) is exact at the muscle mean and the interface."""
        # The single node of roadmap 2.1 (the default splits it since S1).
        p = ThermalParameters(
            t_ambient=15.0, q_basal_fat_vol=0.0, fat_ring_model="half_annulus", fat_nodes=1,
            **CONDUCTION,
        )  # fmt: skip
        act = ActivityProfile(times_min=np.array([0, 5.0]), activities=np.array([0, 0.0]))
        te = np.array([0.0, 300.0])
        F = simulate_fd(FAT_GEOM, SILICONE, p, act, (0, 300), te, "steady_state", FDGrid(scale=4))
        L = simulate_subject(
            "L", "h", FAT_GEOM, SILICONE, p, activity=act, t_span=(0, 300), t_eval=te,
            has_localized=False, initial_state="steady_state",
        )  # fmt: skip
        assert F.T_muscle[0] == pytest.approx(L.T_muscle[0], abs=2e-3)
        assert F.T_interface[0] == pytest.approx(L.T_interface_intact[0], abs=2e-3)
        # The lumped fat node is the value at the log-mean radius; the reference
        # reports the capacity-weighted layer mean of a log-linear profile.
        assert F.T_fat[0] == pytest.approx(L.T_fat[0], abs=0.05)

    def test_arterial_cold_option_acts_in_the_reference(self):
        """A1: the time-dependent resting arterial temperature reaches the
        reference as in the lumped model; off by default."""
        base = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0)
        on = replace(base, arterial_cold_coeff=0.15, arterial_cold_tau_s=1800.0)
        act = ActivityProfile(times_min=np.array([0, 60.0]), activities=np.array([0, 0.0]))
        te = np.array([0.0, 3600.0])
        r0 = simulate_fd(GEOM, SILICONE, base, act, (0, 3600), te, "steady_state")
        r1 = simulate_fd(GEOM, SILICONE, on, act, (0, 3600), te, "steady_state")
        assert r1.T_interface[0] == pytest.approx(r0.T_interface[0], abs=1e-9)  # t = 0
        assert r1.T_interface[-1] < r0.T_interface[-1] - 0.1


def test_warm_start_uses_the_pre_session_room():
    """G3 convention, as in the lumped model: with ``pre_ambient_c`` set, the
    initial state is computed in the pre-session room. Without it the reference
    would start a cold-room session from a cold-room steady state."""
    p = ThermalParameters(t_ambient=10.0, pre_ambient_c=23.0)
    act = ActivityProfile(times_min=np.array([0, 60.0]), activities=np.array([0, 0.0]))
    te = np.array([0.0, 3600.0])
    warm = simulate_fd(GEOM, SILICONE, p, act, (0, 3600), te, "steady_state")
    at23 = simulate_fd(GEOM, SILICONE, replace(p, t_ambient=23.0, pre_ambient_c=None), act,
                       (0, 3600), te, "steady_state")  # fmt: skip
    # Cell temperatures at t = 0 are the 23 °C steady state (the interface value
    # differs by ~1e-4 K, because its latent term uses the session room).
    np.testing.assert_allclose(warm.profiles[0], at23.profiles[0], atol=1e-8)
    L = simulate_subject(
        "L", "h", GEOM, SILICONE, p, activity=act, t_span=(0, 3600), t_eval=te,
        has_localized=False, initial_state="steady_state",
    )  # fmt: skip
    assert warm.T_interface[-1] == pytest.approx(L.T_interface_intact[-1], abs=0.05)


class TestBoneCore:
    """B1: optional central bone core in the reference (bound only)."""

    FAT = Geometry(
        distal_taper_ratio=1.0, r_muscle_out=0.028991, fat_thickness=0.013509, skin_thickness=0.0025
    )

    def test_bone_with_muscle_properties_reproduces_no_bone(self):
        """A 'bone' with the muscle's own properties is muscle: at rest the
        results match the model without bone (up to the changed grid)."""
        from amputee_thermal_model.validation.reference_fd import BoneSpec

        p = ThermalParameters(t_ambient=20.0)
        mu = reference_fd.MATERIAL_PROPERTIES["muscle"]
        fake = BoneSpec(0.012, mu.k, mu.rho * mu.cp, p.perfusion_muscle, p.q_basal_muscle_vol)
        act = ActivityProfile(times_min=np.array([0, 10.0]), activities=np.array([0, 0.0]))
        te = np.array([0.0, 600.0])
        a = simulate_fd(self.FAT, SILICONE, p, act, (0, 600), te, "donning", FDGrid(scale=2))
        b = simulate_fd(
            self.FAT, SILICONE, p, act, (0, 600), te, "donning", FDGrid(scale=2), bone=fake
        )
        np.testing.assert_allclose(b.T_interface, a.T_interface, atol=2e-3)
        s0 = reference_fd.bare_limb_surface_temperature(self.FAT, SILICONE, p)
        s1 = reference_fd.bare_limb_surface_temperature(self.FAT, SILICONE, p, bone=fake)
        assert s1 == pytest.approx(s0, abs=2e-3)

    def test_bone_layer_is_built_innermost(self):
        b = reference_fd.bone_spec("cortical", 0.015)
        m = reference_fd.build_model(self.FAT, SILICONE, ThermalParameters(), bone=b)
        nb = int((m.layer == reference_fd.BONE).sum())
        assert nb == FDGrid().bone and (m.layer[:nb] == reference_fd.BONE).all()
        assert m.r_faces[nb] == pytest.approx(0.015)
        assert m.k[0] == pytest.approx(0.32)
        # Without bone, no bone cells
        m0 = reference_fd.build_model(self.FAT, SILICONE, ThermalParameters())
        assert not (m0.layer == reference_fd.BONE).any()

    def test_bone_radius_must_lie_inside_the_muscle(self):
        with pytest.raises(ValueError, match="bone radius"):
            reference_fd.build_model(
                self.FAT,
                SILICONE,
                ThermalParameters(),
                bone=reference_fd.bone_spec("cortical", 0.03),
            )

    def test_bare_surface_lies_between_room_and_core(self):
        p = ThermalParameters(t_ambient=23.0)
        for tissue in reference_fd.BONE_TISSUES:
            T = reference_fd.bare_limb_surface_temperature(
                self.FAT, SILICONE, p, bone=reference_fd.bone_spec(tissue, 0.015)
            )
            assert 23.0 < T < 37.0

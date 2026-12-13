"""Tests for core thermal model parameters and data classes."""

import numpy as np
import pytest

from amputee_thermal_model import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)


class TestLinerSpec:
    """Tests for LinerSpec data class."""

    def test_liner_library_contains_expected_materials(self):
        expected = {"silicone_standard", "polyurethane_gel", "tpe_cushion", "pelite_foam_fabric"}
        assert set(LINER_LIBRARY.keys()) == expected

    def test_liner_spec_properties(self):
        liner = LINER_LIBRARY["silicone_standard"]
        assert liner.name == "silicone_standard"
        assert liner.k == 0.16
        assert liner.rho == 1120.0
        assert liner.cp == 1350.0
        assert liner.thickness_m == 0.006
        # v0.2.0 P1.1: fraction of bare-skin evaporative conductance (sealed gel liner)
        assert liner.moisture_escape_factor == 0.002

    def test_liner_thermal_properties_order(self):
        """Verify liner conductivities are in expected order."""
        k_values = {name: spec.k for name, spec in LINER_LIBRARY.items()}
        # Foam should be lowest conductivity (best insulator)
        assert k_values["pelite_foam_fabric"] < k_values["polyurethane_gel"]
        assert k_values["polyurethane_gel"] < k_values["silicone_standard"]
        assert k_values["silicone_standard"] < k_values["tpe_cushion"]


class TestMaterialProperties:
    """Tests for MATERIAL_PROPERTIES constants."""

    def test_material_properties_exist(self):
        expected = {"muscle", "skin", "socket", "blood", "fat"}
        assert set(MATERIAL_PROPERTIES.keys()) == expected

    def test_material_property_values(self):
        muscle = MATERIAL_PROPERTIES["muscle"]
        assert muscle.k == 0.50
        assert muscle.rho == 1060.0
        assert muscle.cp == 3600.0

        skin = MATERIAL_PROPERTIES["skin"]
        assert skin.k == 0.42
        assert skin.rho == 1100.0
        assert skin.cp == 3500.0


class TestGeometry:
    """Tests for Geometry data class."""

    def test_default_geometry(self):
        geom = Geometry()
        assert geom.length == 0.14
        assert geom.r_muscle_out == 0.040
        assert geom.skin_thickness == 0.005
        assert geom.socket_thickness == 0.004
        # v0.2.0 (P0.3): default liner radius = skin radius + 6 mm liner.
        # v0.1.x used a fixed 0.046 m, i.e. a 1 mm liner.
        assert geom.r_liner_out == pytest.approx(0.051)
        assert geom.distal_taper_ratio == 1.0

    def test_derived_radii(self):
        geom = Geometry()
        assert geom.r_skin_out == 0.045
        assert geom.r_socket_out == pytest.approx(0.055)

    def test_default_liner_follows_skin_radius(self):
        """The default 6 mm liner tracks the skin radius instead of a fixed outer radius."""
        geom = Geometry(r_muscle_out=0.035, skin_thickness=0.004)
        assert geom.r_liner_out - geom.r_skin_out == pytest.approx(0.006)

    def test_explicit_liner_radius_respected(self):
        assert Geometry(r_liner_out=0.060).r_liner_out == 0.060

    def test_with_liner_returns_copy(self):
        geom = Geometry()
        liner = LINER_LIBRARY["pelite_foam_fabric"]
        g2 = geom.with_liner(liner)
        assert g2.r_liner_out - g2.r_skin_out == pytest.approx(liner.thickness_m)
        assert geom.r_liner_out == pytest.approx(0.051)  # original untouched

    def test_axial_segments_not_silently_ignored(self):
        with pytest.raises(NotImplementedError):
            Geometry(use_axial_segments=True)

    def test_tapered_geometry(self):
        geom = Geometry(
            length=0.15,
            r_muscle_out=0.045,
            skin_thickness=0.005,
            r_liner_out=0.046 + 0.005,
            distal_taper_ratio=0.8,
        )
        # r_skin_out = r_muscle_out + skin_thickness = 0.045 + 0.005 = 0.050
        # r_skin_out_distal = r_skin_out * taper = 0.050 * 0.8 = 0.040
        assert geom.r_skin_out == pytest.approx(0.050)
        assert geom.r_skin_out_distal == pytest.approx(0.040)

    def test_custom_geometry(self):
        geom = Geometry(
            length=0.12,
            r_muscle_out=0.035,
            skin_thickness=0.004,
            socket_thickness=0.003,
        )
        assert geom.length == 0.12
        # r_skin_out = 0.035 + 0.004 = 0.039
        assert geom.r_skin_out == pytest.approx(0.039)
        # v0.2.0: default liner = r_skin_out + 6 mm = 0.045 (v0.1.x: fixed 0.046)
        assert geom.r_liner_out == pytest.approx(0.045)
        # r_socket_out = r_liner_out + socket_thickness = 0.045 + 0.003 = 0.048
        assert geom.r_socket_out == pytest.approx(0.048)


class TestThermalParameters:
    """Tests for ThermalParameters data class."""

    def test_default_parameters(self):
        params = ThermalParameters()
        assert params.q_basal_muscle_vol == 700.0
        assert params.q_walk_muscle_vol == 2800.0
        assert params.q_basal_skin_vol == 360.0
        assert params.perfusion_muscle == 0.0005
        assert params.perfusion_skin == 0.0004
        assert params.perfusion_scale == 1.0
        assert params.t_core == 37.0
        assert params.t_arterial == 35.0  # Counter-current cooling
        assert params.hotspot_heat_w == 0.0
        assert params.localized_fraction == 0.15
        assert params.t_ambient == 25.0
        assert params.rh == 0.50
        assert params.h_base == 6.0
        assert params.emissivity == 0.88
        # v0.2.0 P1.1 moisture defaults (see the change record for sources)
        assert params.sweat_onset_skin_c == 33.0
        assert params.max_sweat_flux_w_m2 == 200.0
        assert params.liner_seal_factor == 0.002
        assert params.skin_film_capacity_kg_m2 == 0.03
        assert params.skin_dry_vapour_conductance == 6.6e-10
        assert params.moisture_model == "vapour"

    def test_doffing_parameters(self):
        params = ThermalParameters()
        assert params.doffing_active is False
        assert params.doffing_start_min == 20.0
        assert params.doffing_duration_min == 5.0

    def test_pathology_parameters(self):
        params = ThermalParameters(
            hotspot_heat_w=1.5,
            localized_fraction=0.20,
            loc_gap_resistance=1.0,
            loc_moisture_boost=2.0,
            perfusion_scale=0.5,
        )
        assert params.hotspot_heat_w == 1.5
        assert params.localized_fraction == 0.20
        assert params.loc_gap_resistance == 1.0
        assert params.loc_moisture_boost == 2.0
        assert params.perfusion_scale == 0.5


class TestActivityProfile:
    """Tests for ActivityProfile data class."""

    # v0.2.0 (P0.1): step (zero-order hold) semantics are the default. The
    # v0.1.x tests asserted a linear ramp (activity 0.5 at 15 min, 2/3 at 25 min)
    # which is the defect being fixed; the legacy behaviour is tested explicitly below.

    def test_default_activity(self):
        act = ActivityProfile()
        assert act.interpolation == "step"
        assert list(act.times_min) == [0, 10, 20, 35]
        assert list(act.activities) == [0.0, 1.0, 0.0, 0.0]

    @pytest.mark.parametrize("minute", [10.0, 12.0, 15.0, 18.0, 19.99])
    def test_full_activity_throughout_walk_bout(self, minute):
        assert ActivityProfile().activity_at(minute * 60) == 1.0

    @pytest.mark.parametrize("minute", [0.0, 5.0, 9.99, 20.0, 25.0, 34.0, 35.0, 50.0])
    def test_zero_activity_outside_walk_bout(self, minute):
        assert ActivityProfile().activity_at(minute * 60) == 0.0

    def test_step_is_right_continuous_at_breakpoints(self):
        act = ActivityProfile()
        assert act.activity_at(600.0 - 1e-6) == 0.0
        assert act.activity_at(600.0) == 1.0
        assert act.activity_at(1200.0 - 1e-6) == 1.0
        assert act.activity_at(1200.0) == 0.0

    def test_mean_activity_equals_walk_fraction(self):
        """10 min of walking in 35 min: time-averaged activity = 10/35."""
        t = np.linspace(0, 35 * 60, 70001)
        mean = np.mean([ActivityProfile().activity_at(x) for x in t])
        assert mean == pytest.approx(10 / 35, abs=1e-3)

    def test_breakpoints(self):
        assert ActivityProfile().breakpoints_sec(0, 2100) == [600.0, 1200.0]
        # Points outside the span are dropped
        assert ActivityProfile().breakpoints_sec(700, 2100) == [1200.0]
        # Linear profiles are continuous
        assert ActivityProfile.rest_walk_rest(interpolation="linear").breakpoints_sec(0, 2100) == []

    def test_legacy_linear_reproduces_v01_ramp(self):
        act = ActivityProfile.rest_walk_rest(interpolation="linear")
        assert list(act.activities) == [0.0, 0.0, 1.0, 0.0]
        assert act.activity_at(15 * 60) == pytest.approx(0.5)
        assert act.activity_at(25 * 60) == pytest.approx(2 / 3, rel=1e-3)

    def test_invalid_interpolation_rejected(self):
        with pytest.raises(ValueError):
            ActivityProfile(interpolation="cubic")

    def test_mismatched_arrays_rejected(self):
        with pytest.raises(ValueError):
            ActivityProfile(times_min=np.array([0.0, 10.0]), activities=np.array([0.0]))

    def test_decreasing_times_rejected(self):
        with pytest.raises(ValueError):
            ActivityProfile(times_min=np.array([0.0, 10.0, 5.0]), activities=np.zeros(3))

    def test_rest_walk_rest_factory(self):
        act = ActivityProfile.rest_walk_rest(rest1_min=5, walk_min=15, rest2_min=10)
        assert list(act.times_min) == [0, 5, 20, 30]
        assert list(act.activities) == [0.0, 1.0, 0.0, 0.0]
        assert act.activity_at(4.9 * 60) == 0.0
        assert act.activity_at(12 * 60) == 1.0
        assert act.activity_at(21 * 60) == 0.0

    def test_continuous_walk_factory(self):
        act = ActivityProfile.continuous_walk(duration_min=30)
        assert list(act.times_min) == [0, 30]
        assert list(act.activities) == [1.0, 1.0]
        assert all(act.activity_at(m * 60) == 1.0 for m in (0, 15, 30))

    def test_intermittent_factory(self):
        act = ActivityProfile.intermittent(n_bouts=2, walk_min=5, rest_min=5)
        assert list(act.times_min) == [0, 5, 10, 15, 20]
        assert list(act.activities) == [0.0, 1.0, 0.0, 1.0, 0.0]
        levels = [act.activity_at(m * 60) for m in (2, 7, 12, 17, 22)]
        assert levels == [0.0, 1.0, 0.0, 1.0, 0.0]

    def test_socket_doffing_factory(self):
        act = ActivityProfile.socket_doffing(walk_min=10, doff_min=5, post_doff_min=10)
        assert list(act.times_min) == [0, 10, 15, 25]
        levels = [act.activity_at(m * 60) for m in (5, 12, 20)]
        assert levels == [1.0, 0.0, 1.0]  # walk, doffed rest, walk


class TestDefaultActivity:
    """Tests for DEFAULT_ACTIVITY constant."""

    def test_default_activity_is_rest_walk_rest(self):
        from amputee_thermal_model import DEFAULT_ACTIVITY

        assert DEFAULT_ACTIVITY.times_min[0] == 0
        assert DEFAULT_ACTIVITY.times_min[-1] == 35
        assert DEFAULT_ACTIVITY.activities[0] == 0.0
        assert DEFAULT_ACTIVITY.activities[-1] == 0.0
        assert 1.0 in DEFAULT_ACTIVITY.activities

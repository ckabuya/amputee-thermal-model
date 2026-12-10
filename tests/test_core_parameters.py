"""Tests for core thermal model parameters and data classes."""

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
        assert liner.moisture_escape_factor == 0.10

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
        expected = {"muscle", "skin", "socket", "blood"}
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
        assert geom.r_liner_out == 0.046
        assert geom.distal_taper_ratio == 1.0

    def test_derived_radii(self):
        geom = Geometry()
        assert geom.r_skin_out == 0.045
        assert geom.r_socket_out == 0.050

    def test_tapered_geometry(self):
        geom = Geometry(
            length=0.15,
            r_muscle_out=0.045,
            skin_thickness=0.005,
            r_liner_out=0.046 + 0.005,
            distal_taper_ratio=0.8,
        )
        # Note: r_liner_out defaults to 0.046, so need to set explicitly for correct distal calc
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
        assert geom.r_liner_out == 0.046  # default
        # r_socket_out = r_liner_out + socket_thickness = 0.046 + 0.003 = 0.049
        assert geom.r_socket_out == pytest.approx(0.049)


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
        assert params.sweat_onset_skin_c == 35.0
        assert params.max_sweat_flux_w_m2 == 200.0
        assert params.liner_seal_factor == 0.05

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

    def test_default_activity(self):
        act = ActivityProfile()
        assert len(act.times_min) == 4
        assert list(act.times_min) == [0, 10, 20, 35]
        assert list(act.activities) == [0.0, 0.0, 1.0, 0.0]

    def test_activity_at_interpolation(self):
        act = ActivityProfile()
        # At rest periods
        assert act.activity_at(0) == 0.0
        assert act.activity_at(5 * 60) == 0.0
        # At walk period
        # Note: 15 min = 900s, which is between 10 min (600s, act=0) and 20 min (1200s, act=1)
        # Linear interpolation gives 0.5
        assert act.activity_at(15 * 60) == 0.5
        # Interpolation at boundaries
        assert act.activity_at(10 * 60) == 0.0
        assert act.activity_at(20 * 60) == 1.0
        # At 25 min (between 20 and 35), linear interpolation from 1.0 to 0.0
        # 25 min = 1500s, 20 min = 1200s, 35 min = 2100s
        # fraction = (1500 - 1200) / (2100 - 1200) = 300/900 = 1/3
        # activity = 1.0 - 1/3 = 2/3 ≈ 0.667
        assert act.activity_at(25 * 60) == pytest.approx(2 / 3, rel=1e-3)
        # At 35 min (end), activity = 0
        assert act.activity_at(35 * 60) == 0.0

    def test_rest_walk_rest_factory(self):
        act = ActivityProfile.rest_walk_rest(rest1_min=5, walk_min=15, rest2_min=10)
        assert list(act.times_min) == [0, 5, 20, 30]
        assert list(act.activities) == [0.0, 0.0, 1.0, 0.0]

    def test_continuous_walk_factory(self):
        act = ActivityProfile.continuous_walk(duration_min=30)
        assert list(act.times_min) == [0, 30]
        assert list(act.activities) == [1.0, 1.0]

    def test_intermittent_factory(self):
        act = ActivityProfile.intermittent(n_bouts=2, walk_min=5, rest_min=5)
        assert len(act.times_min) == 5  # 0, 5, 10, 15, 20
        assert list(act.activities) == [0.0, 0.0, 1.0, 0.0, 1.0]

    def test_socket_doffing_factory(self):
        act = ActivityProfile.socket_doffing(walk_min=10, doff_min=5, post_doff_min=10)
        assert list(act.times_min) == [0, 10, 15, 25]
        assert list(act.activities) == [0.0, 1.0, 0.0, 1.0]


class TestDefaultActivity:
    """Tests for DEFAULT_ACTIVITY constant."""

    def test_default_activity_is_rest_walk_rest(self):
        from amputee_thermal_model import DEFAULT_ACTIVITY

        assert DEFAULT_ACTIVITY.times_min[0] == 0
        assert DEFAULT_ACTIVITY.times_min[-1] == 35
        assert DEFAULT_ACTIVITY.activities[0] == 0.0
        assert DEFAULT_ACTIVITY.activities[-1] == 0.0
        assert 1.0 in DEFAULT_ACTIVITY.activities

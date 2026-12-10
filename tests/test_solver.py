"""Tests for thermal solver and simulation."""

import numpy as np
import pytest

from amputee_thermal_model import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    SimulationResult,
    SubjectSpec,
    ThermalConductances,
    ThermalParameters,
    ThermalSimulator,
    compute_conductances,
    simulate_subject,
)


class TestComputeConductances:
    """Tests for compute_conductances function."""

    def test_conductances_cylinder(self):
        geom = Geometry(distal_taper_ratio=1.0)
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        cond = compute_conductances(geom, liner, params)

        assert isinstance(cond, ThermalConductances)
        assert cond.G_ms > 0
        assert cond.G_ms_loc > 0
        assert cond.G_sl_intact > 0
        assert cond.G_sl_loc > 0
        assert cond.G_lk_intact > 0
        assert cond.G_lk_loc > 0
        assert cond.A_out > 0
        assert cond.V_muscle > 0
        assert cond.V_skin_intact > 0
        assert cond.V_skin_loc > 0
        assert cond.V_liner_intact > 0
        assert cond.V_liner_loc > 0
        assert cond.V_socket > 0

    def test_conductances_frustum(self):
        geom = Geometry(distal_taper_ratio=0.8)
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        cond = compute_conductances(geom, liner, params)

        assert cond.V_muscle > 0
        # Frustum should have different volumes than cylinder
        geom_cyl = Geometry(distal_taper_ratio=1.0)
        cond_cyl = compute_conductances(geom_cyl, liner, params)
        assert cond.V_muscle != cond_cyl.V_muscle

    def test_conductances_with_gap_resistance(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(interface_gap_resistance=0.01)

        cond = compute_conductances(geom, liner, params)

        # Gap resistance should reduce conductances
        params_no_gap = ThermalParameters(interface_gap_resistance=0.0)
        cond_no_gap = compute_conductances(geom, liner, params_no_gap)
        assert cond.G_lk_intact < cond_no_gap.G_lk_intact
        assert cond.G_lk_loc < cond_no_gap.G_lk_loc


class TestThermalConductancesCapacitances:
    """Tests for ThermalConductances capacitance properties."""

    def test_capacitances_positive(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        cond = compute_conductances(geom, liner, params)

        assert cond.C_muscle > 0
        assert cond.C_skin_intact > 0
        assert cond.C_skin_loc > 0
        assert cond.C_liner_intact > 0
        assert cond.C_liner_loc > 0
        assert cond.C_socket > 0


class TestSimulateSubject:
    """Tests for simulate_subject function."""

    def test_basic_simulation(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(t_ambient=25.0, rh=0.5)
        activity = ActivityProfile.rest_walk_rest()

        result = simulate_subject(
            subject_id="TEST_001",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
            activity=activity,
            t_span=(0, 35 * 60),
            t_eval=np.linspace(0, 35 * 60, 10),
        )

        assert isinstance(result, SimulationResult)
        assert len(result.time_sec) == 10
        assert len(result.T_muscle) == 10
        assert len(result.T_skin_intact) == 10
        assert len(result.T_skin_localized) == 10
        assert len(result.T_liner_intact) == 10
        assert len(result.T_liner_localized) == 10
        assert len(result.T_socket) == 10
        assert len(result.activity) == 10
        assert result.has_localized is True

    def test_simulation_4_node(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        result = simulate_subject(
            subject_id="TEST_002",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
            has_localized=False,
        )

        assert result.has_localized is False
        assert len(result.T_skin_localized) == len(result.T_skin_intact)
        assert len(result.T_liner_localized) == len(result.T_liner_intact)
        # When not localized, they should be equal
        np.testing.assert_array_equal(result.T_skin_localized, result.T_skin_intact)
        np.testing.assert_array_equal(result.T_liner_localized, result.T_liner_intact)

    def test_initial_temperature(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        result = simulate_subject(
            subject_id="TEST_003",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
            initial_temp=30.0,
        )

        # All nodes should start at initial_temp
        assert result.T_muscle[0] == 30.0
        assert result.T_skin_intact[0] == 30.0
        assert result.T_skin_localized[0] == 30.0
        assert result.T_liner_intact[0] == 30.0
        assert result.T_liner_localized[0] == 30.0
        assert result.T_socket[0] == 30.0

    def test_time_outputs(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        result = simulate_subject(
            subject_id="TEST_004",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
        )

        # Time in minutes should be time in seconds / 60
        np.testing.assert_allclose(result.time_min, result.time_sec / 60.0)
        # Should end at 35 minutes
        assert result.time_min[-1] == pytest.approx(35.0, rel=1e-3)

    def test_activity_output(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()
        activity = ActivityProfile.rest_walk_rest()

        result = simulate_subject(
            subject_id="TEST_005",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
            activity=activity,
            t_eval=np.linspace(0, 35 * 60, 100),  # More points to capture walk phase
        )

        # Activity should be 0 at start, 1 during walk, 0 at end
        assert result.activity[0] == 0.0
        assert np.any(result.activity > 0)  # Some activity during walk
        assert result.activity[-1] == 0.0


class TestThermalSimulator:
    """Tests for ThermalSimulator class."""

    def test_simulator_defaults(self):
        sim = ThermalSimulator()
        assert sim.t_span == (0, 35 * 60)
        assert sim.initial_temp == 32.5
        assert sim.has_localized is True

    def test_simulate_subject_spec(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()
        spec = SubjectSpec(
            subject_id="SIM_001",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
        )

        sim = ThermalSimulator()
        result = sim.simulate(spec)

        assert isinstance(result, SimulationResult)
        assert len(result.time_sec) == 200  # default t_eval points

    def test_simulate_cohort(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        specs = [
            SubjectSpec(
                subject_id=f"SIM_{i:03d}",
                condition="healthy",
                geometry=geom,
                liner=liner,
                params=params,
            )
            for i in range(3)
        ]

        sim = ThermalSimulator()
        results = sim.simulate_cohort(specs)

        assert len(results) == 3
        for r in results:
            assert isinstance(r, SimulationResult)


class TestSimulationResult:
    """Tests for SimulationResult methods."""

    def test_mean_skin(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()
        spec = SubjectSpec(
            subject_id="RES_001",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
        )
        sim = ThermalSimulator()
        result = sim.simulate(spec)

        mean_skin = result.mean_skin()
        assert len(mean_skin) == len(result.time_sec)
        # Mean should be between intact and localized
        assert np.all(mean_skin >= np.minimum(result.T_skin_intact, result.T_skin_localized))
        assert np.all(mean_skin <= np.maximum(result.T_skin_intact, result.T_skin_localized))

    def test_hotspot_diff(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(hotspot_heat_w=2.0)
        spec = SubjectSpec(
            subject_id="RES_002",
            condition="pre_ulcer_hotspot",
            geometry=geom,
            liner=liner,
            params=params,
        )
        sim = ThermalSimulator()
        result = sim.simulate(spec)

        diff = result.hotspot_diff()
        assert len(diff) == len(result.time_sec)
        # With hotspot heat, localized should be hotter than intact
        assert np.any(diff > 0)

    def test_skin_liner_grad(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()
        spec = SubjectSpec(
            subject_id="RES_003",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
        )
        sim = ThermalSimulator()
        result = sim.simulate(spec)

        grad = result.skin_liner_grad()
        assert len(grad) == len(result.time_sec)
        # Skin should be hotter than liner after some time (walk phase)
        # At t=0, both are at initial_temp, so grad = 0
        assert grad[0] == 0.0
        assert np.any(grad > 0)  # Positive gradient during/after walk

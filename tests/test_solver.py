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
from amputee_thermal_model.core.solver import (
    MAX_MOISTURE_FILM_KG_M2,
    create_ode_system,
    moisture_film_derivative,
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

    def test_gap_resistance_units(self):
        """Verify that loc_gap_resistance and interface_gap_resistance are
        area-specific (m²·K/W) and that conductance changes are consistent with
        the expected area division.

        The conductance reduction from a given area-specific resistance should be
        proportional to 1 / interface_area.  A larger resistance reduces conductance
        more for smaller interface areas.
        """
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        # Use a moderate area-specific resistance that produces a measurable
        # change in conductance; larger values give larger changes.
        # 0.5 m²·K/W is large enough to shift conductance noticeably.
        params_loc = ThermalParameters(loc_gap_resistance=0.5)  # 0.5 m²·K/W
        cond_loc = compute_conductances(geom, liner, params_loc)

        params_loc_nogap = ThermalParameters(loc_gap_resistance=0.0)
        cond_loc_nogap = compute_conductances(geom, liner, params_loc_nogap)

        # The localized conductance should be lower when resistance > 0
        assert cond_loc.G_sl_loc < cond_loc_nogap.G_sl_loc
        localized_area = (
            params_loc.localized_fraction
            * 2
            * np.pi
            * geom.r_skin_out
            * geom.length
        )
        added_resistance = 1 / cond_loc.G_sl_loc - 1 / cond_loc_nogap.G_sl_loc
        assert added_resistance == pytest.approx(0.5 / localized_area)

        # A larger resistance should further reduce conductance
        params_loc_large = ThermalParameters(loc_gap_resistance=1.0)  # 1.0 m²·K/W
        cond_loc_large = compute_conductances(geom, liner, params_loc_large)
        assert cond_loc_large.G_sl_loc < cond_loc.G_sl_loc

        # Also test interface_gap_resistance (intact) behaves similarly
        params_int = ThermalParameters(interface_gap_resistance=0.5)  # 0.5 m²·K/W
        cond_int = compute_conductances(geom, liner, params_int)

        params_int_nogap = ThermalParameters(interface_gap_resistance=0.0)
        cond_int_nogap = compute_conductances(geom, liner, params_int_nogap)

        # The intact liner–socket conductance should be lower when resistance > 0
        assert cond_int.G_lk_intact < cond_int_nogap.G_lk_intact

        # A larger resistance should further reduce conductance
        params_int_large = ThermalParameters(interface_gap_resistance=1.0)  # 1.0 m²·K/W
        cond_int_large = compute_conductances(geom, liner, params_int_large)
        assert cond_int_large.G_lk_intact < cond_int.G_lk_intact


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


class TestMoistureFilmDynamics:
    """Regression tests for moisture mass balance and numerical integration."""

    @staticmethod
    def _sweating_params(**kwargs):
        values = {
            "sweat_onset_skin_c": 30.0,
            "max_sweat_flux_w_m2": 200.0,
            "liner_seal_factor": 0.5,
            "rh": 0.35,
        }
        values.update(kwargs)
        return ThermalParameters(**values)

    def test_rhs_does_not_mutate_moisture_state(self):
        geometry = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = self._sweating_params()
        conductances = compute_conductances(geometry, liner, params)
        ode = create_ode_system(
            conductances, liner, params, lambda _t: 0.0, geometry=geometry
        )
        y = np.array([36.0] * 6 + [0.1, 0.1])
        original = y.copy()

        dy_first = ode(0.0, y)
        dy_second = ode(0.0, y)

        np.testing.assert_array_equal(y, original)
        np.testing.assert_allclose(dy_first, dy_second, rtol=0.0, atol=0.0)

    def test_existing_film_dries_below_sweat_onset(self):
        params = self._sweating_params()
        dM_dt, evaporation = moisture_film_derivative(
            T_skin=29.0, activity=0.0, M_film=0.1, params=params
        )
        assert evaporation > 0.0
        assert dM_dt < 0.0

    def test_moisture_states_are_integrated_and_bounded(self):
        params = self._sweating_params()
        spec = SubjectSpec(
            subject_id="MOISTURE",
            condition="healthy",
            geometry=Geometry(),
            liner=LINER_LIBRARY["silicone_standard"],
            params=params,
        )
        result = ThermalSimulator(
            t_span=(0, 600),
            t_eval=np.linspace(0, 600, 100),
            initial_temp=36.0,
            show_progress=False,
        ).simulate(spec)

        assert np.max(result.M_film_intact) > 0.0
        assert np.all(np.isfinite(result.M_film_intact))
        assert np.all(np.isfinite(result.M_film_loc))
        assert np.min(result.M_film_intact) >= -1e-10
        assert np.max(result.M_film_intact) <= MAX_MOISTURE_FILM_KG_M2 + 1e-6

    def test_temperature_and_film_converge_with_max_step(self):
        results = []
        for max_step in [5.0, 30.0]:
            params = self._sweating_params(max_step=max_step)
            spec = SubjectSpec(
                subject_id=f"MOISTURE_{max_step}",
                condition="healthy",
                geometry=Geometry(),
                liner=LINER_LIBRARY["silicone_standard"],
                params=params,
            )
            results.append(
                ThermalSimulator(
                    t_span=(0, 600),
                    t_eval=np.linspace(0, 600, 100),
                    initial_temp=36.0,
                    show_progress=False,
                ).simulate(spec)
            )

        fine, standard = results
        assert np.max(np.abs(fine.T_skin_intact - standard.T_skin_intact)) < 0.01
        assert np.max(np.abs(fine.M_film_intact - standard.M_film_intact)) < 1e-5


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


class TestPiecewiseActivityIntegration:
    """v0.2.0 P0.1: step activity and integration across breakpoints."""

    def _run(self, activity, **kw):
        return simulate_subject(
            subject_id="PW",
            condition="healthy",
            geometry=Geometry(),
            liner=LINER_LIBRARY["silicone_standard"],
            params=ThermalParameters(t_ambient=25.0, **kw),
            activity=activity,
            t_eval=np.linspace(0, 35 * 60, 211),
        )

    def test_activity_output_is_a_bout(self):
        r = self._run(ActivityProfile.rest_walk_rest())
        walking = (r.time_min >= 10) & (r.time_min < 20)
        assert np.all(r.activity[walking] == 1.0)
        assert np.all(r.activity[~walking] == 0.0)

    def test_output_times_match_t_eval_exactly(self):
        r = self._run(ActivityProfile.rest_walk_rest())
        np.testing.assert_array_equal(r.time_sec, np.linspace(0, 35 * 60, 211))

    def test_muscle_heats_during_bout_and_cools_after(self):
        """With step activity, muscle warms only while walking and cools during recovery."""
        r = self._run(ActivityProfile.rest_walk_rest())
        t = r.time_min
        i10, i20, i35 = (int(np.argmin(np.abs(t - m))) for m in (10, 20, 35))
        assert r.T_muscle[i20] > r.T_muscle[i10]
        assert r.T_muscle[i35] < r.T_muscle[i20]

    def test_state_continuous_across_breakpoints(self):
        """Temperatures are continuous at the 10 and 20 min breakpoints."""
        r = self._run(ActivityProfile.rest_walk_rest())
        steps = np.abs(np.diff(r.T_muscle))
        # 10 s sampling: no jump should be larger than a few hundredths of a degree
        assert steps.max() < 0.05

    def test_piecewise_matches_tight_tolerance_reference(self):
        """Segmented RK45 at default tolerance agrees with a very tight solve."""
        act = ActivityProfile.rest_walk_rest()
        r1 = self._run(act)
        r2 = self._run(act, rtol=1e-10, atol=1e-12, max_step=5.0)
        assert np.max(np.abs(r1.T_skin_intact - r2.T_skin_intact)) < 1e-3

    def test_legacy_linear_still_runs(self):
        r = self._run(ActivityProfile.rest_walk_rest(interpolation="linear"))
        assert r.activity[np.argmin(np.abs(r.time_min - 15))] == pytest.approx(0.5, abs=0.02)

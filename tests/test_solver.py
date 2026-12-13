"""Tests for thermal solver and simulation."""

from dataclasses import replace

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
    LATENT_HEAT_VAPORIZATION_J_KG,
    SKIN_FILM_DRIP_TIME_S,
    bare_limb_steady_state,
    create_ode_system,
    microclimate_moisture,
    moisture_film_derivative,
    saturation_vapour_pressure_pa,
    vapour_escape_conductance,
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
        localized_area = params_loc.localized_fraction * 2 * np.pi * geom.r_skin_out * geom.length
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
        # v0.2.0 P1.3: no imposed temperature; start in steady state.
        assert sim.initial_temp is None
        assert sim.initial_state is None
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
        ode = create_ode_system(conductances, liner, params, lambda _t: 0.0, geometry=geometry)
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
        # v0.2.0 P1.1: the film is held near the skin's capacity; excess drips
        # off with time constant SKIN_FILM_DRIP_TIME_S, so the overshoot is at
        # most (peak sweat rate x drip time).
        peak_sweat = params.max_sweat_flux_w_m2 / LATENT_HEAT_VAPORIZATION_J_KG
        cap = params.skin_film_capacity_kg_m2
        assert np.max(result.M_film_intact) <= cap + peak_sweat * SKIN_FILM_DRIP_TIME_S + 1e-6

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


class TestMoistureP11:
    """v0.2.0 P1.1: vapour-pressure-deficit evaporation through a sealed microclimate."""

    @staticmethod
    def _run(t_ambient=30.0, rh=0.5, has_localized=True, **kw):
        return simulate_subject(
            "M11",
            "healthy",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            ThermalParameters(t_ambient=t_ambient, rh=rh, **kw),
            activity=ActivityProfile.rest_walk_rest(),
            t_eval=np.linspace(0, 2100, 211),
            has_localized=has_localized,
        )

    def test_saturation_vapour_pressure_reference_values(self):
        # Standard tables: 611 Pa (0 °C), 2339 Pa (20 °C), 6274 Pa (37 °C)
        assert saturation_vapour_pressure_pa(0.0) == pytest.approx(611.0, rel=0.005)
        assert saturation_vapour_pressure_pa(20.0) == pytest.approx(2339.0, rel=0.005)
        assert saturation_vapour_pressure_pa(37.0) == pytest.approx(6274.0, rel=0.005)

    def test_wetter_skin_evaporates_more(self):
        """Evaporation increases with film mass (v0.1.x decreased it)."""
        p = ThermalParameters(liner_seal_factor=1.0, rh=0.3)
        E = [microclimate_moisture(34.0, 0.0, M, p)["E"] for M in (0.0, 0.005, 0.015, 0.03)]
        assert all(E[i] < E[i + 1] for i in range(3))

    def test_dry_skin_loses_transepidermal_water(self):
        """Dry skin to open air loses ~TEWL (4-10 g/m²/h at 32 °C, 23 °C / 50 %)."""
        p = ThermalParameters(liner_seal_factor=1.0, rh=0.5, t_ambient=23.0)
        E = microclimate_moisture(32.0, 0.0, 0.0, p)["E"] * 3.6e6  # g/m²/h
        assert 4.0 <= E <= 10.0

    def test_evaporation_follows_vapour_pressure_deficit(self):
        p0 = ThermalParameters(liner_seal_factor=1.0, t_ambient=34.0, rh=0.2)
        p1 = ThermalParameters(liner_seal_factor=1.0, t_ambient=34.0, rh=0.8)
        sat = ThermalParameters(liner_seal_factor=1.0, t_ambient=34.0, rh=1.0)
        E0 = microclimate_moisture(34.0, 0.0, 0.03, p0)["E"]
        E1 = microclimate_moisture(34.0, 0.0, 0.03, p1)["E"]
        assert E0 > E1 > 0.0
        assert E0 / E1 == pytest.approx(0.8 / 0.2, rel=1e-6)  # deficit ratio
        assert microclimate_moisture(34.0, 0.0, 0.03, sat)["E"] == 0.0  # no deficit

    def test_sealed_liner_limits_escape_and_saturates_microclimate(self):
        p = ThermalParameters()  # sealed silicone default
        m = microclimate_moisture(34.0, 1.0, 0.03, p)
        dp = saturation_vapour_pressure_pa(34.0) - p.rh * saturation_vapour_pressure_pa(25.0)
        assert m["E"] <= vapour_escape_conductance(1.0, p) * dp * (1 + 1e-9)
        assert m["rh_mc"] > 0.99

    def test_water_is_conserved_without_escape_or_dripping(self):
        """With no escape and no dripping, film mass equals sweat produced."""
        r = self._run(liner_seal_factor=0.0, skin_film_capacity_kg_m2=10.0, sweat_onset_skin_c=31.0)
        g = Geometry().with_liner(LINER_LIBRARY["silicone_standard"])
        c = compute_conductances(g, LINER_LIBRARY["silicone_standard"], ThermalParameters())
        ode = create_ode_system(
            c, LINER_LIBRARY["silicone_standard"], ThermalParameters(), lambda t: 0.0, geometry=g
        )
        a = 0.15
        film_g = (
            r.M_film_intact[-1] * (1 - a) * ode.skin_area_m2
            + r.M_film_loc[-1] * a * ode.skin_area_m2
        ) * 1e3
        assert r.sweat_produced_g > 0.5
        assert film_g == pytest.approx(r.sweat_produced_g, rel=2e-3)
        assert r.vapour_escaped_g == 0.0

    def test_only_escaping_vapour_removes_latent_heat(self):
        """Heavy sweating under an impermeable liner removes no heat (v0.1.x removed it)."""
        p = ThermalParameters(liner_seal_factor=0.0, sweat_onset_skin_c=30.0)
        g = Geometry().with_liner(LINER_LIBRARY["silicone_standard"])
        c = compute_conductances(g, LINER_LIBRARY["silicone_standard"], p)
        ode = create_ode_system(c, LINER_LIBRARY["silicone_standard"], p, lambda t: 1.0, geometry=g)
        y = np.array([36.0, 35.0, 35.0, 34.0, 34.0, 30.0, 0.02, 0.02, 1.0])
        assert ode.heat_terms(0.0, y)["Q_evaporation"] == 0.0
        p2 = ThermalParameters(liner_seal_factor=0.05, sweat_onset_skin_c=30.0)
        ode2 = create_ode_system(
            c, LINER_LIBRARY["silicone_standard"], p2, lambda t: 1.0, geometry=g
        )
        diag = ode2.moisture_diagnostics(0.0, y)
        assert ode2.heat_terms(0.0, y)["Q_evaporation"] == pytest.approx(
            diag["escape_kg_s"] * LATENT_HEAT_VAPORIZATION_J_KG, rel=1e-9
        )

    def test_rh_matters_through_permeable_liner_not_sealed_liner(self):
        def peak(rh, seal):
            return self._run(rh=rh, liner_seal_factor=seal).T_skin_intact.max()

        permeable = [peak(rh, 0.05) for rh in (0.0, 0.5, 0.9)]
        assert permeable[0] < permeable[1] < permeable[2]
        assert permeable[2] - permeable[0] >= 0.1
        assert abs(peak(0.9, 0.002) - peak(0.0, 0.002)) < 0.05

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "O3 (default h_socket_base = 3.4): the warmer socket keeps the skin above "
            "sweat onset longer, and the uncalibrated defaults (uniform 31 °C start) "
            "produce 1.99 g against 0.97 ± 0.75 g (Klute 2016). Strict: remove this "
            "marker once it passes."
        ),
    )
    def test_klute_protocol_sweat_within_published_range(self):
        """Klute 2016 (doi:10.1682/jrrd.2015.06.0121): 0.97 ± 0.75 g in a suction socket."""
        act = ActivityProfile(
            times_min=np.array([0, 60, 90, 150.0]), activities=np.array([0, 1, 0, 0.0])
        )
        r = simulate_subject(
            "K16",
            "healthy",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            ThermalParameters(t_ambient=23.0, rh=0.5),
            activity=act,
            t_span=(0, 9000),
            t_eval=np.linspace(0, 9000, 451),
            initial_temp=31.0,
        )
        assert 0.97 - 0.75 <= r.sweat_produced_g <= 0.97 + 0.75
        assert r.vapour_escaped_g < 0.5 * r.sweat_produced_g  # sealed: most sweat is retained
        assert np.nanmin(r.microclimate_rh_intact) > 0.8

    def test_legacy_film_model_is_available(self):
        new = self._run(sweat_onset_skin_c=31.0)
        old = self._run(
            moisture_model="legacy_film", sweat_onset_skin_c=31.0, liner_seal_factor=0.05
        )
        assert np.all(np.isnan(old.microclimate_rh_intact)) and old.sweat_produced_g is None
        assert np.max(np.abs(new.T_skin_intact - old.T_skin_intact)) > 0.01


class TestPathologyPhysicsP12:
    """v0.2.0 P1.2: physiological pathology mechanisms."""

    @staticmethod
    def _hotspot_end(t_ambient=10.0, **kw):
        r = simulate_subject(
            "P12",
            "x",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            ThermalParameters(t_ambient=t_ambient, **kw),
            t_eval=np.linspace(0, 2100, 211),
        )
        return r.hotspot_diff()[-1]

    def test_lateral_conductance_matches_sector_conduction_formula(self):
        """Two boundaries, each: arc pi*alpha*r (loc) + pi*(1-alpha)*r (intact) over t*L."""
        g = Geometry().with_liner(LINER_LIBRARY["silicone_standard"])
        p = ThermalParameters(k_skin_loc=0.30)
        c = compute_conductances(g, LINER_LIBRARY["silicone_standard"], p)
        taper = g.distal_taper_ratio
        r_m = g.r_muscle_out * (1 + taper) / 2
        r_s = g.r_skin_out * (1 + taper) / 2
        a, L, t = p.localized_fraction, g.length, r_s - r_m
        r_mid = (r_m + r_s) / 2
        R_b = np.pi * r_mid * (a / 0.30 + (1 - a) / 0.42) / (t * L)
        assert c.G_lat_s == pytest.approx(2 / R_b, rel=1e-12)

    def test_lateral_conductance_scales_with_skin_thickness(self):
        """v0.1.x ignored thickness; doubling it now ~doubles the conductance."""
        liner = LINER_LIBRARY["silicone_standard"]
        thin = Geometry(skin_thickness=0.002).with_liner(liner)
        thick = Geometry(skin_thickness=0.004).with_liner(liner)
        p = ThermalParameters()
        ratio = (
            compute_conductances(thick, liner, p).G_lat_s
            / compute_conductances(thin, liner, p).G_lat_s
        )
        assert 1.9 < ratio < 2.1

    def test_lateral_coupling_scale_is_a_dimensionless_multiplier(self):
        g, liner = Geometry(), LINER_LIBRARY["silicone_standard"]
        base = compute_conductances(g, liner, ThermalParameters())
        half = compute_conductances(g, liner, ThermalParameters(lateral_coupling_scale=0.5))
        assert half.G_lat_s == pytest.approx(0.5 * base.G_lat_s)
        assert half.G_lat_l == pytest.approx(0.5 * base.G_lat_l)

    def test_legacy_lateral_model_reproduces_v01(self):
        g, liner = Geometry(), LINER_LIBRARY["silicone_standard"]
        c = compute_conductances(g, liner, ThermalParameters(lateral_model="legacy"))
        assert c.G_lat_s == pytest.approx(0.0928, rel=0.01)  # P0 baseline value

    def test_hyperemia_hotspot_is_bounded_by_arterial_temperature(self):
        """Even extreme local perfusion cannot heat skin above arterial blood."""
        r = simulate_subject(
            "P12",
            "x",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            ThermalParameters(t_ambient=30.0, loc_perfusion_scale=1000.0, hyperemia_factor=1.0),
            t_eval=np.linspace(0, 2100, 211),
        )
        # With hyperemia_factor = 1 the arterial temperature is t_arterial plus
        # the exercise rise of core temperature (P1.6).
        bound = ThermalParameters().t_arterial + r.core_temperature_offset.max()
        assert r.T_skin_localized.max() <= bound + 1e-6

    def test_local_hyperemia_hotspot_in_clinical_range(self):
        """Prior mean (3x) gives a hotspot inside the clinical band at 10 °C.

        Periwound skin +0.5 °C (doi:10.1002/ajh.23571); 2.2 °C asymmetry is the
        alarm threshold for inflammation (doi:10.1177/19322968241249970).
        """
        assert self._hotspot_end(loc_perfusion_scale=1.0, k_skin_loc=0.42) == pytest.approx(
            0.0, abs=0.01
        )
        d = self._hotspot_end(loc_perfusion_scale=3.0, k_skin_loc=0.42)
        assert 0.3 <= d <= 2.2

    def test_ulcer_dressing_resistance_in_clinical_range(self):
        d = self._hotspot_end(
            loc_gap_resistance=0.03,
            loc_perfusion_scale=2.0,
            loc_moisture_boost=2.0,
            k_skin_loc=0.30,
            perfusion_scale=0.8,
        )
        assert 0.3 <= d <= 2.5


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
        # v0.2.0 P1.3: the default start is steady state, where heat flows
        # outward, so the skin is warmer than the liner from t = 0 (v0.1 started
        # uniform, giving grad[0] == 0).
        assert grad[0] > 0
        assert np.all(grad > 0)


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
        """Walking adds heat during the bout only.

        Compared against an otherwise identical no-walk run, so the test does
        not depend on the initial-condition transient (all nodes start at
        32.5 °C and the muscle keeps warming toward its resting equilibrium).
        """
        r = self._run(ActivityProfile.rest_walk_rest())
        ref = self._run(
            ActivityProfile(times_min=np.array([0.0, 35.0]), activities=np.array([0.0, 0.0]))
        )
        excess = r.T_muscle - ref.T_muscle
        t = r.time_min
        i10, i20, i35 = (int(np.argmin(np.abs(t - m))) for m in (10, 20, 35))
        assert abs(excess[i10]) < 1e-6  # identical before the bout
        assert excess[i20] > 0.05  # walking added heat
        assert excess[i35] < excess[i20]  # excess decays after the bout

    def test_state_continuous_across_breakpoints(self):
        """No jump in state at the 10 and 20 min breakpoints.

        Samples 1 s either side of each breakpoint. The fastest physical rate
        in this run is ~0.34 °C/min (muscle, with exercise hyperemia), i.e.
        ~0.006 °C/s, so a change above 0.01 °C over 1 s would indicate a state
        discontinuity introduced by the piecewise integration. v0.2.0 P0.5
        replaced a fixed 0.05 °C per 10 s sample bound, which legitimate
        hyperemic warming exceeded; the derivative is allowed to change at a
        breakpoint (activity steps), the state is not.
        """
        t_eval = np.array([0.0, 599.0, 600.0, 601.0, 1199.0, 1200.0, 1201.0, 2100.0])
        r = simulate_subject(
            subject_id="PW",
            condition="healthy",
            geometry=Geometry(),
            liner=LINER_LIBRARY["silicone_standard"],
            params=ThermalParameters(t_ambient=25.0),
            activity=ActivityProfile.rest_walk_rest(),
            t_eval=t_eval,
        )
        for series in (r.T_muscle, r.T_skin_intact, r.T_liner_intact, r.T_socket):
            for i in (1, 2, 4, 5):
                assert abs(series[i + 1] - series[i]) < 0.01

    def test_piecewise_matches_tight_tolerance_reference(self):
        """Segmented RK45 at default tolerance agrees with a very tight solve."""
        act = ActivityProfile.rest_walk_rest()
        r1 = self._run(act)
        r2 = self._run(act, rtol=1e-10, atol=1e-12, max_step=5.0)
        assert np.max(np.abs(r1.T_skin_intact - r2.T_skin_intact)) < 1e-3

    def test_legacy_linear_still_runs(self):
        r = self._run(ActivityProfile.rest_walk_rest(interpolation="linear"))
        assert r.activity[np.argmin(np.abs(r.time_min - 15))] == pytest.approx(0.5, abs=0.02)


class TestLayerConductances:
    """v0.2.0 P0.2: each layer's conductivity applies to its own annulus."""

    @staticmethod
    def _setup(liner=None, **params):
        liner = liner or LINER_LIBRARY["silicone_standard"]
        geom = Geometry()
        geom.r_liner_out = geom.r_skin_out + liner.thickness_m
        p = ThermalParameters(**params)
        return geom, liner, p

    @staticmethod
    def _layer_R(k, r_in, r_out, L):
        return np.log(r_out / r_in) / (2 * np.pi * k * L)

    def test_series_resistance_telescopes_to_layer_sum(self):
        """Muscle node -> socket outer surface = core + skin + liner + socket, each with its own k."""
        from amputee_thermal_model import MATERIAL_PROPERTIES as M

        from amputee_thermal_model.core.solver import muscle_core_resistance

        geom, liner, p = self._setup(k_skin_loc=M["skin"].k)
        L = geom.length
        r_m, r_s, r_l, r_k = geom.r_muscle_out, geom.r_skin_out, geom.r_liner_out, geom.r_socket_out
        # P2.3: the core term is the perfused-cylinder value by default and
        # 1/(8 pi k L) with muscle_core_model="uniform" (P0.2).
        for model_name, core in (
            ("uniform", 1 / (8 * np.pi * M["muscle"].k * L)),
            ("perfused", muscle_core_resistance(r_m, L, p, 1.0)),
        ):
            pm = replace(p, muscle_core_model=model_name)
            c = compute_conductances(geom, liner, pm)
            expected = (
                core
                + self._layer_R(M["skin"].k, r_m, r_s, L)
                + self._layer_R(liner.k, r_s, r_l, L)
                + self._layer_R(M["socket"].k, r_l, r_k, L)
            )
            model = (
                1 / (c.G_ms + c.G_ms_loc)
                + 1 / (c.G_sl_intact + c.G_sl_loc)
                + 1 / (c.G_lk_intact + c.G_lk_loc)
                + c.R_socket_out
            )
            assert model == pytest.approx(expected, rel=1e-12), model_name

    def test_liner_resistance_uses_liner_conductivity(self):
        """Skin->socket path contains the full liner layer resistance with liner.k."""
        from amputee_thermal_model import MATERIAL_PROPERTIES as M

        geom, liner, p = self._setup(k_skin_loc=M["skin"].k)
        c = compute_conductances(geom, liner, p)
        L = geom.length
        R_half_skin = self._layer_R(M["skin"].k, geom.r_muscle_out, geom.r_skin_out, L) / 2
        R_half_socket = self._layer_R(M["socket"].k, geom.r_liner_out, geom.r_socket_out, L) / 2
        R_liner = 1 / (c.G_sl_intact + c.G_sl_loc) + 1 / (c.G_lk_intact + c.G_lk_loc)
        R_liner -= R_half_skin + R_half_socket
        assert R_liner == pytest.approx(
            self._layer_R(liner.k, geom.r_skin_out, geom.r_liner_out, L), rel=1e-12
        )
        # Silicone 6 mm: ~0.89 K/W (v0.1.x effectively used k_skin: ~0.34 K/W)
        assert 0.8 < R_liner < 1.0

    def test_liner_k_does_not_change_muscle_skin_conductance(self):
        geom, liner, p = self._setup()
        from dataclasses import replace

        c1 = compute_conductances(geom, liner, p)
        c2 = compute_conductances(geom, replace(liner, k=liner.k / 2), p)
        assert c2.G_ms == c1.G_ms and c2.G_ms_loc == c1.G_ms_loc
        assert c2.G_sl_intact < c1.G_sl_intact
        assert c2.G_lk_intact < c1.G_lk_intact

    def test_k_skin_loc_only_affects_localized_skin_paths(self):
        geom, liner, p1 = self._setup(k_skin_loc=0.42)
        _, _, p2 = self._setup(k_skin_loc=0.21)
        c1 = compute_conductances(geom, liner, p1)
        c2 = compute_conductances(geom, liner, p2)
        assert c2.G_ms_loc < c1.G_ms_loc
        assert c2.G_sl_loc < c1.G_sl_loc
        # Liner->socket and intact paths are unaffected
        assert c2.G_lk_loc == c1.G_lk_loc
        assert c2.G_ms == c1.G_ms and c2.G_sl_intact == c1.G_sl_intact
        assert c2.G_lk_intact == c1.G_lk_intact

    def test_sector_split_is_consistent(self):
        """With identical zone properties, intact + localized = full-circumference conductance."""
        from amputee_thermal_model import MATERIAL_PROPERTIES as M

        geom, liner, pa = self._setup(k_skin_loc=M["skin"].k, localized_fraction=0.1)
        _, _, pb = self._setup(k_skin_loc=M["skin"].k, localized_fraction=0.3)
        ca, cb = compute_conductances(geom, liner, pa), compute_conductances(geom, liner, pb)
        for g in ("G_ms", "G_sl", "G_lk"):
            ia = getattr(ca, g if g == "G_ms" else g + "_intact")
            la = getattr(ca, g + "_loc")
            ib = getattr(cb, g if g == "G_ms" else g + "_intact")
            lb = getattr(cb, g + "_loc")
            assert ia + la == pytest.approx(ib + lb, rel=1e-12)

    def test_thicker_or_less_conductive_liner_insulates_more(self):
        from dataclasses import replace

        base_liner = LINER_LIBRARY["silicone_standard"]
        totals = []
        for liner in (
            base_liner,
            replace(base_liner, thickness_m=0.012),
            replace(base_liner, k=0.08),
        ):
            geom, liner, p = self._setup(liner=liner)
            c = compute_conductances(geom, liner, p)
            totals.append(1 / (c.G_sl_intact + c.G_sl_loc) + 1 / (c.G_lk_intact + c.G_lk_loc))
        assert totals[1] > totals[0] and totals[2] > totals[0]

    def test_ambient_loss_reduces_to_surface_formula_without_series_resistance(self):
        from amputee_thermal_model.core.solver import STEFAN_BOLTZMANN, ambient_heat_loss

        p = ThermalParameters(t_ambient=15.0, h_socket_base=6.0, emissivity=0.9)
        A, T = 0.05, 31.0
        exact = 6.0 * A * (T - 15.0) + 0.9 * STEFAN_BOLTZMANN * A * (
            (T + 273.15) ** 4 - (15.0 + 273.15) ** 4
        )
        assert ambient_heat_loss(T, p, A, 0.0) == pytest.approx(exact, rel=1e-12)
        # A series wall resistance reduces the loss
        assert ambient_heat_loss(T, p, A, 0.0, R_series=0.3) < exact

    def test_steady_state_matches_series_resistance_solution(self):
        """End-to-end: muscle heat only, no perfusion, sweat or radiation.

        At steady state every node temperature equals T_amb + Q x (resistance
        from that node to ambient), with each layer's own conductivity.
        """
        from amputee_thermal_model import MATERIAL_PROPERTIES as M

        liner = LINER_LIBRARY["silicone_standard"]
        geom = Geometry()
        geom.r_liner_out = geom.r_skin_out + liner.thickness_m
        q = 700.0
        p = ThermalParameters(
            t_ambient=20.0,
            q_basal_muscle_vol=q,
            q_walk_muscle_vol=0.0,
            q_basal_skin_vol=0.0,
            perfusion_muscle=0.0,
            perfusion_skin=0.0,
            emissivity=0.0,
            h_base=6.0,
            h_socket_base=6.0,
            sweat_onset_skin_c=100.0,
            liner_seal_factor=0.0,  # no vapour escape (P1.1: dry skin still diffuses)
            k_skin_loc=M["skin"].k,
            max_step=600.0,
        )
        act = ActivityProfile.continuous_walk(duration_min=5000)
        act.activities[:] = 0.0  # no activity at all
        r = simulate_subject(
            "SS",
            "healthy",
            geom,
            liner,
            p,
            activity=act,
            t_span=(0, 3.0e5),
            t_eval=np.array([0.0, 2.9e5, 3.0e5]),
            initial_temp=30.0,
        )
        c = compute_conductances(geom, liner, p)
        L = geom.length
        Q = q * c.V_muscle
        R_surf = 1 / (6.0 * c.A_out)
        R_skin = self._layer_R(M["skin"].k, geom.r_muscle_out, geom.r_skin_out, L)
        R_liner = self._layer_R(liner.k, geom.r_skin_out, geom.r_liner_out, L)
        R_sock = self._layer_R(M["socket"].k, geom.r_liner_out, geom.r_socket_out, L)
        R_core = 1 / (8 * np.pi * M["muscle"].k * L)
        T_m = 20.0 + Q * (R_core + R_skin + R_liner + R_sock + R_surf)
        T_s = 20.0 + Q * (R_skin / 2 + R_liner + R_sock + R_surf)
        T_l = 20.0 + Q * (R_liner / 2 + R_sock + R_surf)
        T_k = 20.0 + Q * (R_sock / 2 + R_surf)
        assert abs(r.T_muscle[-1] - r.T_muscle[-2]) < 1e-4  # reached steady state
        assert r.T_muscle[-1] == pytest.approx(T_m, abs=2e-3)
        assert r.T_skin_intact[-1] == pytest.approx(T_s, abs=2e-3)
        assert r.T_liner_intact[-1] == pytest.approx(T_l, abs=2e-3)
        assert r.T_socket[-1] == pytest.approx(T_k, abs=2e-3)


class TestCodeDefectsP03:
    """v0.2.0 P0.3 regression tests."""

    @staticmethod
    def _spec(sid, **params):
        return SubjectSpec(
            subject_id=sid,
            condition="healthy",
            geometry=Geometry(),
            liner=LINER_LIBRARY["silicone_standard"],
            params=ThermalParameters(**params),
        )

    def test_cohort_failure_does_not_misalign_labels(self, monkeypatch):
        """A failing subject is reported and its neighbours keep their own labels."""
        import amputee_thermal_model.core.model as model_mod

        specs = [self._spec(f"S{i}") for i in range(4)]
        specs[1] = SubjectSpec(
            subject_id="S1",
            condition="ulcer_wound",
            geometry=Geometry(),
            liner=LINER_LIBRARY["silicone_standard"],
            params=ThermalParameters(),
        )
        real = model_mod.simulate_subject

        def flaky(**kw):
            if kw["subject_id"] == "S1":
                raise RuntimeError("forced failure")
            return real(**kw)

        monkeypatch.setattr(model_mod, "simulate_subject", flaky)
        sim = ThermalSimulator(show_progress=False, t_eval=np.linspace(0, 2100, 8))
        with pytest.warns(RuntimeWarning, match="1 of 4"):
            results = sim.simulate_cohort(specs)
        assert [r.subject_id for r in results] == ["S0", "S2", "S3"]
        assert sim.failures[0][0] == "S1"
        ok = sim.successful_specs(specs)
        df = sim.results_to_dataframe(results, ok)
        assert set(df["subject_id"]) == {"S0", "S2", "S3"}
        assert set(df["condition"]) == {"healthy"}
        # Positional pairing with the full spec list is now an error, not silent corruption
        with pytest.raises(ValueError):
            sim.results_to_dataframe(results, specs)

    def test_cohort_raise_mode(self, monkeypatch):
        import amputee_thermal_model.core.model as model_mod

        monkeypatch.setattr(
            model_mod, "simulate_subject", lambda **kw: (_ for _ in ()).throw(RuntimeError("x"))
        )
        with pytest.raises(RuntimeError):
            ThermalSimulator(show_progress=False).simulate_cohort(
                [self._spec("A")], on_error="raise"
            )

    def test_mismatched_ids_rejected(self):
        sim = ThermalSimulator(show_progress=False, t_eval=np.linspace(0, 2100, 5))
        a, b = self._spec("A"), self._spec("B")
        results = [sim.simulate(a), sim.simulate(b)]
        with pytest.raises(ValueError):
            sim.results_to_dataframe(results, [b, a])
        from amputee_thermal_model import FeatureExtractor

        with pytest.raises(ValueError):
            FeatureExtractor().extract_batch(results, [b, a])

    def test_simulator_tolerances_reach_solver(self, monkeypatch):
        import amputee_thermal_model.core.model as model_mod

        seen = {}
        real = model_mod.simulate_subject

        def spy(**kw):
            seen.update(
                rtol=kw["params"].rtol, atol=kw["params"].atol, max_step=kw["params"].max_step
            )
            return real(**kw)

        monkeypatch.setattr(model_mod, "simulate_subject", spy)
        spec = self._spec("TOL")
        ThermalSimulator(
            rtol=1e-9, atol=1e-11, max_step=7.0, t_eval=np.linspace(0, 2100, 5)
        ).simulate(spec)
        assert seen == {"rtol": 1e-9, "atol": 1e-11, "max_step": 7.0}
        assert spec.params.rtol == 1e-6  # caller's params not modified
        ThermalSimulator(t_eval=np.linspace(0, 2100, 5)).simulate(spec)
        assert seen["rtol"] == 1e-6  # defaults defer to params

    def test_mean_skin_uses_simulated_alpha(self):
        r = ThermalSimulator(t_eval=np.linspace(0, 2100, 20)).simulate(
            self._spec("ALPHA", localized_fraction=0.22, hotspot_heat_w=0.5)
        )
        assert r.localized_fraction == 0.22
        expected = 0.78 * r.T_skin_intact + 0.22 * r.T_skin_localized
        np.testing.assert_allclose(r.mean_skin(), expected)
        np.testing.assert_allclose(
            r.mean_liner(), 0.78 * r.T_liner_intact + 0.22 * r.T_liner_localized
        )

    def test_result_records_provenance(self):
        r = ThermalSimulator(t_eval=np.linspace(0, 2100, 5)).simulate(self._spec("PROV"))
        assert r.subject_id == "PROV" and r.condition == "healthy"

    def test_simulate_subject_does_not_mutate_geometry(self):
        geom = Geometry(r_liner_out=0.070)
        simulate_subject(
            "MUT",
            "healthy",
            geom,
            LINER_LIBRARY["pelite_foam_fabric"],
            ThermalParameters(),
            t_eval=np.linspace(0, 2100, 5),
        )
        assert geom.r_liner_out == 0.070

    def test_liner_capacitance_uses_liner_properties(self):
        geom = Geometry()
        for name, liner in LINER_LIBRARY.items():
            c = compute_conductances(geom.with_liner(liner), liner, ThermalParameters())
            assert c.C_liner_intact == pytest.approx(c.V_liner_intact * liner.rho * liner.cp), name
            assert c.C_liner_loc == pytest.approx(c.V_liner_loc * liner.rho * liner.cp), name


class TestExerciseHyperemiaP05:
    """v0.2.0 P0.5: exercise hyperemia, flow-dependent arterial temperature, energy budget."""

    def test_flow_multiplier_limits(self):
        from amputee_thermal_model.core.solver import muscle_flow_multiplier

        p = ThermalParameters(hyperemia_factor=4.0)
        assert muscle_flow_multiplier(0.0, p) == 1.0
        assert muscle_flow_multiplier(1.0, p) == 4.0
        assert muscle_flow_multiplier(0.5, p) == pytest.approx(2.5)
        assert muscle_flow_multiplier(1.7, p) == 4.0  # clipped

    def test_arterial_temperature_limits(self):
        from amputee_thermal_model.core.solver import arterial_temperature

        p = ThermalParameters(t_core=37.0, t_arterial=35.0, arterial_flow_exponent=1.0)
        assert arterial_temperature(1.0, p) == pytest.approx(35.0)  # resting value
        assert arterial_temperature(4.0, p) == pytest.approx(36.5)
        assert arterial_temperature(1e6, p) == pytest.approx(37.0, abs=1e-5)
        fixed = ThermalParameters(arterial_flow_exponent=0.0)
        assert arterial_temperature(4.0, fixed) == pytest.approx(fixed.t_arterial)

    def test_perfusion_warms_muscle_during_walking(self):
        """With hyperemia, arterial blood is warmer than the muscle and perfusion is a heat source."""
        from amputee_thermal_model.core.solver import arterial_temperature, perfusion_heat_rate

        p = ThermalParameters()
        T_art = arterial_temperature(p.hyperemia_factor, p)
        assert perfusion_heat_rate(34.0, p.perfusion_muscle, 7e-4, p, T_art, p.hyperemia_factor) > 0

    @staticmethod
    def _run(act, t_end_min, H=4.0, tau=20.0, n=1.0, ta=23.0, ic=31.0, has_localized=True, **kw):
        return simulate_subject(
            "HYP",
            "healthy",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            ThermalParameters(
                t_ambient=ta,
                rh=0.5,
                hyperemia_factor=H,
                hyperemia_tau_s=tau,
                arterial_flow_exponent=n,
                **kw,
            ),
            activity=act,
            t_span=(0, t_end_min * 60),
            t_eval=np.linspace(0, t_end_min * 60, int(t_end_min * 12) + 1),
            initial_temp=ic,
            has_localized=has_localized,
        )

    def test_perfusion_lag_time_constant(self):
        """The lagged activity reaches 1 - 1/e of a step after tau seconds."""
        act = ActivityProfile(
            times_min=np.array([0.0, 2.0, 10.0]), activities=np.array([0.0, 1.0, 1.0])
        )
        r = self._run(act, 10, tau=60.0)
        t = r.time_sec
        a = r.perfusion_activity
        assert a[t < 120].max() == pytest.approx(0.0, abs=1e-9)
        i = int(np.argmin(np.abs(t - 180.0)))  # 60 s after onset
        assert a[i] == pytest.approx(1 - np.exp(-1), abs=2e-3)
        assert a[-1] == pytest.approx(1.0, abs=1e-3)

    def test_no_hyperemia_is_independent_of_tau(self):
        """With H = 1 and n = 0, the lag state has no influence (v0.1.x perfusion)."""
        act = ActivityProfile.rest_walk_rest()
        r1 = self._run(act, 35, H=1.0, n=0.0, tau=10.0)
        r2 = self._run(act, 35, H=1.0, n=0.0, tau=300.0)
        np.testing.assert_allclose(r1.T_skin_intact, r2.T_skin_intact, atol=1e-6)

    def test_hyperemia_increases_walking_rise(self):
        act = ActivityProfile.rest_walk_rest()
        rise = {}
        for H in (1.0, 4.0):
            r = self._run(act, 35, H=H)
            i10, i20 = (int(np.argmin(np.abs(r.time_min - m))) for m in (10, 20))
            rise[H] = r.T_skin_intact[i20] - r.T_skin_intact[i10]
        assert rise[4.0] > rise[1.0] + 0.5

    @pytest.mark.parametrize("has_localized", [True, False])
    def test_instantaneous_energy_identity(self, has_localized):
        """sum_i C_i dT_i/dt = Q_met + Q_perf - Q_evap - Q_amb at arbitrary states.

        Conduction between nodes must cancel exactly; any leak (as with the
        v0.1.x 4-node coupling to a phantom zone) breaks the identity.
        """
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(
            sweat_onset_skin_c=31.0,
            liner_seal_factor=0.5,
            hotspot_heat_w=0.3 if has_localized else 0.0,
            k_skin_loc=0.30 if has_localized else 0.42,
            loc_moisture_boost=2.0 if has_localized else 1.0,
        )
        c = compute_conductances(geom.with_liner(liner), liner, params)
        ode = create_ode_system(
            c, liner, params, lambda _t: 1.0, has_localized, geometry=geom.with_liner(liner)
        )
        rng = np.random.default_rng(0)
        n = ode.n_temp
        for _ in range(20):
            y = np.concatenate(
                [rng.uniform(25, 37, n), rng.uniform(0, 0.02, 2), rng.uniform(0, 1, 1)]
            )
            dy = ode(600.0, y)
            terms = ode.heat_terms(600.0, y)
            lhs = float(ode.capacitances @ dy[:n])
            rhs = (
                terms["Q_metabolic"]
                + terms["Q_perfusion"]
                - terms["Q_evaporation"]
                - terms["Q_ambient"]
            )
            assert lhs == pytest.approx(rhs, rel=1e-9, abs=1e-9)

    def test_integrated_energy_budget(self):
        """Delta E over a walk protocol equals the time integral of the net heat terms."""
        from scipy.integrate import trapezoid

        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(t_ambient=23.0, sweat_onset_skin_c=32.0, liner_seal_factor=0.5)
        act = ActivityProfile.rest_walk_rest()
        t_eval = np.linspace(0, 2100, 4201)  # 0.5 s
        r = simulate_subject(
            "E", "healthy", geom, liner, params, activity=act, t_eval=t_eval, initial_temp=31.0
        )
        g = geom.with_liner(liner)
        c = compute_conductances(g, liner, params)
        ode = create_ode_system(c, liner, params, act.activity_at, True, geometry=g)
        Y = np.vstack(
            [
                r.T_muscle,
                r.T_skin_intact,
                r.T_skin_localized,
                r.T_liner_intact,
                r.T_liner_localized,
                r.T_socket,
                r.M_film_intact,
                r.M_film_loc,
                r.perfusion_activity,
                r.core_temperature_offset,
            ]
        )
        E = ode.capacitances @ Y[:6]
        net = []
        for k, t in enumerate(r.time_sec):
            terms = ode.heat_terms(t, Y[:, k])
            net.append(
                terms["Q_metabolic"]
                + terms["Q_perfusion"]
                - terms["Q_evaporation"]
                - terms["Q_ambient"]
            )
        net = np.array(net)
        integral = trapezoid(net, r.time_sec)
        throughput = trapezoid(np.abs(net), r.time_sec)
        assert E[-1] - E[0] == pytest.approx(integral, abs=2e-3 * throughput)


def test_four_node_model_ignores_localized_parameters():
    """v0.2.0 P0.5: the 4-node model is a uniform limb; localized parameters cannot leak in.

    v0.1.x let k_skin_loc change the muscle coupling in 4-node mode, which broke
    energy conservation (heat flowed to a phantom localized zone).
    """
    kw = dict(has_localized=False, t_eval=np.linspace(0, 2100, 50))
    geom, liner = Geometry(), LINER_LIBRARY["silicone_standard"]
    sym = simulate_subject("A", "h", geom, liner, ThermalParameters(k_skin_loc=0.42), **kw)
    asym = simulate_subject(
        "B",
        "h",
        geom,
        liner,
        ThermalParameters(k_skin_loc=0.25, hotspot_heat_w=2.0, loc_gap_resistance=0.05),
        **kw,
    )
    np.testing.assert_allclose(sym.T_muscle, asym.T_muscle, atol=1e-9)
    np.testing.assert_allclose(sym.T_skin_intact, asym.T_skin_intact, atol=1e-9)


class TestPublishedProtocolsP05:
    """Physiological plausibility against published transtibial measurements.

    Peery et al. 2005 (doi:10.1682/jrrd.2004.01.0013): after donning, 15 min of
    seated rest raised mean skin temperature by 0.8 °C, and a following 10-min
    walk brought the total rise to 1.7 °C (walk component ≈ 0.9 °C).
    Klute et al. 2014 (doi:10.1007/s11999-014-3741-4), 23 °C: 30-min walk
    +3.1 °C (95 % CI 2.4-3.8); the following 60-min rest -0.9 °C (CI 0.5-1.2).
    These are bands, not fits: the model is not calibrated to them.
    """

    @staticmethod
    def _protocol(times, levels, ta=23.0, initial_state="donning"):
        """v0.2.0 P1.3: both studies began by donning the prosthesis, and their
        sensors sat on the skin inside the liner, so start from the donning state
        and read the skin-liner interface temperature (v0.1/P0.5 used a uniform
        start at the measured value and the skin-layer mean)."""
        act = ActivityProfile(times_min=np.array(times, float), activities=np.array(levels, float))
        end = times[-1] * 60
        r = simulate_subject(
            "PUB",
            "healthy",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            ThermalParameters(t_ambient=ta, rh=0.5),
            activity=act,
            t_span=(0, end),
            t_eval=np.linspace(0, end, int(times[-1]) * 6 + 1),
            initial_state=initial_state,
        )
        return lambda m: r.T_interface_intact[int(np.argmin(np.abs(r.time_min - m)))]

    def test_peery_rest_after_donning_warms(self):
        at = self._protocol([0, 15, 25, 40], [0, 1, 0, 0])
        assert 0.4 <= at(15) - at(0) <= 2.0  # measured +0.8 °C over 15 min seated

    def test_peery_10min_walk_rise_plausible(self):
        at = self._protocol([0, 15, 25, 40], [0, 1, 0, 0])
        assert 0.5 <= at(25) - at(15) <= 2.0  # measured walk component ≈ 0.9 °C

    def test_klute_30min_walk_warms_and_recovery_matches(self):
        at = self._protocol([0, 60, 90, 150], [0, 1, 0, 0])
        assert at(90) - at(60) >= 1.0
        assert -1.5 <= at(150) - at(90) <= -0.4  # measured -0.9 (CI -1.2 to -0.5)

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "O3 (default h_socket_base = 3.4): at the uncalibrated defaults "
            "(perfusion_scale 1) the warmer socket puts the end of Klute's 60-min rest at "
            "32.08 °C, 1.08 °C above the measured 31.0 (limit 1.0; 31.82 with one "
            "coefficient). The calibrated fits are not affected this way: Klute rest |z| "
            "0.72. Strict: remove this marker once it passes."
        ),
    )
    def test_klute_rest_end_at_defaults(self):
        at = self._protocol([0, 60, 90, 150], [0, 1, 0, 0])
        assert abs(at(60) - 31.0) <= 1.0  # measured 31.0 °C at end of 60-min rest

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "v0.2.0 P0.5/P1.3/P1.6/P2.3: model gives about +1.9 °C (interface, donning start) "
            "for Klute's 30-min walk, below the published 95 % CI (2.4-3.8 °C). P1.1 "
            "showed sweat in a sealed liner cannot close it; P1.6 showed the exercise "
            "rise of core temperature cannot either (+0.1 °C at 0.3 °C, +0.4 °C at "
            "1 °C); P2.3 removed the lumping error (+0.4 °C) and verified the rest is "
            "not numerical. Candidate explanations: docs/limitations.md section 6 (G1). "
            "Strict: remove this marker once it passes."
        ),
    )
    def test_klute_30min_walk_rise_within_published_ci(self):
        at = self._protocol([0, 60, 90, 150], [0, 1, 0, 0])
        assert 2.4 <= at(90) - at(60) <= 3.8


class TestInitialStateP13:
    """v0.2.0 P1.3: physically defined initial states and the sensor observable."""

    @staticmethod
    def _spec(ta=23.0, **kw):
        return SubjectSpec(
            subject_id="IC",
            condition="healthy",
            geometry=Geometry(),
            liner=LINER_LIBRARY["silicone_standard"],
            params=ThermalParameters(t_ambient=ta, rh=0.5, **kw),
        )

    @staticmethod
    def _rest(spec, **kw):
        act = ActivityProfile(times_min=np.array([0.0, 30.0]), activities=np.array([0.0, 0.0]))
        return ThermalSimulator(activity=act, t_span=(0, 1800), **kw).simulate(spec)

    def test_steady_state_start_has_no_drift_at_rest(self):
        r = self._rest(self._spec())
        assert r.initial_state == "steady_state"
        for T in (r.T_muscle, r.T_skin_intact, r.T_skin_localized, r.T_socket):
            assert abs(T[-1] - T[0]) < 0.01

    def test_donning_starts_prosthesis_at_ambient(self):
        r = self._rest(self._spec(ta=23.0), initial_state="donning")
        assert r.T_liner_intact[0] == pytest.approx(23.0)
        assert r.T_socket[0] == pytest.approx(23.0)
        # Bare-limb skin is cooler than with the prosthesis on but well above ambient.
        ss = self._rest(self._spec(ta=23.0))
        assert 26.0 < r.T_skin_intact[0] < ss.T_skin_intact[0]
        # Sensor reading rises after donning (Peery et al. 2005 sign).
        assert r.T_interface_intact[-1] > r.T_interface_intact[0] + 0.4

    def test_uniform_start_reproduces_v01(self):
        r = self._rest(self._spec(), initial_temp=32.5)
        assert r.initial_state == "uniform"
        assert r.T_skin_intact[0] == pytest.approx(32.5)
        assert r.T_socket[0] == pytest.approx(32.5)
        r2 = self._rest(self._spec(), initial_state="uniform", initial_temp=32.5)
        np.testing.assert_allclose(r.T_skin_intact, r2.T_skin_intact)

    def test_invalid_initial_state_raises(self):
        with pytest.raises(ValueError):
            self._rest(self._spec(), initial_state="hot")

    def test_cold_ambient_walk_warms_skin_from_steady_state(self):
        """v0.1 showed the skin cooling during a 10 °C walk: an artefact of the
        uniform 32.5 °C start relaxing towards a colder equilibrium."""
        spec = self._spec(ta=10.0)
        r = ThermalSimulator().simulate(spec)
        at = lambda m: r.T_skin_intact[int(np.argmin(np.abs(r.time_min - m)))]  # noqa: E731
        assert at(20) - at(10) > 0.3

    def test_interface_between_skin_and_liner_nodes(self):
        r = ThermalSimulator().simulate(self._spec(hotspot_heat_w=0.5))
        for s_, l_, i_ in (
            (r.T_skin_intact, r.T_liner_intact, r.T_interface_intact),
            (r.T_skin_localized, r.T_liner_localized, r.T_interface_loc),
        ):
            lo, hi = np.minimum(s_, l_), np.maximum(s_, l_)
            assert np.all(i_ >= lo - 1e-9) and np.all(i_ <= hi + 1e-9)
            assert np.all(np.abs(i_ - s_) > 0)

    def test_interface_weight_matches_resistances(self):
        from amputee_thermal_model.core.solver import compute_conductances

        spec = self._spec()
        c = compute_conductances(spec.geometry, spec.liner, spec.params)
        # Silicone liner: skin half-resistance is about a quarter of the skin-liner path.
        assert 0.15 < c.iface_weight_intact < 0.4
        # Localized skin has its own conductivity (k_skin_loc), so its weight differs.
        assert 0.15 < c.iface_weight_loc < 0.4
        # A gap (ulcer) sits on the liner side of the sensor: it lowers the weight.
        spec.params.loc_gap_resistance = 0.03
        c_gap = compute_conductances(spec.geometry, spec.liner, spec.params)
        assert c_gap.iface_weight_loc < c.iface_weight_loc


class TestDoffingP14:
    """v0.2.0 P1.4: doffing is a topology change, not a 1e10 W/K short circuit."""

    LINER = LINER_LIBRARY["silicone_standard"]

    def _run(self, t_eval=None, **kw):
        act = ActivityProfile.socket_doffing(walk_min=10, doff_min=5, post_doff_min=10)
        p = ThermalParameters(
            doffing_active=True, doffing_start_min=10, doffing_duration_min=5, t_ambient=23.0, **kw
        )
        if t_eval is None:
            t_eval = np.arange(0, 1501, 30.0)
        return simulate_subject(
            "D", "healthy", Geometry(), self.LINER, p, activity=act, t_span=(0, 1500), t_eval=t_eval
        )

    def test_doffing_runs_quickly_with_explicit_solver(self):
        import time

        t0 = time.perf_counter()
        r = self._run()
        assert time.perf_counter() - t0 < 10.0  # v0.1.x: > 120 s (stiff 1e10 W/K)
        assert np.all(np.isfinite(r.T_skin_intact))

    def test_doffed_flag_marks_half_open_window(self):
        r = self._run()
        expected = (r.time_min >= 10.0) & (r.time_min < 15.0)
        np.testing.assert_array_equal(r.doffed, expected)

    def test_skin_decoupled_from_liner_while_doffed(self):
        g = Geometry().with_liner(self.LINER)
        p = ThermalParameters()
        c = compute_conductances(g, self.LINER, p)
        ode = create_ode_system(
            c, self.LINER, p, lambda _t: 0.0, True, geometry=g, doffed_fn=lambda _t: True
        )
        y = np.array([36.0, 33.0, 33.0, 30.0, 30.0, 28.0, 0.0, 0.0, 0.0])
        y2 = y.copy()
        y2[3:5] = 20.0  # change liner temperatures only
        np.testing.assert_allclose(ode(0.0, y)[:3], ode(0.0, y2)[:3], rtol=0, atol=1e-15)

    def test_long_doffing_reaches_bare_limb_steady_state(self):
        """The doffed ODE and the bare-limb root solve (P1.3) share one law."""
        act = ActivityProfile(times_min=np.array([0.0, 300.0]), activities=np.array([0.0, 0.0]))
        p = ThermalParameters(
            doffing_active=True, doffing_start_min=0, doffing_duration_min=300, t_ambient=23.0
        )
        r = simulate_subject(
            "D",
            "healthy",
            Geometry(),
            self.LINER,
            p,
            activity=act,
            t_span=(0, 18000),
            t_eval=np.array([0.0, 18000.0]),
        )
        g = Geometry().with_liner(self.LINER)
        ss = bare_limb_steady_state(g, compute_conductances(g, self.LINER, p), p)
        np.testing.assert_allclose(
            [r.T_muscle[-1], r.T_skin_intact[-1], r.T_skin_localized[-1]], ss, atol=1e-4
        )
        # Detached liner and socket relax to room temperature.
        assert r.T_liner_intact[-1] == pytest.approx(23.0, abs=1e-3)
        assert r.T_socket[-1] == pytest.approx(23.0, abs=1e-3)

    def test_doffing_cools_skin_and_dries_film(self):
        r = self._run()
        at = lambda m: int(np.argmin(np.abs(r.time_min - m)))  # noqa: E731
        assert r.T_skin_intact[at(14)] < r.T_skin_intact[at(10)]
        assert r.M_film_intact[at(10)] > 1e-3  # sweat built up while walking in the liner
        assert r.M_film_intact[at(14)] < 0.1 * r.M_film_intact[at(10)]  # evaporates in air
        # Detached liner cools; after re-donning the skin rewarms while walking.
        assert r.T_liner_intact[at(14.5)] < r.T_liner_intact[at(10)]
        assert r.T_skin_intact[at(25)] > r.T_skin_intact[at(15)]

    def test_interface_is_skin_surface_while_doffed(self):
        r = self._run()
        d = r.doffed
        # Exposed surface lies between skin node and room air.
        assert np.all(r.T_interface_intact[d] < r.T_skin_intact[d])
        assert np.all(r.T_interface_intact[d] > 23.0)

    @pytest.mark.parametrize("has_localized", [True, False])
    def test_energy_identity_while_doffed(self, has_localized):
        g = Geometry().with_liner(self.LINER)
        p = ThermalParameters(
            sweat_onset_skin_c=31.0,
            loc_gap_resistance=0.03 if has_localized else 0.0,
            k_skin_loc=0.30 if has_localized else 0.42,
        )
        c = compute_conductances(g, self.LINER, p)
        ode = create_ode_system(
            c, self.LINER, p, lambda _t: 0.5, has_localized, geometry=g, doffed_fn=lambda _t: True
        )
        rng = np.random.default_rng(1)
        n = ode.n_temp
        for _ in range(20):
            y = np.concatenate([rng.uniform(25, 37, n), rng.uniform(0, 0.02, 2), [0.5]])
            terms = ode.heat_terms(0.0, y)
            lhs = float(ode.capacitances @ ode(0.0, y)[:n])
            rhs = (
                terms["Q_metabolic"]
                + terms["Q_perfusion"]
                - terms["Q_evaporation"]
                - terms["Q_ambient"]
            )
            assert lhs == pytest.approx(rhs, rel=1e-9, abs=1e-9)

    def test_stiff_solver_cross_check(self):
        t_eval = np.arange(0, 1501, 60.0)
        a = self._run(t_eval=t_eval)
        b = self._run(t_eval=t_eval, solver_method="Radau")
        np.testing.assert_allclose(a.T_skin_intact, b.T_skin_intact, atol=1e-3)
        np.testing.assert_allclose(a.T_socket, b.T_socket, atol=1e-3)

    def test_legacy_doffing_available_and_switches_to_stiff_solver(self):
        with pytest.warns(RuntimeWarning, match="LSODA"):
            legacy = self._run(doffing_model="legacy")
        new = self._run()
        at = lambda m: int(np.argmin(np.abs(legacy.time_min - m)))  # noqa: E731
        # v0.1.x short-circuits skin to the cold socket: much deeper cooling.
        assert legacy.T_skin_intact[at(14.5)] < new.T_skin_intact[at(14.5)] - 1.0

    def test_invalid_doffing_model_raises(self):
        with pytest.raises(ValueError):
            self._run(doffing_model="magic")

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "v0.2.0 P1.4: bare residual-limb skin surface after > 30 min seated at 23 °C "
            "was 27.7 ± 0.8 °C (Ghoseiri et al. 2021, doi:10.33137/cpoj.v4i1.35070, "
            "n = 8); the model gives about 30.8 °C. Same direction as the Klute rest-end "
            "excess: resting tissue too warm. Not tuned; see docs/limitations.md section 6 "
            "(G4). Strict: "
            "remove this marker once it passes."
        ),
    )
    def test_bare_limb_surface_matches_ghoseiri_2021(self):
        from amputee_thermal_model.core.solver import (
            SKIN_EMISSIVITY,
            convective_coefficient,
            exposed_surface_loss,
        )

        p = ThermalParameters(t_ambient=23.0)
        g = Geometry().with_liner(self.LINER)
        c = compute_conductances(g, self.LINER, p)
        _, T_s, _ = bare_limb_steady_state(g, c, p)
        _, T_surf = exposed_surface_loss(
            T_s,
            c.R_skin_surf_intact,
            c.A_skin_intact,
            convective_coefficient(p, 0.0),
            p,
            SKIN_EMISSIVITY,
        )
        assert abs(T_surf - 27.7) <= 1.6  # 2 SD between subjects


class TestCoreTemperatureP16:
    """v0.2.0 P1.6: exercise rise of core / central blood temperature."""

    LINER = LINER_LIBRARY["silicone_standard"]

    def run(self, params, times=(0, 10, 40, 70), levels=(0, 1, 0, 0), **kw):
        act = ActivityProfile(times_min=np.array(times, float), activities=np.array(levels, float))
        end = times[-1] * 60.0
        return simulate_subject(
            "C", "healthy", Geometry(), self.LINER, params, activity=act,
            t_span=(0.0, end), t_eval=np.arange(0.0, end + 1.0, 60.0), **kw,
        )  # fmt: skip

    def test_core_offset_follows_first_order_response(self):
        p = ThermalParameters()
        r = self.run(p)
        rise, tau = p.core_rise_walk_c, p.core_tau_s
        t = r.time_sec
        walk = (t >= 600) & (t <= 2400)
        expected = rise * (1 - np.exp(-(t[walk] - 600) / tau))
        np.testing.assert_allclose(r.core_temperature_offset[walk], expected, atol=1e-4)
        peak = rise * (1 - np.exp(-1800 / tau))
        after = t > 2400
        np.testing.assert_allclose(
            r.core_temperature_offset[after], peak * np.exp(-(t[after] - 2400) / tau), atol=1e-4
        )
        assert np.all(r.core_temperature_offset[t <= 600] == pytest.approx(0.0, abs=1e-12))

    def test_arterial_temperature_shifts_with_core(self):
        from amputee_thermal_model.core.solver import arterial_temperature

        p = ThermalParameters()
        for F in (1.0, 2.0, 4.0):
            assert arterial_temperature(F, p, 0.4) - arterial_temperature(F, p) == pytest.approx(
                0.4
            )
        assert arterial_temperature(1.0, p) == pytest.approx(p.t_arterial)

    def test_fixed_core_reproduces_previous_behaviour(self):
        fixed = self.run(ThermalParameters(core_model="fixed"))
        zero = self.run(ThermalParameters(core_rise_walk_c=0.0))
        np.testing.assert_allclose(fixed.core_temperature_offset, 0.0, atol=1e-12)
        np.testing.assert_allclose(fixed.T_interface_intact, zero.T_interface_intact, atol=1e-9)
        np.testing.assert_allclose(fixed.T_muscle, zero.T_muscle, atol=1e-9)

    def test_core_rise_warms_the_limb_during_walking(self):
        on = self.run(ThermalParameters())
        off = self.run(ThermalParameters(core_model="fixed"))
        i40 = int(np.argmin(np.abs(on.time_min - 40)))
        gain = on.T_interface_intact[i40] - off.T_interface_intact[i40]
        assert 0.0 < gain < ThermalParameters().core_rise_walk_c

    def test_steady_state_start_includes_core_rise_at_initial_activity(self):
        r = self.run(
            ThermalParameters(), times=(0, 20), levels=(1, 1), initial_state="steady_state"
        )
        np.testing.assert_allclose(r.core_temperature_offset, ThermalParameters().core_rise_walk_c)
        # Equilibrium is held; the small drift is the sweat film, which the
        # steady-state solve keeps dry.
        assert np.ptp(r.T_interface_intact) < 0.01

    def test_unknown_core_model_rejected(self):
        with pytest.raises(ValueError, match="core_model"):
            self.run(ThermalParameters(core_model="dynamic"))

    def test_core_rise_alone_cannot_reach_klute_walk_rise(self):
        """Negative result of P1.6: even a 1 °C core rise (high for slow walking)
        leaves the Klute 30-min walk rise below the lower 95 % CI (2.4 °C)."""
        from amputee_thermal_model.validation.calibration import predict

        rows = predict({"core_rise_walk_c": 1.0}, ["klute_2014"])
        walk = next(r for r in rows if r["key"] == "walk_change_c")
        assert walk["model"] < 2.4

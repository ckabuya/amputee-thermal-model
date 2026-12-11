"""Tests for benchmark initialization and reporting (P2)."""

import numpy as np
import pytest

from amputee_thermal_model import get_benchmark
from amputee_thermal_model.validation.benchmarks import (
    compare_to_benchmark,
    fit_to_benchmark,
    simulate_benchmark,
)


def test_benchmark_profiles_have_measured_initial_temperatures():
    expected = {
        "mathur_10c_subject1": 28.0,
        "mathur_25c_subject1": 32.5,
        "klute_2014_baseline": 31.0,
    }
    for name, temp in expected.items():
        profile = get_benchmark(name)
        assert profile.initial_temp_c == temp
    # Mathur: the rest-start target is the measured initial temperature.
    for name in ("mathur_10c_subject1", "mathur_25c_subject1"):
        profile = get_benchmark(name)
        assert profile.target_temperatures["skin_rest_start"] == profile.initial_temp_c
    # Klute 2014 reports no start-of-protocol temperature; the value at the end
    # of the 60-min initial rest (31.0 °C) seeds the simulation (v0.2.0).
    klute = get_benchmark("klute_2014_baseline")
    assert klute.target_temperatures["skin_initial_rest_end"] == klute.initial_temp_c


def test_simulate_benchmark_initial_temp_override():
    time_min, T_skin, _ = simulate_benchmark("mathur_10c_subject1", initial_temp=30.0)
    assert T_skin[0] == pytest.approx(30.0)
    assert time_min[0] == pytest.approx(0.0)


def test_compare_to_benchmark_reports_initial_floor():
    # With a uniform start at the measured initial temperature, the floor is zero.
    comp = compare_to_benchmark("mathur_10c_subject1", initial_temp=28.0)
    assert comp.initial_temp_c == pytest.approx(28.0)
    assert comp.initial_condition_rmse_floor_c == pytest.approx(0.0, abs=1e-12)
    assert np.isfinite(comp.rmse_excluding_initial_c)

    # Imposing 32.5 °C instead of the measured 28 °C creates a 4.5 °C
    # initial-condition error. With three target points, the unavoidable
    # RMSE contribution from that point alone is sqrt(4.5² / 3).
    comp_override = compare_to_benchmark("mathur_10c_subject1", initial_temp=32.5)
    expected_floor = np.sqrt((32.5 - 28.0) ** 2 / 3)
    assert comp_override.initial_condition_rmse_floor_c == pytest.approx(expected_floor)


def test_benchmark_simulation_does_not_mutate_global_profile():
    profile = get_benchmark("mathur_10c_subject1")
    original_h = profile.subject.params.h_base
    _ = simulate_benchmark("mathur_10c_subject1", params_override={"h_base": 20.0})
    assert get_benchmark("mathur_10c_subject1").subject.params.h_base == original_h


def test_fit_to_benchmark_accepts_initial_temp_override():
    # A lightweight one-parameter fit to verify that the initial-temperature
    # override is propagated and reported.
    result = fit_to_benchmark(
        "mathur_10c_subject1",
        param_names=["h_base"],
        initial_guess=[8.0],
        bounds=[(2.0, 20.0)],
        initial_temp=30.0,
    )
    assert result["initial_temp_c"] == pytest.approx(30.0)
    assert "initial_condition_rmse_floor_c" in result
    assert "rmse_excluding_initial_c" in result
    assert result["fitted_params"]["h_base"] >= 2.0
    assert result["fitted_params"]["h_base"] <= 20.0


def test_klute_2014_profile_matches_published_protocol():
    """v0.2.0: 60-min rest, 30-min walk, 60-min rest at 23 °C (Klute et al. 2014)."""
    b = get_benchmark("klute_2014_baseline")
    assert b.duration_min == 150.0
    a = b.activity
    assert [a.activity_at(m * 60) for m in (30, 59.9, 60, 89.9, 90, 149)] == [
        0.0,
        0.0,
        1.0,
        1.0,
        0.0,
        0.0,
    ]
    assert b.target_times_min == {
        "skin_initial_rest_end": 60.0,
        "skin_walk_end": 90.0,
        "skin_final_rest_end": 150.0,
    }
    assert b.target_temperatures == {
        "skin_initial_rest_end": 31.0,
        "skin_walk_end": 34.1,
        "skin_final_rest_end": 33.2,
    }
    assert b.subject.params.t_ambient == 23.0
    assert "10.1007/s11999-014-3741-4" in b.reference


def test_benchmark_simulates_its_own_protocol():
    time_min, _, _ = simulate_benchmark("klute_2014_baseline")
    assert time_min[-1] == pytest.approx(150.0)
    comp = compare_to_benchmark("klute_2014_baseline")
    assert set(comp.target_temps) <= set(comp.simulated_temps)
    # delta_walk spans the 30-min bout (60 -> 90 min)
    assert comp.simulated_temps["delta_walk"] == pytest.approx(
        comp.simulated_temps["skin_walk_end"] - comp.simulated_temps["skin_initial_rest_end"]
    )


def test_unverified_benchmarks_are_flagged():
    for name in ("mathur_10c_subject1", "mathur_25c_subject1"):
        assert "provenance to be confirmed" in get_benchmark(name).provenance


def test_klute_benchmark_uses_donning_start_and_interface():
    """v0.2.0 P1.3: Klute starts from the donning state; an explicit
    initial_temp still forces the v0.1 uniform start."""
    from amputee_thermal_model.subjects.profiles import KLUTE_2014_BASELINE

    assert KLUTE_2014_BASELINE.initial_state == "donning"
    time_min, T_iface, _ = simulate_benchmark("klute_2014_baseline")
    assert T_iface[0] < 31.0  # liner at ambient pulls the sensor down at donning
    comp = compare_to_benchmark("klute_2014_baseline")
    assert comp.initial_temp_c == pytest.approx(float(T_iface[0]))
    _, T_uniform, _ = simulate_benchmark("klute_2014_baseline", initial_temp=31.0)
    assert T_uniform[0] == pytest.approx(31.0)


def test_mathur_steady_state_start_predicts_measured_t0():
    """v0.2.0 P1.3: starting in equilibrium, the predicted interface temperature
    at t0 lands within 0.5 °C of the (approximate) published value at both
    ambients, without fitting."""
    for name, t0 in (("mathur_10c_subject1", 28.0), ("mathur_25c_subject1", 32.5)):
        assert get_benchmark(name).initial_state == "steady_state"
        comp = compare_to_benchmark(name)
        assert abs(comp.simulated_temps["skin_rest_start"] - t0) < 0.5

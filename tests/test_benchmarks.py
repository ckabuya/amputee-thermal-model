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
        "klute_2014_baseline": 31.5,
    }
    for name, temp in expected.items():
        profile = get_benchmark(name)
        assert profile.initial_temp_c == temp
        assert profile.target_temperatures["skin_rest_start"] == temp


def test_simulate_benchmark_initial_temp_override():
    time_min, T_skin, _ = simulate_benchmark("mathur_10c_subject1", initial_temp=30.0)
    assert T_skin[0] == pytest.approx(30.0)
    assert time_min[0] == pytest.approx(0.0)


def test_compare_to_benchmark_reports_initial_floor():
    # With the benchmark's measured initial temperature, the floor is zero.
    comp = compare_to_benchmark("mathur_10c_subject1")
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

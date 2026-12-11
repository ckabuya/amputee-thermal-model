"""
Benchmark validation against literature data.

Provides tools for comparing model outputs against published
experimental data (Mathur et al., Klute et al., etc.).
"""

import warnings
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from ..core.model import ThermalSimulator
from ..subjects.profiles import ALL_BENCHMARKS, get_benchmark


@dataclass
class BenchmarkComparison:
    """Results of benchmark comparison.

    ``rmse`` includes all matched targets for continuity with earlier reports.
    ``rmse_excluding_initial_c`` omits the measured initial point, which is an
    input when it is used to initialize the simulation rather than an independent
    prediction target.
    """

    benchmark_name: str
    simulated_temps: dict[str, float]
    target_temps: dict[str, float]
    rmse: float
    max_abs_error: float
    parameter_fit: dict[str, float]
    initial_temp_c: float
    initial_condition_rmse_floor_c: float
    rmse_excluding_initial_c: float


def simulate_benchmark(
    benchmark_name: str,
    params_override: dict[str, float] | None = None,
    initial_temp: float | None = None,
) -> tuple[np.ndarray, np.ndarray, dict[str, float]]:
    """Run a benchmark without mutating its reusable profile.

    Args:
        benchmark_name: Registered benchmark identifier.
        params_override: ThermalParameters fields to override for this run.
        initial_temp: Uniform initial nodal temperature in °C. If given, it
            forces a uniform start. If omitted, the benchmark's own
            ``initial_state`` is used (v0.2.0 P1.3).

    Returns the skin-liner interface temperature (the sensor location).
    """
    benchmark = get_benchmark(benchmark_name)
    original = benchmark.subject
    spec = replace(
        original,
        geometry=replace(original.geometry),
        params=replace(original.params),
    )

    if params_override:
        unknown = set(params_override) - set(spec.params.__dataclass_fields__)
        if unknown:
            raise ValueError(f"Unknown thermal parameter(s): {sorted(unknown)}")
        for key, value in params_override.items():
            setattr(spec.params, key, value)

    # v0.2.0 P1.3: an explicit initial_temp forces a uniform start (v0.1
    # behaviour); otherwise the benchmark's own initial state is used.
    if initial_temp is not None:
        initial_state = "uniform"
    else:
        initial_state = benchmark.initial_state
        if initial_state == "uniform":
            initial_temp = benchmark.initial_temp_c
    # Simulate the benchmark's own protocol, sampled every 10 s.
    duration_s = benchmark.duration_min * 60.0
    sim = ThermalSimulator(
        initial_temp=initial_temp,
        initial_state=initial_state,
        activity=benchmark.activity,
        t_span=(0.0, duration_s),
        t_eval=np.linspace(0.0, duration_s, int(round(duration_s / 10.0)) + 1),
        show_progress=False,
    )
    result = sim.simulate(spec)

    # v0.2.0 P1.3: compare at the skin-liner interface, which is where the
    # published in-socket sensors sit (v0.1 compared the skin-layer mean).
    return result.time_min, result.T_interface_intact, benchmark.target_temperatures


def walk_window_min(activity) -> tuple[float, float] | None:
    """(start, end) in minutes of the first walking bout of a step profile."""
    times = np.asarray(activity.times_min, dtype=float)
    levels = np.asarray(activity.activities, dtype=float)
    for i, level in enumerate(levels):
        if level > 0:
            end = times[i + 1] if i + 1 < len(times) else times[-1]
            return float(times[i]), float(end)
    return None


def extract_key_temperatures(
    time_min: np.ndarray,
    T_skin: np.ndarray,
    target_times_min: dict[str, float] | None = None,
    activity=None,
) -> dict[str, float]:
    """Skin temperatures at named protocol times, plus walk and recovery deltas.

    ``target_times_min`` maps target names to read-out times (min); the default
    is the 10 / 10 / 15 min protocol. ``delta_walk`` is the change over the
    first walking bout of ``activity`` (default protocol if None) and
    ``delta_recovery`` the change from the end of that bout to the end of the run.
    """
    from ..subjects.profiles import DEFAULT_TARGET_TIMES_MIN

    times = target_times_min or DEFAULT_TARGET_TIMES_MIN

    def at(m: float) -> float:
        return float(T_skin[int(np.argmin(np.abs(time_min - m)))])

    out = {name: at(m) for name, m in times.items()}
    window = walk_window_min(activity) if activity is not None else (10.0, 20.0)
    if window is not None:
        out["delta_walk"] = at(window[1]) - at(window[0])
        out["delta_recovery"] = float(T_skin[-1]) - at(window[1])
    return out


def compare_to_benchmark(
    benchmark_name: str,
    params_override: dict[str, float] | None = None,
    initial_temp: float | None = None,
) -> BenchmarkComparison:
    """Compare simulation to benchmark targets and report initialization effects.

    The initial-condition RMSE floor is the RMSE that would remain if every
    non-initial target were matched exactly. It isolates bias caused by an
    imposed initial temperature; it is not an additive error component.
    """
    benchmark = get_benchmark(benchmark_name)
    time_min, T_skin, targets = simulate_benchmark(
        benchmark_name, params_override, initial_temp=initial_temp
    )
    if initial_temp is None:
        # Report the simulated starting interface temperature for non-uniform starts.
        initial_temp = (
            benchmark.initial_temp_c if benchmark.initial_state == "uniform" else float(T_skin[0])
        )
    simulated = extract_key_temperatures(
        time_min, T_skin, benchmark.target_times_min, benchmark.activity
    )

    common_keys = sorted(set(simulated) & set(targets))
    if not common_keys:
        raise ValueError(f"No comparable target temperatures for {benchmark_name}")
    errors = {k: simulated[k] - targets[k] for k in common_keys}

    rmse = float(np.sqrt(np.mean([errors[k] ** 2 for k in common_keys])))
    max_abs = max(abs(e) for e in errors.values())
    independent_keys = [k for k in common_keys if k != "skin_rest_start"]
    rmse_excluding_initial = (
        float(np.sqrt(np.mean([errors[k] ** 2 for k in independent_keys])))
        if independent_keys
        else float("nan")
    )
    initial_floor = (
        abs(errors["skin_rest_start"]) / np.sqrt(len(common_keys))
        if "skin_rest_start" in errors
        else 0.0
    )

    return BenchmarkComparison(
        benchmark_name=benchmark_name,
        simulated_temps=simulated,
        target_temps=targets,
        rmse=rmse,
        max_abs_error=max_abs,
        parameter_fit=params_override or {},
        initial_temp_c=float(initial_temp),
        initial_condition_rmse_floor_c=float(initial_floor),
        rmse_excluding_initial_c=rmse_excluding_initial,
    )


def fit_to_benchmark(
    benchmark_name: str,
    param_names: list[str],
    initial_guess: list[float],
    bounds: list[tuple[float, float]],
    initial_temp: float | None = None,
) -> dict[str, Any]:
    """Fit thermal parameters with a fixed, explicit initial condition.

    ``initial_temp`` is a simulation input, not a fitted physiological parameter.
    If omitted, the benchmark's own initial state is used. The
    measured initial point remains in ``final_rmse`` for continuity; an RMSE
    excluding that non-independent point is also reported.
    """
    benchmark = get_benchmark(benchmark_name)
    target_dict = benchmark.target_temperatures

    def objective(params):
        param_dict = dict(zip(param_names, params, strict=False))
        time_min, T_skin, _ = simulate_benchmark(
            benchmark_name, param_dict, initial_temp=initial_temp
        )
        simulated = extract_key_temperatures(
            time_min, T_skin, benchmark.target_times_min, benchmark.activity
        )

        common = set(simulated) & set(target_dict)
        if not common:
            return 1e6

        errors = [simulated[k] - target_dict[k] for k in common]
        return np.sqrt(np.mean(np.array(errors) ** 2))

    result = minimize(
        objective,
        initial_guess,
        bounds=bounds,
        method="L-BFGS-B",
        options={"maxiter": 100, "ftol": 1e-8},
    )

    fitted_params = dict(zip(param_names, result.x, strict=False))
    comparison = compare_to_benchmark(benchmark_name, fitted_params, initial_temp=initial_temp)
    # v0.2.0 P2.1: report degrees of freedom. v0.1.x fitted 3 parameters to
    # the 3 points of one benchmark (dof = 0) and reported the fit RMSE as
    # validation; with dof <= 0 the "fit" is an interpolation.
    n_obs = len(set(comparison.simulated_temps) & set(target_dict))
    dof = n_obs - len(param_names)
    at_bound = {
        name: bool(np.isclose(x, lo) or np.isclose(x, hi))
        for name, x, (lo, hi) in zip(param_names, result.x, bounds, strict=False)
    }
    if dof <= 0:
        warnings.warn(
            f"fit_to_benchmark: {len(param_names)} parameters for {n_obs} observations "
            f"(dof = {dof}); the result is not a validation. Use "
            "validation.calibration.leave_one_study_out for predictive skill.",
            UserWarning,
            stacklevel=2,
        )
    return {
        "n_observations": n_obs,
        "dof": dof,
        "at_bound": at_bound,
        "success": result.success,
        "message": result.message,
        "fitted_params": fitted_params,
        "final_rmse": result.fun,
        "rmse_excluding_initial_c": comparison.rmse_excluding_initial_c,
        "initial_condition_rmse_floor_c": comparison.initial_condition_rmse_floor_c,
        "initial_temp_c": comparison.initial_temp_c,
        "n_iterations": result.nit,
    }


def run_benchmark_suite() -> pd.DataFrame:
    """Run all benchmarks with default parameters."""
    results = []
    for benchmark in ALL_BENCHMARKS:
        comp = compare_to_benchmark(benchmark.name)
        results.append(
            {
                "benchmark": comp.benchmark_name,
                "rmse": comp.rmse,
                "rmse_excluding_initial_c": comp.rmse_excluding_initial_c,
                "initial_condition_rmse_floor_c": comp.initial_condition_rmse_floor_c,
                "initial_temp_c": comp.initial_temp_c,
                "max_abs_error": comp.max_abs_error,
                **{f"sim_{k}": v for k, v in comp.simulated_temps.items()},
                **{f"target_{k}": v for k, v in comp.target_temps.items()},
            }
        )
    return pd.DataFrame(results)


def print_benchmark_comparison(comp: BenchmarkComparison):
    """Print matched targets, errors, and benchmark summary metrics."""
    print(f"\nBenchmark: {comp.benchmark_name}")
    print(f"Initial temperature: {comp.initial_temp_c:.2f} °C")
    print("target                    simulated (°C)   measured (°C)   error (°C)")
    for key in sorted(set(comp.simulated_temps) & set(comp.target_temps)):
        sim = comp.simulated_temps[key]
        target = comp.target_temps[key]
        print(f"{key:<25} {sim:>13.2f} {target:>15.2f} {sim - target:>13.2f}")
    print(f"RMSE: {comp.rmse:.3f} °C; max absolute error: {comp.max_abs_error:.3f} °C")
    print(f"RMSE excluding initial condition: {comp.rmse_excluding_initial_c:.3f} °C")
    print(f"Initial-condition RMSE floor: {comp.initial_condition_rmse_floor_c:.3f} °C")

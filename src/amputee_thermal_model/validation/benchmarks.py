"""
Benchmark validation against literature data.

Provides tools for comparing model outputs against published
experimental data (Mathur et al., Klute et al., etc.).
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional, Any
from scipy.optimize import minimize, least_squares

from ..core.model import ThermalSimulator, SubjectSpec
from ..core.parameters import ThermalParameters, Geometry, LINER_LIBRARY, ActivityProfile
from ..subjects.profiles import ALL_BENCHMARKS, get_benchmark


@dataclass
class BenchmarkComparison:
    """Results of benchmark comparison."""
    benchmark_name: str
    simulated_temps: Dict[str, float]
    target_temps: Dict[str, float]
    rmse: float
    max_abs_error: float
    parameter_fit: Dict[str, float]


def simulate_benchmark(
    benchmark_name: str,
    params_override: Optional[Dict[str, float]] = None,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    """Run simulation for a benchmark profile."""
    benchmark = get_benchmark(benchmark_name)
    spec = benchmark.subject

    # Apply parameter overrides if provided
    if params_override:
        for key, value in params_override.items():
            if hasattr(spec.params, key):
                setattr(spec.params, key, value)

    sim = ThermalSimulator()
    result = sim.simulate(spec)

    return result.time_min, result.T_skin_intact, benchmark.target_temperatures


def extract_key_temperatures(time_min: np.ndarray, T_skin: np.ndarray) -> Dict[str, float]:
    """Extract key temperatures at protocol time points."""
    # Rest start (t=0)
    idx_0 = 0
    # Walk onset (t=10)
    idx_10 = np.argmin(np.abs(time_min - 10.0))
    # Walk end (t=20)
    idx_20 = np.argmin(np.abs(time_min - 20.0))
    # Recovery end (t=35)
    idx_35 = np.argmin(np.abs(time_min - 35.0))

    return {
        "skin_rest_start": float(T_skin[idx_0]),
        "skin_pre_walk": float(T_skin[idx_10]),
        "skin_walk_end": float(T_skin[idx_20]),
        "skin_rest_end": float(T_skin[idx_35]),
        "delta_walk": float(T_skin[idx_20] - T_skin[idx_10]),
        "delta_recovery": float(T_skin[idx_35] - T_skin[idx_20]),
    }


def compare_to_benchmark(
    benchmark_name: str,
    params_override: Optional[Dict[str, float]] = None,
) -> BenchmarkComparison:
    """Compare simulation to benchmark target temperatures."""
    time_min, T_skin, targets = simulate_benchmark(benchmark_name, params_override)
    simulated = extract_key_temperatures(time_min, T_skin)

    # Compute errors on matching keys
    common_keys = set(simulated.keys()) & set(targets.keys())
    errors = {k: simulated[k] - targets[k] for k in common_keys}

    rmse = np.sqrt(np.mean([e**2 for e in errors.values()]))
    max_abs = max(abs(e) for e in errors.values())

    return BenchmarkComparison(
        benchmark_name=benchmark_name,
        simulated_temps=simulated,
        target_temps=targets,
        rmse=rmse,
        max_abs_error=max_abs,
        parameter_fit=params_override or {},
    )


def fit_to_benchmark(
    benchmark_name: str,
    param_names: List[str],
    initial_guess: List[float],
    bounds: List[Tuple[float, float]],
) -> Dict[str, Any]:
    """
    Fit model parameters to benchmark data.

    Args:
        benchmark_name: Name of benchmark profile
        param_names: List of parameter names to fit
        initial_guess: Initial values for parameters
        bounds: List of (min, max) bounds for each parameter

    Returns:
        Optimization result dictionary
    """
    benchmark = get_benchmark(benchmark_name)
    target_dict = benchmark.target_temperatures

    def objective(params):
        param_dict = dict(zip(param_names, params))
        _, T_skin, _ = simulate_benchmark(benchmark_name, param_dict)
        simulated = extract_key_temperatures(*simulate_benchmark(benchmark_name, param_dict)[:2])

        # Compute RMSE on common keys
        common = set(simulated.keys()) & set(target_dict.keys())
        if not common:
            return 1e6

        errors = [simulated[k] - target_dict[k] for k in common]
        return np.sqrt(np.mean(np.array(errors)**2))

    result = minimize(
        objective,
        initial_guess,
        bounds=bounds,
        method="L-BFGS-B",
        options={"maxiter": 100, "ftol": 1e-8},
    )

    return {
        "success": result.success,
        "message": result.message,
        "fitted_params": dict(zip(param_names, result.x)),
        "final_rmse": result.fun,
        "n_iterations": result.nit,
    }


def run_benchmark_suite() -> pd.DataFrame:
    """Run all benchmarks with default parameters."""
    results = []
    for benchmark in ALL_BENCHMARKS:
        comp = compare_to_benchmark(benchmark.name)
        results.append({
            "benchmark": comp.benchmark_name,
            "rmse": comp.rmse,
            "max_abs_error": comp.max_abs_error,
            **{f"sim_{k}": v for k, v in comp.simulated_temps.items()},
            **{f"target_{k}": v for k, v in comp.target_temps.items()},
        })
    return pd.DataFrame(results)


def print_benchmark_comparison(comp: BenchmarkComparison):
    """Print formatted benchmark comparison."""
    print(f"\n=== {comp.benchmark_name} ===")
    print(f"RMSE: {comp.rmse:.3f}°C, Max Abs Error: {comp.max_abs_error:.3f}°C")
    print("Temperatures:")
    for key in sorted(set(comp.simulated_temps.keys()) | set(comp.target_temps.keys())):
        sim = comp.simulated_temps.get(key, "N/A")
        tgt = comp.target_temps.get(key, "N/A")
        if sim != "N/A" and tgt != "N/A":
            diff = sim - tgt
            print(f"  {key:20s}: sim={sim:6.2f}°C, target={tgt:6.2f}°C, diff={diff:+.2f}°C")
        elif sim != "N/A":
            print(f"  {key:20s}: sim={sim:6.2f}°C (no target)")
        else:
            print(f"  {key:20s}: target={tgt:6.2f}°C (no sim)")
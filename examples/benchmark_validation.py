"""
Example: Benchmark validation against literature data.

Demonstrates comparing model outputs to published experimental data
and fitting parameters to benchmark curves.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

from amputee_thermal_model import (
    ThermalSimulator,
    SubjectSpec,
    Geometry,
    LINER_LIBRARY,
    ThermalParameters,
    get_benchmark,
    list_benchmarks,
    compare_to_benchmark,
    fit_to_benchmark,
    extract_key_temperatures,
    run_benchmark_suite,
    print_benchmark_comparison,
)


def main():
    print("=" * 60)
    print("Benchmark Validation Example")
    print("=" * 60)

    # List available benchmarks
    print("\nAvailable benchmarks:")
    for name in list_benchmarks():
        print(f"  - {name}")

    # Run all benchmarks with default parameters
    print("\n" + "=" * 60)
    print("Running Benchmark Suite (Default Parameters)")
    print("=" * 60)

    bench_df = run_benchmark_suite()
    print(bench_df.to_string(index=False))

    # Detailed comparison for each benchmark
    print("\n" + "=" * 60)
    print("Detailed Benchmark Comparisons")
    print("=" * 60)

    for bench_name in list_benchmarks():
        print(f"\n--- {bench_name} ---")
        comp = compare_to_benchmark(bench_name)
        print_benchmark_comparison(comp)

    # Parameter fitting example
    print("\n" + "=" * 60)
    print("Parameter Fitting to Mathur 25°C Benchmark")
    print("=" * 60)

    # Fit h_base, q_walk_muscle_vol, perfusion_scale to match target temperatures
    param_names = ["h_base", "q_walk_muscle_vol", "perfusion_scale"]
    initial_guess = [6.0, 2800.0, 1.0]
    bounds = [(2.0, 20.0), (1000.0, 5000.0), (0.3, 2.0)]

    fit_result = fit_to_benchmark(
        "mathur_25c_subject1",
        param_names,
        initial_guess,
        bounds,
    )

    print(f"\nFitting result:")
    print(f"  Success: {fit_result['success']}")
    print(f"  Message: {fit_result['message']}")
    print(f"  Final RMSE: {fit_result['final_rmse']:.4f}°C")
    print(f"  Fitted parameters:")
    for name, val in fit_result['fitted_params'].items():
        print(f"    {name}: {val:.4f}")

    # Simulate with fitted parameters
    fitted_params = fit_result['fitted_params']
    comp_fitted = compare_to_benchmark("mathur_25c_subject1", fitted_params)
    print_benchmark_comparison(comp_fitted)

    # Visualize benchmark comparison
    print("\nGenerating benchmark comparison plots...")

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    axes = axes.flatten()

    for idx, bench_name in enumerate(list_benchmarks()):
        ax = axes[idx]
        
        # Run simulation with default params
        benchmark = get_benchmark(bench_name)
        spec = benchmark.subject
        
        sim = ThermalSimulator()
        result = sim.simulate(spec)
        
        # Plot simulated skin temperature
        ax.plot(result.time_min, result.T_skin_intact, 'b-', label='Simulated (intact)', linewidth=2)
        ax.plot(result.time_min, result.T_skin_localized, 'b--', label='Simulated (localized)', linewidth=1)
        ax.plot(result.time_min, result.mean_skin(), 'b-', label='Simulated (mean)', linewidth=2, alpha=0.7)
        
        # Plot target temperatures as points
        targets = benchmark.target_temperatures
        target_times = {"skin_rest_start": 0, "skin_pre_walk": 10, 
                        "skin_walk_end": 20, "skin_rest_end": 35}
        
        for key, temp in targets.items():
            if key in target_times:
                ax.plot(target_times[key], temp, 'ro', markersize=10, label=f'Target {key}' if key == list(targets.keys())[0] else "")
        
        ax.set_xlabel('Time (min)')
        ax.set_ylabel('Temperature (°C)')
        ax.set_title(f'{bench_name}')
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(20, 40)

    plt.tight_layout()
    output_dir = Path("./example_output")
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / "benchmark_comparison.png", dpi=150)
    print(f"Benchmark comparison plot saved to {output_dir / 'benchmark_comparison.png'}")

    # Sensitivity analysis around fitted parameters
    print("\n" + "=" * 60)
    print("Parameter Sensitivity (Mathur 25°C)")
    print("=" * 60)

    # Vary each parameter ±20% and observe effect on skin walk rise
    base_params = fitted_params.copy()
    param_ranges = {
        "h_base": np.linspace(4.0, 12.0, 9),
        "q_walk_muscle_vol": np.linspace(2000, 4000, 9),
        "perfusion_scale": np.linspace(0.5, 1.5, 9),
    }

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    for idx, (param, values) in enumerate(param_ranges.items()):
        ax = axes[idx]
        walk_rises = []
        
        for val in values:
            test_params = base_params.copy()
            test_params[param] = val
            comp = compare_to_benchmark("mathur_25c_subject1", test_params)
            walk_rises.append(comp.simulated_temps.get("delta_walk", 0))
        
        ax.plot(values, walk_rises, 'o-', linewidth=2, markersize=6)
        ax.axvline(base_params[param], color='r', linestyle='--', label=f'Fitted: {base_params[param]:.2f}')
        ax.set_xlabel(param)
        ax.set_ylabel('Walk ΔT (°C)')
        ax.set_title(f'Sensitivity to {param}')
        ax.legend()
        ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_dir / "parameter_sensitivity.png", dpi=150)
    print(f"Parameter sensitivity plot saved to {output_dir / 'parameter_sensitivity.png'}")

    # Show fitted parameter plausibility
    print("\n--- Fitted Parameter Plausibility ---")
    print(f"h_base = {fitted_params['h_base']:.2f} W/m²·K (literature: 5-15)")
    print(f"q_walk_muscle_vol = {fitted_params['q_walk_muscle_vol']:.0f} W/m³ (literature: 2000-4000)")
    print(f"perfusion_scale = {fitted_params['perfusion_scale']:.2f} (healthy: 1.0)")


if __name__ == "__main__":
    main()
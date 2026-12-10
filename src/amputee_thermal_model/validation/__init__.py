"""
Validation package for model verification and benchmarking.
"""

from .benchmarks import (
                         BenchmarkComparison,
                         compare_to_benchmark,
                         fit_to_benchmark,
                         print_benchmark_comparison,
                         run_benchmark_suite,
)
from .tests import (
                         run_all_validations,
                         test_ambient_monotonicity,
                         test_feature_table_integrity,
                         test_group_cv_beats_permutation,
                         test_isolated_energy_conservation,
                         test_no_nan_inf_in_timeseries,
                         test_rh_effect_on_evaporation,
                         test_solver_convergence,
                         test_thermal_resistance_slows_transients,
                         test_unseen_climate_shift,
)

__all__ = [
    "run_all_validations",
    "test_solver_convergence",
    "test_isolated_energy_conservation",
    "test_ambient_monotonicity",
    "test_rh_effect_on_evaporation",
    "test_thermal_resistance_slows_transients",
    "test_feature_table_integrity",
    "test_group_cv_beats_permutation",
    "test_unseen_climate_shift",
    "test_no_nan_inf_in_timeseries",
    "run_benchmark_suite",
    "compare_to_benchmark",
    "fit_to_benchmark",
    "BenchmarkComparison",
    "print_benchmark_comparison",
]

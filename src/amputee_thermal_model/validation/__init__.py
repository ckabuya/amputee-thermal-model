"""
Validation package for model verification and benchmarking.

v0.2.0 P1.5: validation functions are named ``check_*``; the former
``test_*`` names remain available as deprecated aliases.
"""

from . import tests as _checks
from .analysis import (
    analytic_linear_response,
    dimensionless_groups,
    linear_network,
    network_time_constants,
)
from .benchmarks import (
    BenchmarkComparison,
    compare_to_benchmark,
    fit_to_benchmark,
    print_benchmark_comparison,
    run_benchmark_suite,
)
from .sensitivity import Factor, run_morris, run_sobol
from .tests import (
    check_ambient_monotonicity,
    check_energy_budget,
    check_feature_table_integrity,
    check_group_cv_beats_permutation,
    check_isolated_energy_conservation,
    check_linear_network_analytic,
    check_no_nan_inf_in_timeseries,
    check_rh_effect_on_evaporation,
    check_solver_convergence,
    check_thermal_resistance_slows_transients,
    check_unseen_climate_shift,
    run_all_validations,
)

__all__ = [
    "run_all_validations",
    "check_solver_convergence",
    "check_isolated_energy_conservation",
    "check_energy_budget",
    "check_linear_network_analytic",
    "check_ambient_monotonicity",
    "check_rh_effect_on_evaporation",
    "check_thermal_resistance_slows_transients",
    "check_feature_table_integrity",
    "check_group_cv_beats_permutation",
    "check_unseen_climate_shift",
    "check_no_nan_inf_in_timeseries",
    "linear_network",
    "analytic_linear_response",
    "network_time_constants",
    "dimensionless_groups",
    "Factor",
    "run_morris",
    "run_sobol",
    "run_benchmark_suite",
    "compare_to_benchmark",
    "fit_to_benchmark",
    "BenchmarkComparison",
    "print_benchmark_comparison",
]


def __getattr__(name: str):
    """Deprecated ``test_*`` aliases (v0.2.0 P1.5)."""
    if name.startswith("test_"):
        return getattr(_checks, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

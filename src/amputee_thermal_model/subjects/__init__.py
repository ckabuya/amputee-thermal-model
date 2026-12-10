"""
Virtual subjects package.

Generates synthetic amputee cohorts with realistic variability
in geometry, liner materials, and pathology conditions.
"""

from .generator import CONDITION_PARAMS, SubjectGenerationConfig, VirtualSubjectGenerator
from .profiles import ALL_BENCHMARKS, BenchmarkProfile, get_benchmark, list_benchmarks

__all__ = [
    "VirtualSubjectGenerator",
    "SubjectGenerationConfig",
    "CONDITION_PARAMS",
    "BenchmarkProfile",
    "ALL_BENCHMARKS",
    "get_benchmark",
    "list_benchmarks",
]

"""
Virtual subjects package.

Generates synthetic amputee cohorts with realistic variability
in geometry, liner materials, and pathology conditions.
"""

from .generator import (
    VirtualSubjectGenerator,
    SubjectGenerationConfig,
    CONDITION_PARAMS,
)
from .profiles import (
    BenchmarkProfile,
    ALL_BENCHMARKS,
    get_benchmark,
    list_benchmarks,
)

__all__ = [
    "VirtualSubjectGenerator",
    "SubjectGenerationConfig",
    "CONDITION_PARAMS",
    "BenchmarkProfile",
    "ALL_BENCHMARKS",
    "get_benchmark",
    "list_benchmarks",
]
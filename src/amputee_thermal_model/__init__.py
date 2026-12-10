"""
Amputee Thermal Model

Physics-inspired lumped-parameter thermal model of transtibial residual limbs
in prosthetic sockets.

Main modules:
- core: ODE solver, parameters, and thermal model
- subjects: Virtual subject generation with realistic variability
- data: Dataset generation and feature extraction
- ml: Machine learning classifiers for pathology detection
- cli: Command-line interface
- web: Flask web API
- validation: Numerical and physical validation tests
"""

from .core import (
                   DEFAULT_ACTIVITY,
                   LINER_LIBRARY,
                   MATERIAL_PROPERTIES,
                   ActivityProfile,
                   Geometry,
                   LinerSpec,
                   SimulationResult,
                   SubjectSpec,
                   ThermalConductances,
                   ThermalParameters,
                   ThermalSimulator,
                   ThermalState,
                   compute_conductances,
                   create_default_simulator,
                   simulate_subject,
)
from .data import (
                   ALL_FEATURES,
                   BASIC_SENSOR_FEATURES,
                   EXTENDED_SENSOR_FEATURES,
                   HIDDEN_PARAMS,
                   LINER_ONLY_FEATURES,
                   SENSOR_ONLY_FEATURES,
                   DatasetConfig,
                   DatasetGenerator,
                   FeatureExtractor,
                   RunFeatures,
                   generate_standard_dataset,
                   get_feature_set,
)
from .ml import (
                   CVResults,
                   HierarchicalClassifier,
                   ModelConfig,
                   ThermalClassifier,
                   compare_models,
                   create_model,
                   domain_shift_test,
                   evaluate_predictions,
                   group_cross_validate,
                   liner_generalization_test,
                   permutation_baseline,
                   plot_confusion_matrix_heatmap,
                   plot_feature_importances,
                   plot_roc_curves,
                   prepare_data,
                   print_confusion_matrix,
)
from .subjects import (
                   ALL_BENCHMARKS,
                   CONDITION_PARAMS,
                   BenchmarkProfile,
                   SubjectGenerationConfig,
                   VirtualSubjectGenerator,
                   get_benchmark,
                   list_benchmarks,
)
from .validation import (
                   compare_to_benchmark,
                   fit_to_benchmark,
                   run_all_validations,
                   run_benchmark_suite,
)

__version__ = "0.1.0"

__all__ = [
    # Core
    "ThermalParameters",
    "Geometry",
    "LinerSpec",
    "LINER_LIBRARY",
    "MATERIAL_PROPERTIES",
    "ActivityProfile",
    "DEFAULT_ACTIVITY",
    "SimulationResult",
    "ThermalState",
    "ThermalConductances",
    "simulate_subject",
    "compute_conductances",
    "ThermalSimulator",
    "SubjectSpec",
    "create_default_simulator",
    # Subjects
    "VirtualSubjectGenerator",
    "SubjectGenerationConfig",
    "CONDITION_PARAMS",
    "BenchmarkProfile",
    "ALL_BENCHMARKS",
    "get_benchmark",
    "list_benchmarks",
    # Data
    "DatasetGenerator",
    "DatasetConfig",
    "generate_standard_dataset",
    "FeatureExtractor",
    "RunFeatures",
    "get_feature_set",
    "SENSOR_ONLY_FEATURES",
    "BASIC_SENSOR_FEATURES",
    "EXTENDED_SENSOR_FEATURES",
    "ALL_FEATURES",
    "HIDDEN_PARAMS",
    "LINER_ONLY_FEATURES",
    # ML
    "ThermalClassifier",
    "HierarchicalClassifier",
    "ModelConfig",
    "CVResults",
    "create_model",
    "prepare_data",
    "group_cross_validate",
    "permutation_baseline",
    "compare_models",
    "evaluate_predictions",
    "print_confusion_matrix",
    "domain_shift_test",
    "liner_generalization_test",
    "plot_feature_importances",
    "plot_confusion_matrix_heatmap",
    "plot_roc_curves",
    # Validation
    "run_all_validations",
    "run_benchmark_suite",
    "compare_to_benchmark",
    "fit_to_benchmark",
]

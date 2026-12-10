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
    ThermalParameters,
    Geometry,
    LinerSpec,
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    DEFAULT_ACTIVITY,
    SimulationResult,
    ThermalState,
    ThermalConductances,
    simulate_subject,
    compute_conductances,
    ThermalSimulator,
    SubjectSpec,
    create_default_simulator,
)

from .subjects import (
    VirtualSubjectGenerator,
    SubjectGenerationConfig,
    CONDITION_PARAMS,
    BenchmarkProfile,
    ALL_BENCHMARKS,
    get_benchmark,
    list_benchmarks,
)

from .data import (
    DatasetGenerator,
    DatasetConfig,
    generate_standard_dataset,
    FeatureExtractor,
    RunFeatures,
    get_feature_set,
    SENSOR_ONLY_FEATURES,
    BASIC_SENSOR_FEATURES,
    EXTENDED_SENSOR_FEATURES,
    ALL_FEATURES,
    HIDDEN_PARAMS,
    LINER_ONLY_FEATURES,
)

from .ml import (
    ThermalClassifier,
    HierarchicalClassifier,
    ModelConfig,
    CVResults,
    create_model,
    prepare_data,
    group_cross_validate,
    permutation_baseline,
    compare_models,
    evaluate_predictions,
    print_confusion_matrix,
    domain_shift_test,
    liner_generalization_test,
    plot_feature_importances,
    plot_confusion_matrix_heatmap,
    plot_roc_curves,
)

from .validation import (
    run_all_validations,
    run_benchmark_suite,
    compare_to_benchmark,
    fit_to_benchmark,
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
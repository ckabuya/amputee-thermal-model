"""
ML package for pathology classification from thermal features.
"""

from .classifier import (
    ThermalClassifier,
    HierarchicalClassifier,
    ModelConfig,
    CVResults,
    create_model,
    prepare_data,
    group_cross_validate,
    permutation_baseline,
    compare_models,
)
from .evaluation import (
    evaluate_predictions,
    print_confusion_matrix,
    domain_shift_test,
    liner_generalization_test,
    plot_feature_importances,
    plot_confusion_matrix_heatmap,
    plot_roc_curves,
)

__all__ = [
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
]
"""
ML package for pathology classification from thermal features.
"""

from .classifier import (
                         CVResults,
                         HierarchicalClassifier,
                         ModelConfig,
                         ThermalClassifier,
                         compare_models,
                         create_model,
                         group_cross_validate,
                         permutation_baseline,
                         prepare_data,
)
from .evaluation import (
                         domain_shift_test,
                         evaluate_predictions,
                         liner_generalization_test,
                         plot_confusion_matrix_heatmap,
                         plot_feature_importances,
                         plot_roc_curves,
                         print_confusion_matrix,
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

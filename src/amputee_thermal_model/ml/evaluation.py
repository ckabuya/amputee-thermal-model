"""
Model evaluation utilities.

Provides functions for detailed model evaluation, confusion matrices,
and domain shift testing.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from sklearn.metrics import (
    confusion_matrix,
    classification_report,
    roc_auc_score,
    roc_curve,
)
import matplotlib.pyplot as plt
from pathlib import Path


def evaluate_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    class_names: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Comprehensive evaluation of predictions."""
    if class_names is None:
        class_names = sorted(np.unique(np.concatenate([y_true, y_pred])))

    cm = confusion_matrix(y_true, y_pred, labels=class_names)
    report = classification_report(y_true, y_pred, target_names=class_names, output_dict=True, zero_division=0)

    # Per-class accuracy
    per_class_acc = cm.diagonal() / cm.sum(axis=1)

    return {
        "confusion_matrix": cm,
        "class_names": class_names,
        "classification_report": report,
        "per_class_accuracy": dict(zip(class_names, per_class_acc)),
        "overall_accuracy": np.trace(cm) / np.sum(cm),
    }


def print_confusion_matrix(cm: np.ndarray, class_names: List[str]):
    """Pretty print confusion matrix."""
    print("\nConfusion Matrix:")
    print("True \\ Pred".ljust(15), end="")
    for name in class_names:
        print(f"{name[:12]:>12}", end="")
    print()

    for i, true_name in enumerate(class_names):
        print(f"{true_name[:14]:<15}", end="")
        for j in range(len(class_names)):
            print(f"{cm[i, j]:>12}", end="")
        print()


def domain_shift_test(
    features_df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = "condition",
    group_col: str = "subject_id",
    shift_col: str = "t_ambient_c",
    shift_values: Optional[List[float]] = None,
    model_config: Optional[Any] = None,
) -> pd.DataFrame:
    """
    Test model generalization across domain shift (e.g., unseen ambient temperature).

    Args:
        features_df: Feature DataFrame
        feature_cols: Feature column names
        target_col: Target column
        group_col: Group column for GroupKFold
        shift_col: Column to shift on (e.g., t_ambient_c)
        shift_values: Values to hold out as test (if None, use all unique values)
        model_config: ModelConfig for classifier

    Returns:
        DataFrame with accuracy for each held-out value
    """
    from .classifier import ThermalClassifier, ModelConfig, prepare_data, group_cross_validate

    if model_config is None:
        model_config = ModelConfig()

    if shift_values is None:
        shift_values = sorted(features_df[shift_col].unique())

    results = []
    for holdout_val in shift_values:
        # Train on all except holdout
        train_df = features_df[features_df[shift_col] != holdout_val]
        test_df = features_df[features_df[shift_col] == holdout_val]

        if len(train_df) == 0 or len(test_df) == 0:
            continue

        X_train, y_train, groups_train = prepare_data(train_df, feature_cols, target_col, group_col)
        X_test, y_test, _ = prepare_data(test_df, feature_cols, target_col, group_col)

        # Train
        clf = ThermalClassifier(model_config)
        clf.train_full(train_df, feature_cols)

        # Evaluate
        y_pred = clf.predict(test_df, feature_cols)
        acc = np.mean(y_pred == y_test)

        # Also do GroupKFold on training data for internal CV
        cv_results = group_cross_validate(X_train, y_train, groups_train, model_config)

        results.append({
            f"held_out_{shift_col}": holdout_val,
            "test_accuracy": acc,
            "train_cv_accuracy": cv_results.accuracy,
            "train_cv_std": cv_results.accuracy_std,
            "n_train": len(train_df),
            "n_test": len(test_df),
        })

    return pd.DataFrame(results)


def liner_generalization_test(
    features_df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = "condition",
    group_col: str = "subject_id",
    model_config: Optional[Any] = None,
) -> pd.DataFrame:
    """
    Test generalization across unseen liner types (hold-one-liner-out).
    """
    from .classifier import ThermalClassifier, ModelConfig, prepare_data, group_cross_validate

    if model_config is None:
        model_config = ModelConfig()

    liners = sorted(features_df["liner_type"].unique())
    results = []

    for holdout_liner in liners:
        train_df = features_df[features_df["liner_type"] != holdout_liner]
        test_df = features_df[features_df["liner_type"] == holdout_liner]

        if len(train_df) == 0 or len(test_df) == 0:
            continue

        X_train, y_train, groups_train = prepare_data(train_df, feature_cols, target_col, group_col)
        X_test, y_test, _ = prepare_data(test_df, feature_cols, target_col, group_col)

        clf = ThermalClassifier(model_config)
        clf.train_full(train_df, feature_cols)

        y_pred = clf.predict(test_df, feature_cols)
        acc = np.mean(y_pred == y_test)

        cv_results = group_cross_validate(X_train, y_train, groups_train, model_config)

        results.append({
            "held_out_liner": holdout_liner,
            "test_accuracy": acc,
            "train_cv_accuracy": cv_results.accuracy,
            "train_cv_std": cv_results.accuracy_std,
            "n_train": len(train_df),
            "n_test": len(test_df),
        })

    return pd.DataFrame(results)


def plot_feature_importances(
    feature_names: List[str],
    importances: np.ndarray,
    top_n: int = 15,
    save_path: Optional[str] = None,
):
    """Plot feature importances."""
    idx = np.argsort(importances)[::-1][:top_n]
    top_names = [feature_names[i] for i in idx]
    top_vals = importances[idx]

    plt.figure(figsize=(10, 6))
    plt.barh(range(len(top_names)), top_vals[::-1])
    plt.yticks(range(len(top_names)), top_names[::-1])
    plt.xlabel("Importance")
    plt.title(f"Top {top_n} Feature Importances")
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150)
    plt.show()


def plot_confusion_matrix_heatmap(
    cm: np.ndarray,
    class_names: List[str],
    save_path: Optional[str] = None,
    normalize: bool = True,
):
    """Plot confusion matrix as heatmap."""
    if normalize:
        cm_norm = cm.astype(float) / cm.sum(axis=1, keepdims=True)
        fmt = ".2f"
        vmax = 1.0
    else:
        cm_norm = cm
        fmt = "d"
        vmax = cm.max()

    plt.figure(figsize=(8, 6))
    im = plt.imshow(cm_norm, interpolation='nearest', cmap=plt.cm.Blues, vmin=0, vmax=vmax)
    plt.colorbar(im)
    plt.xticks(range(len(class_names)), class_names, rotation=45, ha='right')
    plt.yticks(range(len(class_names)), class_names)
    plt.xlabel("Predicted")
    plt.ylabel("True")
    plt.title("Confusion Matrix" + (" (Normalized)" if normalize else ""))

    # Annotate
    thresh = cm_norm.max() / 2.
    for i in range(len(class_names)):
        for j in range(len(class_names)):
            plt.text(j, i, format(cm_norm[i, j], fmt),
                     ha="center", va="center",
                     color="white" if cm_norm[i, j] > thresh else "black")

    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=150)
    plt.show()


def plot_roc_curves(
    y_true: np.ndarray,
    y_score: np.ndarray,
    class_names: List[str],
    save_path: Optional[str] = None,
):
    """Plot ROC curves for multiclass (one-vs-rest)."""
    from sklearn.preprocessing import label_binarize

    y_bin = label_binarize(y_true, classes=class_names)
    n_classes = len(class_names)

    plt.figure(figsize=(8, 6))
    for i in range(n_classes):
        fpr, tpr, _ = roc_curve(y_bin[:, i], y_score[:, i])
        auc = roc_auc_score(y_bin[:, i], y_score[:, i])
        plt.plot(fpr, tpr, label=f"{class_names[i]} (AUC={auc:.3f})")

    plt.plot([0, 1], [0, 1], 'k--', alpha=0.5)
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title("ROC Curves (One-vs-Rest)")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150)
    plt.show()
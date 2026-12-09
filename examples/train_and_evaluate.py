"""
Example: Train and evaluate classifiers on synthetic data.

Demonstrates training Random Forest and Gradient Boosting models,
cross-validation with GroupKFold, and model comparison.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

from amputee_thermal_model import (
    generate_standard_dataset,
    ThermalClassifier,
    ModelConfig,
    HierarchicalClassifier,
    compare_models,
    get_feature_set,
    domain_shift_test,
    liner_generalization_test,
    plot_feature_importances,
    plot_confusion_matrix_heatmap,
    evaluate_predictions,
    print_confusion_matrix,
)


def main():
    print("=" * 60)
    print("Train and Evaluate Classifiers Example")
    print("=" * 60)

    # Generate dataset (or load existing)
    print("\nGenerating dataset...")
    ts_df, feat_df = generate_standard_dataset(
        n_per_condition=12,  # 48 subjects total
        output_dir="./example_output/ml_data",
        seed=42,
    )

    print(f"Dataset: {len(feat_df)} runs, {feat_df['subject_id'].nunique()} subjects")

    # Get feature sets
    sensor_features = get_feature_set("sensor_only")
    all_features = get_feature_set("all")

    sensor_cols = [c for c in sensor_features if c in feat_df.columns]
    all_cols = [c for c in all_features if c in feat_df.columns]

    print(f"\nSensor-only features ({len(sensor_cols)}): {sensor_cols}")
    print(f"All features ({len(all_cols)}): {all_cols}")

    # Compare model types on sensor-only features
    print("\n" + "=" * 60)
    print("Model Comparison (Sensor-Only Features)")
    print("=" * 60)

    comparison = compare_models(feat_df, sensor_cols)
    print(comparison.to_string(index=False))

    # Detailed Random Forest training
    print("\n" + "=" * 60)
    print("Detailed Random Forest Training")
    print("=" * 60)

    rf_config = ModelConfig(model_type="rf", n_estimators=300, n_splits=6)
    rf_clf = ThermalClassifier(rf_config)
    rf_results = rf_clf.cross_validate(feat_df, sensor_cols)
    rf_clf.print_results()

    # Train on full data and save
    rf_clf.train_full(feat_df, sensor_cols)
    rf_clf.save("./example_output/models/rf_sensor_only")
    print("\nModel saved to ./example_output/models/rf_sensor_only")

    # Hierarchical classifier
    print("\n" + "=" * 60)
    print("Hierarchical Classifier (Two-Stage)")
    print("=" * 60)

    from amputee_thermal_model.ml.classifier import prepare_data
    X, y, groups = prepare_data(feat_df, sensor_cols)

    hier_config = ModelConfig(model_type="rf", n_estimators=200, n_splits=6)
    hier_clf = HierarchicalClassifier(
        stage1_config=hier_config,
        stage2a_config=hier_config,
        stage2b_config=hier_config,
        feature_cols=sensor_cols,
    )

    hier_results = hier_clf.cross_validate(X, y, groups)
    print(f"\nHierarchical CV Accuracy: {hier_results.accuracy:.4f} ± {hier_results.accuracy_std:.4f}")
    print(f"Macro F1: {hier_results.macro_f1:.4f}")

    print("\nPer-class metrics:")
    for cls in sorted(hier_results.per_class_precision.keys()):
        print(f"  {cls:25s} P={hier_results.per_class_precision[cls]:.4f} "
              f"R={hier_results.per_class_recall[cls]:.4f} "
              f"F1={hier_results.per_class_f1[cls]:.4f}")

    # Domain shift test
    print("\n" + "=" * 60)
    print("Domain Shift Test (Unseen 30°C)")
    print("=" * 60)

    shift_results = domain_shift_test(
        feat_df, sensor_cols,
        shift_col="t_ambient_c",
        shift_values=[30.0],
        model_config=rf_config,
    )
    print(shift_results.to_string(index=False))

    # Liner generalization test
    print("\n" + "=" * 60)
    print("Liner Generalization Test (Hold-One-Liner-Out)")
    print("=" * 60)

    liner_results = liner_generalization_test(
        feat_df, sensor_cols,
        model_config=rf_config,
    )
    print(liner_results.to_string(index=False))

    # Feature importance plot
    print("\n" + "=" * 60)
    print("Feature Importances")
    print("=" * 60)

    if rf_results.feature_importances is not None and rf_results.feature_names is not None:
        plot_feature_importances(
            rf_results.feature_names,
            rf_results.feature_importances,
            top_n=15,
            save_path="./example_output/feature_importance.png"
        )
        print("Feature importance plot saved")

    # Confusion matrix
    print("\n" + "=" * 60)
    print("Confusion Matrix (RF, Sensor-Only)")
    print("=" * 60)

    eval_results = evaluate_predictions(rf_results.y_true, rf_results.y_pred)
    print_confusion_matrix(eval_results["confusion_matrix"], eval_results["class_names"])

    plot_confusion_matrix_heatmap(
        eval_results["confusion_matrix"],
        eval_results["class_names"],
        save_path="./example_output/confusion_matrix.png",
        normalize=True,
    )
    print("Confusion matrix heatmap saved")

    # Test prediction on new data
    print("\n" + "=" * 60)
    print("Prediction on New Data")
    print("=" * 60)

    # Load saved model
    loaded_clf = ThermalClassifier.load("./example_output/models/rf_sensor_only")

    # Create test sample
    test_sample = feat_df.iloc[:5][sensor_cols].copy()
    predictions = loaded_clf.predict(test_sample)
    
    print("\nSample predictions:")
    for i, (idx, row) in enumerate(feat_df.iloc[:5].iterrows()):
        true_label = row["condition"]
        pred_label = predictions[i]
        print(f"  Subject {row['subject_id']}: True={true_label}, Pred={pred_label} {'✓' if true_label==pred_label else '✗'}")


if __name__ == "__main__":
    main()
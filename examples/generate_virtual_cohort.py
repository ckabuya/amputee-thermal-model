"""
Example: Generate virtual cohort and create synthetic dataset.

Demonstrates generating a cohort of virtual subjects, running simulations
across environmental conditions, and extracting features.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

from amputee_thermal_model import (
    VirtualSubjectGenerator,
    SubjectGenerationConfig,
    DatasetGenerator,
    DatasetConfig,
    ThermalSimulator,
    FeatureExtractor,
    get_feature_set,
    SENSOR_ONLY_FEATURES,
)


def main():
    print("=" * 60)
    print("Virtual Cohort Generation Example")
    print("=" * 60)

    # Create subject generator with custom config
    config = SubjectGenerationConfig(
        length_mean=0.14,
        length_std=0.015,
        r_muscle_out_mean=0.040,
        r_muscle_out_std=0.003,
        liner_weights={
            "silicone_standard": 0.4,
            "polyurethane_gel": 0.25,
            "tpe_cushion": 0.2,
            "pelite_foam_fabric": 0.15,
        },
    )

    gen = VirtualSubjectGenerator(config=config, seed=42)

    # Generate cohort
    print("\nGenerating virtual cohort...")
    subjects = gen.generate_cohort(
        n_per_condition=8,
        conditions=["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"],
    )

    print(f"Generated {len(subjects)} subjects")
    
    # Inspect cohort
    cohort_df = gen.generate_cohort_dataframe(subjects)
    print(f"\nCohort summary:")
    print(f"  Conditions: {cohort_df['condition'].value_counts().to_dict()}")
    print(f"  Liner types: {cohort_df['liner_type'].value_counts().to_dict()}")
    print(f"  Length range: {cohort_df['length_m'].min():.3f}-{cohort_df['length_m'].max():.3f} m")
    print(f"  Muscle radius range: {cohort_df['r_muscle_out_m'].min():.3f}-{cohort_df['r_muscle_out_m'].max():.3f} m")

    # Generate full dataset with environmental sweep
    print("\n" + "=" * 60)
    print("Generating Dataset with Environmental Sweep")
    print("=" * 60)

    data_config = DatasetConfig(
        n_per_condition=8,
        ambient_temps=[10.0, 20.0, 25.0, 30.0],
        humidities=[0.35, 0.60, 0.85],
        conditions=["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"],
        t_eval_points=100,  # Fewer points for speed
        activity_profile="rest_walk_rest",
        output_dir="./example_output/cohort_data",
    )

    data_gen = DatasetGenerator(config=data_config, seed=42)
    ts_df, feat_df = data_gen.generate()

    print(f"\nDataset generated:")
    print(f"  Time-series rows: {len(ts_df)}")
    print(f"  Feature rows: {len(feat_df)}")
    print(f"  Unique subjects: {feat_df['subject_id'].nunique()}")
    print(f"  Conditions: {feat_df['condition'].unique()}")

    # Generate feature sets
    print("\nGenerating feature sets...")
    feature_sets = data_gen.generate_all_feature_sets(feat_df)
    
    for name, df in feature_sets.items():
        print(f"  {name}: {len(df.columns)} columns, {len(df)} rows")

    # Analyze compact sensor features
    compact_df = feature_sets["sensor_only"]
    print(f"\nCompact sensor features shape: {compact_df.shape}")
    print(f"Features: {list(compact_df.columns)}")

    # Visualize feature distributions by condition
    fig, axes = plt.subplots(2, 3, figsize=(15, 10))
    axes = axes.flatten()

    key_features = ["delta_total_c", "walk_ramp_c_per_min", "mean_hotspot_diff_c", 
                    "rec_slope_c_per_min", "mean_skin_liner_grad_c", "loc_skin_liner_diff_mean"]

    for idx, feat in enumerate(key_features):
        if feat in compact_df.columns:
            ax = axes[idx]
            for cond in ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]:
                data = compact_df[compact_df["condition"] == cond][feat]
                ax.hist(data, bins=15, alpha=0.5, label=cond, density=True)
            ax.set_xlabel(feat)
            ax.set_ylabel('Density')
            ax.set_title(f'{feat} by Condition')
            ax.legend(fontsize=8)
            ax.grid(True, alpha=0.3)

    plt.tight_layout()
    output_dir = Path("./example_output")
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / "feature_distributions.png", dpi=150)
    print(f"\nFeature distributions plot saved to {output_dir / 'feature_distributions.png'}")

    # Show condition means
    print("\n--- Mean Features by Condition ---")
    for feat in key_features:
        if feat in compact_df.columns:
            means = compact_df.groupby("condition")[feat].mean()
            print(f"\n{feat}:")
            for cond, val in means.items():
                print(f"  {cond:25s}: {val:.4f}")

    # Demonstrate trajectory feature extraction
    print("\n" + "=" * 60)
    print("Trajectory Feature Extraction")
    print("=" * 60)

    # Simulate a few subjects for trajectory analysis
    import numpy as np
    sim = ThermalSimulator(t_eval=np.linspace(0, 35*60, 200))
    feature_extractor = FeatureExtractor()

    # Run a few simulations
    test_subjects = subjects[:4]
    results = sim.simulate_cohort(test_subjects)
    traj_features = feature_extractor.extract_batch(results, test_subjects)

    print(f"\nExtracted {len(traj_features)} trajectory feature rows")
    print(f"Trajectory features: {[c for c in traj_features.columns if 'walk' in c or 'rec' in c or 'hotspot' in c or 'grad' in c]}")

    # Show walk ramp vs recovery slope
    if "walk_ramp_c_per_min" in traj_features.columns and "rec_slope_c_per_min" in traj_features.columns:
        fig, ax = plt.subplots(figsize=(8, 6))
        for cond in ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]:
            data = traj_features[traj_features["condition"] == cond]
            ax.scatter(data["walk_ramp_c_per_min"], data["rec_slope_c_per_min"], 
                      label=cond, alpha=0.7, s=60)
        ax.set_xlabel('Walk Ramp Rate (°C/min)')
        ax.set_ylabel('Recovery Slope (°C/min)')
        ax.set_title('Walk vs Recovery Dynamics')
        ax.legend()
        ax.grid(True, alpha=0.3)
        ax.axhline(0, color='k', linestyle=':', alpha=0.3)
        ax.axvline(0, color='k', linestyle=':', alpha=0.3)
        plt.tight_layout()
        plt.savefig(output_dir / "trajectory_dynamics.png", dpi=150)
        print(f"Trajectory dynamics plot saved to {output_dir / 'trajectory_dynamics.png'}")


if __name__ == "__main__":
    main()
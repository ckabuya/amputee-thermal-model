"""
Example: Generate virtual cohort and create synthetic dataset.

Demonstrates generating a cohort of virtual subjects, running simulations
across environmental conditions, and extracting features.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from amputee_thermal_model import (
    DatasetConfig,
    DatasetGenerator,
    FeatureExtractor,
    SubjectGenerationConfig,
    ThermalSimulator,
    VirtualSubjectGenerator,
)


def main():
    print("=" * 60)
    print("Virtual cohort generation")
    print("=" * 60)
    print("\nGenerating virtual cohort...")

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
    subjects = gen.generate_cohort(
        n_per_condition=8,
        conditions=["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"],
    )

    # Inspect cohort
    cohort_df = gen.generate_cohort_dataframe(subjects)
    print(f"Generated {len(subjects)} subjects")
    print("\nCohort summary:")
    print(f"  Conditions: {cohort_df['condition'].value_counts().to_dict()}")
    print(f"  Liner types: {cohort_df['liner_type'].value_counts().to_dict()}")
    print(f"  Length range: {cohort_df['length_m'].min():.3f}-{cohort_df['length_m'].max():.3f} m")
    print(
        f"  Muscle radius range: {cohort_df['r_muscle_out_m'].min():.3f}-"
        f"{cohort_df['r_muscle_out_m'].max():.3f} m"
    )

    print("\n" + "=" * 60)
    print("Dataset with environmental sweep")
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
    print("\nDataset generated:")
    print(f"  Time-series rows: {len(ts_df)}")
    print(f"  Feature rows: {len(feat_df)}")
    print(f"  Unique subjects: {feat_df['subject_id'].nunique()}")
    print(f"  Conditions: {sorted(feat_df['condition'].unique())}")

    # Generate feature sets
    feature_sets = data_gen.generate_all_feature_sets(feat_df)

    print("\nFeature sets:")
    for name, df in feature_sets.items():
        print(f"  {name}: {len(df.columns)} columns, {len(df)} rows")

    # Analyze compact sensor features
    compact_df = feature_sets["sensor_only"]
    print(f"\nCompact sensor features shape: {compact_df.shape}")

    # Visualize feature distributions by condition
    # Use box plots for clearer comparison across conditions
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    axes = axes.flatten()

    key_features = [
        "delta_total_c",
        "walk_ramp_c_per_min",
        "mean_hotspot_diff_c",
        "rec_slope_c_per_min",
        "mean_skin_liner_grad_c",
        "loc_skin_liner_diff_mean",
    ]

    # Color palette for conditions
    cond_colors = {
        "healthy": "#2ecc71",
        "diabetic_vascular": "#3498db",
        "pre_ulcer_hotspot": "#f39c12",
        "ulcer_wound": "#e74c3c",
    }
    cond_order = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]

    for idx, feat in enumerate(key_features):
        if feat in compact_df.columns:
            ax = axes[idx]

            # Prepare data for box plot
            plot_data = [
                compact_df[compact_df["condition"] == cond][feat].values
                for cond in cond_order
                if cond in compact_df["condition"].values
            ]
            plot_labels = [cond for cond in cond_order if cond in compact_df["condition"].values]
            plot_colors = [cond_colors[cond] for cond in plot_labels]

            # Box plot with individual points
            bp = ax.boxplot(plot_data, patch_artist=True, showfliers=True, widths=0.6)
            ax.set_xticks(range(1, len(plot_labels) + 1))
            ax.set_xticklabels(plot_labels)

            for patch, color in zip(bp["boxes"], plot_colors, strict=False):
                patch.set_facecolor(color)
                patch.set_alpha(0.6)
            for median in bp["medians"]:
                median.set_color("black")
                median.set_linewidth(2)
            for flier in bp["fliers"]:
                flier.set_marker("o")
                flier.set_alpha(0.5)
                flier.set_markersize(4)

            ax.set_xlabel("Condition", fontsize=11)
            ax.set_ylabel(feat.replace("_", " ").title(), fontsize=11)
            ax.set_title(
                f'{feat.replace("_", " ").title()} by Condition', fontsize=12, fontweight="bold"
            )
            ax.grid(True, alpha=0.3, axis="y")
            ax.tick_params(axis="x", rotation=15)

    plt.tight_layout()
    output_dir = Path("./example_output")
    output_dir.mkdir(exist_ok=True)
    plt.savefig(output_dir / "feature_distributions.png", dpi=150, bbox_inches="tight")

    # Also create a violin plot version for comparison
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    axes = axes.flatten()

    for idx, feat in enumerate(key_features):
        if feat in compact_df.columns:
            ax = axes[idx]

            plot_data = [
                compact_df[compact_df["condition"] == cond][feat].values
                for cond in cond_order
                if cond in compact_df["condition"].values
            ]
            plot_labels = [cond for cond in cond_order if cond in compact_df["condition"].values]
            plot_colors = [cond_colors[cond] for cond in plot_labels]

            # Violin plot
            parts = ax.violinplot(plot_data, showmeans=True, showmedians=True, widths=0.8)

            for i, pc in enumerate(parts["bodies"]):
                pc.set_facecolor(plot_colors[i])
                pc.set_alpha(0.6)
                pc.set_edgecolor("black")
            if "cmeans" in parts:
                parts["cmeans"].set_color("black")
                parts["cmeans"].set_linewidth(2)
            if "cmedians" in parts:
                parts["cmedians"].set_color("black")
                parts["cmedians"].set_linewidth(1.5)

            ax.set_xticks(range(1, len(plot_labels) + 1))
            ax.set_xticklabels(plot_labels, rotation=15)
            ax.set_xlabel("Condition", fontsize=11)
            ax.set_ylabel(feat.replace("_", " ").title(), fontsize=11)
            ax.set_title(
                f'{feat.replace("_", " ").title()} by Condition (Violin)',
                fontsize=12,
                fontweight="bold",
            )
            ax.grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    plt.savefig(output_dir / "feature_distributions_violin.png", dpi=150, bbox_inches="tight")
    print(f"\nFeature distribution plots saved to {output_dir}")

    # Show condition means
    print("\n--- Mean features by condition ---")
    for feat in key_features:
        if feat in compact_df.columns:
            print(f"\n{feat}:")
            means = compact_df.groupby("condition")[feat].mean()
            for cond, val in means.items():
                print(f"  {cond:25s}: {val:.4f}")

    print("\n" + "=" * 60)
    print("Trajectory feature extraction")
    print("=" * 60)

    # Demonstrate trajectory feature extraction

    # Simulate a few subjects for trajectory analysis
    sim = ThermalSimulator(t_eval=np.linspace(0, 35 * 60, 200))
    feature_extractor = FeatureExtractor()

    # Run a few simulations
    test_subjects = subjects[:4]
    results = sim.simulate_cohort(test_subjects)
    # Pair by success, not by position: failed subjects are skipped.
    traj_features = feature_extractor.extract_batch(results, sim.successful_specs(test_subjects))
    print(f"\nExtracted {len(traj_features)} trajectory feature rows")
    if sim.failures:
        print(f"Failed simulations: {sim.failures}")

    # Show walk ramp vs recovery slope
    if (
        "walk_ramp_c_per_min" in traj_features.columns
        and "rec_slope_c_per_min" in traj_features.columns
    ):
        fig, ax = plt.subplots(figsize=(10, 8))

        cond_colors = {
            "healthy": "#2ecc71",
            "diabetic_vascular": "#3498db",
            "pre_ulcer_hotspot": "#f39c12",
            "ulcer_wound": "#e74c3c",
        }
        cond_order = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]

        for cond in cond_order:
            data = traj_features[traj_features["condition"] == cond]
            if len(data) > 0:
                ax.scatter(
                    data["walk_ramp_c_per_min"],
                    data["rec_slope_c_per_min"],
                    label=cond.replace("_", " ").title(),
                    color=cond_colors[cond],
                    alpha=0.8,
                    s=80,
                    edgecolors="black",
                    linewidth=0.5,
                )

        ax.set_xlabel("Walk Ramp Rate (°C/min)", fontsize=12)
        ax.set_ylabel("Recovery Slope (°C/min)", fontsize=12)
        ax.set_title("Walk vs Recovery Dynamics by Condition", fontsize=14, fontweight="bold")
        ax.legend(fontsize=11, framealpha=0.9, loc="best")
        ax.grid(True, alpha=0.3)
        ax.axhline(0, color="k", linestyle=":", alpha=0.5, linewidth=1)
        ax.axvline(0, color="k", linestyle=":", alpha=0.5, linewidth=1)

        # Add quadrant labels
        ax.annotate(
            "Fast Warm\nSlow Cool",
            xy=(0.95, 0.95),
            xycoords="axes fraction",
            ha="right",
            va="top",
            fontsize=10,
            alpha=0.5,
            color="gray",
        )
        ax.annotate(
            "Fast Warm\nFast Cool",
            xy=(0.95, 0.05),
            xycoords="axes fraction",
            ha="right",
            va="bottom",
            fontsize=10,
            alpha=0.5,
            color="gray",
        )
        ax.annotate(
            "Slow Warm\nSlow Cool",
            xy=(0.05, 0.95),
            xycoords="axes fraction",
            ha="left",
            va="top",
            fontsize=10,
            alpha=0.5,
            color="gray",
        )
        ax.annotate(
            "Slow Warm\nFast Cool",
            xy=(0.05, 0.05),
            xycoords="axes fraction",
            ha="left",
            va="bottom",
            fontsize=10,
            alpha=0.5,
            color="gray",
        )

        plt.tight_layout()
        plt.savefig(output_dir / "trajectory_dynamics.png", dpi=150, bbox_inches="tight")
        print(f"Trajectory dynamics plot saved to {output_dir / 'trajectory_dynamics.png'}")


if __name__ == "__main__":
    main()

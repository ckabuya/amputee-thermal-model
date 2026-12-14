"""
Example 3: Early Hotspot Detection & Wearable Sensor Placement

Answers: "Can wearable sensors realistically catch a pre-ulcer hotspot before skin
breakdown—and where do the sensors need to sit?"

Demonstrates:
- Simulates a silent pre-ulcer hotspot in diabetic/vascular residual limb
- Compares three hardware configurations:
  1. Skin-interface array (direct skin thermistors: intact vs. distal/localized site)
  2. Non-invasive outer-liner array (between liner and hard socket)
  3. Single-point sensor (no spatial differential)
- Proves why spatial differential sensing (localized - intact) is key to early detection
- Shows accuracy retention when moving sensors outside the liner
- Sweeps the per-session sensor offset (the largest sensor error source in the
  v0.2.0 P2.4 ablation) and re-scores the skin and liner arrays

Features are computed from measured channels through the sensor model
(``data.sensors.SensorModel``): the "skin" configuration reads the skin-liner
interface thermistors, and it also includes the liner features.

Generates: ./assets/demos/03_early_hotspot_sensor_placement.png
"""

from dataclasses import replace
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch
from sklearn.inspection import permutation_importance
from sklearn.metrics import auc, confusion_matrix, precision_recall_curve, roc_curve
from sklearn.model_selection import GroupKFold

from amputee_thermal_model import (
    EXTENDED_SENSOR_FEATURES,
    LINER_ONLY_FEATURES,
    FeatureExtractor,
    ModelConfig,
    ThermalClassifier,
    ThermalSimulator,
    VirtualSubjectGenerator,
)
from amputee_thermal_model.data.sensors import SensorModel

# Per-session offset SD levels for the noise sweep (°C); 0.15 is the default.
OFFSET_LEVELS = (0.0, 0.1, 0.15, 0.3, 0.5, 1.0)


def main():

    output_dir = Path("./assets/demos")
    output_dir.mkdir(parents=True, exist_ok=True)

    # ----------------------------------------------------------------------
    # 1. Generate virtual cohort with pre-ulcer hotspot condition
    # ----------------------------------------------------------------------

    vsg = VirtualSubjectGenerator(seed=42)

    # Generate subjects with pre-ulcer condition (diabetic + hotspot)
    subjects_pre_ulcer = vsg.generate_cohort(
        n_per_condition=20,  # Reduced for speed
        conditions=["diabetic_pre_ulcer"],
        t_ambient=25.0,
        rh=0.60,
    )

    # Also generate healthy controls
    subjects_healthy = vsg.generate_cohort(
        n_per_condition=20,  # Reduced for speed
        conditions=["healthy"],
        t_ambient=25.0,
        rh=0.60,
    )

    # Combine
    all_subjects = subjects_pre_ulcer + subjects_healthy

    # ----------------------------------------------------------------------
    # 2. Simulate all subjects
    # ----------------------------------------------------------------------
    sim = ThermalSimulator(t_eval=np.linspace(0, 35 * 60, 100))
    all_results = []

    for spec in all_subjects:
        result = sim.simulate(spec)
        result.subject_id = spec.subject_id
        result.condition = spec.condition
        all_results.append(result)

    # ----------------------------------------------------------------------
    # 3. Create features for different sensor configurations
    # ----------------------------------------------------------------------

    feature_extractor = FeatureExtractor()
    all_features = feature_extractor.extract_batch(all_results, all_subjects)

    # Add label column
    condition_map = {s.subject_id: s.condition for s in all_subjects}
    all_features["label"] = all_features["subject_id"].map(
        lambda x: 1 if condition_map.get(x) == "diabetic_pre_ulcer" else 0
    )

    # Configuration 1: Skin-interface array (full features including skin sensors)
    # Only features measurable by skin + liner sensors. The raw feature table also
    # holds ground-truth simulation parameters (hotspot_heat_w, perfusion_scale, ...)
    # which would leak the label, so they are deliberately excluded.
    skin_features = list(dict.fromkeys(EXTENDED_SENSOR_FEATURES + LINER_ONLY_FEATURES))
    df_skin = all_features[skin_features + ["label", "subject_id"]]

    # Configuration 2: Outer-liner array (liner surface sensors only)
    df_liner = all_features[LINER_ONLY_FEATURES + ["label", "subject_id"]]

    # Configuration 3: Single-point sensor (liner temp only, no spatial diff)
    single_features = [
        c
        for c in LINER_ONLY_FEATURES
        if "loc_diff" not in c.lower() and "loc_" not in c.lower() and "mean_liner" not in c.lower()
    ]
    df_single = all_features[single_features + ["label", "subject_id"]]

    # ----------------------------------------------------------------------
    # 4. Train and evaluate classifiers
    # ----------------------------------------------------------------------

    def oof_probability(df, config):
        """Subject-grouped out-of-fold probability of the pre-ulcer class."""
        X = df.drop(columns=["label", "subject_id"])
        feature_cols = X.columns.tolist()
        oof = np.zeros(len(df))
        for train_idx, test_idx in GroupKFold(n_splits=config.n_splits).split(
            X, df["label"], df["subject_id"]
        ):
            fold_clf = ThermalClassifier(model_config=config)
            fold_clf.train_full(
                df.iloc[train_idx],
                feature_cols=feature_cols,
                target_col="label",
                group_col="subject_id",
            )
            oof[test_idx] = fold_clf.predict_proba(df.iloc[test_idx])[:, 1]
        return oof

    def evaluate_config(df, config_name):
        """Train and evaluate a single configuration."""
        X = df.drop(columns=["label", "subject_id"])
        y = df["label"]
        groups = df["subject_id"]

        feature_cols = X.columns.tolist()
        config = ModelConfig(model_type="histgb", n_splits=3)
        clf = ThermalClassifier(model_config=config)
        cv_results = clf.cross_validate(
            df, feature_cols=feature_cols, target_col="label", group_col="subject_id"
        )

        # Out-of-fold probabilities (subject-grouped) for honest ROC/PR/confusion
        oof_prob = oof_probability(df, config)

        # Train on full data (used for feature importance)
        clf.train_full(df, feature_cols=feature_cols, target_col="label", group_col="subject_id")

        return {
            "oof_prob": oof_prob,
            "config": config_name,
            "clf": clf,
            "cv_results": cv_results,
            "X": X,
            "y": y,
            "groups": groups,
        }

    results_skin = evaluate_config(df_skin, "Skin-Interface Array")
    results_liner = evaluate_config(df_liner, "Outer-Liner Array")
    results_single = evaluate_config(df_single, "Single-Point Sensor")

    # ----------------------------------------------------------------------
    # 5. Generate ROC/PR curves
    # ----------------------------------------------------------------------

    def get_roc_pr_data(eval_result):
        """Get ROC and PR curve data from trained model."""
        eval_result["clf"]
        eval_result["X"]
        y = eval_result["y"]
        eval_result["groups"]

        # Out-of-fold predictions (each subject scored by a model that never saw it)
        y_prob = eval_result["oof_prob"]

        fpr, tpr, _ = roc_curve(y, y_prob)
        prec, rec, _ = precision_recall_curve(y, y_prob)

        roc_auc = auc(fpr, tpr)
        pr_auc = auc(rec, prec)

        return fpr, tpr, roc_auc, prec, rec, pr_auc

    fpr_skin, tpr_skin, auc_skin, prec_skin, rec_skin, pr_auc_skin = get_roc_pr_data(results_skin)
    fpr_liner, tpr_liner, auc_liner, prec_liner, rec_liner, pr_auc_liner = get_roc_pr_data(
        results_liner
    )
    fpr_single, tpr_single, auc_single, prec_single, rec_single, pr_auc_single = get_roc_pr_data(
        results_single
    )

    # ----------------------------------------------------------------------
    # 6. Confusion matrices at optimal threshold
    # ----------------------------------------------------------------------

    def get_confusion_at_threshold(eval_result, threshold=0.5):
        eval_result["clf"]
        eval_result["X"]
        y = eval_result["y"]
        y_pred = (eval_result["oof_prob"] >= threshold).astype(int)
        return confusion_matrix(y, y_pred, labels=[0, 1])

    cm_skin = get_confusion_at_threshold(results_skin)
    cm_liner = get_confusion_at_threshold(results_liner)
    cm_single = get_confusion_at_threshold(results_single)

    # ----------------------------------------------------------------------
    # 7. Feature importance analysis
    # ----------------------------------------------------------------------

    # HistGradientBoosting has no feature_importances_; use permutation importance.
    # It is computed on the held-out fold of each subject-grouped split: on the
    # training rows the boosted trees fit 40 subjects perfectly, so permuting any
    # one of the many redundant features leaves the AUC at 1 and every
    # importance at 0.
    X_skin, y_skin = results_skin["X"], results_skin["y"]
    fold_importances = []
    cv_config = ModelConfig(model_type="histgb", n_splits=3)
    for train_idx, test_idx in GroupKFold(n_splits=cv_config.n_splits).split(
        X_skin, y_skin, results_skin["groups"]
    ):
        fold_clf = ThermalClassifier(model_config=cv_config)
        fold_clf.train_full(
            df_skin.iloc[train_idx],
            feature_cols=X_skin.columns.tolist(),
            target_col="label",
            group_col="subject_id",
        )
        perm = permutation_importance(
            fold_clf.model,
            X_skin.values[test_idx],
            y_skin.values[test_idx],
            n_repeats=10,
            random_state=42,
            scoring="roc_auc",
        )
        fold_importances.append(perm.importances_mean)
    feature_importance = np.mean(fold_importances, axis=0)
    feature_names = results_skin["X"].columns.tolist()

    # Top 10 features
    idx = np.argsort(feature_importance)[::-1][:10]
    top_features = [(feature_names[i], feature_importance[i]) for i in idx]

    def sensor_of(feature):
        """Which measured channel a feature comes from."""
        if feature in ("t_ambient_c", "rh"):
            return "environment"
        if "skin_liner" in feature:
            return "interface-liner"
        if feature.startswith("liner") or "liner_loc" in feature:
            return "liner"
        return "interface"

    # ----------------------------------------------------------------------
    # 7b. Sensor-noise sweep: re-extract features through the sensor model
    #     with a larger or smaller per-session offset, then re-score.
    # ----------------------------------------------------------------------
    noise_config = ModelConfig(model_type="histgb", n_splits=3)
    noise_auc = {"skin": [], "liner": []}
    for offset_sd in OFFSET_LEVELS:
        extractor = FeatureExtractor(sensor_model=replace(SensorModel(), offset_sd=offset_sd))
        feats = extractor.extract_batch(all_results, all_subjects)
        feats["label"] = feats["subject_id"].map(
            lambda x: 1 if condition_map.get(x) == "diabetic_pre_ulcer" else 0
        )
        for name, cols in (("skin", skin_features), ("liner", LINER_ONLY_FEATURES)):
            df_n = feats[cols + ["label", "subject_id"]]
            fpr_n, tpr_n, _ = roc_curve(df_n["label"], oof_probability(df_n, noise_config))
            noise_auc[name].append(auc(fpr_n, tpr_n))

    # ----------------------------------------------------------------------
    # 8. Time-series example: hotspot evolution
    # ----------------------------------------------------------------------

    # Find a pre-ulcer subject with clear hotspot
    pre_ulcer_results = [r for r in all_results if r.condition == "diabetic_pre_ulcer"]
    example_result = max(
        pre_ulcer_results,
        key=lambda r: np.max(r.T_skin_localized - r.T_skin_intact),
    )

    # ----------------------------------------------------------------------
    # 9. Plot everything
    # ----------------------------------------------------------------------

    fig = plt.figure(figsize=(19, 15))
    # Column 3 is an empty gutter between the left and right panels so the
    # twin 'Activity' axis on the left never collides with the right panel's y-label.
    L, R = slice(0, 3), slice(4, 7)
    gs = fig.add_gridspec(4, 7, width_ratios=[1, 1, 1, 0.45, 1, 1, 1], hspace=0.6, wspace=0.6)

    colors = {
        "skin": "#e74c3c",
        "liner": "#3498db",
        "single": "#95a5a6",
        "healthy": "#2ecc71",
        "pre_ulcer": "#e74c3c",
    }

    # --- Subplot 1: ROC Curves ---
    ax1 = fig.add_subplot(gs[0, L])
    ax1.plot(
        fpr_skin,
        tpr_skin,
        color=colors["skin"],
        linewidth=2.5,
        label=f"Skin-Interface Array (AUC={auc_skin:.3f})",
    )
    ax1.plot(
        fpr_liner,
        tpr_liner,
        color=colors["liner"],
        linewidth=2.5,
        label=f"Outer-Liner Array (AUC={auc_liner:.3f})",
    )
    ax1.plot(
        fpr_single,
        tpr_single,
        color=colors["single"],
        linewidth=2.5,
        label=f"Single-Point Sensor (AUC={auc_single:.3f})",
    )
    ax1.plot([0, 1], [0, 1], "k--", alpha=0.4, label="Random")
    ax1.set_xlabel("False Positive Rate", fontsize=11)
    ax1.set_ylabel("True Positive Rate", fontsize=11)
    ax1.set_title("ROC Curves: Sensor Configuration Comparison", fontsize=12, fontweight="bold")
    ax1.legend(fontsize=9, loc="lower right")
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim([0, 1])
    ax1.set_ylim([0, 1])

    # --- Subplot 2: Precision-Recall Curves ---
    ax2 = fig.add_subplot(gs[0, R])
    ax2.plot(
        rec_skin,
        prec_skin,
        color=colors["skin"],
        linewidth=2.5,
        label=f"Skin-Interface (PR-AUC={pr_auc_skin:.3f})",
    )
    ax2.plot(
        rec_liner,
        prec_liner,
        color=colors["liner"],
        linewidth=2.5,
        label=f"Outer-Liner (PR-AUC={pr_auc_liner:.3f})",
    )
    ax2.plot(
        rec_single,
        prec_single,
        color=colors["single"],
        linewidth=2.5,
        label=f"Single-Point (PR-AUC={pr_auc_single:.3f})",
    )
    ax2.set_xlabel("Recall", fontsize=11)
    ax2.set_ylabel("Precision", fontsize=11)
    ax2.set_title("Precision-Recall Curves", fontsize=12, fontweight="bold")
    ax2.legend(fontsize=9, loc="lower left")
    ax2.grid(True, alpha=0.3)
    ax2.set_xlim([0, 1])
    ax2.set_ylim([0, 1])

    # --- Subplot 3-5: Confusion Matrices ---
    cms = [cm_skin, cm_liner, cm_single]
    titles = ["Skin-Interface", "Outer-Liner", "Single-Point"]

    for i, (cm, title) in enumerate(zip(cms, titles, strict=False)):
        ax = fig.add_subplot(gs[1, 4 + i])
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=np.max(cms))
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Pred:\nHealthy", "Pred:\nPre-Ulcer"], fontsize=8)
        ax.set_yticklabels(
            ["True:\nHealthy", "True:\nPre-Ulcer"] if i == 0 else ["", ""], fontsize=8
        )
        ax.set_title(f"{title}\nConfusion Matrix", fontsize=11, fontweight="bold")
        # Annotate
        for r in range(2):
            for c in range(2):
                ax.text(
                    c,
                    r,
                    str(cm[r, c]),
                    ha="center",
                    va="center",
                    fontsize=14,
                    fontweight="bold",
                    color="white" if cm[r, c] > cm.max() / 2 else "black",
                )

    # --- Subplot 6: Feature Importance ---
    ax4 = fig.add_subplot(gs[1, L])
    feat_names = [f[0] for f in top_features]
    feat_vals = [f[1] for f in top_features]
    y_pos = np.arange(len(feat_names))
    channel_colors = {
        "interface": colors["skin"],
        "liner": colors["liner"],
        "interface-liner": "#8e44ad",
        "environment": "gray",
    }
    feat_channels = [sensor_of(n) for n in feat_names]
    ax4.barh(y_pos, feat_vals, color=[channel_colors[c] for c in feat_channels], alpha=0.8)
    ax4.set_yticks(y_pos)
    ax4.set_yticklabels(feat_names, fontsize=10)
    ax4.invert_yaxis()
    ax4.set_xlabel("Held-out permutation importance (ROC-AUC drop)", fontsize=11)
    ax4.set_title(
        "Top 10 Features: Skin-Interface Array\n(interface and liner sensors)",
        fontsize=12,
        fontweight="bold",
    )
    ax4.legend(
        handles=[
            Patch(color=channel_colors[c], alpha=0.8, label=f"{c} sensor")
            for c in channel_colors
            if c in feat_channels
        ],
        fontsize=9,
        loc="lower right",
    )
    ax4.grid(True, alpha=0.3, axis="x")

    # --- Subplot 7: Time-series - Hotspot evolution ---
    ax5 = fig.add_subplot(gs[2, L])
    res = example_result
    ax5.plot(
        res.time_min,
        res.T_skin_intact,
        label="Skin (Intact Site)",
        color=colors["skin"],
        linewidth=2,
    )
    ax5.plot(
        res.time_min,
        res.T_skin_localized,
        label="Skin (Hotspot Site)",
        color="#c0392b",
        linewidth=2,
        linestyle="--",
    )
    ax5.plot(
        res.time_min,
        res.T_liner_intact,
        label="Liner (Intact Site)",
        color=colors["liner"],
        linewidth=1.5,
    )
    ax5.plot(
        res.time_min,
        res.T_liner_localized,
        label="Liner (Hotspot Site)",
        color="#2980b9",
        linewidth=1.5,
        linestyle="--",
    )
    ax5.plot(
        res.time_min,
        res.T_muscle,
        label="Muscle",
        color=colors["healthy"],
        linewidth=1.5,
        alpha=0.7,
    )

    # Activity overlay
    ax5_twin = ax5.twinx()
    ax5_twin.plot(res.time_min, res.activity, "k:", alpha=0.5, linewidth=2, label="Activity")
    ax5_twin.set_ylabel("Activity", color="k", fontsize=10)
    ax5_twin.set_ylim(-0.1, 1.1)

    ax5.set_xlabel("Time (min)", fontsize=11)
    ax5.set_ylabel("Temperature (degC)", fontsize=11)
    ax5.set_title(
        "Pre-Ulcer Hotspot Evolution: Silent Thermal Signature", fontsize=12, fontweight="bold"
    )
    ax5.legend(fontsize=9, loc="upper left", ncol=2)
    ax5.grid(True, alpha=0.3)
    ax5.set_ylim(30, 39)

    # Highlight the differential
    diff = res.T_skin_localized - res.T_skin_intact
    ax5.fill_between(
        res.time_min,
        res.T_skin_intact,
        res.T_skin_localized,
        alpha=0.2,
        color="red",
        label="Hotspot Differential",
    )

    # Annotate peak differential
    peak_diff_idx = np.argmax(diff)
    ax5.annotate(
        f"Peak dT = {diff[peak_diff_idx]:.2f}degC",
        xy=(res.time_min[peak_diff_idx], res.T_skin_localized[peak_diff_idx]),
        xytext=(res.time_min[peak_diff_idx] + 3, res.T_skin_localized[peak_diff_idx] + 2.2),
        arrowprops={"arrowstyle": "->", "color": "red"},
        fontsize=11,
        fontweight="bold",
        color="red",
    )

    # --- Subplot 8: Spatial differential comparison ---
    ax6 = fig.add_subplot(gs[2, R])
    # Compute spatial differentials for all subjects
    skin_diffs_pre = []
    skin_diffs_healthy = []
    liner_diffs_pre = []
    liner_diffs_healthy = []

    for r in all_results:
        skin_diff = r.T_skin_localized - r.T_skin_intact
        liner_diff = r.T_liner_localized - r.T_liner_intact
        max_skin = np.max(skin_diff)
        max_liner = np.max(liner_diff)

        if r.condition == "diabetic_pre_ulcer":
            skin_diffs_pre.append(max_skin)
            liner_diffs_pre.append(max_liner)
        else:
            skin_diffs_healthy.append(max_skin)
            liner_diffs_healthy.append(max_liner)

    bp_data = [skin_diffs_healthy, skin_diffs_pre, liner_diffs_healthy, liner_diffs_pre]
    bp_labels = [
        "Skin dT\n(Healthy)",
        "Skin dT\n(Pre-Ulcer)",
        "Liner dT\n(Healthy)",
        "Liner dT\n(Pre-Ulcer)",
    ]

    bp = ax6.boxplot(bp_data, tick_labels=bp_labels, patch_artist=True, widths=0.6)
    colors_box = [colors["healthy"], colors["pre_ulcer"], colors["healthy"], colors["pre_ulcer"]]
    for patch, color in zip(bp["boxes"], colors_box, strict=False):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)

    ax6.set_ylabel("Max Spatial dT (degC)", fontsize=11)
    ax6.set_title("Spatial Differential: Skin vs Liner Sensors", fontsize=12, fontweight="bold")
    ax6.grid(True, alpha=0.3, axis="y")
    ax6.axhline(
        y=0.5, color="orange", linestyle="--", alpha=0.7, label="Detection threshold (0.5degC)"
    )
    ax6.legend(fontsize=9)

    # --- Subplot 9: Accuracy vs Sensor Noise ---
    ax7 = fig.add_subplot(gs[3, L])

    noise_levels = np.array(OFFSET_LEVELS)
    skin_auc_noise = noise_auc["skin"]
    liner_auc_noise = noise_auc["liner"]

    ax7.plot(
        noise_levels,
        skin_auc_noise,
        "o-",
        color=colors["skin"],
        linewidth=2.5,
        label="Skin-Interface Array",
        markersize=8,
    )
    ax7.plot(
        noise_levels,
        liner_auc_noise,
        "s-",
        color=colors["liner"],
        linewidth=2.5,
        label="Outer-Liner Array",
        markersize=8,
    )
    ax7.axhline(y=0.5, color="k", linestyle=":", alpha=0.4, label="Random")
    ax7.axvline(x=SensorModel().offset_sd, color="gray", linestyle="--", alpha=0.6,
                label="Default sensor model")  # fmt: skip
    ax7.set_xlabel(
        "Per-session sensor offset SD (degC)\n(white noise, drift, quantisation at defaults)",
        fontsize=11,
    )
    ax7.set_ylabel("Out-of-fold ROC-AUC", fontsize=11)
    ax7.set_title("Robustness to Sensor Offset", fontsize=12, fontweight="bold")
    ax7.legend(fontsize=9)
    ax7.grid(True, alpha=0.3)
    ax7.set_ylim([0.4, 1.05])

    # --- Subplot 10: Summary metrics table ---
    ax8 = fig.add_subplot(gs[3, R])
    ax8.axis("off")

    summary_data = [
        ["Configuration", "ROC-AUC", "PR-AUC", "Sensitivity", "Specificity", "Key Advantage"],
        [
            "Skin-Interface Array",
            f"{auc_skin:.3f}",
            f"{pr_auc_skin:.3f}",
            f"{cm_skin[1,1]/(cm_skin[1,1]+cm_skin[1,0]):.2f}",
            f"{cm_skin[0,0]/(cm_skin[0,0]+cm_skin[0,1]):.2f}",
            "Direct skin contact;\nhighest spatial fidelity",
        ],
        [
            "Outer-Liner Array",
            f"{auc_liner:.3f}",
            f"{pr_auc_liner:.3f}",
            f"{cm_liner[1,1]/(cm_liner[1,1]+cm_liner[1,0]):.2f}",
            f"{cm_liner[0,0]/(cm_liner[0,0]+cm_liner[0,1]):.2f}",
            "Non-invasive;\nclinically practical",
        ],
        [
            "Single-Point Sensor",
            f"{auc_single:.3f}",
            f"{pr_auc_single:.3f}",
            f"{cm_single[1,1]/(cm_single[1,1]+cm_single[1,0]):.2f}",
            f"{cm_single[0,0]/(cm_single[0,0]+cm_single[0,1]):.2f}",
            "Low cost; misses spatial\ndifferential",
        ],
    ]

    table = ax8.table(
        cellText=summary_data,
        loc="center",
        cellLoc="center",
        colWidths=[0.24, 0.1, 0.1, 0.13, 0.13, 0.3],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1.0, 2.8)

    for i in range(6):
        table[(0, i)].set_facecolor("#34495e")
        table[(0, i)].set_text_props(weight="bold", color="white")
    for i in range(1, 4):
        for j in range(6):
            if j == 0:
                table[(i, j)].set_facecolor("#ecf0f1")
                table[(i, j)].set_text_props(weight="bold")
            elif j <= 4:
                table[(i, j)].set_facecolor("#f8f9fa")

    ax8.set_title(
        "Quantitative Sensor Configuration Comparison", fontsize=12, fontweight="bold", pad=20
    )

    # Overall title
    fig.suptitle(
        "Early Hotspot Detection & Sensor Placement Strategy\n"
        "Diabetic/Vascular Pre-Ulcer: Can Wearables Catch Silent Thermal Injury?",
        fontsize=15,
        fontweight="bold",
        y=0.98,
    )

    # Save
    fig.savefig(output_dir / "03_early_hotspot_sensor_placement.png", dpi=200, bbox_inches="tight")

    # ----------------------------------------------------------------------
    # 10. Print summary
    # ----------------------------------------------------------------------
    print("=" * 60)
    print("Early hotspot detection and sensor placement")
    print("=" * 60)
    print(f"Subjects: {len(all_subjects)} ({len(subjects_pre_ulcer)} pre-ulcer, "
          f"{len(subjects_healthy)} healthy); subject-grouped 3-fold CV")  # fmt: skip
    rows = (
        ("Skin-interface array", auc_skin, pr_auc_skin, cm_skin),
        ("Outer-liner array", auc_liner, pr_auc_liner, cm_liner),
        ("Single-point sensor", auc_single, pr_auc_single, cm_single),
    )
    for name, roc_auc, pr_auc, cm in rows:
        sens_ = cm[1, 1] / max(cm[1, 1] + cm[1, 0], 1)
        spec_ = cm[0, 0] / max(cm[0, 0] + cm[0, 1], 1)
        print(f"  {name:22s} ROC-AUC {roc_auc:.3f}  PR-AUC {pr_auc:.3f}  "
              f"sensitivity {sens_:.2f}  specificity {spec_:.2f}")  # fmt: skip
    print("\nTop features (skin-interface array):")
    for name, val in top_features:
        print(f"  {name:30s} {val:+.4f}  [{sensor_of(name)}]")
    print("\nOut-of-fold ROC-AUC against per-session offset SD:")
    for i, sd in enumerate(OFFSET_LEVELS):
        print(
            f"  {sd:4.2f} degC: skin {noise_auc['skin'][i]:.3f}  liner {noise_auc['liner'][i]:.3f}"
        )
    print(f"\nFigure saved to {output_dir / '03_early_hotspot_sensor_placement.png'}")


if __name__ == "__main__":
    main()

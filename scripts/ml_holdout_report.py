"""ML benchmark under realistic sensors and leakage-free holdouts (v0.2.0 P2.4).

Simulates one cohort per prior setting, then extracts features under four
observation settings, adding one change at a time:

  A  legacy      skin node, ideal sensors, P1.2 priors (behaviour before P2.4)
  B  interface   interface temperature, ideal sensors, P1.2 priors
  C  + sensors   interface temperature, SensorModel(), P1.2 priors
  D  + overlap   interface temperature, SensorModel(), overlapping priors (default)
  E  + zeroing   D with a 2-min pre-donning zeroing (roadmap 4.2 Z1, opt-in;
                 docs/hypotheses/Z1_predonning_zeroing.md)

For each setting and feature set it reports:
- GroupKFold accuracy and a subject-label permutation p-value;
- the climate holdout with and without the test subjects in training;
- the liner holdout.

Usage:
    python scripts/ml_holdout_report.py [--n 8] [--perms 39] [--json out.json]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import time

import numpy as np
import pandas as pd

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set
from amputee_thermal_model.data.sensors import SensorModel
from amputee_thermal_model.ml.classifier import (
    ModelConfig,
    group_cross_validate,
    permutation_baseline,
    prepare_data,
)
from amputee_thermal_model.ml.evaluation import domain_shift_test, liner_generalization_test
from amputee_thermal_model.subjects.generator import (
    SubjectGenerationConfig,
    VirtualSubjectGenerator,
)

AMBIENTS = [10.0, 20.0, 25.0, 30.0]
HUMIDITIES = [0.35, 0.60, 0.85]
CONDITIONS = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]

SETTINGS = {
    "A_legacy": {"signal": "skin", "sensor": SensorModel.ideal(), "benign_sd": 0.0},
    "B_interface": {"signal": "interface", "sensor": SensorModel.ideal(), "benign_sd": 0.0},
    "C_sensors": {"signal": "interface", "sensor": SensorModel(), "benign_sd": 0.0},
    "D_overlap": {"signal": "interface", "sensor": SensorModel(), "benign_sd": 0.25},
    "E_zeroing": {
        "signal": "interface",
        "sensor": SensorModel(zeroing_window_min=2.0),
        "benign_sd": 0.25,
    },
}


def simulate(n: int, benign_sd: float, seed: int):
    gen = VirtualSubjectGenerator(
        config=SubjectGenerationConfig(benign_loc_perfusion_sd=benign_sd), seed=seed
    )
    sim = create_default_simulator(t_eval_points=200)
    runs = []
    for subj in gen.generate_cohort(n_per_condition=n, conditions=CONDITIONS):
        for t_amb in AMBIENTS:
            for rh in HUMIDITIES:
                params = dataclasses.replace(subj.params, t_ambient=t_amb, rh=rh)
                spec = SubjectSpec(
                    subj.subject_id, subj.condition, subj.geometry, subj.liner, params
                )
                runs.append((sim.simulate(spec), spec))
    return runs


def evaluate(df: pd.DataFrame, cols: list[str], perms: int) -> dict:
    cfg = ModelConfig(model_type="rf", n_splits=6, n_estimators=200)
    X, y, g = prepare_data(df, cols)
    cv = group_cross_validate(X, y, g, cfg)
    pm, _, ps = permutation_baseline(X, y, g, cfg, n_permutations=perms, return_scores=True)
    p = (1 + int(np.sum(ps >= cv.accuracy))) / (perms + 1)
    strict = domain_shift_test(df, cols, model_config=cfg, exclude_test_subjects=True)
    leaky = domain_shift_test(df, cols, model_config=cfg, exclude_test_subjects=False)
    liner = liner_generalization_test(df, cols, model_config=cfg)
    return {
        "group_cv_accuracy": cv.accuracy,
        "group_cv_std": cv.accuracy_std,
        "macro_f1": cv.macro_f1,
        "per_class_recall": {k: float(v) for k, v in cv.per_class_recall.items()},
        "permutation_mean": pm,
        "permutation_p": p,
        "climate_holdout_subject_and_climate": dict(
            zip(strict.iloc[:, 0].tolist(), strict["test_accuracy"].tolist(), strict=True)
        ),
        "climate_holdout_climate_only_legacy": dict(
            zip(leaky.iloc[:, 0].tolist(), leaky["test_accuracy"].tolist(), strict=True)
        ),
        "liner_holdout": dict(
            zip(liner["held_out_liner"].tolist(), liner["test_accuracy"].tolist(), strict=True)
        ),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8, help="subjects per condition")
    ap.add_argument("--perms", type=int, default=39)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--json")
    a = ap.parse_args()

    t0 = time.time()
    cohorts = {sd: simulate(a.n, sd, a.seed) for sd in {s["benign_sd"] for s in SETTINGS.values()}}
    out = {
        "settings": {
            "n_per_condition": a.n,
            "ambients": AMBIENTS,
            "humidities": HUMIDITIES,
            "permutations": a.perms,
            "seed": a.seed,
            "sensor_model": dataclasses.asdict(SensorModel()),
            "model": "random forest, 200 trees, GroupKFold(6)",
        },
        "results": {},
    }
    for name, s in SETTINGS.items():
        fx = FeatureExtractor(signal=s["signal"], sensor_model=s["sensor"], seed=a.seed)
        runs = cohorts[s["benign_sd"]]
        df = fx.extract_batch([r for r, _ in runs], [sp for _, sp in runs])
        healthy = df[df.condition == "healthy"]
        out["results"][name] = {
            "healthy_mean_hotspot_sd_c": float(healthy["mean_hotspot_diff_c"].std()),
            "healthy_mean_hotspot_abs_mean_c": float(healthy["mean_hotspot_diff_c"].abs().mean()),
        }
        for fs in ("sensor_only", "liner_only"):
            cols = [c for c in get_feature_set(fs) if c in df.columns]
            r = evaluate(df, cols, a.perms)
            out["results"][name][fs] = r
            strict = np.mean(list(r["climate_holdout_subject_and_climate"].values()))
            leaky = np.mean(list(r["climate_holdout_climate_only_legacy"].values()))
            print(
                f"{name:12s} {fs:12s} CV {r['group_cv_accuracy']:.3f} "
                f"(perm {r['permutation_mean']:.3f}, p={r['permutation_p']:.3f})  "
                f"climate holdout {strict:.3f} (climate-only {leaky:.3f})  "
                f"liner {np.mean(list(r['liner_holdout'].values())):.3f}",
                flush=True,
            )
    out["runtime_s"] = time.time() - t0
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, default=float)


if __name__ == "__main__":
    main()

"""Z1: pre-donning zeroing of in-socket sensors (roadmap 4.2, #89).

Runs the settings fixed in docs/hypotheses/Z1_predonning_zeroing.md on the
cohort and evaluation of scripts/ml_holdout_report.py (row D):

  D    SensorModel(), sensor_only features (baseline)
  Z0   offset_sd = 0 (ceiling)
  Z2   + zeroing, 2-min window, isothermal bench
  Z5   + zeroing, 5-min window
  Z2g  Z2 with bench gradient SD 0.1 °C (sensitivity)
  F    SensorModel(), offset-invariant features only

Each setting runs with sensor seeds 42, 43 and 44; the permutation test runs
for seed 42 only. D and Z2 are repeated on the sourced basis (seed 42).
Provisional: re-run unchanged on the frozen baseline at roadmap 4.1.

Usage:
    python scripts/z1_predonning_zeroing.py [--n 8] [--perms 39] [--json out.json]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ml_holdout_report import AMBIENTS, CONDITIONS, HUMIDITIES  # noqa: E402

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator  # noqa: E402
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set  # noqa: E402
from amputee_thermal_model.data.sensors import SensorModel  # noqa: E402
from amputee_thermal_model.ml.classifier import (  # noqa: E402
    ModelConfig,
    group_cross_validate,
    permutation_baseline,
    prepare_data,
)
from amputee_thermal_model.ml.evaluation import (  # noqa: E402
    domain_shift_test,
    liner_generalization_test,
)
from amputee_thermal_model.subjects.generator import (  # noqa: E402
    SubjectGenerationConfig,
    VirtualSubjectGenerator,
)

BENIGN_SD = 0.25  # row D of the ablation
SEEDS = (42, 43, 44)
OFFSET_INVARIANT = [
    "t_ambient_c",
    "rh",
    "delta_total_c",
    "walk_ramp_c_per_min",
    "rec_slope_c_per_min",
    "hotspot_diff_walk_change",
]
SETTINGS = {
    "D": (SensorModel(), "sensor_only"),
    "Z0": (SensorModel(offset_sd=0.0), "sensor_only"),
    "Z2": (SensorModel(zeroing_window_min=2.0), "sensor_only"),
    "Z5": (SensorModel(zeroing_window_min=5.0), "sensor_only"),
    "Z2g": (SensorModel(zeroing_window_min=2.0, zeroing_gradient_sd=0.1), "sensor_only"),
    "F": (SensorModel(), "offset_invariant"),
}
LINER_ONLY_FOR = ("D", "Z0", "Z2")
SOURCED_CHECK = ("D", "Z2")
REFERENCE_D = {"group_cv_accuracy": 0.518, "holdout": 0.448}  # v0.4.0, seed 42


def simulate(n: int, seed: int, basis: str):
    cfg = SubjectGenerationConfig(benign_loc_perfusion_sd=BENIGN_SD, basis=basis)
    gen = VirtualSubjectGenerator(config=cfg, seed=seed)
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


def columns(feature_set: str, df) -> list[str]:
    names = OFFSET_INVARIANT if feature_set == "offset_invariant" else get_feature_set(feature_set)
    return [c for c in names if c in df.columns]


def evaluate(df, cols, perms: int) -> dict:
    cfg = ModelConfig(model_type="rf", n_splits=6, n_estimators=200)
    X, y, g = prepare_data(df, cols)
    cv = group_cross_validate(X, y, g, cfg)
    strict = domain_shift_test(df, cols, model_config=cfg, exclude_test_subjects=True)
    liner = liner_generalization_test(df, cols, model_config=cfg)
    out = {
        "group_cv_accuracy": cv.accuracy,
        "group_cv_std": cv.accuracy_std,
        "macro_f1": cv.macro_f1,
        "per_class_recall": {k: float(v) for k, v in cv.per_class_recall.items()},
        "climate_holdout_subject_and_climate": dict(
            zip(strict.iloc[:, 0].tolist(), strict["test_accuracy"].tolist(), strict=True)
        ),
        "liner_holdout": dict(
            zip(liner["held_out_liner"].tolist(), liner["test_accuracy"].tolist(), strict=True)
        ),
    }
    out["holdout"] = float(np.mean(list(out["climate_holdout_subject_and_climate"].values())))
    out["liner_holdout_mean"] = float(np.mean(list(out["liner_holdout"].values())))
    if perms > 0:
        pm, _, ps = permutation_baseline(X, y, g, cfg, n_permutations=perms, return_scores=True)
        out["permutation_mean"] = pm
        out["permutation_p"] = (1 + int(np.sum(ps >= cv.accuracy))) / (perms + 1)
    return out


def run_setting(runs, sensor: SensorModel, feature_set: str, seed: int, perms: int) -> dict:
    fx = FeatureExtractor(signal="interface", sensor_model=sensor, seed=seed)
    df = fx.extract_batch([r for r, _ in runs], [sp for _, sp in runs])
    healthy = df[df.condition == "healthy"]
    res = evaluate(df, columns(feature_set, df), perms)
    res["healthy_mean_hotspot_sd_c"] = float(healthy["mean_hotspot_diff_c"].std())
    return res


def summary(per_seed: dict) -> dict:
    keys = ("holdout", "group_cv_accuracy", "liner_holdout_mean", "healthy_mean_hotspot_sd_c")
    return {
        k: {
            "mean": float(np.mean([r[k] for r in per_seed.values()])),
            "min": float(np.min([r[k] for r in per_seed.values()])),
            "max": float(np.max([r[k] for r in per_seed.values()])),
        }
        for k in keys
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8, help="subjects per condition")
    ap.add_argument("--perms", type=int, default=39)
    ap.add_argument("--cohort-seed", type=int, default=42)
    ap.add_argument("--json")
    ap.add_argument(
        "--skip-guard", action="store_true", help="smoke tests only: do not stop on the guard"
    )
    a = ap.parse_args()

    t0 = time.time()
    out = {
        "settings": {
            "n_per_condition": a.n,
            "ambients": AMBIENTS,
            "humidities": HUMIDITIES,
            "benign_sd": BENIGN_SD,
            "cohort_seed": a.cohort_seed,
            "sensor_seeds": list(SEEDS),
            "permutations_seed_42": a.perms,
            "model": "random forest, 200 trees, GroupKFold(6)",
            "sensor_models": {k: dataclasses.asdict(s) for k, (s, _) in SETTINGS.items()},
            "feature_sets": {k: f for k, (_, f) in SETTINGS.items()},
            "offset_invariant_features": OFFSET_INVARIANT,
            "provisional": "current model; re-run unchanged on the frozen baseline (roadmap 4.1)",
        },
        "guard_skipped": a.skip_guard,
        "default": {},
        "liner_only": {},
        "sourced": {},
    }

    runs = simulate(a.n, a.cohort_seed, "default")
    for name, (sensor, fs) in SETTINGS.items():
        per_seed = {}
        for seed in SEEDS:
            per_seed[str(seed)] = run_setting(runs, sensor, fs, seed, a.perms if seed == 42 else 0)
            r = per_seed[str(seed)]
            print(
                f"default {name:4s} seed {seed}: holdout {r['holdout']:.3f}  "
                f"CV {r['group_cv_accuracy']:.3f}  "
                f"healthy hotspot SD {r['healthy_mean_hotspot_sd_c']:.3f}",
                flush=True,
            )
            if name == "D" and seed == 42:
                ok = all(
                    round(r[k], 3) == v
                    for k, v in (
                        ("group_cv_accuracy", REFERENCE_D["group_cv_accuracy"]),
                        ("holdout", REFERENCE_D["holdout"]),
                    )
                )
                out["guard_reproduces_v0_4_0"] = ok
                if not ok and not a.skip_guard:
                    print("GUARD FAILED: D does not reproduce v0.4.0; stopping.", flush=True)
                    if a.json:
                        Path(a.json).write_text(json.dumps(out, indent=2, default=float))
                    sys.exit(2)
        out["default"][name] = {"per_seed": per_seed, "summary": summary(per_seed)}

    for name in LINER_ONLY_FOR:
        sensor, _ = SETTINGS[name]
        r = run_setting(runs, sensor, "liner_only", 42, 0)
        out["liner_only"][name] = r
        print(f"liner_only {name:4s}: holdout {r['holdout']:.3f}", flush=True)

    runs_s = simulate(a.n, a.cohort_seed, "sourced")
    for name in SOURCED_CHECK:
        sensor, fs = SETTINGS[name]
        r = run_setting(runs_s, sensor, fs, 42, 0)
        out["sourced"][name] = r
        print(f"sourced {name:4s}: holdout {r['holdout']:.3f}", flush=True)

    m = {k: v["summary"]["holdout"]["mean"] for k, v in out["default"].items()}
    gain = {k: m[k] - m["D"] for k in m}
    sd_z2 = out["default"]["Z2"]["summary"]["healthy_mean_hotspot_sd_c"]["mean"]
    src_gain = out["sourced"]["Z2"]["holdout"] - out["sourced"]["D"]["holdout"]
    out["predictions"] = {
        "P1_Z2_gain_ge_0.05": {"value": gain["Z2"], "holds": gain["Z2"] >= 0.05},
        "P2_Z0_minus_Z2_le_0.03": {
            "value": m["Z0"] - m["Z2"],
            "holds": abs(m["Z0"] - m["Z2"]) <= 0.03,
        },
        "P3_F_gain_lt_Z2_gain": {"value": [gain["F"], gain["Z2"]], "holds": gain["F"] < gain["Z2"]},
        "P4_Z2_healthy_hotspot_sd_lt_0.10": {"value": sd_z2, "holds": sd_z2 < 0.10},
        "P5_Z5_vs_Z2_lt_0.02": {
            "value": m["Z5"] - m["Z2"],
            "holds": abs(m["Z5"] - m["Z2"]) < 0.02,
        },
        "P6_sourced_same_sign_half_size": {
            "value": [src_gain, gain["Z2"]],
            "holds": bool(np.sign(src_gain) == np.sign(gain["Z2"]))
            and abs(src_gain) >= 0.5 * abs(gain["Z2"]),
        },
    }
    if gain["Z2"] >= 0.05:
        decision = "D1"
    elif gain["Z0"] >= 0.05:
        decision = "D2"
    else:
        decision = "D3"
    out["decision"] = decision
    out["holdout_mean"] = m
    out["runtime_s"] = time.time() - t0
    print(json.dumps({"holdout_mean": m, "decision": decision}, indent=2), flush=True)
    for k, v in out["predictions"].items():
        print(f"{k}: {v['holds']}  {v['value']}", flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=2, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()

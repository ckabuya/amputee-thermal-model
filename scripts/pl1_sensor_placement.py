"""PL1: sensor placement and observability (roadmap 4.2, #90).

Runs the settings fixed in docs/hypotheses/PL1_sensor_placement.md on the
cohort and evaluation of scripts/ml_holdout_report.py (row D), as Z1 does:

  Part 1, coverage: D (overlap U(0.5, 1)), O100/O75/O50/O25/O0 (overlap fixed),
          I (ideal sensors); sensor_only features, sensor seeds 42-44
          (I once); O100/O50/O0 again with 2-min zeroing (seed 42).
  Part 2, layer: liner_only features for D, O100, I (seed 42); single-feature
          AUC of the liner and interface contrasts; ideal attenuation ratio.
  Part 3, size: each lesion subject re-simulated at 20 °C, RH 0.60 with the
          lesion fraction alpha swept; ideal contrasts and detection floors.
  Sourced check: O100 and O0 on the sourced basis (seed 42).

Provisional: re-run unchanged on the frozen baseline at roadmap 4.1.

Usage:
    python scripts/pl1_sensor_placement.py [--n 8] [--perms 39] [--json out.json]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ml_holdout_report import AMBIENTS, HUMIDITIES  # noqa: E402
from z1_predonning_zeroing import (  # noqa: E402
    BENIGN_SD,
    REFERENCE_D,
    SEEDS,
    evaluate,
    simulate,
    summary,
)

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator  # noqa: E402
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set  # noqa: E402
from amputee_thermal_model.data.sensors import SensorModel  # noqa: E402

LESIONS = ("pre_ulcer_hotspot", "ulcer_wound")
OVERLAPS = {"O100": 1.0, "O75": 0.75, "O50": 0.5, "O25": 0.25, "O0": 0.0}
SETTINGS = {
    "D": SensorModel(),
    **{k: SensorModel(overlap_min=o, overlap_max=o) for k, o in OVERLAPS.items()},
}
IDEAL = SensorModel.ideal()
ZEROED_FOR = ("O100", "O50", "O0")
LINER_FOR = ("D", "O100", "I")
PERMS_FOR = ("D", "O0")
SOURCED_FOR = ("O100", "O0")
ALPHAS = (0.02, 0.05, 0.08, 0.15, 0.25, 0.35)
COHORT_ALPHA_RANGE = (0.08, 0.25)
SIZE_CLIMATE = (20.0, 0.60)
TOLERANCE = 0.03


def zeroed(sensor: SensorModel) -> SensorModel:
    return dataclasses.replace(sensor, zeroing_window_min=2.0)


def features(runs, sensor: SensorModel, seed: int):
    fx = FeatureExtractor(signal="interface", sensor_model=sensor, seed=seed)
    return fx.extract_batch([r for r, _ in runs], [sp for _, sp in runs])


def contrast_auc(df) -> dict:
    """Single-feature AUC (lesion vs healthy), per lesion condition and layer."""
    out = {}
    healthy = df[df.condition == "healthy"]
    for cond in LESIONS:
        les = df[df.condition == cond]
        y = np.r_[np.zeros(len(healthy)), np.ones(len(les))]
        out[cond] = {
            layer: float(roc_auc_score(y, np.r_[healthy[col].values, les[col].values]))
            for layer, col in (
                ("interface", "mean_hotspot_diff_c"),
                ("liner", "mean_liner_loc_diff_c"),
            )
        }
    return out


def run(runs, sensor, feature_set, seed, perms) -> tuple[dict, object]:
    df = features(runs, sensor, seed)
    cols = [c for c in get_feature_set(feature_set) if c in df.columns]
    res = evaluate(df, cols, perms)
    res["healthy_mean_hotspot_sd_c"] = float(
        df[df.condition == "healthy"]["mean_hotspot_diff_c"].std()
    )
    res["contrast_auc"] = contrast_auc(df)
    return res, df


def attenuation(df_ideal) -> dict:
    """Median over lesion sessions of mean liner contrast / mean interface contrast."""
    out = {}
    for cond in LESIONS:
        d = df_ideal[df_ideal.condition == cond]
        out[cond] = float(np.median(d["mean_liner_loc_diff_c"] / d["mean_hotspot_diff_c"]))
    return out


def size_sweep(runs) -> dict:
    """Ideal contrasts of each lesion subject at 20 °C, RH 0.60, alpha swept."""
    t_amb, rh = SIZE_CLIMATE
    specs = {}
    for _, sp in runs:
        if sp.condition in LESIONS:
            specs.setdefault(sp.subject_id, sp)
    sim = create_default_simulator(t_eval_points=200)
    fx = FeatureExtractor(signal="interface", sensor_model=IDEAL, seed=0)
    out = {cond: {} for cond in LESIONS}
    for a in ALPHAS:
        rows = {cond: {"interface": [], "liner": []} for cond in LESIONS}
        for sp in specs.values():
            params = dataclasses.replace(sp.params, t_ambient=t_amb, rh=rh, localized_fraction=a)
            s2 = SubjectSpec(sp.subject_id, sp.condition, sp.geometry, sp.liner, params)
            f = fx.extract(sim.simulate(s2), s2)
            rows[sp.condition]["interface"].append(f.mean_hotspot_diff_c)
            rows[sp.condition]["liner"].append(f.mean_liner_loc_diff_c)
        for cond in LESIONS:
            out[cond][str(a)] = {
                "median_interface_c": float(np.median(rows[cond]["interface"])),
                "median_liner_c": float(np.median(rows[cond]["liner"])),
                "n_subjects": len(rows[cond]["interface"]),
                "in_cohort_range": COHORT_ALPHA_RANGE[0] <= a <= COHORT_ALPHA_RANGE[1],
            }
    return out


def floor(df) -> float:
    """95th percentile of |mean_hotspot_diff_c| among healthy sessions."""
    return float(np.percentile(np.abs(df[df.condition == "healthy"]["mean_hotspot_diff_c"]), 95))


def smallest_alpha(sweep_cond: dict, threshold: float):
    for a in ALPHAS:
        if abs(sweep_cond[str(a)]["median_interface_c"]) > threshold:
            return a
    return None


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
            "permutations_seed_42": dict.fromkeys(PERMS_FOR, a.perms),
            "model": "random forest, 200 trees, GroupKFold(6)",
            "sensor_models": {k: dataclasses.asdict(s) for k, s in SETTINGS.items()},
            "alphas": list(ALPHAS),
            "size_climate": list(SIZE_CLIMATE),
            "provisional": "current model; re-run unchanged on the frozen baseline (roadmap 4.1)",
        },
        "guard_skipped": a.skip_guard,
        "coverage": {},
        "zeroed": {},
        "liner_only": {},
        "sourced": {},
    }

    def dump():
        if a.json:
            Path(a.json).write_text(json.dumps(out, indent=2, default=float), encoding="utf-8")

    runs = simulate(a.n, a.cohort_seed, "default")
    df_d42 = None
    for name, sensor in SETTINGS.items():
        per_seed = {}
        for seed in SEEDS:
            perms = a.perms if (seed == 42 and name in PERMS_FOR) else 0
            r, df = run(runs, sensor, "sensor_only", seed, perms)
            per_seed[str(seed)] = r
            print(
                f"{name:4s} seed {seed}: holdout {r['holdout']:.3f}  "
                f"CV {r['group_cv_accuracy']:.3f}  AUC {r['contrast_auc']}",
                flush=True,
            )
            if name == "D" and seed == 42:
                df_d42 = df
                ok = (
                    round(r["group_cv_accuracy"], 3) == REFERENCE_D["group_cv_accuracy"]
                    and round(r["holdout"], 3) == REFERENCE_D["holdout"]
                )
                out["guard_reproduces_v0_4_0"] = ok
                if not ok and not a.skip_guard:
                    print("GUARD FAILED: D does not reproduce v0.4.0; stopping.", flush=True)
                    dump()
                    sys.exit(2)
        out["coverage"][name] = {"per_seed": per_seed, "summary": summary(per_seed)}

    r_i, df_i = run(runs, IDEAL, "sensor_only", 42, 0)
    out["coverage"]["I"] = r_i
    out["attenuation_ideal"] = attenuation(df_i)
    print(f"I: holdout {r_i['holdout']:.3f}  attenuation {out['attenuation_ideal']}", flush=True)

    for name in ZEROED_FOR:
        r, df = run(runs, zeroed(SETTINGS[name]), "sensor_only", 42, 0)
        out["zeroed"][name] = r
        print(f"zeroed {name}: holdout {r['holdout']:.3f}", flush=True)
    df_z42 = features(runs, zeroed(SETTINGS["D"]), 42)

    for name in LINER_FOR:
        sensor = IDEAL if name == "I" else SETTINGS[name]
        r, _ = run(runs, sensor, "liner_only", 42, 0)
        out["liner_only"][name] = r
        print(f"liner_only {name}: holdout {r['holdout']:.3f}", flush=True)

    sweep = size_sweep(runs)
    floors = {"D": floor(df_d42), "Z2": floor(df_z42)}
    out["size"] = {
        "sweep": sweep,
        "detection_floor_c": floors,
        "smallest_alpha_above_floor": {
            f: {cond: smallest_alpha(sweep[cond], v) for cond in LESIONS} for f, v in floors.items()
        },
    }
    print(json.dumps(out["size"], indent=2), flush=True)

    runs_s = simulate(a.n, a.cohort_seed, "sourced")
    for name in SOURCED_FOR:
        r, _ = run(runs_s, SETTINGS[name], "sensor_only", 42, 0)
        out["sourced"][name] = r
        print(f"sourced {name}: holdout {r['holdout']:.3f}", flush=True)

    m = {k: v["summary"]["holdout"]["mean"] for k, v in out["coverage"].items() if k != "I"}
    order = ["O100", "O75", "O50", "O25", "O0"]
    auc_o0 = out["coverage"]["O0"]["per_seed"]["42"]["contrast_auc"]
    auc_o100 = out["coverage"]["O100"]["per_seed"]["42"]["contrast_auc"]
    gap = m["O100"] - m["O0"]
    src_gap = out["sourced"]["O100"]["holdout"] - out["sourced"]["O0"]["holdout"]

    def monotone(cond):
        vals = [abs(sweep[cond][str(x)]["median_interface_c"]) for x in ALPHAS]
        return all(b > a_ for a_, b in zip(vals, vals[1:], strict=False)), vals

    p6 = {cond: monotone(cond) for cond in LESIONS}
    out["predictions"] = {
        "P1_O100_minus_O0_ge_0.05": {"value": gap, "holds": gap >= 0.05},
        "P2_no_rise_as_coverage_falls": {
            "value": [m[k] for k in order],
            "holds": all(m[hi] >= m[lo] - 0.02 for hi, lo in zip(order, order[1:], strict=False)),
        },
        "P3_D_within_0.03_of_O75": {
            "value": m["D"] - m["O75"],
            "holds": abs(m["D"] - m["O75"]) <= 0.03,
        },
        "P4_O0_interface_auc_in_0.40_0.60": {
            "value": {c: auc_o0[c]["interface"] for c in LESIONS},
            "holds": all(0.40 <= auc_o0[c]["interface"] <= 0.60 for c in LESIONS),
        },
        "P5_liner_sees_less": {
            "value": {"auc_O100": auc_o100, "attenuation_ideal": out["attenuation_ideal"]},
            "holds": all(
                abs(auc_o100[c]["liner"] - 0.5) < abs(auc_o100[c]["interface"] - 0.5)
                and out["attenuation_ideal"][c] < 1
                for c in LESIONS
            ),
        },
        "P6_contrast_increases_with_alpha": {
            "value": {c: v[1] for c, v in p6.items()},
            "holds": all(v[0] for v in p6.values()),
        },
        "P7_sourced_same_sign_half_size": {
            "value": [src_gap, gap],
            "holds": bool(np.sign(src_gap) == np.sign(gap)) and abs(src_gap) >= 0.5 * abs(gap),
        },
    }
    o_star = next(
        (
            o
            for o in (0.0, 0.25, 0.5, 0.75, 1.0)
            if abs(m[f"O{int(o * 100)}"] - m["O100"]) <= TOLERANCE
        ),
        1.0,
    )
    if gap < 0.05:
        decision = "none (P1 failed)"
    elif o_star <= 0.5:
        decision = "D1"
    elif o_star == 0.75:
        decision = "D2"
    else:
        decision = "D3"
    out["o_star"] = o_star
    out["decision"] = decision
    out["holdout_mean"] = m
    out["runtime_s"] = time.time() - t0
    print(json.dumps({"holdout_mean": m, "o_star": o_star, "decision": decision}, indent=2))
    for k, v in out["predictions"].items():
        print(f"{k}: {v['holds']}  {v['value']}", flush=True)
    dump()


if __name__ == "__main__":
    main()

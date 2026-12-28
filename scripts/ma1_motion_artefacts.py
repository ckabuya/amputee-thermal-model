"""MA1: motion artefacts and dropouts (roadmap 4.2, #92).

Runs the settings fixed in docs/hypotheses/MA1_motion_artefacts.md:

  Lift:      ΔR = R_eff(K2, film) - R_eff(K0) of S1a and S5 at every ST1 corner,
             for films of 0.05 and 0.5 mm; the largest value per liner is used.
  Features:  disturbance ratio of every feature in N1-N2, L1-L2, LP1-LP2, M1-M4,
             C1 and C2, all added to Z2, with standard and robust processing.
  Accuracy:  matched (trained and tested with the artefact) and shifted (trained
             on Z2) subject + climate holdout, sensor seeds 42-44.
  Secondary: D, C1 and C2 without zeroing (three seeds); Z2 and C2 on the
             sourced basis (seed 42). Matched, standard processing only.

Guards (exit code 2 on failure; the JSON written so far says what failed):
  the ST1 values of R_eff, the patch guards, D (v0.4.0), Z2 (committed Z1
  values), delta_total_c untouched by N1, N2, L1 and L2, no missing feature.

Provisional: re-run unchanged on the frozen baseline at roadmap 4.1.

Usage:
    python scripts/ma1_motion_artefacts.py [--n 8] [--json out.json]
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ml_holdout_report import AMBIENTS, HUMIDITIES  # noqa: E402
from st1_sensor_thermal_effect import (  # noqa: E402
    MM,
    corners,
    guard_d,
    guard_z2,
    liner_body_guard,
    patch_guards,
    patch_inputs,
    solve_case,
)
from z1_predonning_zeroing import BENIGN_SD, SEEDS, evaluate, simulate, summary  # noqa: E402

from amputee_thermal_model.core.parameters import LINER_LIBRARY  # noqa: E402
from amputee_thermal_model.data.features import (  # noqa: E402
    PROCESSINGS,
    FeatureExtractor,
    get_feature_set,
)
from amputee_thermal_model.data.sensors import SensorModel  # noqa: E402
from amputee_thermal_model.ml.classifier import ModelConfig, make_pipeline  # noqa: E402

ST1_JSON = (
    Path(__file__).resolve().parents[1] / "docs/changes/metrics/st1_sensor_thermal_effect.json"
)
LIMIT_COST = 0.03
LIMIT_RHO = 0.33
TIE = 1e-9  # accuracies are averages of counts; this only absorbs rounding
FILMS_MM = (0.05, 0.5)
LIFT_TYPES = ("S1a", "S5")
CLASSIFIER = ModelConfig(model_type="rf", n_splits=6, n_estimators=200)  # as in evaluate()

D = SensorModel()
Z2 = SensorModel(zeroing_window_min=2.0)
N1 = {"spike_probability": 0.05, "spike_sd": 0.5}
N2 = {"spike_probability": 0.20, "spike_sd": 2.0}
M1, M2 = {"loss_probability": 0.05}, {"loss_probability": 0.20}
# setting: (sensor fields, film in mm or None, persistent lift-off)
ARTEFACTS = {
    "N1": (N1, None, False),
    "N2": (N2, None, False),
    "L1": ({}, 0.05, False),
    "L2": ({}, 0.5, False),
    "LP1": ({}, 0.05, True),
    "LP2": ({}, 0.5, True),
    "M1": (M1, None, False),
    "M2": (M2, None, False),
    "M3": ({"gap_min": 5.0}, None, False),
    "M4": ({"interface_failure": True}, None, False),
    "C1": ({**N1, **M1}, 0.05, False),
    "C2": ({**N2, **M2}, 0.5, True),
}
GROUPS = {
    "spikes": ("N1", "N2"),
    "lift_off": ("L1", "L2", "LP1", "LP2"),
    "missing_samples": ("M1", "M2", "M3"),
    "sensor_failure": ("M4",),
}
DELTA_TOTAL_UNCHANGED = ("N1", "N2", "L1", "L2")
UNZEROED = ("C1", "C2")
COLS = get_feature_set("sensor_only")
SENSOR_FEATURES = [c for c in COLS if c not in ("t_ambient_c", "rh")]
OTHER_FEATURES = sorted(
    (set(get_feature_set("extended_sensor")) | set(get_feature_set("liner_only")))
    - set(SENSOR_FEATURES)
    - {"t_ambient_c", "rh"}
)


# --- lift-off resistance -----------------------------------------------------


def lift_cases(par, bases=("default", "sourced")) -> tuple[list[dict], list[dict]]:
    """K0 and both K2 films for every liner, type and corner; and the liner bodies."""
    todo = [
        (key, inp, s, label, kw)
        for key, inp in patch_inputs().items()
        if key.split("/")[0] in bases
        for s in LIFT_TYPES
        for label, kw in corners(s).items()
    ]
    contacts = [("K0", "K0", FILMS_MM[0]), *[(f"K2_{f:g}mm", "K2", f) for f in FILMS_MM]]

    def solve(name, contact, film, *case):
        return {**solve_case(*case, contact, film * MM), "contact": name}

    cases = par(delayed(solve)(*c, *case) for case in todo for c in contacts)
    bodies = par(delayed(liner_body_guard)(*case) for case in todo)
    return cases, [x for b in bodies for x in b]


def st1_differences(cases, reference) -> dict:
    """Largest relative difference from the committed ST1 values, and its case."""
    ref = {(c["patch"], c["type"], c["corner"], c["contact"]): c["R_eff"] for c in reference}
    names = {"K0": "K0", "K2_0.05mm": "K2"}
    diff = {}
    for c in cases:
        if c["contact"] in names:
            r = ref[(c["patch"], c["type"], c["corner"], names[c["contact"]])]
            diff[f"{c['patch']} {c['type']} {c['corner']} {c['contact']}"] = abs(c["R_eff"] / r - 1)
    at = max(diff, key=diff.get)
    return {"n": len(diff), "worst": diff[at], "at": at, "ok": diff[at] < 1e-6}


def lift_resistances(cases) -> dict:
    """{basis: {film: {liner: largest ΔR and the case that gives it}}}."""
    table = {(c["patch"], c["type"], c["corner"], c["contact"]): c["R_eff"] for c in cases}
    out = {}
    for (patch, stype, corner, contact), R in table.items():
        if contact == "K0":
            continue
        basis, liner = patch.split("/")
        film = contact.removeprefix("K2_").removesuffix("mm")
        dR = R - table[(patch, stype, corner, "K0")]
        best = out.setdefault(basis, {}).setdefault(film, {})
        if liner not in best or dR > best[liner]["delta_R"]:
            best[liner] = {"delta_R": dR, "at": f"{stype} {corner}"}
    return out


# --- features and accuracy ---------------------------------------------------


def sensor_for(base: SensorModel, setting: str | None, liner: str, dR: dict) -> SensorModel:
    """The sensor model of one setting; ``dR`` is ``lift_resistances`` of one basis."""
    if setting is None:
        return base
    fields, film, persistent = ARTEFACTS[setting]
    lift = {}
    if film is not None:
        lift = {
            "lift_resistance": dR[f"{film:g}"][liner]["delta_R"],
            "lift_persistent": persistent,
        }
    return dataclasses.replace(base, **fields, **lift)


def features(runs, base, setting, dR, seed: int, processings=PROCESSINGS) -> dict:
    """Feature table for each kind of processing, sessions in cohort order."""
    out = {}
    for p in processings:
        fx = {
            name: FeatureExtractor(
                sensor_model=sensor_for(base, setting, name, dR), seed=seed, processing=p
            )
            for name in LINER_LIBRARY
        }
        out[p] = pd.DataFrame([fx[sp.liner.name].extract(r, sp).__dict__ for r, sp in runs])
    return out


def shifted_holdout(train_df, test_df, cols, cfg: ModelConfig = CLASSIFIER) -> float:
    """Subject + climate holdout, trained on ``train_df`` and tested on ``test_df``.

    Both tables hold the same sessions in the same order. The folds are those of
    ``domain_shift_test``, which this reproduces when the two tables are equal.
    """
    for key in ("subject_id", "condition", "t_ambient_c", "rh"):
        if not np.array_equal(train_df[key].values, test_df[key].values):
            raise ValueError(f"the two tables hold different sessions ({key})")
    subject, y = train_df["subject_id"].values, train_df["condition"].values
    ambient = train_df["t_ambient_c"].values
    X_train, X_test = train_df[cols].values, test_df[cols].values
    accuracy = []
    for held in sorted(set(ambient)):
        inside = ambient == held
        subjects = pd.unique(subject[inside])
        folds = GroupKFold(min(cfg.n_splits, len(subjects))).split(subjects, groups=subjects)
        correct = 0
        for _, k in folds:
            out = np.isin(subject, subjects[k])
            model = make_pipeline(cfg)
            model.fit(X_train[~inside & ~out], y[~inside & ~out])
            correct += np.sum(model.predict(X_test[inside & out]) == y[inside & out])
        accuracy.append(correct / inside.sum())
    return float(np.mean(accuracy))


def accuracy(df, clean=None) -> dict:
    """Matched evaluation, and the shifted holdout if a clean table is given."""
    res = evaluate(df, COLS, 0)
    healthy = df[df.condition == "healthy"]
    res["healthy_mean_hotspot_sd_c"] = float(healthy["mean_hotspot_diff_c"].std())
    if clean is not None:
        res["shifted_holdout"] = shifted_holdout(clean, df, COLS)
    return res


def within_sd(df, cols) -> pd.Series:
    """Pooled within-condition standard deviation of each feature."""
    g = df.groupby("condition")[cols]
    return np.sqrt((g.var() * (g.count() - 1)).sum() / (len(df) - g.ngroups))


def disturbance(artefact, clean, sd, cols) -> dict:
    """ρ of each feature; the tables hold the sessions of all seeds, in one order."""
    d = artefact[cols].values - clean[cols].values
    return dict(zip(cols, (np.sqrt(np.mean(d**2, axis=0)) / sd[cols].values).tolist(), strict=True))


def missing_features(df) -> list[str]:
    cols = [*COLS, *OTHER_FEATURES]
    return [c for c in cols if not np.isfinite(df[c].values.astype(float)).all()]


# --- decision ----------------------------------------------------------------


def cost(z2_standard: float, matched: float, shifted: float) -> dict:
    m, s = z2_standard - matched, z2_standard - shifted
    return {"matched": m, "shifted": s, "counts": max(m, s)}


def decide(costs: dict, robust_clean_cost: float) -> dict:
    """D1-D3 per group; ``costs[processing][setting]["counts"]``."""
    out = {}
    robust_ok = robust_clean_cost <= LIMIT_COST + TIE
    for group, settings in GROUPS.items():
        passes = {
            p: [s for s in settings if costs[p][s]["counts"] <= LIMIT_COST + TIE]
            for p in PROCESSINGS
        }
        if len(passes["standard"]) == len(settings):
            rule = "D1"
        elif len(passes["robust"]) == len(settings) and robust_ok:
            rule = "D2"
        else:
            rule = "D3"
        out[group] = {
            "decision": rule,
            "passes": passes,
            "fails": {p: [s for s in settings if s not in passes[p]] for p in PROCESSINGS},
            "robust_processing_usable": robust_ok,
        }
    return out


def robust_features(rho: dict) -> dict:
    """Features with ρ <= 0.33 in every setting of each group, per processing."""
    return {
        group: {
            p: [f for f in SENSOR_FEATURES if all(rho[p][s][f] <= LIMIT_RHO for s in settings)]
            for p in PROCESSINGS
        }
        for group, settings in GROUPS.items()
    }


def predictions(costs, rho, unzeroed: dict, sourced: dict, default_42: dict) -> dict:
    """P1-P11. ``unzeroed`` holds mean holdouts; the last two hold seed 42 only."""
    std = {s: c["counts"] for s, c in costs["standard"].items()}
    rob = {s: c["counts"] for s, c in costs["robust"].items()}

    def at_most(limit, *settings):
        value = {s: std[s] for s in settings}
        return {"value": value, "holds": all(v <= limit + TIE for v in value.values())}

    def recovered(s, limit, half: bool):
        """Cost above ``limit``, and at least half recovered (or less than half)."""
        enough = rob[s] <= 0.5 * std[s] + TIE
        return {
            "value": {"standard": std[s], "robust": rob[s]},
            "holds": std[s] > limit + TIE and enough == half,
        }

    n1, n2 = at_most(0.02, "N1"), recovered("N2", 0.03, True)
    largest = {s: max(rho["standard"][s], key=rho["standard"][s].get) for s in ("N2", "L2")}
    p7 = {s: rho["standard"][s]["mean_hotspot_diff_c"] for s in ("N2", "LP2")}
    p9 = {s: costs["standard"][s] for s in ("N2", "L2", "LP2")}
    c2 = {"zeroed": costs["standard"]["C2"]["matched"], "unzeroed": unzeroed["D"] - unzeroed["C2"]}
    basis = {k: v["Z2"] - v["C2"] for k, v in (("sourced", sourced), ("default", default_42))}
    return {
        "P1_M1_M2_le_0.02": at_most(0.02, "M1", "M2"),
        "P2_M3_le_0.03": at_most(0.03, "M3"),
        "P3_N1_le_0.02_N2_gt_0.03_half_recovered": {
            "value": {"N1": n1["value"]["N1"], "N2": n2["value"]},
            "holds": n1["holds"] and n2["holds"],
        },
        "P4_L1_LP1_le_0.03": at_most(0.03, "L1", "LP1"),
        "P5_LP2_gt_0.05_less_than_half_recovered": recovered("LP2", 0.05, False),
        "P6_hotspot_walk_change_largest_rho": {
            "value": largest,
            "holds": set(largest.values()) == {"hotspot_diff_walk_change"},
        },
        "P7_mean_hotspot_robust_to_N2_not_LP2": {
            "value": p7,
            "holds": p7["N2"] <= LIMIT_RHO < p7["LP2"],
        },
        "P8_M4_gt_0.03_half_recovered": recovered("M4", 0.03, True),
        "P9_shifted_at_least_matched": {
            "value": p9,
            "holds": all(c["shifted"] >= c["matched"] - TIE for c in p9.values()),
        },
        "P10_C2_costs_less_unzeroed": {"value": c2, "holds": c2["unzeroed"] < c2["zeroed"] - TIE},
        "P11_sourced_same_sign_half_size": {
            "value": basis,
            "holds": bool(np.sign(basis["sourced"]) == np.sign(basis["default"]))
            and abs(basis["sourced"]) >= 0.5 * abs(basis["default"]) - TIE,
        },
    }


# --- main --------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8, help="subjects per condition")
    ap.add_argument("--cohort-seed", type=int, default=42)
    ap.add_argument("--jobs", type=int, default=-2)
    ap.add_argument("--json")
    ap.add_argument(
        "--skip-guard", action="store_true", help="smoke tests only: do not stop on a guard"
    )
    ap.add_argument("--quiet", action="store_true", help="smoke tests only: print no result values")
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
            "artefacts": {
                k: {**f, "film_mm": film, "lift_persistent": p}
                for k, (f, film, p) in ARTEFACTS.items()
            },
            "base": dataclasses.asdict(Z2),
            "limit_cost": LIMIT_COST,
            "limit_rho": LIMIT_RHO,
            "model": "random forest, 200 trees, GroupKFold(6)",
            "provisional": "current model; re-run unchanged on the frozen baseline (roadmap 4.1)",
        },
        "guard_skipped": a.skip_guard,
        "guards": {},
    }

    def say(text):
        if not a.quiet:
            print(text, flush=True)

    def stage(name):
        print(f"[{time.time() - t0:.0f} s] {name}", flush=True)

    def dump():
        if a.json:
            Path(a.json).write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")

    def check(name, ok):
        out["guards"][name] = bool(ok)
        if not ok:
            print(f"GUARD FAILED: {name}", flush=True)
            if not a.skip_guard:
                dump()
                sys.exit(2)

    par = Parallel(n_jobs=a.jobs)

    # Lift-off resistance
    cases, bodies = lift_cases(par)
    reference = json.loads(ST1_JSON.read_text(encoding="utf-8"))["part1"]["cases"]
    out["guard_details"] = {
        "st1": st1_differences(cases, reference),
        "patch": patch_guards(cases, bodies),
    }
    resistances = lift_resistances(cases)
    out["lift"] = {"cases": cases, "delta_R": resistances}
    check("st1_values", out["guard_details"]["st1"]["ok"])
    check("patch", out["guard_details"]["patch"]["ok"])
    say(json.dumps(resistances, indent=1))
    stage("lift-off resistances done")
    dump()

    # Cohorts and feature tables. "Z2" and "D" are the clean settings.
    runs, runs_s = par(delayed(simulate)(a.n, a.cohort_seed, b) for b in ("default", "sourced"))
    stage("cohorts simulated")

    # Guards first: D and Z2 must reproduce before any artefact is evaluated.
    standard = ("standard",)
    clean = par(
        delayed(features)(runs, base, None, {}, seed, p)
        for base, p in ((Z2, PROCESSINGS), (D, standard))
        for seed in SEEDS
    )
    tables = {("Z2", s): t for s, t in zip(SEEDS, clean, strict=False)}
    tables |= {("D", s): t for s, t in zip(SEEDS, clean[len(SEEDS) :], strict=True)}
    acc = {}

    def classify(jobs):
        """Jobs are (name, processing, seed); artefact settings are also shifted."""
        res = par(
            delayed(accuracy)(
                tables[(name, seed)][p],
                tables[("Z2", seed)][p] if name in ARTEFACTS else None,
            )
            for name, p, seed in jobs
        )
        for (name, p, seed), r in zip(jobs, res, strict=True):
            acc.setdefault(p, {}).setdefault(name, {"per_seed": {}})["per_seed"][str(seed)] = r
            shifted = f"  shifted {r['shifted_holdout']:.3f}" if "shifted_holdout" in r else ""
            say(
                f"{name:6s} {p:8s} seed {seed}: holdout {r['holdout']:.3f}{shifted}  "
                f"CV {r['group_cv_accuracy']:.3f}  liner {r['liner_holdout_mean']:.3f}"
            )
        for name, p in dict.fromkeys((name, p) for name, p, _ in jobs):
            entry = acc[p][name]
            entry["summary"] = summary(entry["per_seed"])
            if name in ARTEFACTS:
                values = [r["shifted_holdout"] for r in entry["per_seed"].values()]
                entry["summary"]["shifted_holdout"] = {
                    "mean": float(np.mean(values)),
                    "min": min(values),
                    "max": max(values),
                }
        out["default"] = acc
        dump()

    classify([(name, "standard", s) for name in ("D", "Z2") for s in SEEDS])
    check("D_reproduces_v0_4_0", guard_d(acc["standard"]["D"]["per_seed"]["42"]))
    for seed in SEEDS:
        check(
            f"Z2_reproduces_Z1_seed_{seed}",
            guard_z2(acc["standard"]["Z2"]["per_seed"][str(seed)], seed),
        )
    stage("D and Z2 done")

    # Feature tables with artefacts
    jobs = [(name, Z2, name, PROCESSINGS, s) for name in ARTEFACTS for s in SEEDS]
    jobs += [(f"D+{name}", D, name, standard, s) for name in UNZEROED for s in SEEDS]
    res = par(
        delayed(features)(runs, base, setting, resistances["default"], seed, p)
        for _, base, setting, p, seed in jobs
    )
    tables |= {(name, seed): t for (name, *_, seed), t in zip(jobs, res, strict=True)}
    missing = {
        f"{name} {p} {seed}": m
        for (name, seed), t in tables.items()
        for p, df in t.items()
        if (m := missing_features(df))
    }
    out["guard_details"]["missing_features"] = missing
    check("no_missing_feature", not missing)

    def pooled(name, p):
        return pd.concat([tables[(name, s)][p] for s in SEEDS], ignore_index=True)

    cols = [*SENSOR_FEATURES, *OTHER_FEATURES]
    sd = within_sd(pooled("Z2", "standard"), cols)
    rho_all = {
        p: {
            s: disturbance(
                pooled(s, p), pooled("Z2", p), sd, cols if p == "standard" else SENSOR_FEATURES
            )
            for s in ARTEFACTS
        }
        for p in PROCESSINGS
    }
    rho = {
        p: {s: {f: r[f] for f in SENSOR_FEATURES} for s, r in by_setting.items()}
        for p, by_setting in rho_all.items()
    }
    out["features"] = {
        "within_condition_sd": sd.to_dict(),
        "rho": rho,
        "rho_other_features_standard": {
            s: {f: r[f] for f in OTHER_FEATURES} for s, r in rho_all["standard"].items()
        },
        "robust_features": robust_features(rho),
    }
    check(
        "delta_total_unchanged",
        all(rho["standard"][s]["delta_total_c"] == 0.0 for s in DELTA_TOTAL_UNCHANGED),
    )
    say(pd.DataFrame(rho["standard"]).round(2).to_string())
    say(pd.DataFrame(rho["robust"]).round(2).to_string())
    stage("features done")

    # Accuracy
    classify(
        [("Z2", "robust", s) for s in SEEDS]
        + [(name, p, s) for name in ARTEFACTS for p in PROCESSINGS for s in SEEDS]
        + [(f"D+{name}", "standard", s) for name in UNZEROED for s in SEEDS]
    )
    stage("classification done")

    # Sourced basis
    names = {"Z2": None, "C2": "C2"}
    res = par(
        delayed(features)(runs_s, Z2, s, resistances["sourced"], 42, standard)
        for s in names.values()
    )
    bad = {n: m for n, t in zip(names, res, strict=True) if (m := missing_features(t["standard"]))}
    check("no_missing_feature_sourced", not bad)
    res = par(delayed(accuracy)(t["standard"]) for t in res)
    out["sourced"] = dict(zip(names, res, strict=True))

    # Costs, decision, predictions
    hold = {p: {n: e["summary"]["holdout"]["mean"] for n, e in v.items()} for p, v in acc.items()}
    z2 = hold["standard"]["Z2"]
    costs = {
        p: {
            s: cost(z2, hold[p][s], acc[p][s]["summary"]["shifted_holdout"]["mean"])
            for s in ARTEFACTS
        }
        for p in PROCESSINGS
    }
    robust_clean = z2 - hold["robust"]["Z2"]
    out["costs"] = costs
    out["robust_processing_cost_on_clean_data"] = robust_clean
    out["decisions"] = decide(costs, robust_clean)
    out["predictions"] = predictions(
        costs,
        rho,
        {"D": hold["standard"]["D"], "C2": hold["standard"]["D+C2"]},
        {n: r["holdout"] for n, r in out["sourced"].items()},
        {n: acc["standard"][n]["per_seed"]["42"]["holdout"] for n in ("Z2", "C2")},
    )
    out["holdout_mean"] = hold
    out["runtime_s"] = time.time() - t0
    say(json.dumps({"costs": costs, "robust_clean": robust_clean}, indent=1, default=float))
    say(json.dumps(out["decisions"], indent=1))
    for k, v in out["predictions"].items():
        say(f"{k}: {v['holds']}  {v['value']}")
    dump()
    stage("finished")


if __name__ == "__main__":
    main()

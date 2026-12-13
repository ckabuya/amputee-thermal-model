"""Evaluation for gap G3: warm start of the Mathur sessions (pre-registered).

See docs/hypotheses/G3_warm_start.md. For each start scenario the Mathur
sessions begin from the initial state computed at a warmer pre-session room
(``pre_ambient_c``); perfusion_scale and hyperemia_factor are refitted on all
observations. Reports the recalibrated observables, the liner trajectory
against the measured liner at both chamber temperatures (criterion C1), the
initial-rest skin change (P3), and leave-one-study-out for the baseline and
the primary scenario (C3).

    python scripts/g3_warm_start.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import warnings
from dataclasses import replace

import numpy as np

from amputee_thermal_model.core.parameters import ActivityProfile, Geometry
from amputee_thermal_model.core.solver import simulate_subject
from amputee_thermal_model.validation import calibration as cal

warnings.filterwarnings("ignore")
PARAMS = ["perfusion_scale", "hyperemia_factor"]
SCENARIOS = {
    "baseline (equilibrium at chamber)": ("steady_state", None),
    "warm arrival 23 C (primary)": ("steady_state", 23.0),
    "warm arrival 20 C": ("steady_state", 20.0),
    "warm arrival 25 C": ("steady_state", 25.0),
    "warm donning 23 C": ("donning", 23.0),
}
LOSO_FOR = ("baseline (equilibrium at chamber)", "warm arrival 23 C (primary)")
TIMES = (0.0, 10.0, 20.0, 35.0)


def measured_liner():
    with open("docs/changes/metrics/mathur_2016_targets.json", encoding="utf-8") as fh:
        ses = json.load(fh)["sessions"]
    keys = ("liner_rest_start", "liner_pre_walk", "liner_walk_end", "liner_rest_end")
    out = {}
    for amb in (10, 25):
        pair = [ses[f"s{i}_{amb}c"] for i in (1, 2)]
        out[amb] = {
            "liner": [float(np.mean([p["liner"][k] for p in pair])) for k in keys],
            "skin_rest_change": float(np.mean([p["rest_change_c"] for p in pair])),
        }
    return out


def mathur_series(theta, amb):
    """Liner sensor and skin sensor at TIMES, mean of the two subjects' prostheses.

    Mathur's liner thermocouples sat between liner and socket, so the model
    value is the liner-socket interface temperature, not the liner mid-node
    (corrected 2026-12-13; the first G3 run compared the mid-node).
    """
    p = replace(
        cal._params(theta, "mathur_2016"),
        t_ambient=float(amb),
        pre_ambient_c=cal.MATHUR_START["pre_ambient_c"],
    )
    act = ActivityProfile(times_min=np.array(TIMES), activities=np.array([0.0, 1.0, 0.0, 0.0]))
    liners, skins = [], []
    for liner, socket_m in cal.MATHUR_PROSTHESIS.values():
        r = simulate_subject(
            "CAL", "healthy", replace(Geometry(), socket_thickness=socket_m), liner, p,
            activity=act, t_span=(0.0, 35 * 60.0), t_eval=np.array(TIMES) * 60.0,
            initial_state=cal.MATHUR_START["initial_state"],
        )  # fmt: skip
        liners.append(r.T_liner_socket_intact)
        skins.append(r.T_interface_intact)
    return [float(v) for v in np.mean(liners, 0)], [float(v) for v in np.mean(skins, 0)]


def run(name, start, pre):
    cal.MATHUR_START = {"initial_state": start, "pre_ambient_c": pre}
    fit = cal.calibrate(PARAMS)
    theta = {**fit.fixed, **fit.values}
    obs = cal.predict(theta)
    meas = measured_liner()
    traj = {}
    for amb in (10, 25):
        liner, skin = mathur_series(theta, amb)
        traj[amb] = {
            "liner": liner,
            "liner_measured": meas[amb]["liner"],
            "liner_rmse": float(np.sqrt(np.mean((np.array(liner) - meas[amb]["liner"]) ** 2))),
            "skin_rest_change": skin[1] - skin[0],
            "skin_rest_change_measured": meas[amb]["skin_rest_change"],
        }
    row = {
        "scenario": name,
        "initial_state": start,
        "pre_ambient_c": pre,
        "fit": fit.values,
        "at_bound": fit.at_bound,
        "chi2_dof": fit.reduced_chi2,
        "observations": [
            {k: o[k] for k in ("study", "key", "measured", "model", "z")} for o in obs
        ],
        "mathur_trajectory": traj,
    }
    if name in LOSO_FOR:
        loso = cal.leave_one_study_out(PARAMS)
        row["loso_sum_z2"] = float(sum(t["z"] ** 2 for r in loso for t in r["test"]))
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/g3_warm_start.json")
    args = ap.parse_args()
    orig = dict(cal.MATHUR_START)
    try:
        rows = [run(n, *sc) for n, sc in SCENARIOS.items()]
    finally:
        cal.MATHUR_START = orig
    for r in rows:
        z = {f"{o['study'][:6]}:{o['key']}": o for o in r["observations"]}
        t10, t25 = r["mathur_trajectory"][10], r["mathur_trajectory"][25]
        print(f"\n== {r['scenario']}  chi2/dof {r['chi2_dof']:.2f}  fit {r['fit']}  "
              f"bound {[k for k, b in r['at_bound'].items() if b]}"
              + (f"  LOSO sum z2 {r['loso_sum_z2']:.1f}" if "loso_sum_z2" in r else ""))  # fmt: skip
        for k, o in z.items():
            print(
                f"   {k:34s} meas {o['measured']:+6.2f} model {o['model']:+6.2f} z {o['z']:+5.2f}"
            )
        for amb, t in ((10, t10), (25, t25)):
            print(f"   liner {amb} C model {[round(v, 1) for v in t['liner']]} "
                  f"meas {[round(v, 1) for v in t['liner_measured']]} RMSE {t['liner_rmse']:.2f}; "
                  f"initial-rest skin change {t['skin_rest_change']:+.2f} "
                  f"(meas {t['skin_rest_change_measured']:+.2f})")  # fmt: skip
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

"""Evaluation for O2: separate socket and skin convection (pre-registered).

See docs/hypotheses/O2_socket_skin_convection.md. It compares the default
(one coefficient, h_base = 6) with h_socket_base = 3.4 while h_base (skin) stays
at 6. It covers the equilibrium and warm (23 °C) Mathur starts.
perfusion_scale and hyperemia_factor are refitted, and LOSO is run for the
warm starts. The Mathur liner sensors are compared at the liner-socket
interface.

    python scripts/o2_socket_skin_convection.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g3_warm_start as g3  # noqa: E402

from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
PARAMS = ["perfusion_scale", "hyperemia_factor"]
CASES = {"one coefficient (h_base 6)": {}, "split (socket 3.4, skin 6)": {"h_socket_base": 3.4}}
STARTS = {"equilibrium": None, "warm 23 C": 23.0}


def run(case, fixed, start_name, pre):
    orig = dict(cal.MATHUR_START)
    try:
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": pre}
        fit = cal.calibrate(PARAMS, fixed=fixed or None)
        theta = {**fixed, **fit.values}
        obs = cal.predict(theta)
        meas = g3.measured_liner()
        traj = {}
        for amb in (10, 25):
            liner, skin = g3.mathur_series(theta, amb)
            traj[amb] = {
                "liner": liner,
                "liner_rmse": float(np.sqrt(np.mean((np.array(liner) - meas[amb]["liner"]) ** 2))),
                "skin_rest_change": skin[1] - skin[0],
            }
        loso = cal.leave_one_study_out(PARAMS, fixed=fixed or None) if pre is not None else None
    finally:
        cal.MATHUR_START = orig
    return {
        "case": case,
        "fixed": fixed,
        "start": start_name,
        "fit": fit.values,
        "at_bound": fit.at_bound,
        "chi2_dof": fit.reduced_chi2,
        "loso_sum_z2": (
            None if loso is None else float(sum(t["z"] ** 2 for r in loso for t in r["test"]))
        ),
        "observations": [
            {k: o[k] for k in ("study", "key", "measured", "model", "z")} for o in obs
        ],
        "mathur_trajectory": traj,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/o2_socket_skin_convection.json")
    args = ap.parse_args()
    rows = [run(c, f, s, pre) for s, pre in STARTS.items() for c, f in CASES.items()]
    for r in rows:
        t10, t25 = r["mathur_trajectory"][10], r["mathur_trajectory"][25]
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        bound = [k for k, b in r["at_bound"].items() if b]
        print(
            f"\n== {r['case']} | {r['start']}: chi2/dof {r['chi2_dof']:.2f}{loso} "
            f"fit {r['fit']} bound {bound}"
        )
        for o in r["observations"]:
            print(
                f"   {o['study'] + ':' + o['key']:36s} meas {o['measured']:+6.2f} "
                f"model {o['model']:+6.2f} z {o['z']:+5.2f}"
            )
        print(
            f"   liner sensor 10 C {[round(v, 1) for v in t10['liner']]} RMSE "
            f"{t10['liner_rmse']:.2f}; 25 C RMSE {t25['liner_rmse']:.2f}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"rows": rows}, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

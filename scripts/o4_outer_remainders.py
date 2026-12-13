"""Evaluation for O4: bounds on the remaining outer-surface candidates (pre-registered).

See docs/hypotheses/O4_outer_remainders.md. Every scenario uses the warm Mathur start
and refits perfusion_scale and hyperemia_factor. The Mathur liner sensor is read at
the liner-socket interface. The wall offset (radiant_offset_c) and the pre-session
room temperature apply to the Mathur sessions only; emissivity and h_walk_scale apply
to every study.

    python scripts/o4_outer_remainders.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g3_warm_start as g3  # noqa: E402

from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
PARAMS = ["perfusion_scale", "hyperemia_factor"]

# name: (parameters for every study, Mathur wall offset K, Mathur pre-session room °C)
SCENARIOS = {
    "baseline": ({}, 0.0, 23.0),
    "emissivity 0.81": ({"emissivity": 0.81}, 0.0, 23.0),
    "emissivity 0.97": ({"emissivity": 0.97}, 0.0, 23.0),
    "walls +2 K": ({}, 2.0, 23.0),
    "walls +5 K": ({}, 5.0, 23.0),
    "pre-session 25 C": ({}, 0.0, 25.0),
    "pre-session 28 C": ({}, 0.0, 28.0),
    "h_walk_scale 1.5": ({"h_walk_scale": 1.5}, 0.0, 23.0),
    "h_walk_scale 1.0": ({"h_walk_scale": 1.0}, 0.0, 23.0),
    "joint": ({"emissivity": 0.81, "h_walk_scale": 1.0}, 5.0, 28.0),
}

_ORIG_PARAMS = cal._params


def _with_mathur_offset(offset):
    def params(theta, study):
        p = _ORIG_PARAMS(theta, study)
        return replace(p, radiant_offset_c=offset) if study == "mathur_2016" else p

    return params


def phases(series):
    return [series[i + 1] - series[i] for i in range(len(series) - 1)]


def run(name, fixed, offset, pre):
    orig_start = dict(cal.MATHUR_START)
    try:
        cal._params = _with_mathur_offset(offset)
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": pre}
        fit = cal.calibrate(PARAMS, fixed=fixed or None)
        theta = {**fixed, **fit.values}
        obs = cal.predict(theta)
        meas = g3.measured_liner()
        liner, _ = g3.mathur_series(theta, 10)
        liner25, _ = g3.mathur_series(theta, 25)
    finally:
        cal._params = _ORIG_PARAMS
        cal.MATHUR_START = orig_start
    m10, m25 = meas[10]["liner"], meas[25]["liner"]
    return {
        "scenario": name,
        "fixed": fixed,
        "mathur_wall_offset_k": offset,
        "mathur_pre_ambient_c": pre,
        "fit": fit.values,
        "at_bound": fit.at_bound,
        "chi2_dof": fit.reduced_chi2,
        "liner_10c": liner,
        "liner_10c_phases": phases(liner),
        "liner_rmse_10c": float(np.sqrt(np.mean((np.array(liner) - m10) ** 2))),
        "liner_rmse_25c": float(np.sqrt(np.mean((np.array(liner25) - m25) ** 2))),
        "observations": [
            {k: o[k] for k in ("study", "key", "measured", "model", "z")} for o in obs
        ],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/o4_outer_remainders.json")
    args = ap.parse_args()
    meas = g3.measured_liner()[10]["liner"]
    print(f"measured liner 10 C {[round(v, 1) for v in meas]} phases "
          f"{[round(v, 2) for v in phases(meas)]}")  # fmt: skip
    rows = [run(n, f, off, pre) for n, (f, off, pre) in SCENARIOS.items()]
    for r in rows:
        worst = max(r["observations"], key=lambda o: abs(o["z"]))
        bound = [k for k, b in r["at_bound"].items() if b]
        print(
            f"{r['scenario']:18s} chi2/dof {r['chi2_dof']:.2f} liner RMSE 10C "
            f"{r['liner_rmse_10c']:.2f} 25C {r['liner_rmse_25c']:.2f} | "
            f"{[round(v, 1) for v in r['liner_10c']]} phases "
            f"{[round(v, 2) for v in r['liner_10c_phases']]} | worst |z| "
            f"{worst['study']}:{worst['key']} {worst['z']:+.2f} | bound {bound}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"measured_liner_10c": meas, "rows": rows}, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

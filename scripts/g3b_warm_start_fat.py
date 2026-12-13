"""Evaluation for G3b: warm start together with the fat layer (pre-registered).

See docs/hypotheses/G3b_warm_start_with_fat.md. The Mathur sessions use the
warm-arrival start from 23 °C (G3 primary scenario). The Sherk et al. 2010
fat layers are applied as in scripts/h21_bound.py (geometry and skin
conductivity patched in this process only). For each case perfusion_scale
and hyperemia_factor are refitted, and leave-one-study-out is run.

    python scripts/g3b_warm_start_fat.py [--json out.json]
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
from h21_bound import SCENARIOS, k_layer  # noqa: E402

from amputee_thermal_model.core import parameters as par  # noqa: E402
from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
PARAMS = ["perfusion_scale", "hyperemia_factor"]
OUTER_MM = 45.0
WARM = {"initial_state": "steady_state", "pre_ambient_c": 23.0}


def run(name, layer_mm):
    orig = (cal.Geometry, g3.Geometry, par.MATERIAL_PROPERTIES["skin"], dict(cal.MATHUR_START))
    fixed = {}
    try:
        cal.MATHUR_START = dict(WARM)
        if layer_mm is not None:
            k = k_layer(layer_mm)
            geom = par.Geometry(
                r_muscle_out=(OUTER_MM - layer_mm) / 1000.0, skin_thickness=layer_mm / 1000.0
            )
            cal.Geometry = g3.Geometry = lambda: geom  # noqa: E731 - process-local patch
            par.MATERIAL_PROPERTIES["skin"] = replace(orig[2], k=k)
            fixed = {"k_skin_loc": k}
        fit = cal.calibrate(PARAMS, fixed=fixed)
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
                "skin_rest_change_measured": meas[amb]["skin_rest_change"],
            }
        loso = cal.leave_one_study_out(PARAMS, fixed=fixed)
    finally:
        cal.Geometry, g3.Geometry, par.MATERIAL_PROPERTIES["skin"], cal.MATHUR_START = orig
    return {
        "scenario": name,
        "layer_mm": layer_mm,
        "fit": fit.values,
        "at_bound": fit.at_bound,
        "chi2_dof": fit.reduced_chi2,
        "loso_sum_z2": float(sum(t["z"] ** 2 for r in loso for t in r["test"])),
        "observations": [
            {k: o[k] for k in ("study", "key", "measured", "model", "z")} for o in obs
        ],
        "mathur_trajectory": traj,
    }


SHOWN = (
    "ghoseiri_2021:bare_limb_surface_c",
    "klute_2014:walk_change_c",
    "mathur_2016:recovery_change_10c",
    "mathur_2016:walk_change_10c",
    "mathur_2016:walk_change_25c",
    "mathur_2016:recovery_change_25c",
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/g3b_warm_start_fat.json")
    args = ap.parse_args()
    rows = [run(n, mm) for n, mm in SCENARIOS.items()]
    for r in rows:
        o = {f"{x['study']}:{x['key']}": x for x in r["observations"]}
        t10, t25 = r["mathur_trajectory"][10], r["mathur_trajectory"][25]
        bound = [k for k, b in r["at_bound"].items() if b]
        print(
            f"\n== warm 23 C + {r['scenario']}: chi2/dof {r['chi2_dof']:.2f} "
            f"LOSO {r['loso_sum_z2']:.1f} fit {r['fit']} bound {bound}"
        )
        for k in SHOWN:
            print(
                f"   {k:36s} meas {o[k]['measured']:+6.2f} model {o[k]['model']:+6.2f} "
                f"z {o[k]['z']:+5.2f}"
            )
        print(
            f"   liner RMSE 10/25 C {t10['liner_rmse']:.2f}/{t25['liner_rmse']:.2f}; "
            f"initial-rest skin change 10 C {t10['skin_rest_change']:+.2f} "
            f"(meas {t10['skin_rest_change_measured']:+.2f})"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

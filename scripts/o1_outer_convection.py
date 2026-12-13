"""Evaluation for O1: sourced still-air convection at the socket (pre-registered).

See docs/hypotheses/O1_outer_convection.md. For h_base in (6.0, 4.0, 3.4) and
the equilibrium and warm (23 °C) Mathur starts, perfusion_scale and
hyperemia_factor are refitted; LOSO is run for the warm-start cases. The
Mathur liner sensors are compared at the liner-socket interface. Also prints
the Churchill-Chu natural-convection coefficient for a vertical 0.14 m surface.

    python scripts/o1_outer_convection.py [--json out.json]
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
H_VALUES = (6.0, 4.0, 3.4)
STARTS = {"equilibrium": None, "warm 23 C": 23.0}


def churchill_chu(height_m, t_air_c, dt_k):
    """Natural convection h (W/m²K) on a vertical surface, Churchill-Chu (all Ra)."""
    t_film = t_air_c + dt_k / 2 + 273.15
    nu = 1.5e-5 * (t_film / 293.15) ** 1.75  # air kinematic viscosity, m²/s
    k = 0.0257 * (t_film / 293.15) ** 0.85  # air conductivity, W/mK
    pr = 0.71
    alpha = nu / pr
    ra = 9.81 / t_film * dt_k * height_m**3 / (nu * alpha)
    nu_l = (0.825 + 0.387 * ra ** (1 / 6) / (1 + (0.492 / pr) ** (9 / 16)) ** (8 / 27)) ** 2
    return nu_l * k / height_m


def run(h, start_name, pre):
    orig = dict(cal.MATHUR_START)
    fixed = {"h_base": h}
    try:
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": pre}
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
            }
        loso = cal.leave_one_study_out(PARAMS, fixed=fixed) if pre is not None else None
    finally:
        cal.MATHUR_START = orig
    return {
        "h_base": h,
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
    ap.add_argument("--json", default="docs/changes/metrics/o1_outer_convection.json")
    args = ap.parse_args()
    cc = {
        f"air {ta:.0f} C, dT {dt:.0f} K": churchill_chu(0.14, ta, dt)
        for ta in (10.0, 25.0)
        for dt in (5.0, 10.0, 15.0)
    }
    print("Churchill-Chu, vertical 0.14 m: " + ", ".join(f"{k}: {v:.2f}" for k, v in cc.items()))
    rows = [run(h, s, pre) for s, pre in STARTS.items() for h in H_VALUES]
    for r in rows:
        o = {f"{x['study']}:{x['key']}": x for x in r["observations"]}
        t10, t25 = r["mathur_trajectory"][10], r["mathur_trajectory"][25]
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        bound = [k for k, b in r["at_bound"].items() if b]
        print(
            f"\n== h_base {r['h_base']} {r['start']}: chi2/dof {r['chi2_dof']:.2f}{loso} "
            f"fit {r['fit']} bound {bound}"
        )
        for k in SHOWN:
            print(
                f"   {k:36s} meas {o[k]['measured']:+6.2f} model {o[k]['model']:+6.2f} "
                f"z {o[k]['z']:+5.2f}"
            )
        print(
            f"   liner sensor 10 C {[round(v, 1) for v in t10['liner']]} RMSE "
            f"{t10['liner_rmse']:.2f}; 25 C RMSE {t25['liner_rmse']:.2f}; "
            f"10 C initial-rest skin {t10['skin_rest_change']:+.2f}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"churchill_chu": cc, "rows": rows}, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

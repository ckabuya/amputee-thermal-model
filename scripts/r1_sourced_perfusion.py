"""Evaluation for R1: resting perfusion fixed at sourced values (pre-registered).

See docs/hypotheses/R1_sourced_resting_perfusion.md. Warm Mathur start (23 °C).
The reference fits perfusion_scale and hyperemia_factor. The R1 cases fix
perfusion_scale at 0.7 (Gulati 2022) or 1.0 (default) and refit hyperemia_factor
only, each without and with A1 at its central setting (k 0.15, tau 30 min).
LOSO is run for the reference and the 0.7 cases.

    python scripts/r1_sourced_perfusion.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import o4_outer_remainders as o4  # noqa: E402

from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
BOTH = ["perfusion_scale", "hyperemia_factor"]
HYP = ["hyperemia_factor"]
A1 = {"arterial_cold_coeff": 0.15, "arterial_cold_tau_s": 1800.0}

# name: (fixed parameters, fitted parameters, run LOSO)
SCENARIOS = {
    "reference (fitted)": ({}, BOTH, True),
    "reference + A1": (dict(A1), BOTH, True),
    "scale 0.7": ({"perfusion_scale": 0.7}, HYP, True),
    "scale 0.7 + A1": ({"perfusion_scale": 0.7, **A1}, HYP, True),
    "scale 1.0": ({"perfusion_scale": 1.0}, HYP, False),
    "scale 1.0 + A1": ({"perfusion_scale": 1.0, **A1}, HYP, False),
}


def loso(fixed, params):
    orig = dict(cal.MATHUR_START)
    try:
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": 23.0}
        res = cal.leave_one_study_out(params, fixed=fixed or None)
    finally:
        cal.MATHUR_START = orig
    return float(sum(t["z"] ** 2 for r in res for t in r["test"]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/r1_sourced_perfusion.json")
    args = ap.parse_args()
    rows = []
    for name, (fixed, params, with_loso) in SCENARIOS.items():
        o4.PARAMS = params
        r = o4.run(name, fixed, 0.0, 23.0)
        r["fitted"] = params
        r["chi2"] = float(sum(o["z"] ** 2 for o in r["observations"]))
        r["loso_sum_z2"] = loso(fixed, params) if with_loso else None
        rows.append(r)
        z = {f"{o['study']}:{o['key']}": o for o in r["observations"]}
        rec = z["mathur_2016:recovery_change_10c"]
        loso_txt = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{name:20s} chi2 {r['chi2']:.2f} chi2/dof {r['chi2_dof']:.2f}{loso_txt} fit "
            f"{ {k: round(v, 3) for k, v in r['fit'].items()} } | G2 model {rec['model']:+.2f} "
            f"z {rec['z']:+.2f} | liner RMSE 10C {r['liner_rmse_10c']:.2f}"
        )
        for o in r["observations"]:
            print(
                f"     {o['study'] + ':' + o['key']:36s} meas {o['measured']:+6.2f} "
                f"model {o['model']:+6.2f} z {o['z']:+5.2f}"
            )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"rows": rows}, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

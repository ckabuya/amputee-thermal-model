"""Evaluation for A1: arterial inflow that cools with time in a cold room (pre-registered).

See docs/hypotheses/A1_arterial_inflow_cold.md. Warm Mathur start (23 °C), with
perfusion_scale and hyperemia_factor refitted. Baseline (k = 0), central
(k = 0.15, tau = 30 min) and the grid k in {0.08, 0.23} x tau in {15, 45} min.
LOSO is run for the baseline and the central case.

    python scripts/a1_arterial_inflow_cold.py [--json out.json]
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
PARAMS = ["perfusion_scale", "hyperemia_factor"]


def setting(k, tau_min):
    return {} if k == 0 else {"arterial_cold_coeff": k, "arterial_cold_tau_s": tau_min * 60.0}


SCENARIOS = {
    "baseline (k 0)": setting(0, 0),
    "central (k 0.15, tau 30 min)": setting(0.15, 30),
    "k 0.08, tau 15 min": setting(0.08, 15),
    "k 0.08, tau 45 min": setting(0.08, 45),
    "k 0.23, tau 15 min": setting(0.23, 15),
    "k 0.23, tau 45 min": setting(0.23, 45),
}
WITH_LOSO = ("baseline (k 0)", "central (k 0.15, tau 30 min)")


def loso(fixed):
    orig = dict(cal.MATHUR_START)
    try:
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": 23.0}
        res = cal.leave_one_study_out(PARAMS, fixed=fixed or None)
    finally:
        cal.MATHUR_START = orig
    return float(sum(t["z"] ** 2 for r in res for t in r["test"]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/a1_arterial_inflow_cold.json")
    args = ap.parse_args()
    rows = []
    for name, fixed in SCENARIOS.items():
        r = o4.run(name, fixed, 0.0, 23.0)
        r["loso_sum_z2"] = loso(fixed) if name in WITH_LOSO else None
        rows.append(r)
        z = {f"{o['study']}:{o['key']}": o for o in r["observations"]}
        rec = z["mathur_2016:recovery_change_10c"]
        loso_txt = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{name:30s} chi2/dof {r['chi2_dof']:.2f}{loso_txt} fit "
            f"{ {k: round(v, 3) for k, v in r['fit'].items()} } | G2 model {rec['model']:+.2f} "
            f"z {rec['z']:+.2f} | liner RMSE 10C {r['liner_rmse_10c']:.2f} phases "
            f"{[round(v, 2) for v in r['liner_10c_phases']]}"
        )
        for o in r["observations"]:
            print(
                f"     {o['study'] + ':' + o['key']:36s} model {o['model']:+6.2f} z {o['z']:+5.2f}"
            )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"rows": rows}, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

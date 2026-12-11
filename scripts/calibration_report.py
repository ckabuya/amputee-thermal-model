"""Calibration and cross-prediction report (v0.2.0 P2.1).

Fits shared physiological parameters to the verified observations in
``validation.calibration.OBSERVATIONS`` and predicts each study from a fit to
the others. Run from the repository root:

    python scripts/calibration_report.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import warnings

import numpy as np

from amputee_thermal_model.validation.calibration import (
    OBSERVATIONS,
    STUDY_CONDITIONS,
    calibrate,
    leave_one_study_out,
    predict,
)

warnings.filterwarnings("ignore")

FITS = {
    "two_param": ["perfusion_scale", "hyperemia_factor"],
    "three_param": ["perfusion_scale", "hyperemia_factor", "h_base"],
    # P1.6: can a free core-temperature rise close the walking gap?
    "core_param": ["perfusion_scale", "hyperemia_factor", "core_rise_walk_c"],
}


def _cal_dict(c) -> dict:
    return {
        "params": c.param_names,
        "values": {k: float(v) for k, v in c.values.items()},
        "std_error": {k: float(v) for k, v in c.std_error.items()},
        "at_bound": c.at_bound,
        "n_obs": c.n_obs,
        "dof": c.dof,
        "chi2": c.chi2,
        "reduced_chi2": c.reduced_chi2,
        "condition_number": c.condition_number,
        "correlation": np.round(c.correlation, 4).tolist(),
        "residuals": c.residuals,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the report to this JSON file")
    args = ap.parse_args()
    default = predict()
    report = {
        "observations": [o.__dict__ for o in OBSERVATIONS],
        "study_conditions": STUDY_CONDITIONS,
        "default": {
            "residuals": default,
            "chi2": float(sum(r["z"] ** 2 for r in default)),
        },
        "fits": {name: _cal_dict(calibrate(p)) for name, p in FITS.items()},
        "leave_one_study_out": leave_one_study_out(FITS["two_param"]),
    }
    text = json.dumps(report, indent=2, default=float)
    print(text)  # noqa: T201 - CLI output
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            fh.write(text)


if __name__ == "__main__":
    main()

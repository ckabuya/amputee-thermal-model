"""Roadmap 2.5: grid Bayesian calibration with posterior predictive intervals.

Evaluates the model on a 41 x 41 grid of (perfusion_scale, hyperemia_factor)
inside the calibration bounds, once per set-up, and reports:

* the posterior of both parameters (mean, sd, 95 % interval, mass at the bounds);
* for every observation, the 95 % interval from parameter uncertainty only and
  the posterior predictive interval including the observation scatter;
* leave-one-study-out: each study predicted from the posterior of the others,
  with whether the measurement falls inside the predictive interval.

Set-ups (refresh, docs/bayesian_calibration.md): A the default (equilibrium
start of the Mathur sessions), B the G3 warm start from 23 °C, C the sourced
configuration (fat node, dermis heat, A1 central, warm start) and D that with
the W1 walking heat path (E 1.4, friction 20 W/m²). See
src/amputee_thermal_model/validation/bayes.py.

    python scripts/bayes_calibration.py [--n 41] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import math
import warnings

from amputee_thermal_model.core.parameters import Geometry
from amputee_thermal_model.validation import bayes
from amputee_thermal_model.validation import calibration as cal

warnings.filterwarnings("ignore")

DERMIS = {"q_basal_skin_vol": 1827.0}  # G4c
A1 = {"arterial_cold_coeff": 0.15, "arterial_cold_tau_s": 1800.0}
WARM = {"initial_state": "steady_state", "pre_ambient_c": 23.0}


def sourced_geometry() -> Geometry:
    """G4c: Sherk 2010 composition inside 2.5 mm of skin at a 45 mm outer radius."""
    r_m = (45.0 - 2.5) * math.sqrt(1621.3 / (1621.3 + 1862.9))
    return Geometry(
        r_muscle_out=r_m / 1000.0,
        fat_thickness=(45.0 - 2.5 - r_m) / 1000.0,
        skin_thickness=0.0025,
    )


# name: (Mathur start, fixed parameters, geometry or None for the default)
SETUPS = {
    "A. default (equilibrium start)": (
        {"initial_state": "steady_state", "pre_ambient_c": None},
        {},
        None,
    ),
    "B. warm start 23 C (G3)": (WARM, {}, None),
    "C. sourced (fat node, dermis, A1, warm)": (WARM, {**DERMIS, **A1}, sourced_geometry),
    "D. sourced + E 1.4, friction 20 W/m2": (
        WARM,
        {**DERMIS, **A1, "skin_exercise_factor": 1.4, "interface_friction_w_m2": 20.0},
        sourced_geometry,
    ),
}


def run(name, setup, n):
    start, fixed, geometry = setup
    orig_start, orig_geom = dict(cal.MATHUR_START), cal.Geometry
    try:
        cal.MATHUR_START = dict(start)
        if geometry is not None:
            cal.Geometry = geometry  # process-local
        grid = bayes.evaluate_grid(n=n, fixed=fixed)
    finally:
        cal.MATHUR_START, cal.Geometry = orig_start, orig_geom
    full = bayes.posterior_summary(grid)
    loso = bayes.leave_one_study_out_posterior(grid)
    held = [o for r in loso for o in r["observations"] if not o["in_likelihood"]]
    return {
        "setup": name,
        "mathur_start": start,
        "fixed": fixed,
        "geometry_mm": (
            None
            if geometry is None
            else {
                "muscle_radius": geometry().r_muscle_out * 1e3,
                "fat": geometry().fat_thickness * 1e3,
                "skin": geometry().skin_thickness * 1e3,
            }
        ),
        "grid_n": n,
        "posterior": full,
        "loso": loso,
        "loso_coverage": {
            "inside": sum(o["measured_inside_predictive_95"] for o in held),
            "total": len(held),
        },
    }


def show(r):
    p = r["posterior"]
    print(f"\n== {r['setup']}  (grid {r['grid_n']}x{r['grid_n']})")
    for name, s in p["parameters"].items():
        b = s["mass_at_bound"]
        print(
            f"   {name:17s} mean {s['mean']:.3f} sd {s['sd']:.3f} 95% "
            f"[{s['q95'][0]:.3f}, {s['q95'][1]:.3f}]  mass at bounds "
            f"{b['low']:.3f}/{b['high']:.3f}"
        )
    print("   observation (all studies in likelihood): measured | model 95% | predictive 95%")
    for o in p["observations"]:
        m, q = o["model_95"], o["predictive_95"]
        flag = "" if o["measured_inside_predictive_95"] else "  OUTSIDE"
        print(
            f"   {o['study'][:7]}:{o['key']:22s} {o['measured']:+6.2f} | "
            f"[{m[0]:+.2f}, {m[1]:+.2f}] | [{q[0]:+.2f}, {q[1]:+.2f}]{flag}"
        )
    print("   leave-one-study-out (held-out study predicted from the others):")
    for res in r["loso"]:
        for o in res["observations"]:
            if o["in_likelihood"]:
                continue
            q = o["predictive_95"]
            flag = "" if o["measured_inside_predictive_95"] else "  OUTSIDE"
            print(
                f"   {o['study'][:7]}:{o['key']:22s} {o['measured']:+6.2f} | "
                f"predictive [{q[0]:+.2f}, {q[1]:+.2f}]{flag}"
            )
    c = r["loso_coverage"]
    print(f"   LOSO coverage of 95% predictive intervals: {c['inside']}/{c['total']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=41)
    ap.add_argument("--json", default="docs/changes/metrics/bayes_calibration.json")
    args = ap.parse_args()
    rows = []
    for name, setup in SETUPS.items():
        rows.append(run(name, setup, args.n))
        show(rows[-1])
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

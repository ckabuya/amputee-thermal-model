"""Roadmap 2.5: grid Bayesian calibration with posterior predictive intervals.

Evaluates the model on a 41 x 41 grid of (perfusion_scale, hyperemia_factor)
inside the calibration bounds, once per set-up, and reports:

* the posterior of both parameters (mean, sd, 95 % interval, mass at the bounds);
* for every observation, the 95 % interval from parameter uncertainty only and
  the posterior predictive interval including the observation scatter;
* leave-one-study-out: each study predicted from the posterior of the others,
  with whether the measurement falls inside the predictive interval.

Set-ups: the default (equilibrium start of the Mathur sessions) and the G3
warm start from 23 °C. See src/amputee_thermal_model/validation/bayes.py.

    python scripts/bayes_calibration.py [--n 41] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import warnings

from amputee_thermal_model.validation import bayes
from amputee_thermal_model.validation import calibration as cal

warnings.filterwarnings("ignore")
SETUPS = {
    "default (equilibrium start)": {"initial_state": "steady_state", "pre_ambient_c": None},
    "warm start 23 C (G3)": {"initial_state": "steady_state", "pre_ambient_c": 23.0},
}


def run(name, start, n):
    orig = dict(cal.MATHUR_START)
    try:
        cal.MATHUR_START = dict(start)
        grid = bayes.evaluate_grid(n=n)
    finally:
        cal.MATHUR_START = orig
    full = bayes.posterior_summary(grid)
    loso = bayes.leave_one_study_out_posterior(grid)
    held = [o for r in loso for o in r["observations"] if not o["in_likelihood"]]
    return {
        "setup": name,
        "mathur_start": start,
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
    rows = [run(name, start, args.n) for name, start in SETUPS.items()]
    for r in rows:
        show(r)
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

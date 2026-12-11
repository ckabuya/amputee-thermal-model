"""Global sensitivity report (v0.2.0 P2.2).

Morris screening and Sobol indices of the calibration observables with
respect to the factors in ``validation.sensitivity.DEFAULT_FACTORS``, plus
the reach of each observable over the sampled factor box. Run from the
repository root:

    python scripts/sensitivity_report.py [--r 40] [--n 256] [--json out.json]

n (k + 2) + r (k + 1) model runs (k = 13: 3840 + 560 by default, ~12 min).
"""

from __future__ import annotations

import argparse
import json
import time
import warnings

import numpy as np

from amputee_thermal_model.validation.calibration import OBSERVATIONS
from amputee_thermal_model.validation.sensitivity import (
    DEFAULT_FACTORS,
    OUTPUTS,
    reach,
    run_morris,
    run_sobol,
)

warnings.filterwarnings("ignore")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--r", type=int, default=40, help="Morris trajectories")
    ap.add_argument("--n", type=int, default=256, help="Sobol base sample (power of 2)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", help="write the report to this JSON file")
    args = ap.parse_args()
    names = [f.name for f in DEFAULT_FACTORS]
    measured = {f"{o.study}:{o.key}": (o.value, o.sd) for o in OBSERVATIONS}

    t0 = time.time()
    mor = run_morris(DEFAULT_FACTORS, r=args.r, seed=args.seed)
    t1 = time.time()
    sob = run_sobol(DEFAULT_FACTORS, n=args.n, seed=args.seed)
    t2 = time.time()
    Y = np.concatenate([mor["Y"], sob["Y"]])
    U = np.concatenate([mor["X"], sob["U"]])
    rch = reach(Y, U, DEFAULT_FACTORS)

    report = {
        "factors": [f.__dict__ for f in DEFAULT_FACTORS],
        "settings": {"morris_r": args.r, "sobol_n": args.n, "seed": args.seed},
        "runtime_s": {"morris": t1 - t0, "sobol": t2 - t1},
        "outputs": {},
    }
    for j, out in enumerate(OUTPUTS):
        value, sd = measured[out]
        r = rch[j]
        report["outputs"][out] = {
            "measured": value,
            "sd": sd,
            "reach_min": r["min"],
            "reach_max": r["max"],
            "measured_within_reach": bool(r["min"] <= value <= r["max"]),
            "argmax": r["argmax"],
            "sobol_output_sd": float(np.std(sob["Y"][:, j])),
            "morris": {
                n: {
                    "mu_star": float(mor["mu_star"][i, j]),
                    "mu": float(mor["mu"][i, j]),
                    "sigma": float(mor["sigma"][i, j]),
                }
                for i, n in enumerate(names)
            },
            "sobol": {
                n: {
                    "S1": float(sob["S1"][i, j]),
                    "S1_ci": sob["S1_ci"][:, i, j].tolist(),
                    "ST": float(sob["ST"][i, j]),
                    "ST_ci": sob["ST_ci"][:, i, j].tolist(),
                }
                for i, n in enumerate(names)
            },
        }

    for out, d in report["outputs"].items():
        top = sorted(d["sobol"].items(), key=lambda kv: -kv[1]["ST"])[:4]
        print(  # noqa: T201 - CLI output
            f"{out:42s} measured {d['measured']:+6.2f}  reach [{d['reach_min']:+6.2f}, "
            f"{d['reach_max']:+6.2f}]  ST: " + ", ".join(f"{n} {v['ST']:.2f}" for n, v in top)
        )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)


if __name__ == "__main__":
    main()

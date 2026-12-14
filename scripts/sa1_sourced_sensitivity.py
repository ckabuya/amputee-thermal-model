"""SA1: global sensitivity and reach on the sourced configuration (pre-registered).

See docs/hypotheses/SA1_sourced_sensitivity.md. The estimators, sample sizes
and seed are those of scripts/sensitivity_report.py (Morris r = 40, Sobol
N = 256, seed 0). What changes is the configuration around the factors:

* the base is the G4c central (sourced) configuration: Sherk 2010 composition
  at a 45 mm outer radius with 2.5 mm of dermis skin (1827 W/m³), perfusion
  0.7, A1 on (k 0.15, τ 1800 s), warm Mathur start (23 °C), fat ring with the
  S1 defaults;
* the 14 factors of ``validation.sensitivity.DEFAULT_FACTORS`` keep their
  ranges (comparability with P2.2/P2.3);
* five factors that exist only on the sourced basis are added with their
  sourced ranges (``SOURCED_FACTORS``).

    python scripts/sa1_sourced_sensitivity.py [--check] [--r 40] [--n 256] [--json out.json]

``--check`` only evaluates the central setting and compares it with the G4c
central re-run (docs/changes/metrics/rerun_s1/g4c_dermis_skin.json).
"""

from __future__ import annotations

import argparse
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np

from amputee_thermal_model.core import parameters as par
from amputee_thermal_model.validation import calibration as cal
from amputee_thermal_model.validation import sensitivity as sens

warnings.filterwarnings("ignore")

OUTER_MM, SKIN_MM = 45.0, 2.5  # G4c central: Gulati 2022 Table 3 lower-leg skin
MUSCLE, FAT, FAT_SD = 1621.3, 1862.9, 1397.4  # Sherk 2010, Table 2, mm²

# Fixed parameters of the sourced configuration (G4c central, re-run after S1).
SOURCED_FIXED = {
    "perfusion_scale": 0.7,
    "arterial_cold_coeff": 0.15,
    "arterial_cold_tau_s": 1800.0,
    "q_basal_skin_vol": 1827.0,
}
MATHUR_PRE_C = 23.0
CENTRAL_HYPEREMIA = 8.0  # G4c central refit, at its upper bound

SOURCED_FACTORS: tuple[sens.Factor, ...] = (
    sens.Factor(
        "fat_area_mm2", FAT - FAT_SD, FAT + FAT_SD,
        "Sherk 2010 Table 2 transtibial fat area, mean ± 1 SD (G4b scenarios)",
    ),
    sens.Factor(
        "arterial_cold_coeff", 0.09, 0.26,
        "A1 source audit: Bazett 1948 Table I paired within subject",
    ),
    sens.Factor("arterial_cold_tau_s", 900.0, 2700.0, "A1: 15-45 min (Bazett 1948)"),
    sens.Factor(
        "skin_exercise_factor", 1.0, 3.9,
        "H2.2b: none to calf reactive hyperaemia (1.4 thigh exercise, Tew 2010)",
    ),
    sens.Factor(
        "interface_friction_w_m2", 0.0, 55.0, "H2.4: sized from shear and slip data",
    ),
)  # fmt: skip

FACTORS: tuple[sens.Factor, ...] = sens.DEFAULT_FACTORS + SOURCED_FACTORS


def geometry(fat_area: float) -> par.Geometry:
    """Sherk's muscle share inside the skin at a 45 mm outer radius (as G4b/G4c)."""
    r_m = (OUTER_MM - SKIN_MM) * math.sqrt(MUSCLE / (MUSCLE + fat_area))
    return par.Geometry(
        r_muscle_out=r_m / 1000.0,
        fat_thickness=(OUTER_MM - SKIN_MM - r_m) / 1000.0,
        skin_thickness=SKIN_MM / 1000.0,
    )


def evaluate(theta: dict[str, float]) -> np.ndarray:
    """Model value of each calibration observable on the sourced basis."""
    theta = dict(theta)
    geom = geometry(float(theta.pop("fat_area_mm2", FAT)))
    full = {**SOURCED_FIXED, **theta}
    orig = (cal.Geometry, dict(cal.MATHUR_START))
    try:
        cal.Geometry = lambda: geom  # noqa: E731 - process-local, as in G4b/G4c
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": MATHUR_PRE_C}
        return sens.evaluate(full)
    finally:
        cal.Geometry, cal.MATHUR_START = orig[0], orig[1]


def central() -> dict[str, float]:
    return {"hyperemia_factor": CENTRAL_HYPEREMIA}


def check(path: str) -> float:
    ref = json.loads(Path(path).read_text(encoding="utf-8"))["rows"][0]
    want = {f"{o['study']}:{o['key']}": o["model"] for o in ref["observations"]}
    got = dict(zip(sens.OUTPUTS, evaluate(central()), strict=True))
    worst = 0.0
    for k in sens.OUTPUTS:
        d = got[k] - want[k]
        worst = max(worst, abs(d))
        print(f"{k:36s} G4c {want[k]:+8.4f}  SA1 {got[k]:+8.4f}  diff {d:+.2e}")
    print(f"largest |diff| {worst:.2e} °C")
    return worst


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--ref", default="docs/changes/metrics/rerun_s1/g4c_dermis_skin.json")
    ap.add_argument("--r", type=int, default=40, help="Morris trajectories")
    ap.add_argument("--n", type=int, default=256, help="Sobol base sample (power of 2)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--json", default="docs/changes/metrics/sa1_sourced_sensitivity.json")
    ap.add_argument("--save-samples", help="also write all factor settings and outputs (.npz)")
    args = ap.parse_args()
    if args.check:
        check(args.ref)
        return
    names = [f.name for f in FACTORS]
    measured = {f"{o.study}:{o.key}": (o.value, o.sd) for o in cal.OBSERVATIONS}
    central_y = dict(zip(sens.OUTPUTS, evaluate(central()), strict=True))

    t0 = time.time()
    mor = sens.run_morris(FACTORS, r=args.r, seed=args.seed, func=evaluate)
    t1 = time.time()
    print(f"Morris done in {t1 - t0:.0f} s", flush=True)
    sob = sens.run_sobol(FACTORS, n=args.n, seed=args.seed, func=evaluate)
    t2 = time.time()
    print(f"Sobol done in {t2 - t1:.0f} s", flush=True)
    Y = np.concatenate([mor["Y"], sob["Y"]])
    U = np.concatenate([mor["X"], sob["U"]])
    rch = sens.reach(Y, U, FACTORS)
    if args.save_samples:
        X = np.column_stack([f.scale(U[:, c]) for c, f in enumerate(FACTORS)])
        np.savez_compressed(
            args.save_samples, X=X, Y=Y, factors=np.array(names), outputs=np.array(sens.OUTPUTS)
        )

    report = {
        "base": {**SOURCED_FIXED, "mathur_pre_ambient_c": MATHUR_PRE_C,
                 "outer_radius_mm": OUTER_MM, "skin_mm": SKIN_MM},  # fmt: skip
        "factors": [f.__dict__ for f in FACTORS],
        "settings": {"morris_r": args.r, "sobol_n": args.n, "seed": args.seed,
                     "n_runs": int(len(Y))},  # fmt: skip
        "runtime_s": {"morris": t1 - t0, "sobol": t2 - t1},
        "outputs": {},
    }
    for j, out in enumerate(sens.OUTPUTS):
        value, sd = measured[out]
        r = rch[j]
        report["outputs"][out] = {
            "measured": value,
            "sd": sd,
            "central": central_y[out],
            "reach_min": r["min"],
            "reach_max": r["max"],
            "measured_within_reach": bool(r["min"] <= value <= r["max"]),
            "argmax": r["argmax"],
            "argmin": {
                f.name: float(f.scale(U[int(np.argmin(Y[:, j])), c])) for c, f in enumerate(FACTORS)
            },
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
                    "ST": float(sob["ST"][i, j]),
                    "S1_ci": [float(x) for x in sob["S1_ci"][:, i, j]],
                    "ST_ci": [float(x) for x in sob["ST_ci"][:, i, j]],
                }
                for i, n in enumerate(names)
            },
        }
        top = sorted(names, key=lambda n: -report["outputs"][out]["sobol"][n]["ST"])[:3]
        print(
            f"{out:36s} meas {value:+6.2f} central {central_y[out]:+6.2f} reach "
            f"[{r['min']:+6.2f}, {r['max']:+6.2f}] "
            f"{'in ' if report['outputs'][out]['measured_within_reach'] else 'OUT'} | "
            + ", ".join(f"{n} {report['outputs'][out]['sobol'][n]['ST']:.2f}" for n in top)
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

"""Evaluation for G4b: limb composition with the resolved fat node (pre-registered).

See docs/hypotheses/G4b_fat_node.md. As scripts/g4_limb_composition.py, but the
fat is the model's own fat node (Geometry.fat_thickness) between the muscle and
2 mm of skin, not a lumped skin layer. The calibration geometry is replaced in
this process only; perfusion_scale is fixed at 0.7, A1 is central, the Mathur
start is warm (23 °C) and only hyperemia_factor is refitted.

    python scripts/g4b_fat_node.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g3_warm_start as g3  # noqa: E402
import o4_outer_remainders as o4  # noqa: E402

from amputee_thermal_model.core import parameters as par  # noqa: E402
from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
OUTER_MM, SKIN_MM = 45.0, 2.0
MUSCLE, FAT, FAT_SD = 1621.3, 1862.9, 1397.4  # Sherk 2010, Table 2, mm²
BASE = {"perfusion_scale": 0.7, "arterial_cold_coeff": 0.15, "arterial_cold_tau_s": 1800.0}
HYP = ["hyperemia_factor"]


def geometry(fat_area: float) -> par.Geometry:
    """Sherk's muscle share inside 2 mm of skin at a 45 mm outer radius."""
    r_m = (OUTER_MM - SKIN_MM) * math.sqrt(MUSCLE / (MUSCLE + fat_area))
    return par.Geometry(
        r_muscle_out=r_m / 1000.0,
        fat_thickness=(OUTER_MM - SKIN_MM - r_m) / 1000.0,
        skin_thickness=SKIN_MM / 1000.0,
    )


SCENARIOS = {
    "central (Sherk mean)": (geometry(FAT), True),
    "fat -1 SD": (geometry(FAT - FAT_SD), False),
    "fat +1 SD": (geometry(FAT + FAT_SD), False),
}


def run(name, geom, with_loso):
    orig = (cal.Geometry, g3.Geometry, o4.PARAMS)
    fixed = dict(BASE)
    try:
        o4.PARAMS = HYP
        cal.Geometry = g3.Geometry = lambda: geom  # noqa: E731 - process-local
        r = o4.run(name, fixed, 0.0, 23.0)
        loso = None
        if with_loso:
            start = dict(cal.MATHUR_START)
            cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": 23.0}
            try:
                res = cal.leave_one_study_out(HYP, fixed=fixed)
            finally:
                cal.MATHUR_START = start
            loso = float(sum(t["z"] ** 2 for x in res for t in x["test"]))
    finally:
        cal.Geometry, g3.Geometry, o4.PARAMS = orig
    r["geometry_mm"] = {
        "muscle_radius": geom.r_muscle_out * 1e3,
        "fat": geom.fat_thickness * 1e3,
        "skin": geom.skin_thickness * 1e3,
    }
    r["chi2"] = float(sum(o["z"] ** 2 for o in r["observations"]))
    r["loso_sum_z2"] = loso
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/g4b_fat_node.json")
    args = ap.parse_args()
    rows = []
    for name, (geom, with_loso) in SCENARIOS.items():
        r = run(name, geom, with_loso)
        rows.append(r)
        gm = r["geometry_mm"]
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{name:22s} muscle {gm['muscle_radius']:.1f} fat {gm['fat']:.1f} mm "
            f"chi2 {r['chi2']:.2f} chi2/dof {r['chi2_dof']:.2f}{loso} "
            f"hyperemia {r['fit']['hyperemia_factor']:.2f} | liner RMSE 10/25 C "
            f"{r['liner_rmse_10c']:.2f}/{r['liner_rmse_25c']:.2f}"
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

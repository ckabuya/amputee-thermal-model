"""Evaluation for G4: residual-limb composition at sourced perfusion (pre-registered).

See docs/hypotheses/G4_limb_composition.md. The outer tissue radius is kept at 45 mm
(Bramley et al. 2021). The muscle core holds Sherk et al. 2010's muscle share of
the area inside 2 mm of skin, and the rest is fat (k 0.211 W/m·K), lumped with the
skin into one layer of series conductivity. The patch is applied in this process
only (as in scripts/h21_bound.py). perfusion_scale is fixed at 0.7 (R1), A1 is on
at its central setting, the Mathur start is warm (23 °C), and only
hyperemia_factor is refitted.

    python scripts/g4_limb_composition.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g3_warm_start as g3  # noqa: E402
import o4_outer_remainders as o4  # noqa: E402
from h21_bound import k_layer  # noqa: E402

from amputee_thermal_model.core import parameters as par  # noqa: E402
from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
OUTER_MM, SKIN_MM = 45.0, 2.0
MUSCLE, FAT, FAT_SD = 1621.3, 1862.9, 1397.4  # Sherk 2010, Table 2, mm²
BASE = {"perfusion_scale": 0.7, "arterial_cold_coeff": 0.15, "arterial_cold_tau_s": 1800.0}
HYP = ["hyperemia_factor"]


def layer_mm(fat_area: float) -> float:
    """Skin + fat layer thickness for Sherk's muscle share inside 2 mm of skin."""
    share = MUSCLE / (MUSCLE + fat_area)
    return OUTER_MM - (OUTER_MM - SKIN_MM) * math.sqrt(share)


SCENARIOS = {
    "R1 reference (no fat, 0.7 + A1)": (None, True),
    "central (Sherk mean)": (layer_mm(FAT), True),
    "fat -1 SD": (layer_mm(FAT - FAT_SD), False),
    "fat +1 SD": (layer_mm(FAT + FAT_SD), False),
}


def run(name, layer, with_loso):
    orig = (cal.Geometry, g3.Geometry, par.MATERIAL_PROPERTIES["skin"], o4.PARAMS)
    fixed = dict(BASE)
    try:
        o4.PARAMS = HYP
        if layer is not None:
            k = k_layer(layer)
            geom = par.Geometry(
                r_muscle_out=(OUTER_MM - layer) / 1000.0, skin_thickness=layer / 1000.0
            )
            cal.Geometry = g3.Geometry = lambda: geom  # noqa: E731 - process-local patch
            par.MATERIAL_PROPERTIES["skin"] = replace(orig[2], k=k)
            fixed["k_skin_loc"] = k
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
        cal.Geometry, g3.Geometry, par.MATERIAL_PROPERTIES["skin"], o4.PARAMS = orig
    r["layer_mm"] = layer
    r["muscle_radius_mm"] = None if layer is None else OUTER_MM - layer
    r["chi2"] = float(sum(o["z"] ** 2 for o in r["observations"]))
    r["loso_sum_z2"] = loso
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/g4_limb_composition.json")
    args = ap.parse_args()
    rows = []
    for name, (layer, with_loso) in SCENARIOS.items():
        r = run(name, layer, with_loso)
        rows.append(r)
        lay = "-" if layer is None else f"{layer:.1f} mm"
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{name:32s} layer {lay:8s} chi2 {r['chi2']:.2f} chi2/dof {r['chi2_dof']:.2f}{loso} "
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

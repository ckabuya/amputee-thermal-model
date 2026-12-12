"""Exploratory bound for hypothesis 2.2b: fat layer plus exercise skin perfusion.

The 2.1 bound showed that a fat layer fixes the bare limb (G4) but cuts the
walking rises; 2.4 showed that friction heat within the sourced range does
not restore them. Skin perfusion that rises with activity brings arterial
heat to the skin directly, bypassing the fat. This grid combines the Sherk
et al. 2010 fat thicknesses with skin perfusion multipliers at full activity
from 1 (off) through the sourced range (1.4 early exercise, Tew et al. 2010;
3.9 calf reactive hyperaemia, Hoffmann et al. 1995) to 8, beyond it, and
refits perfusion_scale and hyperemia_factor for each. The geometry is
patched in this process only, as in h21_bound.py.

    python scripts/h22b_bound.py [--json out.json]
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from h21_bound import KEYS, SCENARIOS, k_layer  # noqa: E402

from amputee_thermal_model.core import parameters as par  # noqa: E402
from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
FACTORS = (1.0, 1.4, 2.0, 3.9, 8.0)
OUTER_MM = 45.0


def run(layer_mm, e):
    from dataclasses import replace

    orig_geom, orig_skin = cal.Geometry, par.MATERIAL_PROPERTIES["skin"]
    fixed = {"skin_exercise_factor": e}
    try:
        if layer_mm is not None:
            k = k_layer(layer_mm)
            geom = par.Geometry(
                r_muscle_out=(OUTER_MM - layer_mm) / 1000.0, skin_thickness=layer_mm / 1000.0
            )
            cal.Geometry = lambda: geom  # noqa: E731 - process-local patch
            par.MATERIAL_PROPERTIES["skin"] = replace(orig_skin, k=k)
            fixed["k_skin_loc"] = k
        fit = cal.calibrate(["perfusion_scale", "hyperemia_factor"], fixed=fixed)
        res = cal.predict({**fixed, **fit.values})
    finally:
        cal.Geometry, par.MATERIAL_PROPERTIES["skin"] = orig_geom, orig_skin
    vals = {f"{s}:{k}": next(r for r in res if r["study"] == s and r["key"] == k) for s, k in KEYS}
    return {
        "layer_mm": layer_mm,
        "skin_exercise_factor": e,
        "model": {k: v["model"] for k, v in vals.items()},
        "measured": {k: v["measured"] for k, v in vals.items()},
        "chi2_dof": fit.reduced_chi2,
        "fit": fit.values,
        "at_bound": fit.at_bound,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/h22b_bound.json")
    args = ap.parse_args()
    rows = [run(SCENARIOS[n], q) for n, q in itertools.product(SCENARIOS, FACTORS)]
    meas = rows[0]["measured"]
    short = {k: k.split(":")[1][:14] for k in meas}
    print("Fat + exercise skin perfusion bound (recalibrated; geometry patched in process)")
    print("measured: " + ", ".join(f"{short[k]} {v:+.2f}" for k, v in meas.items()))
    print(
        f"{'fat':>9s} {'E_skin':>7s} "
        + " ".join(f"{short[k]:>15s}" for k in meas)
        + f" {'chi2/dof':>9s}  bound?"
    )
    for r in rows:
        fat = "none" if r["layer_mm"] is None else f"{r['layer_mm']:.1f} mm"
        hit = ",".join(k[:4] for k, b in r["at_bound"].items() if b) or "-"
        print(
            f"{fat:>9s} {r['skin_exercise_factor']:7.1f} "
            + " ".join(f"{r['model'][k]:15.2f}" for k in meas)
            + f" {r['chi2_dof']:9.2f}  {hit}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

"""Exploratory bound for hypothesis 2.4: fat layer plus liner-socket friction heat.

The 2.1 bound (scripts/h21_bound.py) showed that a fat layer fixes the bare
limb (G4) but cuts the walking rises, because walking heat comes from the
muscle. Friction heat is generated at the liner-socket interface and so
bypasses the fat. This grid combines the Sherk et al. 2010 fat thicknesses
with friction fluxes across the sourced range (2-55 W/m² at full activity)
and refits perfusion_scale and hyperemia_factor for each. The geometry is
patched in this process only, as in h21_bound.py.

    python scripts/h24_bound.py [--json out.json]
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
FRICTION = (0.0, 10.0, 20.0, 40.0, 55.0)
OUTER_MM = 45.0


def run(layer_mm, q):
    from dataclasses import replace

    orig_geom, orig_skin = cal.Geometry, par.MATERIAL_PROPERTIES["skin"]
    fixed = {"interface_friction_w_m2": q}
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
        "friction_w_m2": q,
        "model": {k: v["model"] for k, v in vals.items()},
        "measured": {k: v["measured"] for k, v in vals.items()},
        "chi2_dof": fit.reduced_chi2,
        "fit": fit.values,
        "at_bound": fit.at_bound,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/h24_bound.json")
    args = ap.parse_args()
    rows = [run(SCENARIOS[n], q) for n, q in itertools.product(SCENARIOS, FRICTION)]
    meas = rows[0]["measured"]
    short = {k: k.split(":")[1][:14] for k in meas}
    print("Fat + friction bound (recalibrated; geometry patched in process)")
    print("measured: " + ", ".join(f"{short[k]} {v:+.2f}" for k, v in meas.items()))
    print(
        f"{'fat':>9s} {'q W/m2':>7s} "
        + " ".join(f"{short[k]:>15s}" for k in meas)
        + f" {'chi2/dof':>9s}  bound?"
    )
    for r in rows:
        fat = "none" if r["layer_mm"] is None else f"{r['layer_mm']:.1f} mm"
        hit = ",".join(k[:4] for k, b in r["at_bound"].items() if b) or "-"
        print(
            f"{fat:>9s} {r['friction_w_m2']:7.0f} "
            + " ".join(f"{r['model'][k]:15.2f}" for k in meas)
            + f" {r['chi2_dof']:9.2f}  {hit}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

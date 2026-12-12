"""Exploratory bound for hypothesis 2.1 (subcutaneous fat layer).

Before a fat node is implemented, this asks whether a fat layer of the
measured size could move the open gaps at all (G2: 10 °C final-rest cooling;
G4: Ghoseiri bare-limb surface). The existing skin layer is thickened and
given the series conductivity of 2 mm skin plus fat; the muscle radius
shrinks to keep the outer radius. Nothing in the model code changes: the
geometry used by the calibration studies and the skin conductivity are
patched in this process only.

Layer thicknesses come from Sherk, Bemben & Bemben 2010 (Arch Phys Med Rehabil
91:1077-1081, Table 2; pQCT at the end of transtibial residual limbs, n=7):
muscle 1621 ± 711 mm², fat 1863 ± 1397 mm², converted to concentric annuli.
Fat conductivity 0.211 W/m·K (IT'IS V5.0 mean).

    python scripts/h21_bound.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from dataclasses import replace

from amputee_thermal_model.core import parameters as par
from amputee_thermal_model.validation import calibration as cal

warnings.filterwarnings("ignore")

K_SKIN = par.MATERIAL_PROPERTIES["skin"].k
K_FAT = 0.211  # IT'IS V5.0
SKIN_MM = 2.0
OUTER_MM = 45.0  # model default outer tissue radius (40 + 5)
MUSCLE, FAT, FAT_SD = 1621.0, 1862.9, 1397.4  # Sherk 2010, mm²


def sherk_layer_mm(fat_area: float) -> float:
    r = math.sqrt(MUSCLE / math.pi)
    return math.sqrt((MUSCLE + fat_area) / math.pi) - r


SCENARIOS = {
    "baseline": None,
    "fat -1 SD (3.1 mm)": sherk_layer_mm(FAT - FAT_SD),
    "fat mean (10.6 mm)": sherk_layer_mm(FAT),
    "fat +1 SD (16.7 mm)": sherk_layer_mm(FAT + FAT_SD),
}
KEYS = (
    ("ghoseiri_2021", "bare_limb_surface_c"),
    ("mathur_2016", "walk_change_10c"),
    ("mathur_2016", "recovery_change_10c"),
    ("mathur_2016", "recovery_change_25c"),
    ("klute_2014", "walk_change_c"),
)


def k_layer(t_mm: float) -> float:
    """Series conductivity of SKIN_MM of skin plus the rest as fat (planar)."""
    skin = min(SKIN_MM, t_mm)
    return t_mm / (skin / K_SKIN + (t_mm - skin) / K_FAT)


def run(layer_mm: float | None) -> dict:
    orig_geom, orig_skin = cal.Geometry, par.MATERIAL_PROPERTIES["skin"]
    try:
        if layer_mm is not None:
            k = k_layer(layer_mm)
            geom = par.Geometry(
                r_muscle_out=(OUTER_MM - layer_mm) / 1000.0, skin_thickness=layer_mm / 1000.0
            )
            cal.Geometry = lambda: geom  # noqa: E731 - process-local patch
            par.MATERIAL_PROPERTIES["skin"] = replace(orig_skin, k=k)
            fixed = {"k_skin_loc": k}
        else:
            k, fixed = K_SKIN, {}
        default = cal.predict(fixed)
        fit = cal.calibrate(["perfusion_scale", "hyperemia_factor"], fixed=fixed)
        refit = cal.predict({**fixed, **fit.values})
    finally:
        cal.Geometry, par.MATERIAL_PROPERTIES["skin"] = orig_geom, orig_skin

    def pick(res):
        return {
            f"{s}:{k}": next(r for r in res if r["study"] == s and r["key"] == k) for s, k in KEYS
        }

    return {
        "layer_mm": layer_mm,
        "k_layer": k,
        "default": {k: v["model"] for k, v in pick(default).items()},
        "measured": {k: v["measured"] for k, v in pick(default).items()},
        "refit": {k: v["model"] for k, v in pick(refit).items()},
        "refit_values": fit.values,
        "refit_chi2_dof": fit.reduced_chi2,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/h21_bound.json")
    args = ap.parse_args()
    out = {name: run(t) for name, t in SCENARIOS.items()}
    meas = out["baseline"]["measured"]
    print("Fat-layer bound (no model code changed; geometry patched in process)\n")
    print(f"{'observable':38s}{'measured':>9s}" + "".join(f"{n[:18]:>20s}" for n in out))
    for key in meas:
        row = "".join(f"{o['default'][key]:>9.2f} /{o['refit'][key]:>7.2f}  " for o in out.values())
        print(f"{key:38s}{meas[key]:>9.2f}  {row}")
    print("\n(each cell: current calibration / recalibrated perfusion_scale + hyperemia_factor)")
    for n, o in out.items():
        v = o["refit_values"]
        print(
            f"{n:22s} k_layer {o['k_layer']:.3f}  refit chi2/dof {o['refit_chi2_dof']:.2f}  "
            f"perfusion_scale {v['perfusion_scale']:.2f}  hyperemia {v['hyperemia_factor']:.2f}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

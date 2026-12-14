"""Evaluation for G4c: dermis properties for the skin node over resolved fat.

See docs/hypotheses/G4c_dermis_skin.md (pre-registered). Same setup as
scripts/g4b_fat_node.py (Sherk composition, perfusion 0.7, A1 central, warm
Mathur start, hyperaemia refitted), with the skin node given dermis heat
generation (IT'IS V5.0 and Gulati 2022 Table A1: 1827 W/m³) and the lower-leg
skin thickness of Gulati 2022 Table 3 (2.5 mm).

    python scripts/g4c_dermis_skin.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g4b_fat_node as g4b  # noqa: E402

DERMIS_Q = 1827.0  # W/m³, IT'IS V5.0 "Skin"; Gulati 2022 Table A1 skin-dermis
ITIS_SKIN_PERFUSION = 1.97e-3  # 1/s, IT'IS whole-body average (bound only)
SCALE = g4b.BASE["perfusion_scale"]

# name: (skin mm, extra fixed parameters, run LOSO)
SCENARIOS = {
    "central (sourced dermis)": (2.5, {"q_basal_skin_vol": DERMIS_Q}, True),
    "heat only (2 mm)": (2.0, {"q_basal_skin_vol": DERMIS_Q}, False),
    "upper bound (IT'IS perfusion)": (
        2.5,
        {"q_basal_skin_vol": DERMIS_Q, "perfusion_skin": ITIS_SKIN_PERFUSION / SCALE},
        False,
    ),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/g4c_dermis_skin.json")
    args = ap.parse_args()
    rows = []
    base, skin = dict(g4b.BASE), g4b.SKIN_MM
    for name, (skin_mm, extra, with_loso) in SCENARIOS.items():
        try:
            g4b.SKIN_MM = skin_mm
            g4b.BASE = {**base, **extra}
            r = g4b.run(name, g4b.geometry(g4b.FAT), with_loso)
        finally:
            g4b.SKIN_MM, g4b.BASE = skin, base
        rows.append(r)
        gm = r["geometry_mm"]
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{name:30s} muscle {gm['muscle_radius']:.1f} fat {gm['fat']:.1f} "
            f"skin {gm['skin']:.1f} mm chi2 {r['chi2']:.2f} chi2/dof "
            f"{r['chi2_dof']:.2f}{loso} hyperemia {r['fit']['hyperemia_factor']:.2f}"
            f" | liner RMSE 10/25 C {r['liner_rmse_10c']:.2f}/{r['liner_rmse_25c']:.2f}"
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

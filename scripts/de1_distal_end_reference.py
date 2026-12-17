"""Evaluation for DE1: a 2-D reference with a distal end (pre-registered).

See docs/hypotheses/DE1_distal_end_reference.md. Steady bare limb in the
Ghoseiri room on the sourced basis (Sherk composition at 45 mm, skin 2.5 mm,
dermis heat, perfusion scale 0.7), resolved in r and z:

* E0: L 0.25 m (Ghoseiri inclusion criterion), flat distal face;
* ES: L 0.13 m (OpenLimbTT median residual tibia);
* ER: L 0.25 m, distal exchange area x2 (rounded-end proxy).

Scored on Ghoseiri 2021 rows at 1/4, 1/2 and 3/4 of the length from the knee.

    python scripts/de1_distal_end_reference.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g4b_fat_node as g4b  # noqa: E402
import g4c_dermis_skin as g4c  # noqa: E402

from amputee_thermal_model.core.parameters import LINER_LIBRARY  # noqa: E402
from amputee_thermal_model.validation import calibration as cal  # noqa: E402
from amputee_thermal_model.validation import reference_2d as r2  # noqa: E402
from amputee_thermal_model.validation import reference_fd as fd  # noqa: E402

SKIN_MM = 2.5  # Gulati 2022 Table 3, lower leg (G4c, as W1/SB1/VC1)
CELLS = [
    # name, length (m), distal exchange-area factor
    ("E0", 0.25, 1.0),
    ("ES", 0.13, 1.0),
    ("ER", 0.25, 2.0),
]
ROWS = (0.25, 0.5, 0.75)  # Ghoseiri sensor rows, fraction of knee-to-end distance
# Ghoseiri 2021 Table 3 (row means, °C) and grand mean with SD (calibration target).
MEASURED_ROWS = {"proximal": 28.3, "middle": 28.0, "distal": 26.9}
GRAND_MEAN, GRAND_SD = 27.7, 0.83
DEFICIT_MEASURED = 1.1  # middle minus distal row
PENETRATION_K = 0.1  # °C


def basis():
    """Sourced geometry and Ghoseiri-room parameters (as SB1's baseline cell)."""
    skin = g4b.SKIN_MM
    try:
        g4b.SKIN_MM = SKIN_MM
        geom = g4b.geometry(g4b.FAT)
    finally:
        g4b.SKIN_MM = skin
    theta = {
        **g4b.BASE,
        "q_basal_skin_vol": g4c.DERMIS_Q,
        "hyperemia_factor": 8.0,  # sourced-basis fit; no effect at rest
        "skin_exercise_factor": 1.0,
        "interface_friction_w_m2": 0.0,
    }
    return geom, cal._params(theta, "ghoseiri_2021")


def lumped_bare_limb(geom, params) -> float:
    orig = cal.Geometry
    try:
        cal.Geometry = lambda: geom  # noqa: E731 - process-local
        return cal._ghoseiri(params)["bare_limb_surface_c"]
    finally:
        cal.Geometry = orig


def penetration_length(res: dict, length: float, ref: float) -> float:
    """Distance from the distal end beyond which the side-wall skin is within
    PENETRATION_K of ``ref`` (the 1-D value)."""
    z, s = res["z_centres"], res["side_surface_c"]
    off = np.abs(s - ref) >= PENETRATION_K
    return 0.0 if not off.any() else float(length - z[np.argmax(off)])


def run_cell(name, length, area, geom, params, one_d) -> dict:
    res = r2.solve_steady(r2.build_model(geom, params, length, end_area_factor=area))
    rows = [r2.side_surface_at(res, f * length) for f in ROWS]
    mean3 = float(np.mean(rows))
    return {
        "cell": name,
        "length_m": length,
        "end_area_factor": area,
        "rows_c": dict(zip(MEASURED_ROWS, rows, strict=True)),
        "three_row_mean_c": mean3,
        "three_row_mean_z": (mean3 - GRAND_MEAN) / GRAND_SD,
        "distal_deficit_c": rows[1] - rows[2],
        "mid_minus_1d_c": rows[1] - one_d,
        "mean_minus_1d_c": mean3 - one_d,
        "penetration_length_m": penetration_length(res, length, one_d),
        "end_face_centre_c": float(res["end_surface_c"][0]),
        "end_face_edge_c": float(res["end_surface_c"][-1]),
        "profile": {
            "z_m": res["z_centres"].tolist(),
            "side_surface_c": res["side_surface_c"].tolist(),
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/de1_distal_end_reference.json")
    args = ap.parse_args()

    geom, params = basis()
    lumped = lumped_bare_limb(geom, params)
    one_d = fd.bare_limb_surface_temperature(geom, LINER_LIBRARY["silicone_standard"], params)
    print(f"lumped {lumped:.3f}  1-D reference {one_d:.3f}")
    rows = [run_cell(*c, geom, params, one_d) for c in CELLS]
    for r in rows:
        rr = r["rows_c"]
        print(
            f"{r['cell']} L {r['length_m']:.2f} area x{r['end_area_factor']:.0f} | rows "
            f"{rr['proximal']:.2f}/{rr['middle']:.2f}/{rr['distal']:.2f} mean "
            f"{r['three_row_mean_c']:.2f} (z {r['three_row_mean_z']:+.2f}) | deficit "
            f"{r['distal_deficit_c']:+.3f} | mid-1D {r['mid_minus_1d_c']:+.4f} | penetration "
            f"{100 * r['penetration_length_m']:.1f} cm | end face {r['end_face_centre_c']:.2f}"
            f"/{r['end_face_edge_c']:.2f}",
            flush=True,
        )
    by = {r["cell"]: r for r in rows}
    e0, es = by["E0"], by["ES"]
    predictions = {
        "P1_E0_penetration_below_6cm": e0["penetration_length_m"] < 0.06,
        "P2_E0_deficit_below_0.5": e0["distal_deficit_c"] < 0.5,
        "P3_E0_mean_within_0.3_of_1d": abs(e0["mean_minus_1d_c"]) < 0.3,
        "P4_ES_deficit_larger_than_E0": es["distal_deficit_c"] > e0["distal_deficit_c"],
    }
    d1 = any(
        by[c]["distal_deficit_c"] >= DEFICIT_MEASURED / 2 and abs(by[c]["three_row_mean_z"]) <= 1
        for c in ("E0", "ER")
    )
    decision = "D1" if d1 else "D2"
    mid_valid = all(abs(r["mid_minus_1d_c"]) < 0.1 for r in rows)
    print(f"predictions {predictions}")
    print(f"decision {decision}; mid-limb 1-D valid in every cell: {mid_valid}")

    report = {
        "pre_registration": "docs/hypotheses/DE1_distal_end_reference.md",
        "measured": {"rows_c": MEASURED_ROWS, "grand_mean_c": GRAND_MEAN, "grand_sd_c": GRAND_SD,
                     "distal_deficit_c": DEFICIT_MEASURED},  # fmt: skip
        "lumped_bare_limb_c": lumped,
        "one_d_reference_c": one_d,
        "rows": rows,
        "predictions": predictions,
        "decision": decision,
        "mid_limb_1d_valid": mid_valid,
    }
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

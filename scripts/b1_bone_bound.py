"""B1: bound on a central bone core, in the resolved 1-D reference (pre-registered).

See docs/hypotheses/B1_bone_bound.md. For each bone tissue (IT'IS cortical bone,
yellow marrow) and radius (15 mm bound, 10 mm context), the reference is run
with and without the bone core on the sourced configuration, and nine
observables are compared (with bone minus without):

* O1 Ghoseiri bare limb: steady skin surface, bare, seated, 23 °C;
* O2 Klute 60/30/60 min at 23 °C, donning start: interface at the end of the
  rest, walking change, recovery change;
* O3 Mathur 10/10/15 min at 10 and 25 °C, steady start in the 23 °C
  pre-session room: walking change, recovery change.

    python scripts/b1_bone_bound.py [--json docs/changes/metrics/b1_bone_bound.json]
"""

from __future__ import annotations

import argparse
import json
import warnings
from dataclasses import replace

import numpy as np

from amputee_thermal_model import LINER_LIBRARY, ActivityProfile, Geometry, ThermalParameters
from amputee_thermal_model.validation.reference_fd import (
    BONE_TISSUES,
    FDGrid,
    bare_limb_surface_temperature,
    bone_spec,
    simulate_fd,
)

warnings.filterwarnings("ignore")

GEOM = Geometry(
    distal_taper_ratio=1.0, r_muscle_out=0.028991, fat_thickness=0.013509, skin_thickness=0.0025
)
LINER = LINER_LIBRARY["silicone_standard"]
PARAMS = ThermalParameters(
    q_basal_skin_vol=1827.0,
    perfusion_scale=0.7,
    hyperemia_factor=8.0,
    arterial_cold_coeff=0.15,
    arterial_cold_tau_s=1800.0,
    pre_ambient_c=23.0,
)
GRID = FDGrid(scale=2)
RADII_MM = (15.0, 10.0)


def observables(bone) -> dict[str, float]:
    out = {}
    # O1: bare limb in a 23 °C room (no pre-session room)
    p1 = replace(PARAMS, t_ambient=23.0, pre_ambient_c=None)
    out["O1_bare_limb_surface"] = bare_limb_surface_temperature(GEOM, LINER, p1, 0.0, GRID, bone)
    # O2: Klute protocol
    act = ActivityProfile(
        times_min=np.array([0, 60, 90, 150.0]), activities=np.array([0, 1, 0, 0.0])
    )
    te = np.array([0.0, 3600.0, 5400.0, 9000.0])
    r = simulate_fd(
        GEOM, LINER, replace(PARAMS, t_ambient=23.0), act, (0, 9000), te, "donning", GRID, bone=bone
    )
    T = r.T_interface
    out["O2_klute_rest_level"] = float(T[1])
    out["O2_klute_walk_change"] = float(T[2] - T[1])
    out["O2_klute_recovery_change"] = float(T[3] - T[2])
    # O3: Mathur protocol at 10 and 25 °C
    act = ActivityProfile(
        times_min=np.array([0, 10, 20, 35.0]), activities=np.array([0, 1, 0, 0.0])
    )
    te = np.array([0.0, 600.0, 1200.0, 2100.0])
    for amb in (10.0, 25.0):
        r = simulate_fd(
            GEOM, LINER, replace(PARAMS, t_ambient=amb), act, (0, 2100), te, "steady_state", GRID,
            bone=bone,
        )  # fmt: skip
        T = r.T_interface
        out[f"O3_mathur_{amb:.0f}c_walk_change"] = float(T[2] - T[1])
        out[f"O3_mathur_{amb:.0f}c_recovery_change"] = float(T[3] - T[2])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/b1_bone_bound.json")
    args = ap.parse_args()
    base = observables(None)
    print("no bone:", {k: round(v, 3) for k, v in base.items()})  # noqa: T201
    rows = []
    for r_mm in RADII_MM:
        for tissue in BONE_TISSUES:
            obs = observables(bone_spec(tissue, r_mm / 1000.0))
            delta = {k: obs[k] - base[k] for k in base}
            worst = max(delta, key=lambda k: abs(delta[k]))
            rows.append(
                {"tissue": tissue, "radius_mm": r_mm, "with_bone": obs, "delta": delta,
                 "max_abs_delta_c": abs(delta[worst]), "max_abs_delta_observable": worst}
            )  # fmt: skip
            print(  # noqa: T201
                f"{tissue:14s} r {r_mm:4.1f} mm  max |delta| {abs(delta[worst]):.3f} ({worst})  "
                + " ".join(f"{k.split('_', 1)[1]} {v:+.3f}" for k, v in delta.items())
            )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "configuration": "sourced (RS1), cylinder, silicone liner, grid scale 2",
                "threshold_c": 0.1,
                "no_bone": base,
                "rows": rows,
            },
            fh,
            indent=2,
        )
    print(f"wrote {args.json}")  # noqa: T201


if __name__ == "__main__":
    main()

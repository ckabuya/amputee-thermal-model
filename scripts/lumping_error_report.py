"""Lumping error of the production model against the 1-D reference (v0.2.0 P2.3).

Runs the Klute protocol (60 min rest, 30 min walk, 60 min rest) for three
liners, three ambients and both start states, with the muscle core resistance
of P0.2 ("uniform") and of P2.3 ("perfused"), and compares the skin-liner
interface temperature with the resolved finite-volume reference. V1 adds a
third set, "sourced": the G4c configuration with the fat node (Sherk
composition, 2.5 mm skin, dermis heat, perfusion 0.7, hyperaemia 8, A1 central
from a 23 °C pre-session room), against the reference with its fat layer. F1
adds "sourced_perfused_ring", the same set with the perfused-annulus fat ring
(``fat_ring_model="perfused"``). Run from the repository root:

    python scripts/lumping_error_report.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import warnings

import numpy as np

from amputee_thermal_model import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    ThermalParameters,
    simulate_subject,
)
from amputee_thermal_model.validation.reference_fd import FDGrid, simulate_fd

# V1 / G4c sourced configuration (cylinder for the reference).
SOURCED_GEOMETRY = Geometry(
    distal_taper_ratio=1.0, r_muscle_out=0.028991, fat_thickness=0.013509, skin_thickness=0.0025
)
SOURCED_PARAMS = {
    "q_basal_skin_vol": 1827.0,
    "perfusion_scale": 0.7,
    "hyperemia_factor": 8.0,
    "arterial_cold_coeff": 0.15,
    "arterial_cold_tau_s": 1800.0,
    "pre_ambient_c": 23.0,
    "fat_ring_model": "half_annulus",
}


def setup(model: str, amb: float):
    if model == "sourced":
        return SOURCED_GEOMETRY, ThermalParameters(t_ambient=amb, **SOURCED_PARAMS)
    if model == "sourced_perfused_ring":  # F1
        return SOURCED_GEOMETRY, ThermalParameters(
            t_ambient=amb, **{**SOURCED_PARAMS, "fat_ring_model": "perfused"}
        )
    return Geometry(distal_taper_ratio=1.0), ThermalParameters(
        t_ambient=amb, muscle_core_model=model
    )


warnings.filterwarnings("ignore")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the report to this JSON file")
    args = ap.parse_args()
    act = ActivityProfile(
        times_min=np.array([0, 60, 90, 150.0]), activities=np.array([0, 1, 0, 0.0])
    )
    te = np.arange(0.0, 9001.0, 30.0)
    i60, i90 = 120, 180
    rows = []
    for model in ("uniform", "perfused", "sourced", "sourced_perfused_ring"):
        for ln in ("silicone_standard", "pelite_foam_fabric", "tpe_cushion"):
            for amb in (10.0, 23.0, 30.0):
                for init in ("donning", "steady_state"):
                    g, p = setup(model, amb)
                    liner = LINER_LIBRARY[ln]
                    lum = simulate_subject(
                        "L", "h", g, liner, p, activity=act, t_span=(0, 9000), t_eval=te,
                        has_localized=False, initial_state=init,
                    )  # fmt: skip
                    ref = simulate_fd(g, liner, p, act, (0, 9000), te, init, FDGrid(scale=2))
                    ef = (
                        None
                        if ref.T_fat is None
                        else float(np.abs(lum.T_fat - ref.T_fat)[te >= 600].max())
                    )
                    e = lum.T_interface_intact - ref.T_interface
                    late = te >= 600
                    wl = lum.T_interface_intact[i90] - lum.T_interface_intact[i60]
                    wr = ref.T_interface[i90] - ref.T_interface[i60]
                    rows.append(
                        {
                            "muscle_core_model": model,
                            "liner": ln,
                            "t_ambient": amb,
                            "initial_state": init,
                            "max_abs_error_c": float(np.abs(e).max()),
                            "max_abs_error_after_10min_c": float(np.abs(e[late]).max()),
                            "walk_change_lumped_c": float(wl),
                            "walk_change_reference_c": float(wr),
                            "max_abs_fat_mean_error_after_10min_c": ef,
                        }
                    )
                    r = rows[-1]
                    print(  # noqa: T201 - CLI output
                        f"{model:8s} {ln:19s} {amb:4.0f} {init:12s} "
                        f"max|e| {r['max_abs_error_c']:.3f} "
                        f"(>10 min {r['max_abs_error_after_10min_c']:.3f})  "
                        f"walk lumped {wl:+.2f} reference {wr:+.2f}"
                    )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(
                {"protocol": "Klute 60/30/60 min", "grid_scale": 2, "rows": rows}, fh, indent=2
            )


if __name__ == "__main__":
    main()

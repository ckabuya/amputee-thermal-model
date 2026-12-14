"""Lumping error of the production model against the 1-D reference (v0.2.0 P2.3).

Runs the Klute protocol (60 min rest, 30 min walk, 60 min rest) for three
liners, three ambients and both start states, with the muscle core resistance
of P0.2 ("uniform") and of P2.3 ("perfused"), and compares the skin-liner
interface temperature with the resolved finite-volume reference. V1 adds a
third set, "sourced": the G4c configuration with the fat node (Sherk
composition, 2.5 mm skin, dermis heat, perfusion 0.7, hyperaemia 8, A1 central
from a 23 °C pre-session room), against the reference with its fat layer. F1
adds "sourced_perfused_ring", the same set with the perfused-annulus fat ring
(``fat_ring_model="perfused"``). S1 adds "sourced_split" and
"sourced_perfused_split": the two ring models with the fat split into two
nodes (``fat_nodes=2``). ``--steady`` adds the steady-state diagnostic of V1
(rest, A1 off, grid scale 4, 23 and 10 °C). Run from the repository root:

    python scripts/lumping_error_report.py [--json out.json] [--sets a,b] [--steady]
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
    # The V1 fat representation, pinned (the defaults changed in S1).
    "fat_ring_model": "half_annulus",
    "fat_nodes": 1,
}


SETS = (
    "uniform",
    "perfused",
    "sourced",
    "sourced_perfused_ring",
    "sourced_split",
    "sourced_perfused_split",
)
SOURCED_VARIANTS = {
    "sourced": {},
    "sourced_perfused_ring": {"fat_ring_model": "perfused"},  # F1
    "sourced_split": {"fat_nodes": 2},  # S1
    "sourced_perfused_split": {"fat_ring_model": "perfused", "fat_nodes": 2},  # S1
}


def setup(model: str, amb: float, **extra):
    if model in SOURCED_VARIANTS:
        return SOURCED_GEOMETRY, ThermalParameters(
            t_ambient=amb, **{**SOURCED_PARAMS, **SOURCED_VARIANTS[model], **extra}
        )
    return Geometry(distal_taper_ratio=1.0), ThermalParameters(
        t_ambient=amb, muscle_core_model=model
    )


warnings.filterwarnings("ignore")


def fat_mean(lum, p) -> np.ndarray:
    """Capacity-weighted mean of the lumped fat node(s) (one node: T_fat)."""
    if lum.T_fat_inner is None:
        return lum.T_fat
    from amputee_thermal_model.core.solver import compute_conductances

    g = SOURCED_GEOMETRY.with_liner(LINER_LIBRARY["silicone_standard"])
    c = compute_conductances(g, LINER_LIBRARY["silicone_standard"], p)
    return (c.C_fat * lum.T_fat + c.C_fat_in * lum.T_fat_inner) / (c.C_fat + c.C_fat_in)


def steady_diagnostic(sets) -> list[dict]:
    """V1 diagnostic: steady interface error at rest, A1 off, grid scale 4."""
    rest = ActivityProfile(times_min=np.array([0, 10.0]), activities=np.array([0, 0.0]))
    te = np.array([0.0])
    liner = LINER_LIBRARY["silicone_standard"]
    out = []
    for model in sets:
        if model not in SOURCED_VARIANTS:
            continue
        for amb in (23.0, 10.0):
            g, p = setup(model, amb, arterial_cold_coeff=0.0, pre_ambient_c=None)
            lum = simulate_subject(
                "S", "h", g, liner, p, activity=rest, t_span=(0, 600), t_eval=te,
                has_localized=False, initial_state="steady_state",
            )  # fmt: skip
            ref = simulate_fd(g, liner, p, rest, (0, 600), te, "steady_state", FDGrid(scale=4))
            e = float(lum.T_interface_intact[0] - ref.T_interface[0])
            out.append({"set": model, "t_ambient": amb, "steady_interface_error_c": e})
            print(f"steady {model:24s} {amb:4.0f}  lumped - reference {e:+.4f}")  # noqa: T201
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the report to this JSON file")
    ap.add_argument("--sets", default=",".join(SETS), help="comma-separated sets to run")
    ap.add_argument("--steady", action="store_true", help="add the V1 steady diagnostic")
    args = ap.parse_args()
    sets = [x for x in args.sets.split(",") if x]
    if unknown := set(sets) - set(SETS):
        raise SystemExit(f"unknown sets: {sorted(unknown)}")
    steady = steady_diagnostic(sets) if args.steady else []
    act = ActivityProfile(
        times_min=np.array([0, 60, 90, 150.0]), activities=np.array([0, 1, 0, 0.0])
    )
    te = np.arange(0.0, 9001.0, 30.0)
    i60, i90 = 120, 180
    rows = []
    for model in sets:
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
                        else float(np.abs(fat_mean(lum, p) - ref.T_fat)[te >= 600].max())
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
                        f"{model:22s} {ln:19s} {amb:4.0f} {init:12s} "
                        f"max|e| {r['max_abs_error_c']:.3f} "
                        f"(>10 min {r['max_abs_error_after_10min_c']:.3f})  "
                        f"walk lumped {wl:+.2f} reference {wr:+.2f}"
                    )
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            report = {"protocol": "Klute 60/30/60 min", "grid_scale": 2, "rows": rows}
            if steady:
                report["steady_diagnostic"] = {"grid_scale": 4, "rows": steady}
            json.dump(report, fh, indent=2)


if __name__ == "__main__":
    main()

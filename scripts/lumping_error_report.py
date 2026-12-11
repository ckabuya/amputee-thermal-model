"""Lumping error of the production model against the 1-D reference (v0.2.0 P2.3).

Runs the Klute protocol (60 min rest, 30 min walk, 60 min rest) for three
liners, three ambients and both start states, with the muscle core resistance
of P0.2 ("uniform") and of P2.3 ("perfused"), and compares the skin-liner
interface temperature with the resolved finite-volume reference. Run from the
repository root:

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

warnings.filterwarnings("ignore")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the report to this JSON file")
    args = ap.parse_args()
    g = Geometry(distal_taper_ratio=1.0)
    act = ActivityProfile(
        times_min=np.array([0, 60, 90, 150.0]), activities=np.array([0, 1, 0, 0.0])
    )
    te = np.arange(0.0, 9001.0, 30.0)
    i60, i90 = 120, 180
    rows = []
    for model in ("uniform", "perfused"):
        for ln in ("silicone_standard", "pelite_foam_fabric", "tpe_cushion"):
            for amb in (10.0, 23.0, 30.0):
                for init in ("donning", "steady_state"):
                    p = ThermalParameters(t_ambient=amb, muscle_core_model=model)
                    liner = LINER_LIBRARY[ln]
                    lum = simulate_subject(
                        "L", "h", g, liner, p, activity=act, t_span=(0, 9000), t_eval=te,
                        has_localized=False, initial_state=init,
                    )  # fmt: skip
                    ref = simulate_fd(g, liner, p, act, (0, 9000), te, init, FDGrid(scale=2))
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

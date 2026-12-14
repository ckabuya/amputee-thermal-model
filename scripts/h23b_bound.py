"""Sweat-evaporation bound (roadmap 2.3) recomputed on the fat-node configuration.

See the "Recompute after 2.1" section of docs/hypotheses/H2.3_sweat_evaporation.md
(pre-registered). Same two steps as scripts/h23_bound.py, on the Mathur
subject-1 geometry and liner with the G4c configuration: Sherk composition
inside 2.5 mm of skin (fat node), dermis heat 1827 W/m³, perfusion_scale 0.7
and A1 central, evaluated with A1 unrelaxed (t = 0) and fully relaxed.

    python scripts/h23b_bound.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g4b_fat_node as g4b  # noqa: E402

from amputee_thermal_model.core.solver import (  # noqa: E402
    LATENT_HEAT_VAPORIZATION_J_KG,
    compute_conductances,
    create_ode_system,
    microclimate_moisture,
    prosthesis_steady_state,
)
from amputee_thermal_model.subjects.profiles import ALL_BENCHMARKS  # noqa: E402

SEAL_MULTIPLIERS = (1.0, 10.0, 100.0)
DQ_VOL = -2000.0  # W/m³ probe change of skin heat generation
GAP_C = 0.83  # G4c central: Mathur 10 °C final rest -0.86 vs -1.69 measured
CONFIG = {
    "perfusion_scale": 0.7,
    "q_basal_skin_vol": 1827.0,
    "arterial_cold_coeff": 0.15,
    "arterial_cold_tau_s": 1800.0,
    "pre_ambient_c": 23.0,
}
TIMES = {"A1 unrelaxed (t = 0)": 0.0, "A1 relaxed": 1.0e6}


def fat_geometry(subject_geometry):
    skin = g4b.SKIN_MM
    try:
        g4b.SKIN_MM = 2.5
        g = g4b.geometry(g4b.FAT)
    finally:
        g4b.SKIN_MM = skin
    return replace(
        subject_geometry,
        r_muscle_out=g.r_muscle_out,
        fat_thickness=g.fat_thickness,
        skin_thickness=g.skin_thickness,
    )


def steady(geometry, liner, params, t0):
    geom = geometry.with_liner(liner)
    c = compute_conductances(geom, liner, params)
    ode = create_ode_system(c, liner, params, lambda _t: 0.0, True, geometry=geom)
    return prosthesis_steady_state(ode, ode.n_temp, t0, 0.0), c, ode


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/h23b_bound.json")
    args = ap.parse_args()
    report = {}
    for b in ALL_BENCHMARKS:
        if not b.name.startswith("mathur") or not b.name.endswith("subject1"):
            continue
        s = b.subject
        geom = fat_geometry(s.geometry)
        p = replace(s.params, **CONFIG)
        for label, t0 in TIMES.items():
            T0, c, ode = steady(geom, s.liner, p, t0)
            q1 = replace(p, q_basal_skin_vol=p.q_basal_skin_vol + DQ_VOL)
            T1, _, _ = steady(geom, s.liner, q1, t0)
            sink_w_m2 = -DQ_VOL * (c.V_skin_intact + c.V_skin_loc) / ode.skin_area_m2
            per_w = (T0[3] - T1[3]) / sink_w_m2  # liner inner node, °C per W/m²
            latent = {}
            for m in SEAL_MULTIPLIERS:
                q = replace(p, liner_seal_factor=p.liner_seal_factor * m)
                mc = microclimate_moisture(T0[1], 0.0, q.skin_film_capacity_kg_m2, q)
                latent[m] = mc["E"] * LATENT_HEAT_VAPORIZATION_J_KG
            key = f"{b.name} | {label}"
            report[key] = {
                "t_ambient": p.t_ambient,
                "rh": p.rh,
                "liner_seal_factor": p.liner_seal_factor,
                "fat_mm": geom.fat_thickness * 1e3,
                "skin_c": float(T0[1]),
                "fat_c": float(T0[ode.n_temp - 1]),
                "interface_c": float(T0[3]),
                "interface_c_per_w_m2": float(per_w),
                "latent_w_m2_by_seal_multiplier": {str(k): float(v) for k, v in latent.items()},
                "max_cooling_c_by_seal_multiplier": {
                    str(k): float(v * per_w) for k, v in latent.items()
                },
                "w_m2_needed_for_gap": GAP_C / per_w,
            }
            print(
                f"{key}: Ta {p.t_ambient:.0f} C, skin {T0[1]:.2f} C, interface "
                f"{T0[3]:.2f} C; {per_w * 10:.3f} C per 10 W/m2 removed; "
                f"gap {GAP_C} C needs {GAP_C / per_w:.0f} W/m2"
            )
            for m in SEAL_MULTIPLIERS:
                print(
                    f"   seal x{m:g} ({p.liner_seal_factor * m:g}): wet-skin latent "
                    f"{latent[m]:.2f} W/m2 -> at most {latent[m] * per_w:.3f} C"
                )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

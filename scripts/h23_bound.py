"""Upper bound on interface cooling from sweat evaporation (roadmap 2.3).

Computed before any sweating mechanism is implemented
(docs/hypotheses/H2.3_sweat_evaporation.md). Under the v0.3.0 moisture model,
latent heat leaves the limb only as vapour escaping through the liner, so:

1. the largest latent loss is that of fully wet skin at the steady skin
   temperature, for the ledger seal factor and for 10x and 100x leakier
   liners, at 10 and 25 °C (Mathur conditions);
2. the steady interface response to a heat sink at the skin is computed by
   lowering skin heat generation by a known amount.

Their product bounds the cooling any sweat drive could cause: sweat cannot
evaporate faster than the escape path allows.

    python scripts/h23_bound.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace

from amputee_thermal_model.core.solver import (
    LATENT_HEAT_VAPORIZATION_J_KG,
    compute_conductances,
    create_ode_system,
    microclimate_moisture,
    prosthesis_steady_state,
)
from amputee_thermal_model.subjects.profiles import ALL_BENCHMARKS

SEAL_MULTIPLIERS = (1.0, 10.0, 100.0)
DQ_VOL = -2000.0  # W/m³ change of skin heat generation used as the probe sink
GAP_C = 2.0  # model +0.4 °C vs measured -1.5 to -1.8 °C (verification §3.1b)


def steady(subject, params):
    geom = subject.geometry.with_liner(subject.liner)
    c = compute_conductances(geom, subject.liner, params)
    ode = create_ode_system(c, subject.liner, params, lambda _t: 0.0, True, geometry=geom)
    return prosthesis_steady_state(ode, 6, 0.0, 0.0), c, ode


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/h23_bound.json")
    args = ap.parse_args()
    report = {}
    for b in ALL_BENCHMARKS:
        if not b.name.startswith("mathur") or not b.name.endswith("subject1"):
            continue
        s, p = b.subject, b.subject.params
        T0, c, ode = steady(s, p)
        T1, _, _ = steady(s, replace(p, q_basal_skin_vol=p.q_basal_skin_vol + DQ_VOL))
        sink_w_m2 = -DQ_VOL * (c.V_skin_intact + c.V_skin_loc) / ode.skin_area_m2
        per_w = (T0[3] - T1[3]) / sink_w_m2  # interface (liner node) °C per W/m² removed
        latent = {}
        for m in SEAL_MULTIPLIERS:
            q = replace(p, liner_seal_factor=p.liner_seal_factor * m)
            mc = microclimate_moisture(T0[1], 0.0, q.skin_film_capacity_kg_m2, q)
            latent[m] = mc["E"] * LATENT_HEAT_VAPORIZATION_J_KG
        report[b.name] = {
            "t_ambient": p.t_ambient,
            "rh": p.rh,
            "skin_c": float(T0[1]),
            "interface_c": float(T0[3]),
            "interface_c_per_w_m2": float(per_w),
            "latent_w_m2_by_seal_multiplier": {str(k): float(v) for k, v in latent.items()},
            "max_cooling_c_by_seal_multiplier": {
                str(k): float(v * per_w) for k, v in latent.items()
            },
            "w_m2_needed_for_gap": GAP_C / per_w,
        }
        print(
            f"{b.name}: Ta {p.t_ambient:.0f} C, skin {T0[1]:.2f} C; "
            f"interface {per_w * 10:.2f} C per 10 W/m2 removed; "
            f"{GAP_C:.0f} C needs {GAP_C / per_w:.0f} W/m2"
        )
        for m in SEAL_MULTIPLIERS:
            print(
                f"   seal x{m:g} ({p.liner_seal_factor * m:g}): wet-skin latent loss "
                f"{latent[m]:.2f} W/m2 -> at most {latent[m] * per_w:.2f} C cooling"
            )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

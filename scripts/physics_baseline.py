"""Physics baseline metrics for the v0.2.0 revision.

Prints a fixed set of physically meaningful metrics so that every change in
docs/changes/v0.2.0_physics_revision.md can quote before/after numbers produced
by the same code. Run from the repository root:

    python scripts/physics_baseline.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import time
import warnings

import numpy as np

from amputee_thermal_model.core.parameters import (
    DEFAULT_ACTIVITY,
    LINER_LIBRARY,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import compute_conductances, simulate_subject
from amputee_thermal_model.subjects.generator import VirtualSubjectGenerator
from amputee_thermal_model.validation.analysis import dimensionless_groups
from amputee_thermal_model.validation.benchmarks import compare_to_benchmark

warnings.filterwarnings("ignore")


def _idx(t_min: np.ndarray, m: float) -> int:
    return int(np.argmin(np.abs(t_min - m)))


def walk_metrics(t_ambient: float) -> dict:
    liner = LINER_LIBRARY["silicone_standard"]
    r = simulate_subject(
        "BASE", "healthy", Geometry(), liner, ThermalParameters(t_ambient=t_ambient)
    )
    t = r.time_min
    s = r.T_skin_intact
    return {
        "skin_t0": float(s[0]),
        "skin_10": float(s[_idx(t, 10)]),
        "skin_20": float(s[_idx(t, 20)]),
        "skin_35": float(s[_idx(t, 35)]),
        "walk_rise": float(s[_idx(t, 20)] - s[_idx(t, 10)]),
        "rest_drift_0_10": float(s[_idx(t, 10)] - s[0]),
        "muscle_20": float(r.T_muscle[_idx(t, 20)]),
        "socket_10": float(r.T_socket[_idx(t, 10)]),
        # v0.2.0 P1.3: default start is steady state; interface = sensor reading.
        "initial_state": r.initial_state,
        "iface_walk_rise": (
            float(r.T_interface_intact[_idx(t, 20)] - r.T_interface_intact[_idx(t, 10)])
            if r.T_interface_intact is not None
            else None
        ),
    }


def doffing_metrics() -> dict:
    """10 min walk, 5 min doffed (seated), 10 min walk; 23 °C (v0.2.0 P1.4)."""
    from amputee_thermal_model.core.parameters import ActivityProfile

    act = ActivityProfile.socket_doffing(walk_min=10, doff_min=5, post_doff_min=10)
    t_eval = np.arange(0, 1501, 30.0)
    out = {}
    for model in ("bare_limb", "legacy"):
        p = ThermalParameters(
            t_ambient=23.0,
            doffing_active=True,
            doffing_start_min=10,
            doffing_duration_min=5,
            doffing_model=model,
            solver_method="RK45" if model == "bare_limb" else "LSODA",
        )
        t0 = time.perf_counter()
        r = simulate_subject(
            "DOFF",
            "healthy",
            Geometry(),
            LINER_LIBRARY["silicone_standard"],
            p,
            activity=act,
            t_span=(0, 1500),
            t_eval=t_eval,
        )
        t = r.time_min
        out[model] = {
            "seconds": time.perf_counter() - t0,
            "skin_10": float(r.T_skin_intact[_idx(t, 10)]),
            "skin_15": float(r.T_skin_intact[_idx(t, 15)]),
            "skin_drop_doffed": float(r.T_skin_intact[_idx(t, 10)] - r.T_skin_intact[_idx(t, 15)]),
            "liner_15": float(r.T_liner_intact[_idx(t, 15)]),
            "socket_15": float(r.T_socket[_idx(t, 15)]),
            "skin_25": float(r.T_skin_intact[_idx(t, 25)]),
        }
    return out


def resistances() -> dict:
    g = Geometry()
    liner = LINER_LIBRARY["silicone_standard"]
    g.r_liner_out = g.r_skin_out + liner.thickness_m
    p = ThermalParameters(localized_fraction=0.15)
    c = compute_conductances(g, liner, p)
    return {
        "R_muscle_skin_K_W": float(1.0 / (c.G_ms + c.G_ms_loc)),
        "R_skin_liner_K_W": float(1.0 / (c.G_sl_intact + c.G_sl_loc)),
        "R_liner_socket_K_W": float(1.0 / (c.G_lk_intact + c.G_lk_loc)),
        "G_lat_skin_W_K": float(c.G_lat_s),
    }


def activity_samples() -> dict:
    return {f"{m}min": DEFAULT_ACTIVITY.activity_at(m * 60.0) for m in (5, 12, 15, 18, 20, 25, 30)}


def cohort_metrics(n_per_condition: int = 5) -> dict:
    gen = VirtualSubjectGenerator(seed=1)
    sweat, total = 0, 0
    hotspot = {}
    sweat_g = {10.0: [], 30.0: []}  # v0.2.0 P1.1
    rh_mc = {10.0: [], 30.0: []}
    t0 = time.time()
    for s in gen.generate_cohort(n_per_condition=n_per_condition):
        for ta in (10.0, 30.0):
            s.params.t_ambient = ta
            r = simulate_subject(s.subject_id, s.condition, s.geometry, s.liner, s.params)
            total += 1
            sweat += int(r.M_film_intact.max() > 0)
            if r.sweat_produced_g is not None:
                sweat_g[ta].append(r.sweat_produced_g)
                rh_mc[ta].append(float(np.nanmean(r.microclimate_rh_intact)))
            hotspot.setdefault(s.condition, []).append(float(r.hotspot_diff().max()))
    return {
        "runs": total,
        "runs_with_sweat": sweat,
        "mean_max_hotspot_diff_by_condition": {k: float(np.mean(v)) for k, v in hotspot.items()},
        "mean_sweat_produced_g_by_ambient": {
            str(k): float(np.mean(v)) if v else None for k, v in sweat_g.items()
        },
        "mean_microclimate_rh_by_ambient": {
            str(k): float(np.mean(v)) if v else None for k, v in rh_mc.items()
        },
        "seconds_per_run": (time.time() - t0) / total,
    }


def benchmark_metrics() -> dict:
    out = {}
    for b in (
        "mathur_10c_subject1",
        "mathur_25c_subject1",
        "mathur_10c_subject2",
        "mathur_25c_subject2",
        "klute_2014_baseline",
    ):
        c = compare_to_benchmark(b)
        out[b] = {
            "walk_rise": c.simulated_temps["delta_walk"],
            "rmse_excluding_initial": c.rmse_excluding_initial_c,
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write metrics to this JSON file")
    args = ap.parse_args()
    metrics = {
        "activity": activity_samples(),
        "resistances": resistances(),
        "walk_25C": walk_metrics(25.0),
        "walk_10C": walk_metrics(10.0),
        "benchmarks": benchmark_metrics(),
        "doffing": doffing_metrics(),
        "dimensionless": dimensionless_groups(),
        "cohort": cohort_metrics(),
    }
    text = json.dumps(metrics, indent=2)
    print(text)  # noqa: T201 - CLI output
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            fh.write(text)


if __name__ == "__main__":
    main()

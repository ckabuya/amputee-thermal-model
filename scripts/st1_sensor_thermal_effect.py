"""ST1: the sensor's own thermal effect (roadmap 4.2, #91).

Runs the settings fixed in docs/hypotheses/ST1_sensor_thermal_effect.md:

  Part 1: effective measurement resistance R_eff, self-heating S, lag and lead
          decay length of the sensor types S1a-S5, for every combination of
          the bracket ends, in contacts K0/K1/K2 and each library liner, on
          the default and sourced bases.
  Part 2: level (M1) and contrast (M2, M3) errors over the row D cohort.
  Part 3: effect on the Klute 2014 (S1b, S1a) and Mathur 2016 (S3) protocols.
  Part 4: classification with the flux error, without and with 2-min zeroing.

Guards (exit code 2 on failure; the JSON written so far says what failed):
  the patch guards run on every case of Part 1; D must reproduce v0.4.0 and
  Z2 the committed Z1 values.

Provisional: re-run unchanged on the frozen baseline at roadmap 4.1.

Usage:
    python scripts/st1_sensor_thermal_effect.py [--n 8] [--json out.json]
        [--parts 1 | 123 | 1234]
"""

from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ml_holdout_report import AMBIENTS, HUMIDITIES  # noqa: E402
from z1_predonning_zeroing import (  # noqa: E402
    BENIGN_SD,
    REFERENCE_D,
    SEEDS,
    evaluate,
    simulate,
    summary,
)

from amputee_thermal_model.core.model import simulate_subject  # noqa: E402
from amputee_thermal_model.core.parameters import (  # noqa: E402
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.presets import sourced  # noqa: E402
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set  # noqa: E402
from amputee_thermal_model.data.sensors import SensorModel, interface_heat_flux  # noqa: E402
from amputee_thermal_model.subjects.profiles import MATHUR_PROSTHESIS  # noqa: E402
from amputee_thermal_model.validation.sensor_patch import (  # noqa: E402
    CONTACTS,
    LIFT_FILM_M,
    SHAPES,
    PatchGrid,
    Sensor,
    SensorLayer,
    build_patch,
    lead_decay_length,
    solve_patch,
    step_response,
    undisturbed_interface,
)

Z1_JSON = Path(__file__).resolve().parents[1] / "docs/changes/metrics/z1_predonning_zeroing.json"
MM, MJ = 1e-3, 1e6
LIMIT_CONTRAST = 0.03  # °C
LIMIT_LEVEL = 0.15  # °C
STANDARD = "silicone_standard"
PATCH_AMBIENT = 25.0
CLIMATE_CHECK = (10.0, 30.0)
DECISION_CONTACTS = ("K0", "K1")
# A change of R_eff passes the grid and depth guards if it is below 2 %, or if it
# moves the reading by less than 0.001 °C at 130 W/m² (R_eff can cross zero).
GUARD_REL, GUARD_ABS_C, GUARD_FLUX = 0.02, 1e-3, 130.0
METAL_K = 10.0  # W/(m K): above this the corner at the air gap needs a finer grid
BODY_K = (0.15, 1.0)
BODY_RC = (1.5 * MJ, 3.0 * MJ)

POWER_W = {"S1a": 0.0055e-3, "S1b": 0.1e-3, "S2": 0.144e-3, "S3": 0.0, "S4": 0.012e-3, "S5": 0.1e-3}
# (k of the wire, diameter); two wires each
LEADS = {"S1a": (90.7, 0.101 * MM), "S1b": (401.0, 0.321 * MM), "S2": (401.0, 0.30 * MM)}


# --- sensor table ------------------------------------------------------------


def _s1(diameter):
    def make(k, rc_end):
        layer = SensorLayer(diameter, k, BODY_RC[rc_end])
        return Sensor((layer,), diameter * 9.5 * MM, diameter)

    return make


def _s2(k, length, rc_end):
    t = 1.2 * MM
    return Sensor((SensorLayer(t, k, BODY_RC[rc_end]),), 1.2 * MM * length, 1.2 * MM)


def _s3(d, k, tape_t, tape_k, rc_end):
    junction = SensorLayer(d, k, (1.5 * MJ, 3.4 * MJ)[rc_end])
    tape = SensorLayer(tape_t, tape_k, BODY_RC[rc_end], heated=False)
    return Sensor((junction, tape), math.pi * d**2 / 4, d, sensing_depth=d / 2)


def _s4(carrier_t, carrier_k, rc_end):
    carrier = SensorLayer(carrier_t, carrier_k, 1420.0 * 1090.0, heated=False)
    ic = SensorLayer(0.8 * MM, 2.1, 1.59 * MJ)
    return Sensor((carrier, ic), 4e-6, 2.0 * MM, sensing_depth=carrier_t + 0.10 * MM)


def _s5(t, k, face, rc_end):
    layer = SensorLayer(t, k, (1.25 * MJ, 3.0 * MJ)[rc_end])
    depth = 0.0 if face == "skin" else t
    return Sensor((layer,), 21.0 * MM * 26.0 * MM, 21.0 * MM, sensing_depth=depth)


# type: (factory, bracket ends of the quantities that act at steady state).
# rho_c acts on the lag only; rc_end 0/1 picks the lower/upper end.
TYPES = {
    "S1a": (_s1(0.8 * MM), {"k": BODY_K}),
    "S1b": (_s1(2.03 * MM), {"k": BODY_K}),
    "S2": (_s2, {"k": BODY_K, "length": (1.2 * MM, 2.4 * MM)}),
    "S3": (
        _s3,
        {
            "d": (0.25 * MM, 1.0 * MM),
            "k": (0.15, 23.0),
            "tape_t": (0.05 * MM, 0.3 * MM),
            "tape_k": (0.1, 0.3),
        },
    ),
    "S4": (_s4, {"carrier_t": (0.05 * MM, 0.3 * MM), "carrier_k": (0.12, 0.20)}),
    "S5": (_s5, {"t": (0.05 * MM, 0.3 * MM), "k": (0.12, 1.0), "face": ("skin", "liner")}),
}


def corners(stype: str) -> dict[str, dict]:
    """All combinations of the bracket ends of a type, by label."""
    names, ends = zip(*TYPES[stype][1].items(), strict=True)
    out = {}
    for values in itertools.product(*ends):
        kw = dict(zip(names, values, strict=True))
        label = ",".join(
            f"{n}={v if isinstance(v, str) else format(v, 'g')}" for n, v in kw.items()
        )
        out[label] = kw
    return out


def make_sensor(stype: str, kw: dict, rc_end: int = 0) -> Sensor:
    return TYPES[stype][0](**kw, rc_end=rc_end)


def grid_for(sensor: Sensor, refine: int = 1) -> PatchGrid:
    metal = max(x.k for x in sensor.layers) > METAL_K
    return PatchGrid(cells=200 if metal else 12, refine=refine)


# --- patches -----------------------------------------------------------------


def patch_inputs() -> dict[str, tuple]:
    """(liner, geometry, params) of every patch; the ambient is set later."""
    out = {}
    g_s, p_s = sourced()
    for name, liner in LINER_LIBRARY.items():
        out[f"default/{name}"] = (liner, Geometry(), ThermalParameters())
        out[f"sourced/{name}"] = (liner, g_s, p_s)
    for subject, (liner, socket_m) in MATHUR_PROSTHESIS.items():
        g = dataclasses.replace(Geometry(), socket_thickness=socket_m)
        out[f"mathur/{subject}"] = (liner, g, ThermalParameters())
    return out


def make_patch(inputs, ambient=PATCH_AMBIENT, **kw):
    liner, geometry, params = inputs
    return build_patch(liner, geometry, dataclasses.replace(params, t_ambient=ambient), **kw)


def solve_case(key, inputs, stype, label, kw, contact, lift_film=LIFT_FILM_M) -> dict:
    """One type, bracket combination, contact and patch: both shapes and the guards.

    ``lift_film`` is the air film of K2; ST1 itself uses the default only.
    """
    film = {"lift_film": lift_film}
    patch = make_patch(inputs)
    deep = make_patch(inputs, muscle_depth=30 * MM)
    sensor = make_sensor(stype, kw)
    T_exact, _ = undisturbed_interface(patch)
    rows = {}
    for shape in SHAPES:
        r = solve_patch(patch, sensor, shape, contact, grid_for(sensor), **film)
        fine = solve_patch(patch, sensor, shape, contact, grid_for(sensor, 2), **film)
        dp = solve_patch(deep, sensor, shape, contact, grid_for(sensor), **film)
        rows[shape] = {
            "R_eff": r.R_eff,
            "S": r.S,
            "guard_undisturbed_c": abs(r.T_undisturbed - T_exact),
            "guard_balance": max(r.balance_error, fine.balance_error, dp.balance_error),
            "guard_grid_rel": abs(fine.R_eff / r.R_eff - 1),
            "guard_depth_rel": abs(dp.R_eff / r.R_eff - 1),
            "guard_grid_rel_c": abs(fine.R_eff - r.R_eff) * GUARD_FLUX,
            "guard_depth_rel_c": abs(dp.R_eff - r.R_eff) * GUARD_FLUX,
        }
    shape = max(SHAPES, key=lambda s: abs(rows[s]["R_eff"]))
    climate = {}
    for amb in CLIMATE_CHECK:
        rc = solve_patch(make_patch(inputs, amb), sensor, shape, contact, grid_for(sensor), **film)
        climate[str(amb)] = rc.R_eff / rows[shape]["R_eff"] - 1
    return {
        "patch": key,
        "type": stype,
        "corner": label,
        "contact": contact,
        "shape": shape,
        "R_eff": rows[shape]["R_eff"],
        "S": rows[shape]["S"],
        "climate_rel_change": climate,
        "shapes": rows,
    }


def lag_case(key, inputs, stype, label, kw, contact, shape, rc_end) -> dict:
    r = step_response(make_patch(inputs), make_sensor(stype, kw, rc_end), shape, contact)
    return {
        "patch": key,
        "type": stype,
        "corner": label,
        "contact": contact,
        "rc_end": rc_end,
        "lag_error": r["lag_error"],
    }


def liner_body_guard(key, inputs, stype, label, kw) -> list[dict]:
    """The type's outline filled with liner material must read R_eff = t/(2k)."""
    liner = inputs[0]
    s = make_sensor(stype, kw)
    body = Sensor(
        (SensorLayer(s.thickness, liner.k, liner.rho * liner.cp),), s.footprint_m2, s.width
    )
    exact = s.thickness / (2 * liner.k)
    patch = make_patch(inputs)
    return [
        {
            "case": f"{key} {stype} {label} {shape}",
            "rel_error": abs(solve_patch(patch, body, shape).R_eff / exact - 1),
        }
        for shape in SHAPES
    ]


def patch_guards(cases: list[dict], liner_bodies: list[dict]) -> dict:
    """Worst value and every failure of the pre-registered patch guards."""
    limits = {
        "guard_undisturbed_c": 1e-3,
        "guard_balance": 1e-3,
        "guard_grid_rel": GUARD_REL,
        "guard_depth_rel": GUARD_REL,
    }
    out = {}
    for name, limit in limits.items():
        rows = [
            (c["shapes"][s], f"{c['patch']} {c['type']} {c['corner']} {c['contact']} {s}")
            for c in cases
            for s in SHAPES
        ]
        over = [(v, w) for v, w in rows if not v[name] < limit]
        # Only the two relative guards carry an absolute change in °C.
        failures = [(v, w) for v, w in over if not v.get(f"{name}_c", math.inf) < GUARD_ABS_C]
        worst, at = max(rows, key=lambda r: r[0][name])
        out[name] = {
            "limit": limit,
            "worst": worst[name],
            "at": at,
            "failures": [{"case": w, "value": v[name]} for v, w in failures],
            "passed_on_absolute_change": [
                {"case": w, "value": v[name], "change_c": v[f"{name}_c"]}
                for v, w in over
                if (v, w) not in failures
            ],
        }
    w = max(liner_bodies, key=lambda r: r["rel_error"])
    out["guard_liner_body_rel"] = {
        "limit": 5e-3,
        "worst": w["rel_error"],
        "at": w["case"],
        "failures": [r for r in liner_bodies if not r["rel_error"] <= 5e-3],
    }
    out["ok"] = not any(v["failures"] for v in out.values())
    return out


# --- Part 2 ------------------------------------------------------------------


def cohort_flux(runs) -> pd.DataFrame:
    """Session-mean skin-to-liner flux at both sites."""
    rows = []
    for result, sp in runs:
        if sp.liner != LINER_LIBRARY[sp.liner.name]:
            raise ValueError(f"cohort liner {sp.liner.name!r} differs from the library")
        q = interface_heat_flux(result, sp.geometry, sp.liner, sp.params)
        rows.append(
            {
                "condition": sp.condition,
                "liner": sp.liner.name,
                "t_ambient": sp.params.t_ambient,
                "q_intact": float(np.mean(q["interface_intact"])),
                "q_loc": float(np.mean(q["interface_loc"])),
            }
        )
    return pd.DataFrame(rows)


def error_metrics(R0, R1, heating, q_intact, q_loc) -> dict[str, np.ndarray]:
    """M1-M3 (°C) per session, as pre-registered."""
    return {
        "M1": np.maximum(np.abs(R0 * q_intact), np.abs(R1 * q_intact)) + heating,
        "M2": np.maximum(np.abs(R0), np.abs(R1)) * np.abs(q_loc - q_intact),
        "M3": np.maximum(np.abs(R1 * q_loc - R0 * q_intact), np.abs(R0 * q_loc - R1 * q_intact)),
    }


def stats(x) -> dict:
    return {
        "median": float(np.median(x)),
        "p95": float(np.percentile(x, 95)),
        "max": float(np.max(x)),
    }


def part2(flux: pd.DataFrame, table: dict) -> dict:
    out = {}
    q_i, q_l = flux.q_intact.values, flux.q_loc.values
    for stype in TYPES:
        per_corner = {}
        for label in corners(stype):

            def by_liner(contact, field, stype=stype, label=label):
                look = {
                    name: table[(f"default/{name}", stype, label, contact)][field]
                    for name in LINER_LIBRARY
                }
                return flux.liner.map(look).values

            R0, R1 = by_liner("K0", "R_eff"), by_liner("K1", "R_eff")
            heating = POWER_W[stype] * np.maximum(by_liner("K0", "S"), by_liner("K1", "S"))
            m = error_metrics(R0, R1, heating, q_i, q_l)
            per_corner[label] = {k: stats(v) for k, v in m.items()}
            per_corner[label]["self_heating"] = stats(heating)
        worst = {}
        for metric in ("M1", "M2", "M3"):
            label = max(per_corner, key=lambda c, metric=metric: per_corner[c][metric]["p95"])
            worst[metric] = {"corner": label, **per_corner[label][metric]}
        out[stype] = {"worst": worst, "per_corner": per_corner}
    return out


def decide(worst: dict, q_p95: float) -> dict:
    m1, m2, m3 = (worst[m]["p95"] for m in ("M1", "M2", "M3"))
    if m2 > LIMIT_CONTRAST:
        rule = "D3"
    elif m3 > LIMIT_CONTRAST:
        rule = "D2"
    else:
        rule = "D1"
    out = {"decision": rule, "absolute_bias_must_be_stated": m1 > LIMIT_LEVEL}
    if rule == "D2":
        out["max_contact_spread_of_R_eff_m2K_W"] = LIMIT_CONTRAST / q_p95
    return out


# --- Part 3 ------------------------------------------------------------------


def protocol(times, levels, inputs, ambient, rh, initial_state) -> dict:
    """Undisturbed interface temperature and flux of a published protocol."""
    liner, geometry, params = inputs
    params = dataclasses.replace(params, t_ambient=ambient, rh=rh)
    end = times[-1] * 60.0
    r = simulate_subject(
        "ST1", "healthy", geometry, liner, params,
        activity=ActivityProfile(
            times_min=np.array(times, float), activities=np.array(levels, float)
        ),
        t_span=(0.0, end), t_eval=np.arange(0.0, end + 1.0, 30.0), initial_state=initial_state,
    )  # fmt: skip
    g = geometry.with_liner(liner)
    q = interface_heat_flux(r, g, liner, params)["interface_intact"]
    idx = [int(np.argmin(np.abs(r.time_min - t))) for t in times]
    return {
        "times_min": list(times),
        "T_interface_c": [float(r.T_interface_intact[i]) for i in idx],
        "q_w_m2": [float(q[i]) for i in idx],
    }


def protocol_effect(runs: list[tuple[dict, str]], stype, table, pre, post) -> dict:
    """Range over brackets and contacts of the sensor's effect, mean over ``runs``.

    ``runs`` pairs each protocol run with its patch; ``pre`` and ``post`` index
    the start and end of walking.
    """
    level, rise = {}, {}
    for label in corners(stype):
        for contact in DECISION_CONTACTS:
            lv, rs = [], []
            for run, key in runs:
                c = table[(key, stype, label, contact)]
                q = run["q_w_m2"]
                lv.append(-c["R_eff"] * q[pre] + POWER_W[stype] * c["S"])
                rs.append(-c["R_eff"] * (q[post] - q[pre]))
            level[f"{label} {contact}"] = float(np.mean(lv))
            rise[f"{label} {contact}"] = float(np.mean(rs))
    T = [r["T_interface_c"] for r, _ in runs]
    out = {"undisturbed_walk_change_c": float(np.mean([t[post] - t[pre] for t in T]))}
    for name, d in (("level_change_c", level), ("walk_change_change_c", rise)):
        lo, hi = min(d, key=d.get), max(d, key=d.get)
        out[name] = {"min": d[lo], "min_at": lo, "max": d[hi], "max_at": hi}
    return out


def part3(table) -> dict:
    base = (LINER_LIBRARY[STANDARD], Geometry(), ThermalParameters())
    klute = protocol([0, 60, 90, 150], [0, 1, 0, 0], base, 23.0, 0.50, "donning")
    key = f"default/{STANDARD}"
    out = {
        "klute_2014": {
            "run": klute,
            **{s: protocol_effect([(klute, key)], s, table, 1, 2) for s in ("S1b", "S1a")},
        }
    }
    patches = patch_inputs()
    for amb in (10.0, 25.0):
        runs = [
            (
                protocol(
                    [0, 10, 20, 35], [0, 1, 0, 0], patches[f"mathur/{s}"], amb, 0.40, "steady_state"
                ),
                f"mathur/{s}",
            )
            for s in MATHUR_PROSTHESIS
        ]
        out[f"mathur_2016_{amb:g}c"] = {
            "runs": {k: r for r, k in runs},
            "S3": protocol_effect(runs, "S3", table, 1, 2),
        }
    return out


# --- Part 4 ------------------------------------------------------------------


def flux_ranges(table, basis, stype, corner) -> dict[str, tuple[float, float]]:
    """(min, max) of R0 and R1 for each liner."""
    out = {}
    for name in LINER_LIBRARY:
        pair = [table[(f"{basis}/{name}", stype, corner, c)]["R_eff"] for c in DECISION_CONTACTS]
        out[name] = (min(pair), max(pair))
    return out


def classify(runs, sensor: SensorModel, ranges, seed: int) -> dict:
    """sensor_only evaluation; ``ranges`` gives each session its liner's R range."""
    models = {
        name: (
            dataclasses.replace(
                sensor, flux_resistance_min=ranges[name][0], flux_resistance_max=ranges[name][1]
            )
            if ranges
            else sensor
        )
        for name in LINER_LIBRARY
    }
    fx = {
        name: FeatureExtractor(signal="interface", sensor_model=m, seed=seed)
        for name, m in models.items()
    }
    df = pd.DataFrame([fx[sp.liner.name].extract(r, sp).__dict__ for r, sp in runs])
    cols = [c for c in get_feature_set("sensor_only") if c in df.columns]
    res = evaluate(df, cols, 0)
    res["healthy_mean_hotspot_sd_c"] = float(
        df[df.condition == "healthy"]["mean_hotspot_diff_c"].std()
    )
    return res


def guard_d(r) -> bool:
    return all(round(r[k], 3) == v for k, v in REFERENCE_D.items())


def guard_z2(r, seed) -> bool:
    ref = json.loads(Z1_JSON.read_text(encoding="utf-8"))["default"]["Z2"]["per_seed"][str(seed)]
    keys = ("holdout", "group_cv_accuracy", "liner_holdout_mean", "healthy_mean_hotspot_sd_c")
    return all(abs(r[k] - ref[k]) < 1e-9 for k in keys)


# --- main --------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8, help="subjects per condition")
    ap.add_argument("--cohort-seed", type=int, default=42)
    ap.add_argument("--jobs", type=int, default=-2)
    ap.add_argument("--parts", default="1234", choices=("1", "123", "1234"))
    ap.add_argument("--json")
    ap.add_argument(
        "--skip-guard", action="store_true", help="smoke tests only: do not stop on a guard"
    )
    a = ap.parse_args()

    t0 = time.time()
    out = {
        "settings": {
            "n_per_condition": a.n,
            "ambients": AMBIENTS,
            "humidities": HUMIDITIES,
            "benign_sd": BENIGN_SD,
            "cohort_seed": a.cohort_seed,
            "sensor_seeds": list(SEEDS),
            "patch_ambient_c": PATCH_AMBIENT,
            "power_w": POWER_W,
            "brackets": {k: v[1] for k, v in TYPES.items()},
            "model": "random forest, 200 trees, GroupKFold(6)",
            "provisional": "current model; re-run unchanged on the frozen baseline (roadmap 4.1)",
        },
        "guard_skipped": a.skip_guard,
        "guards": {},
    }

    def stage(name):
        print(f"[{time.time() - t0:.0f} s] {name}", flush=True)

    def dump():
        if a.json:
            Path(a.json).write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")

    def check(name, ok):
        if not ok:
            print(f"GUARD FAILED: {name}", flush=True)
            if not a.skip_guard:
                dump()
                sys.exit(2)

    # Part 1
    patches = patch_inputs()
    combos = [(s, label, kw) for s in TYPES for label, kw in corners(s).items()]
    par = Parallel(n_jobs=a.jobs)
    cases = par(
        delayed(solve_case)(key, inp, s, label, kw, contact)
        for key, inp in patches.items()
        for s, label, kw in combos
        for contact in CONTACTS
    )
    table = {(c["patch"], c["type"], c["corner"], c["contact"]): c for c in cases}
    bodies = par(
        delayed(liner_body_guard)(key, inp, s, label, kw)
        for key, inp in patches.items()
        for s, label, kw in combos
    )
    guards = patch_guards(cases, [x for b in bodies for x in b])
    out["part1"] = {"cases": cases}
    out["guards"]["patch"] = guards
    for name, g in guards.items():
        if name != "ok":
            print(
                f"{name}: worst {g['worst']:.2e} (limit {g['limit']:g}) at {g['at']}; "
                f"{len(g['failures'])} failures, "
                f"{len(g.get('passed_on_absolute_change', []))} passed on the absolute change",
                flush=True,
            )
    check("patch", guards["ok"])

    stage("steady cases done")
    lags = par(
        delayed(lag_case)(
            key, inp, s, label, kw, contact, table[(key, s, label, contact)]["shape"], e
        )
        for key, inp in patches.items()
        if key.startswith("default/") or key == f"sourced/{STANDARD}"
        for s, label, kw in combos
        for contact in DECISION_CONTACTS
        for e in (0, 1)
    )
    out["part1"]["lag_worst"] = {
        s: max((x for x in lags if x["type"] == s), key=lambda x: x["lag_error"]) for s in TYPES
    }
    stage("lag cases done")
    lead_patch = make_patch(patches[f"default/{STANDARD}"])
    out["part1"]["three_decay_lengths_m"] = {
        s: 3 * lead_decay_length(k, d, lead_patch) for s, (k, d) in LEADS.items()
    }
    out["part1"]["climate_rel_change_max"] = max(
        abs(v) for c in cases for v in c["climate_rel_change"].values()
    )
    for s in TYPES:
        for contact in CONTACTS:
            R = [
                c["R_eff"] * 1e3
                for c in cases
                if c["type"] == s
                and c["contact"] == contact
                and c["patch"] == f"default/{STANDARD}"
            ]
            print(
                f"{s} {contact} silicone: R_eff {min(R):.3f} .. {max(R):.3f} e-3 m2K/W", flush=True
            )
    print(json.dumps({k: v for k, v in out["part1"].items() if k != "cases"}, indent=1), flush=True)
    dump()
    if a.parts == "1":
        return

    # Part 2
    bases = ("default", "sourced") if a.parts == "1234" else ("default",)
    sims = par(delayed(simulate)(a.n, a.cohort_seed, b) for b in bases)
    runs = sims[0]
    stage("cohort simulated")
    flux = cohort_flux(runs)
    out["part2"] = part2(flux, table)
    q_p95 = float(np.percentile(np.abs(flux.q_intact), 95))
    out["flux"] = {
        "q_intact": stats(flux.q_intact),
        "abs_q_loc_minus_q_intact": stats(np.abs(flux.q_loc - flux.q_intact)),
        "median_q_intact_by_ambient": flux.groupby("t_ambient").q_intact.median().to_dict(),
        "median_contrast_flux_by_condition": (flux.q_loc - flux.q_intact)
        .groupby(flux.condition)
        .median()
        .to_dict(),
    }
    print(json.dumps(out["flux"], indent=1), flush=True)
    out["decisions"] = {s: decide(out["part2"][s]["worst"], q_p95) for s in TYPES}
    for s in TYPES:
        w = out["part2"][s]["worst"]
        print(
            f"{s:4s}" + "  ".join(
                f"{m} {w[m]['median']:.3f}/{w[m]['p95']:.3f}/{w[m]['max']:.3f}" for m in w
            ) + f"  {out['decisions'][s]}",
            flush=True,
        )  # fmt: skip

    # Part 3
    out["part3"] = part3(table)
    print(json.dumps(out["part3"], indent=1), flush=True)
    dump()
    if a.parts == "123":
        return

    # Part 4
    m3 = {s: out["part2"][s]["worst"]["M3"] for s in TYPES}
    dw_type = max((s for s in TYPES if s != "S5"), key=lambda s: m3[s]["p95"])
    picks = {"DW": (dw_type, m3[dw_type]["corner"]), "DP": ("S5", m3["S5"]["corner"])}
    rng = {k: flux_ranges(table, "default", *v) for k, v in picks.items()}
    base, zeroed = SensorModel(), SensorModel(zeroing_window_min=2.0)
    settings = {
        "D": (base, None),
        "DW": (base, rng["DW"]),
        "DP": (base, rng["DP"]),
        "Z2": (zeroed, None),
        "Z2W": (zeroed, rng["DW"]),
        "Z2P": (zeroed, rng["DP"]),
    }
    p4 = {"flux_error_types": picks, "flux_resistance_ranges": rng, "default": {}, "sourced": {}}
    out["part4"] = p4

    def run_settings(names):
        jobs = [(name, seed) for name in names for seed in SEEDS]
        res = par(delayed(classify)(runs, *settings[n], seed) for n, seed in jobs)
        for (name, seed), r in zip(jobs, res, strict=True):
            p4["default"].setdefault(name, {"per_seed": {}})["per_seed"][str(seed)] = r
            print(
                f"{name:4s} seed {seed}: holdout {r['holdout']:.3f}  "
                f"CV {r['group_cv_accuracy']:.3f}  liner {r['liner_holdout_mean']:.3f}  "
                f"healthy hotspot SD {r['healthy_mean_hotspot_sd_c']:.3f}",
                flush=True,
            )
        for name in names:
            p4["default"][name]["summary"] = summary(p4["default"][name]["per_seed"])
        dump()

    # Guards first: D and Z2 must reproduce before any flux-error setting runs.
    run_settings(("D", "Z2"))
    ok = guard_d(p4["default"]["D"]["per_seed"]["42"])
    out["guards"]["D_reproduces_v0_4_0"] = ok
    check("D does not reproduce v0.4.0", ok)
    for seed in SEEDS:
        ok = guard_z2(p4["default"]["Z2"]["per_seed"][str(seed)], seed)
        out["guards"][f"Z2_reproduces_Z1_seed_{seed}"] = ok
        check(f"Z2 seed {seed} does not reproduce Z1", ok)
    run_settings(("DW", "DP", "Z2W", "Z2P"))

    runs_s = sims[1]
    pair = {"Z2": None, "Z2W": flux_ranges(table, "sourced", *picks["DW"])}
    res = par(delayed(classify)(runs_s, zeroed, r, 42) for r in pair.values())
    for name, r in zip(pair, res, strict=True):
        p4["sourced"][name] = r
        print(f"sourced {name:4s}: holdout {r['holdout']:.3f}", flush=True)

    # Predictions
    hold = {k: v["summary"]["holdout"]["mean"] for k, v in p4["default"].items()}
    p95 = {s: {m: w["p95"] for m, w in out["part2"][s]["worst"].items()} for s in TYPES}
    rise = out["part3"]["klute_2014"]["S1b"]["walk_change_change_c"]
    heat = max(c["self_heating"]["max"] for c in out["part2"]["S1a"]["per_corner"].values())
    lag = {s: v["lag_error"] for s, v in out["part1"]["lag_worst"].items()}
    out["predictions"] = {
        "P1_S1a_M1_in_0.1_0.5": {
            "value": p95["S1a"]["M1"],
            "holds": 0.1 <= p95["S1a"]["M1"] <= 0.5,
        },
        "P2_M2_le_0.03_all": {
            "value": {s: p95[s]["M2"] for s in TYPES},
            "holds": all(p95[s]["M2"] <= LIMIT_CONTRAST for s in TYPES),
        },
        "P3_S1a_M3_gt_0.03": {
            "value": p95["S1a"]["M3"],
            "holds": p95["S1a"]["M3"] > LIMIT_CONTRAST,
        },
        "P4_S5_M3_le_0.03": {"value": p95["S5"]["M3"], "holds": p95["S5"]["M3"] <= LIMIT_CONTRAST},
        "P5_S1b_klute_rise_lt_0.1": {
            "value": [rise["min"], rise["max"]],
            "holds": max(abs(rise["min"]), abs(rise["max"])) < 0.1,
        },
        "P6_S1a_self_heating_le_0.01": {"value": heat, "holds": heat <= 0.01},
        "P7_DW_within_0.03_of_D": {
            "value": hold["DW"] - hold["D"],
            "holds": abs(hold["DW"] - hold["D"]) <= 0.03,
        },
        "P8_Z2W_at_least_0.02_below_Z2": {
            "value": hold["Z2W"] - hold["Z2"],
            "holds": hold["Z2W"] <= hold["Z2"] - 0.02,
        },
        "P9_lag_lt_0.03_all": {"value": lag, "holds": all(v < 0.03 for v in lag.values())},
    }
    out["holdout_mean"] = hold
    out["runtime_s"] = time.time() - t0
    print(json.dumps({"holdout_mean": hold, "decisions": out["decisions"]}, indent=1), flush=True)
    for k, v in out["predictions"].items():
        print(f"{k}: {v['holds']}  {v['value']}", flush=True)
    dump()


if __name__ == "__main__":
    main()

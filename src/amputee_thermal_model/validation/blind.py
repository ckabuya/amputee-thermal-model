"""Blind prediction pipeline (roadmap 3.3): freeze a prediction, then score data.

Applies the validation protocol (``docs/validation_protocol.md``, v1.0) to a new
experiment. ``freeze`` computes the prediction and seals it; ``score`` compares
measurements with the sealed record and never changes it. Definitions of the
observables and of the classification are in ``docs/blind_prediction.md``.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import asdict, fields, replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from jsonschema import ValidationError, validate
from scipy.optimize import curve_fit

from .. import __version__
from ..core.parameters import LINER_LIBRARY, ActivityProfile, Geometry, LinerSpec, ThermalParameters
from ..core.solver import INITIAL_STATES, simulate_subject
from ..data.bundle import git_commit
from ..ledger import read_ledger, status_tag
from . import acceptance as acc

SIGNALS = {
    "interface_intact": "T_interface_intact",
    "interface_loc": "T_interface_loc",
    "skin_intact": "T_skin_intact",
    "liner_intact": "T_liner_intact",
}
OBSERVABLES = ("O1", "O2", "O3", "O4", "O5", "O6")
RECORD_FILES = ("prediction.json", "traces.csv", "envelope_traces.csv")
DONNING_WINDOW_MIN = 10.0
_GEOMETRY_FIELDS = {f.name for f in fields(Geometry)}
_PARAM_FIELDS = {f.name for f in fields(ThermalParameters)}
_LINER_FIELDS = {f.name for f in fields(LinerSpec)}

DESCRIPTION_SCHEMA = {
    "type": "object",
    "required": ["name", "protocol"],
    "properties": {
        "name": {"type": "string", "pattern": "^[A-Za-z0-9_.-]{1,80}$"},
        "description": {"type": "string"},
        "geometry": {"type": "object", "propertyNames": {"enum": sorted(_GEOMETRY_FIELDS)}},
        "params": {"type": "object", "propertyNames": {"enum": sorted(_PARAM_FIELDS)}},
        "liner": {
            "anyOf": [
                {"type": "string", "enum": list(LINER_LIBRARY)},
                {
                    "type": "object",
                    "required": sorted(_LINER_FIELDS),
                    "propertyNames": {"enum": sorted(_LINER_FIELDS)},
                },
            ]
        },
        "initial_state": {"type": "string", "enum": list(INITIAL_STATES)},
        "protocol": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["phase", "minutes", "activity"],
                "properties": {
                    "phase": {"type": "string"},
                    "minutes": {"type": "number", "exclusiveMinimum": 0},
                    "activity": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "additionalProperties": False,
            },
        },
        "signal": {"type": "string", "enum": list(SIGNALS)},
        "t_step_s": {"type": "number", "exclusiveMinimum": 0, "maximum": 60},
        "uncertain": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["target", "sd"],
                "properties": {
                    "target": {
                        "type": "string",
                        "pattern": "^(geometry|params|liner)\\.[a-z_0-9]+$",
                    },
                    "sd": {"type": "number", "exclusiveMinimum": 0},
                    "low": {"type": "number"},
                    "high": {"type": "number"},
                },
                "additionalProperties": False,
            },
        },
        "n_envelope": {"type": "integer", "minimum": 8, "maximum": 2000},
        "seed": {"type": "integer", "minimum": 0},
        "u_sensor_c": {"type": "number", "minimum": 0},
    },
    "additionalProperties": False,
}

DESCRIPTION_DEFAULTS = {
    "description": "",
    "geometry": {},
    "params": {},
    "liner": "silicone_standard",
    "initial_state": "steady_state",
    "signal": "interface_intact",
    "t_step_s": 10.0,
    "uncertain": [],
    "n_envelope": 100,
    "seed": 0,
    "u_sensor_c": 0.0,
}


class BlindError(ValueError):
    """An invalid description, a tampered record or unusable data."""


# --- description and simulation ------------------------------------------------------


def resolve_description(desc: dict) -> dict:
    """Validate a description and fill in the defaults."""
    try:
        validate(instance=desc, schema=DESCRIPTION_SCHEMA)
    except ValidationError as e:
        raise BlindError(f"invalid description: {e.message}") from e
    out = {**copy.deepcopy(DESCRIPTION_DEFAULTS), **copy.deepcopy(desc)}
    for u in out["uncertain"]:
        group, name = u["target"].split(".", 1)
        allowed = {"geometry": _GEOMETRY_FIELDS, "params": _PARAM_FIELDS, "liner": _LINER_FIELDS}
        if name not in allowed[group] or name == "name":
            raise BlindError(f"unknown uncertain target {u['target']!r}")
        if "low" in u and "high" in u and u["low"] > u["high"]:
            raise BlindError(f"{u['target']}: low > high")
    return out


def description_hash(desc: dict) -> str:
    return hashlib.sha256(json.dumps(desc, sort_keys=True).encode()).hexdigest()


def _phases(desc: dict) -> list[dict]:
    """Phases with start and end in minutes and a type (active or rest)."""
    out, t = [], 0.0
    for i, p in enumerate(desc["protocol"]):
        out.append(
            {
                "index": i,
                "phase": p["phase"],
                "start": t,
                "end": t + p["minutes"],
                "minutes": float(p["minutes"]),
                "activity": float(p["activity"]),
                "type": "active" if p["activity"] > 0 else "rest",
            }
        )
        t += p["minutes"]
    return out


def _first_change_min(phases: list[dict]) -> float | None:
    for p in phases[1:]:
        if p["activity"] != phases[0]["activity"]:
            return p["start"]
    return None


def _inputs(desc: dict, overrides: dict | None = None):
    geo = dict(desc["geometry"])
    par = dict(desc["params"])
    liner = desc["liner"]
    liner = LINER_LIBRARY[liner] if isinstance(liner, str) else LinerSpec(**liner)
    lin = asdict(liner)
    for target, value in (overrides or {}).items():
        group, name = target.split(".", 1)
        {"geometry": geo, "params": par, "liner": lin}[group][name] = value
    return Geometry(**geo), ThermalParameters(**par), LinerSpec(**lin)


def simulate(desc: dict, overrides: dict | None = None) -> pd.DataFrame:
    """Time (min), the compared signal and the skin temperature for a description."""
    phases = _phases(desc)
    geometry, params, liner = _inputs(desc, overrides)
    activity = ActivityProfile(
        times_min=np.array([p["start"] for p in phases]),
        activities=np.array([p["activity"] for p in phases]),
    )
    end_s = phases[-1]["end"] * 60.0
    n = int(round(end_s / desc["t_step_s"])) + 1
    t_eval = np.linspace(0.0, end_s, n)
    result = simulate_subject(
        subject_id=desc["name"],
        condition="experiment",
        geometry=geometry,
        liner=liner,
        params=(
            replace(params, liner_seal_factor=liner.moisture_escape_factor)
            if "liner_seal_factor" not in desc["params"]
            else params
        ),
        activity=activity,
        t_span=(0.0, end_s),
        t_eval=t_eval,
        initial_state=desc["initial_state"],
    )
    return pd.DataFrame(
        {
            "time_min": result.time_min,
            "temperature_c": np.asarray(getattr(result, SIGNALS[desc["signal"]]), float),
            "skin_c": np.asarray(result.T_skin_intact, float),
        }
    )


# --- observables ---------------------------------------------------------------------


def _window(t, y, a, b):
    m = (t >= a - 1e-9) & (t <= b + 1e-9)
    return t[m], y[m]


def _tau_fit(t, y):
    """Exponential time constant within a phase: (tau, identifiable-fit flag)."""
    if len(t) < 6:
        return None, False
    t0 = t - t[0]
    span = t0[-1]
    if span <= 0 or np.ptp(y) < 1e-6:
        return None, False

    def f(x, t_inf, d, tau):
        return t_inf + d * np.exp(-x / tau)

    lo, hi = span / 100.0, 10.0 * span
    guess = (y[-1], y[0] - y[-1], span / 3.0)
    try:
        popt, _ = curve_fit(
            f, t0, y, p0=guess, bounds=([-np.inf, -np.inf, lo], [np.inf, np.inf, hi])
        )
    except (RuntimeError, ValueError):
        return None, False
    tau = float(popt[2])
    at_bound = tau <= lo * 1.01 or tau >= hi * 0.99
    return tau, not at_bound


def phase_observables(t, y, phases, pre_donning=None, donning=False) -> dict:
    """O1, O2, O3, O5 and the O6 fit per phase, for one series.

    ``pre_donning`` is the pre-donning value (O5); O4 needs two series and is
    computed in ``shape_rmse``.
    """
    t, y = np.asarray(t, float), np.asarray(y, float)
    out = {}
    for p in phases:
        tw, yw = _window(t, y, p["start"], p["end"])
        if len(tw) < 2:
            continue
        first = yw[tw <= p["start"] + 1.0].mean()
        last = yw[tw >= p["end"] - 1.0].mean()
        tau, ok = _tau_fit(tw, yw) if p["index"] > 0 else (None, False)
        out[p["index"]] = {
            "O1": float(yw.mean()),
            "O2": float(last - first),
            "O3": float(np.polyfit(tw, yw, 1)[0]),
            "O6": tau,
            "O6_fit_ok": ok,
        }
    if donning and pre_donning is not None and np.isfinite(pre_donning):
        tw, yw = _window(t, y, 1e-9, DONNING_WINDOW_MIN)
        if len(tw):
            dev = yw - pre_donning
            out["O5"] = float(dev[np.argmax(np.abs(dev))])
    return out


def _referenced(t, y, t_ref):
    """Series minus its mean over the last minute before ``t_ref``."""
    m = (t >= t_ref - 1.0 - 1e-9) & (t <= t_ref + 1e-9)
    return y - (y[m].mean() if m.any() else y[0])


def shape_rmse(t_meas, y_meas, t_model, y_model, phases) -> dict:
    """O4 per phase: RMSE after referencing each series (see docs)."""
    t_meas, y_meas = np.asarray(t_meas, float), np.asarray(y_meas, float)
    t_ref = _first_change_min(phases)
    if t_ref is None:
        t_ref = phases[0]["end"]
    ym = _referenced(t_meas, y_meas, t_ref)
    yp = _referenced(np.asarray(t_model), np.asarray(y_model), t_ref)
    yp_at = np.interp(t_meas, t_model, yp)
    out = {}
    for p in phases:
        m = (t_meas >= p["start"] - 1e-9) & (t_meas <= p["end"] + 1e-9)
        if m.sum() >= 2:
            out[p["index"]] = float(np.sqrt(np.mean((yp_at[m] - ym[m]) ** 2)))
    return out


# --- freeze --------------------------------------------------------------------------


def _sample(desc: dict) -> list[dict]:
    rng = np.random.default_rng(desc["seed"])
    base_geo, base_par, base_lin = _inputs(desc)
    bases = {"geometry": asdict(base_geo), "params": asdict(base_par), "liner": asdict(base_lin)}
    draws = []
    for _ in range(desc["n_envelope"]):
        d = {}
        for u in desc["uncertain"]:
            group, name = u["target"].split(".", 1)
            centre = float(bases[group][name])
            lo, hi = u.get("low", -np.inf), u.get("high", np.inf)
            for _try in range(100):
                v = rng.normal(centre, u["sd"])
                if lo <= v <= hi:
                    break
            else:
                v = float(np.clip(v, lo, hi))
            d[u["target"]] = float(v)
        draws.append(d)
    return draws


def _parameter_table(desc: dict) -> list[dict]:
    geometry, params, liner = _inputs(desc)
    ledger = read_ledger()
    given = {**{f"geometry.{k}": 1 for k in desc["geometry"]},
             **{f"params.{k}": 1 for k in desc["params"]}}  # fmt: skip
    uncertain = {u["target"]: u for u in desc["uncertain"]}
    rows = []
    for group, obj in (("geometry", geometry), ("params", params), ("liner", liner)):
        for k, v in asdict(obj).items():
            key = f"{group}.{k}"
            if group == "liner":
                status = "experiment" if not isinstance(desc["liner"], str) else "library"
            elif key in given:
                status = "experiment"
            else:
                status = status_tag(k) if k in ledger else "code default"
            row = {"parameter": key, "value": v, "status": status}
            if key in uncertain:
                row["sd"] = uncertain[key]["sd"]
            rows.append(row)
    return rows


def freeze(desc: dict, out_dir: str | Path, allow_dirty: bool = False) -> dict:
    """Compute and seal a prediction. Refuses to overwrite an existing record."""
    desc = resolve_description(desc)
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise BlindError(f"{out} is not empty; a frozen prediction is never overwritten")
    commit = git_commit()
    if commit["dirty"] and not allow_dirty:
        raise BlindError(
            "the checkout has uncommitted changes; commit them so the commit identifies the model"
        )

    phases = _phases(desc)
    donning = desc["initial_state"] == "donning"
    central = simulate(desc)
    pre = float(central["skin_c"].iloc[0]) if donning else None
    obs = phase_observables(central["time_min"], central["temperature_c"], phases, pre, donning)

    members, member_obs, member_shape = [], [], []
    for draw in _sample(desc):
        sim = simulate(desc, draw)
        members.append(sim["temperature_c"].to_numpy())
        pre_m = float(sim["skin_c"].iloc[0]) if donning else None
        member_obs.append(
            phase_observables(sim["time_min"], sim["temperature_c"], phases, pre_m, donning)
        )
        member_shape.append(
            shape_rmse(central["time_min"], central["temperature_c"], sim["time_min"],
                       sim["temperature_c"], phases)  # fmt: skip
        )

    def spread(values):
        v = np.array([x for x in values if x is not None and np.isfinite(x)], float)
        if not len(v):
            return {"low": None, "high": None, "u_model": None}
        return {"low": float(v.min()), "high": float(v.max()),
                "u_model": float(v.std(ddof=1)) if len(v) > 1 else 0.0}  # fmt: skip

    predicted = []
    for p in phases:
        i = p["index"]
        if i not in obs:
            continue
        entry = {"phase": p, "observables": {}}
        for cid in ("O1", "O2", "O3", "O6"):
            value = obs[i][cid]
            if cid == "O6" and value is None:
                continue
            env = spread(m.get(i, {}).get(cid) for m in member_obs)
            entry["observables"][cid] = {"predicted": value, **env}
        entry["observables"]["O6"] = entry["observables"].get("O6", {"predicted": None})
        entry["observables"]["O6"]["fit_ok"] = obs[i]["O6_fit_ok"]
        entry["observables"]["O4"] = {"predicted": 0.0, **spread(s.get(i) for s in member_shape)}
        predicted.append(entry)
    donning_obs = None
    if "O5" in obs:
        donning_obs = {"predicted": obs["O5"], "pre_donning_c": pre,
                       **spread(m.get("O5") for m in member_obs)}  # fmt: skip

    out.mkdir(parents=True, exist_ok=True)
    env = np.vstack(members) if members else np.empty((0, len(central)))
    traces = central[["time_min", "temperature_c"]].rename(columns={"temperature_c": "central_c"})
    if len(env):
        traces["envelope_min_c"] = env.min(axis=0)
        traces["envelope_max_c"] = env.max(axis=0)
    traces.to_csv(out / "traces.csv", index=False)
    wide = pd.DataFrame(env.T, columns=[f"m{k:04d}" for k in range(len(env))])
    wide.insert(0, "time_min", central["time_min"])
    wide.to_csv(out / "envelope_traces.csv", index=False)

    record = {
        "kind": "amputee-thermal-model blind prediction",
        "frozen_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": {"version": __version__, **commit},
        "protocol": {"version": acc.PROTOCOL_VERSION, "date": acc.PROTOCOL_DATE},
        "description": desc,
        "description_sha256": description_hash(desc),
        "parameters": _parameter_table(desc),
        "initial_state": desc["initial_state"],
        "phases": predicted,
        "donning": donning_obs,
    }
    (out / "prediction.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    manifest = "".join(
        f"{hashlib.sha256((out / f).read_bytes()).hexdigest()}  {f}\n" for f in RECORD_FILES
    )
    (out / "MANIFEST.sha256").write_text(manifest, encoding="utf-8")
    return record


# --- score ---------------------------------------------------------------------------


def load_record(record_dir: str | Path) -> dict:
    """Read a frozen record after checking every file against its manifest."""
    d = Path(record_dir)
    manifest = d / "MANIFEST.sha256"
    if not manifest.exists():
        raise BlindError("no MANIFEST.sha256: not a frozen record")
    expected = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        expected[name.strip()] = digest
    if set(expected) != set(RECORD_FILES):
        raise BlindError("the manifest does not list the record files")
    for name, digest in expected.items():
        if not (d / name).exists() or hashlib.sha256((d / name).read_bytes()).hexdigest() != digest:
            raise BlindError(f"{name} does not match the manifest: the record has changed")
    record = json.loads((d / "prediction.json").read_text(encoding="utf-8"))
    if record["protocol"]["version"] != acc.PROTOCOL_VERSION:
        raise BlindError(
            f"record frozen under protocol {record['protocol']['version']}, "
            f"this code applies {acc.PROTOCOL_VERSION}"
        )
    record["_traces"] = pd.read_csv(d / "traces.csv")
    record["_envelope"] = pd.read_csv(d / "envelope_traces.csv")
    return record


def read_measured(path_or_df) -> pd.DataFrame:
    df = pd.read_csv(path_or_df) if not isinstance(path_or_df, pd.DataFrame) else path_or_df
    need = {"time_min", "repeat", "sensor", "temperature_c"}
    if not need <= set(df.columns):
        raise BlindError(f"measured data need the columns {sorted(need)}")
    df = df.dropna(subset=["time_min", "temperature_c"]).copy()
    df["repeat"] = df["repeat"].astype(str)
    df["sensor"] = df["sensor"].astype(str)
    return df.sort_values(["repeat", "sensor", "time_min"])


def data_requirements(df: pd.DataFrame, phases: list[dict], u_sensor: float) -> list[dict]:
    """Checks of protocol section 5 that the data themselves can show."""
    reps = df["repeat"].unique()
    sensors = df.groupby("repeat")["sensor"].nunique()
    dts = df.groupby(["repeat", "sensor"])["time_min"].apply(
        lambda t: np.median(np.diff(t)) if len(t) > 1 else np.inf
    )
    first_change = _first_change_min(phases)
    base_end = first_change if first_change is not None else phases[0]["end"]
    slopes = []
    for (_r, _s), g in df.groupby(["repeat", "sensor"]):
        m = (g["time_min"] >= base_end - 5.0) & (g["time_min"] <= base_end)
        if m.sum() >= 2:
            slopes.append(abs(np.polyfit(g["time_min"][m], g["temperature_c"][m], 1)[0]))
    max_slope = max(slopes) if slopes else None
    return [
        {"check": "at least 3 repeats", "ok": len(reps) >= 3, "value": int(len(reps))},
        {"check": "at least two sensors at the same level", "ok": bool((sensors >= 2).all()),
         "value": int(sensors.min())},
        {"check": "sampling interval 10 s or shorter", "ok": bool((dts <= 10 / 60 + 1e-9).all()),
         "value": round(float(dts.max()) * 60.0, 2)},
        {"check": "sensor calibration uncertainty stated", "ok": u_sensor > 0, "value": u_sensor},
        {"check": "baseline slope over its last 5 min at most 0.02 °C/min",
         "ok": max_slope is not None and acc.baseline_stable(max_slope),
         "value": None if max_slope is None else round(max_slope, 4)},
        {"check": "conditioning, room logging, phase length vs time constants",
         "ok": None, "value": "not checkable from the data; state in the report"},
    ]  # fmt: skip


def _sensor_observables(df, phases, donning):
    """Observables per repeat and sensor, plus the per-repeat sensor mean series."""
    per = {}
    for (rep, sen), g in df.groupby(["repeat", "sensor"]):
        t, y = g["time_min"].to_numpy(), g["temperature_c"].to_numpy()
        pre = None
        if donning:
            m = (t >= -1.0 - 1e-9) & (t < 0)
            pre = float(y[m].mean()) if m.any() else None
        per[(rep, sen)] = {"t": t, "y": y, "obs": phase_observables(t, y, phases, pre, donning)}
    return per


def _classify(cid, e_mean, U, u_meas, measured_mean, env, rep_errors, rep_measured, U_rep):
    """Classes of protocol section 4 for one non-passing comparison."""
    classes = []
    signs = {np.sign(e) for e in rep_errors if e != 0}
    if abs(e_mean) <= U and len(signs) > 1:
        classes.append("noise")
    low, high = env.get("low"), env.get("high")
    Um = acc.COVERAGE_K * u_meas
    if low is not None and low - Um <= measured_mean <= high + Um:
        classes.append("parameter uncertainty")
    n = len(rep_measured)
    need = n if n <= 2 else 2
    if low is not None and n:
        m1 = sum(
            acc.outside_reach(v, low, high, u)
            for v, u in zip(rep_measured, U_rep["u_meas"], strict=True)
        )
        if m1 >= need:
            classes.append("missing mechanism (M1, outside the reach)")
        if cid in ("O2", "O3"):
            env_signs = {np.sign(low), np.sign(high)}
            m3 = sum(abs(v) > U and np.sign(v) not in env_signs for v in rep_measured)
            if m3 >= need:
                classes.append("missing mechanism (M3, wrong sign)")
    return classes


def score(record_dir: str | Path, measured, out_dir: str | Path | None = None) -> dict:
    """Compare measured data with a frozen record; write report.json and report.md."""
    record = load_record(record_dir)
    desc = record["description"]
    phases = _phases(desc)
    donning = desc["initial_state"] == "donning"
    df = read_measured(measured)
    u_sensor = float(desc["u_sensor_c"])
    per = _sensor_observables(df, phases, donning)
    reps = sorted(df["repeat"].unique())
    central = record["_traces"]

    def gather(key_fn):
        """Per repeat: mean across sensors, and u_site; then the repeat values."""
        rep_vals, sites = [], []
        for r in reps:
            vals = [key_fn(v) for (rr, _s), v in per.items() if rr == r]
            vals = [x for x in vals if x is not None and np.isfinite(x)]
            if not vals:
                continue
            rep_vals.append(float(np.mean(vals)))
            if len(vals) >= 2:
                diffs = [abs(a - b) for k, a in enumerate(vals) for b in vals[k + 1 :]]
                sites.append(0.5 * float(np.mean(diffs)))
        u_site = float(np.mean(sites)) if sites else 0.0
        return rep_vals, u_site

    results = []

    def judge(label, phase, cid, tolerance, predicted, env, key_fn, error_is_value=False):
        """``u_sensor`` is in °C; for a slope it is spread over the phase, as T is."""
        rep_vals, u_site = gather(key_fn)
        u_cal = u_sensor / phase["minutes"] if cid == "O3" and phase else u_sensor
        if not rep_vals:
            results.append({"phase": label, "observable": cid, "verdict": "not judged",
                            "reason": "no measured value"})  # fmt: skip
            return
        n = len(rep_vals)
        u_rep = float(np.std(rep_vals, ddof=1)) if n > 1 else 0.0
        u_model = env.get("u_model") or 0.0
        u_meas_mean = math.sqrt(u_cal**2 + u_site**2 + (u_rep / math.sqrt(n)) ** 2)
        u_meas_one = math.sqrt(u_cal**2 + u_site**2 + u_rep**2)
        mean = float(np.mean(rep_vals))
        if error_is_value:  # O4: the RMSE is the error
            e_mean, rep_err = mean, rep_vals
        else:
            e_mean, rep_err = predicted - mean, [predicted - v for v in rep_vals]
        U = acc.expanded_uncertainty(u_meas_mean, u_model)
        U_one = acc.expanded_uncertainty(u_meas_one, u_model)
        v_mean = acc.verdict(e_mean, tolerance, U)
        rep_verdicts = [acc.verdict(e, tolerance, U_one) for e in rep_err]
        row = {
            "phase": label, "phase_type": phase["type"] if phase else None,
            "observable": cid, "tolerance": tolerance, "predicted": predicted,
            "measured_mean": mean, "measured_repeats": rep_vals, "error": e_mean,
            "u_sensor": u_cal, "u_site": u_site, "u_rep": u_rep, "u_model": u_model,
            "U": U, "verdict": v_mean, "repeat_errors": rep_err, "repeat_verdicts": rep_verdicts,
            "envelope": [env.get("low"), env.get("high")],
        }  # fmt: skip
        if v_mean != "pass" and not error_is_value:
            row["classes"] = _classify(cid, e_mean, U, u_meas_mean, mean, env, rep_err, rep_vals,
                                       {"u_meas": [u_meas_one] * n})  # fmt: skip
        results.append(row)

    for entry in record["phases"]:
        p = entry["phase"]
        i = p["index"]
        label = f"{i + 1}: {p['phase']}"
        ob = entry["observables"]
        for cid, tol in (("O1", acc.CRITERIA["O1"].tolerance), ("O2", acc.CRITERIA["O2"].tolerance),
                         ("O3", acc.slope_tolerance(p["minutes"]))):  # fmt: skip
            judge(label, p, cid, tol, ob[cid]["predicted"], ob[cid],
                  lambda v, i=i, cid=cid: v["obs"].get(i, {}).get(cid))  # fmt: skip
        # O4 shape, per sensor series against the central trace.
        judge(label, p, "O4", acc.CRITERIA["O4"].tolerance, 0.0, ob["O4"],
              lambda v, i=i: shape_rmse(v["t"], v["y"], central["time_min"], central["central_c"],
                                        phases).get(i),
              error_is_value=True)  # fmt: skip
        # O6 time scale.
        tau_pred = ob["O6"].get("predicted")
        meas = [v["obs"].get(i, {}) for v in per.values()]
        taus = [m.get("O6") for m in meas if m.get("O6") is not None and m.get("O6_fit_ok")]
        identifiable = (
            tau_pred is not None and ob["O6"].get("fit_ok") and len(taus) == len(meas) and len(taus) > 0
            and p["minutes"] >= 3.0 * tau_pred
        )  # fmt: skip
        tau_meas = float(np.mean(taus)) if taus else None
        results.append({
            "phase": label, "phase_type": p["type"], "observable": "O6",
            "predicted": tau_pred, "measured_mean": tau_meas,
            "verdict": acc.time_scale_verdict(tau_pred, tau_meas, True) if identifiable else "not judged",
            "reason": None if identifiable else "time scale not identifiable (protocol section 2)",
        })  # fmt: skip

    if record.get("donning"):
        d = record["donning"]
        judge("donning", None, "O5", acc.CRITERIA["O5"].tolerance, d["predicted"], d,
              lambda v: v["obs"].get("O5"))  # fmt: skip

    _phase_type_signatures(results, len(reps))
    counts = {k: sum(r["verdict"] == k for r in results)
              for k in ("pass", "fail", "inconclusive", "not judged")}  # fmt: skip
    report = {
        "kind": "amputee-thermal-model blind prediction report",
        "scored_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "record": {
            "name": desc["name"],
            "frozen_utc": record["frozen_utc"],
            "model": record["model"],
            "protocol": record["protocol"],
            "manifest": (Path(record_dir) / "MANIFEST.sha256").read_text(encoding="utf-8"),
        },
        "repeats": reps,
        "requirements": data_requirements(df, phases, u_sensor),
        "counts": counts,
        "results": results,
    }
    if out_dir is not None:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "report.json").write_text(
            json.dumps(report, indent=2, default=float), encoding="utf-8"
        )
        (out / "report.md").write_text(report_markdown(report), encoding="utf-8")
    return report


def _phase_type_signatures(results: list[dict], n_repeats: int):
    """M2: O3 or O4 fails in one phase type only, same sign in every repeat."""
    need = n_repeats if n_repeats <= 2 else 2
    for cid in ("O3", "O4"):
        rows = [r for r in results if r["observable"] == cid and r.get("phase_type")]
        for ptype in ("active", "rest"):
            mine = [r for r in rows if r["phase_type"] == ptype]
            others = [r for r in rows if r["phase_type"] != ptype]
            if not mine or not others:
                continue
            failing = [r for r in mine if r["verdict"] == "fail"]
            if len(failing) != len(mine) or any(r["verdict"] == "fail" for r in others):
                continue
            for r in failing:
                errs = r.get("repeat_errors", [])
                same_sign = len({np.sign(e) for e in errs}) == 1 if errs else False
                n_fail = sum(v == "fail" for v in r.get("repeat_verdicts", []))
                if same_sign and n_fail >= need:
                    r.setdefault("classes", []).append(
                        f"missing mechanism (M2, confined to {ptype} phases)"
                    )


def _fmt(v, digits=3):
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.{digits}f}"
    return str(v)


def report_markdown(report: dict) -> str:
    rec = report["record"]
    c = report["counts"]
    lines = [
        f"# Blind prediction report: {rec['name']}",
        "",
        f"- Prediction frozen {rec['frozen_utc']}; model {rec['model']['version']}, "
        f"commit {rec['model'].get('commit') or 'unknown'}; protocol v{rec['protocol']['version']}.",
        f"- Scored {report['scored_utc']}; repeats: {', '.join(report['repeats'])}.",
        f"- **Pass {c['pass']}, fail {c['fail']}, inconclusive {c['inconclusive']}, "
        f"not judged {c['not judged']}.** No combined score (protocol rule 3).",
        "",
        "## Data requirements (protocol section 5)",
        "",
        "| Check | Met | Value |",
        "|---|---|---|",
        *[f"| {r['check']} | {'yes' if r['ok'] else ('–' if r['ok'] is None else 'no')} | {_fmt(r['value'])} |"
          for r in report["requirements"]],  # fmt: skip
        "",
        "## Results",
        "",
        "| Phase | Obs. | Predicted | Measured (mean) | Error | T | U | Verdict | Repeats | Classes |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in report["results"]:
        lines.append(
            f"| {r['phase']} | {r['observable']} | {_fmt(r.get('predicted'))} | "
            f"{_fmt(r.get('measured_mean'))} | {_fmt(r.get('error'))} | {_fmt(r.get('tolerance'))} | "
            f"{_fmt(r.get('U'))} | {r['verdict']} | {', '.join(r.get('repeat_verdicts', [])) or '–'} | "
            f"{'; '.join(r.get('classes', [])) or (r.get('reason') or '–')} |"
        )
    lines += [
        "",
        "Verdicts: fail if |e| > T + U; pass if |e| ≤ T and U ≤ T; otherwise inconclusive "
        "(docs/validation_protocol.md). Error = model minus measured; for O4 the error is the "
        "shape RMSE. This report is published whatever the outcome.",
        "",
        "## Record manifest",
        "",
        "```",
        rec["manifest"].rstrip(),
        "```",
        "",
    ]
    return "\n".join(lines)


__all__ = [
    "BlindError",
    "DESCRIPTION_SCHEMA",
    "data_requirements",
    "freeze",
    "load_record",
    "phase_observables",
    "resolve_description",
    "score",
    "shape_rmse",
    "simulate",
]

"""Trajectory validation on the Mathur et al. (2016) raw data (roadmap item 1.5).

Compares the full measured skin time series (0.5 Hz, 35 min) of the four
Strathclyde sessions with the model, instead of four summary points.

Model: each session's benchmark profile (``subjects/profiles.py``), simulated
exactly as ``validation.benchmarks.simulate_benchmark`` does (default
physiology, steady-state start, skin-liner interface temperature), but
sampled at the measurement times.

Measured: mean of the lateral and medial skin thermocouples, read by
``scripts/derive_mathur_targets.py``. The liner thermocouples are reported as
indicative only: their exact position in the liner wall is not documented.

Reported per session and phase (rest 0-10 min, walk 10-20, rest 20-35, all):

* absolute: bias (model - measured), MAE, RMSE, maximum absolute error;
* shape: the same after subtracting each series' own mean over the last
  pre-walk minute (9-10 min), i.e. the error in the response, not the level;
* rates: least-squares slope (°C/min) of model and measured in each phase;
* time constants: tau of a + b exp(-(t - t0)/tau) fitted to the walk and the
  final rest; "n/r" when the fit is not resolved (tau at a bound or failed);
* measurement spread: half the mean |lateral - medial| difference in each
  phase, a lower bound on the uncertainty of the two-site mean. The
  thermocouple accuracy is not stated in the paper or the dataset.

Usage (from the repository root, with the raw files in data/mathur_2016/):

    python scripts/mathur_trajectory_report.py
    python scripts/mathur_trajectory_report.py --json out.json --plot out.png

The printed summary is short; the JSON holds every number.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from derive_mathur_targets import SESSIONS, load_session  # noqa: E402

from amputee_thermal_model.core.model import ThermalSimulator  # noqa: E402
from amputee_thermal_model.subjects.profiles import get_benchmark  # noqa: E402

PHASES = {"rest1": (0.0, 10.0), "walk": (10.0, 20.0), "rest2": (20.0, 35.0), "all": (0.0, 35.0)}
REF_WINDOW = (9.0, 10.0)
TAU_BOUNDS_MIN = (0.2, 200.0)
DEFAULT_JSON = ROOT / "docs" / "changes" / "metrics" / "mathur_trajectories.json"


def measured_series(path: Path) -> dict:
    s = load_session(path)
    t = s["time_min"]
    ch = s["channels"]
    skin = {k: v for k, v in ch.items() if "Skin" in k}
    liner = {k: v for k, v in ch.items() if "Liner" in k}
    lat = next(v for k, v in skin.items() if "Lateral" in k)
    med = next(v for k, v in skin.items() if "Medial" in k)
    keep = t <= 35.0 + 1e-9
    identical = np.abs(lat - med)[keep] < 1e-9
    return {
        "t": t[keep],
        "skin": np.mean(list(skin.values()), axis=0)[keep],
        "liner": np.mean(list(liner.values()), axis=0)[keep],
        "half_spread": 0.5 * np.abs(lat - med)[keep],
        "defective_sites": bool(identical.mean() > 0.5),
    }


def model_series(name: str, t_min: np.ndarray) -> dict:
    b = get_benchmark(name)
    sim = ThermalSimulator(
        initial_state=b.initial_state,
        activity=b.activity,
        t_span=(0.0, float(t_min[-1]) * 60.0),
        t_eval=t_min * 60.0,
        show_progress=False,
    )
    r = sim.simulate(b.subject)
    return {"skin": np.asarray(r.T_interface_intact), "liner": np.asarray(r.T_liner_intact)}


def _errors(err: np.ndarray) -> dict:
    return {
        "bias": float(err.mean()),
        "mae": float(np.abs(err).mean()),
        "rmse": float(np.sqrt((err**2).mean())),
        "max_abs": float(np.abs(err).max()),
    }


def _slope(t: np.ndarray, y: np.ndarray) -> float:
    return float(np.polyfit(t, y, 1)[0])


def _tau(t: np.ndarray, y: np.ndarray) -> float | None:
    t0 = t - t[0]

    def f(x, a, b, tau):
        return a + b * np.exp(-x / tau)

    p0 = (y[-1], y[0] - y[-1], 5.0)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            p, _ = curve_fit(
                f,
                t0,
                y,
                p0=p0,
                bounds=([-np.inf, -np.inf, TAU_BOUNDS_MIN[0]], [np.inf, np.inf, TAU_BOUNDS_MIN[1]]),
                maxfev=20000,
            )
    except (RuntimeError, ValueError):
        return None
    tau = float(p[2])
    if np.isclose(tau, TAU_BOUNDS_MIN[0], rtol=1e-3) or np.isclose(
        tau, TAU_BOUNDS_MIN[1], rtol=1e-3
    ):
        return None
    return tau


def analyse(name: str, path: Path) -> dict:
    meas = measured_series(path)
    t = meas["t"]
    mod = model_series(name, t)
    ref = (t >= REF_WINDOW[0]) & (t < REF_WINDOW[1])
    out = {"file": path.name, "n_samples": int(len(t)), "defective_sites": meas["defective_sites"]}
    shape_m = meas["skin"] - meas["skin"][ref].mean()
    shape_s = mod["skin"] - mod["skin"][ref].mean()
    for phase, (lo, hi) in PHASES.items():
        m = (t >= lo) & (t <= hi) if phase in ("rest2", "all") else (t >= lo) & (t < hi)
        out[phase] = {
            "absolute": _errors(mod["skin"][m] - meas["skin"][m]),
            "shape": _errors(shape_s[m] - shape_m[m]),
            "slope_measured": _slope(t[m], meas["skin"][m]),
            "slope_model": _slope(t[m], mod["skin"][m]),
            "half_spread": float(meas["half_spread"][m].mean()),
            "liner_absolute_indicative": _errors(mod["liner"][m] - meas["liner"][m]),
        }
        if phase in ("walk", "rest2"):
            out[phase]["tau_measured_min"] = _tau(t[m], meas["skin"][m])
            out[phase]["tau_model_min"] = _tau(t[m], mod["skin"][m])
    out["_series"] = {
        "t": t,
        "measured": meas["skin"],
        "model": mod["skin"],
        "measured_liner": meas["liner"],
        "model_liner": mod["liner"],
    }
    return out


def _f(x, nd=2):
    return "n/r" if x is None else f"{x:+.{nd}f}" if nd == 2 else f"{x:.{nd}f}"


def summary(results: dict) -> str:
    lines = ["Mathur 2016 trajectory validation (model - measured, °C; skin, sensor site)", ""]
    lines.append(
        "session    phase  bias   RMSE  max|e| | shape RMSE | slope meas/model °C/min"
        " | tau meas/model min | site ±"
    )
    for name, r in results.items():
        tag = name.replace("mathur_", "").replace("_subject", " S")
        if r["defective_sites"]:
            tag += "*"
        for ph in ("rest1", "walk", "rest2", "all"):
            p = r[ph]
            a, s = p["absolute"], p["shape"]
            tau = ""
            if "tau_measured_min" in p:
                tm, ts = p["tau_measured_min"], p["tau_model_min"]
                tau = f"{'n/r' if tm is None else f'{tm:5.1f}'} / {'n/r' if ts is None else f'{ts:5.1f}'}"
            lines.append(
                f"{tag:10s} {ph:5s} {a['bias']:+5.2f} {a['rmse']:5.2f} {a['max_abs']:5.2f}"
                f"  |  {s['rmse']:5.2f}     | {p['slope_measured']:+.3f} / {p['slope_model']:+.3f}"
                f"       | {tau:18s} | {p['half_spread']:.2f}"
            )
        lines.append("")
    lines.append(
        "* lateral and medial skin channels identical (defective); site spread not usable."
    )
    lines.append(
        "shape = error after removing each series' mean over 9-10 min (response, not level)."
    )
    return "\n".join(lines)


def plot(results: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True)
    for ax, (name, r) in zip(axes.ravel(), results.items(), strict=False):
        s = r["_series"]
        ax.plot(s["t"], s["measured"], color="0.2", lw=1.2, label="measured skin")
        ax.plot(s["t"], s["model"], color="tab:red", lw=1.5, label="model (interface)")
        ax.plot(s["t"], s["measured_liner"], color="0.6", lw=0.8, ls="--", label="measured liner")
        ax.plot(s["t"], s["model_liner"], color="tab:orange", lw=0.8, ls="--", label="model liner")
        ax.axvspan(10, 20, color="0.92", zorder=0)
        ax.set_title(name)
        ax.set_ylabel("°C")
    for ax in axes[-1]:
        ax.set_xlabel("time (min)")
    axes[0, 0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", nargs="?", default=str(ROOT / "data" / "mathur_2016"))
    ap.add_argument("--json", default=str(DEFAULT_JSON))
    ap.add_argument("--plot", default=None, help="optional PNG of the four sessions")
    args = ap.parse_args(argv)
    folder = Path(args.folder)
    results = {}
    for (subject, ambient), fname in SESSIONS.items():
        path = folder / fname
        if not path.exists():
            print(f"missing {path}", file=sys.stderr)
            return 1
        results[f"mathur_{ambient}c_subject{subject}"] = analyse(
            f"mathur_{ambient}c_subject{subject}", path
        )
    print(summary(results))
    clean = {k: {kk: vv for kk, vv in v.items() if kk != "_series"} for k, v in results.items()}
    Path(args.json).write_text(json.dumps(clean, indent=2), encoding="utf-8")
    print(f"\nwrote {args.json}")
    if args.plot:
        plot(results, Path(args.plot))
        print(f"wrote {args.plot}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

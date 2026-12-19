"""Runtime of one simulated session, for the performance statement in the docs and paper.

Times ``simulate_subject`` for one 35-minute rest-walk-rest session (the
default protocol, 20 °C room, silicone liner) on the default and on the sourced
basis. Each case runs twice untimed, then ``--repeats`` times; the median and
interquartile range are reported in milliseconds. Single process, single
thread of Python; the machine is recorded by processor name and core count
only (no host name, user or path).

    python scripts/runtime_benchmark.py [--repeats 20] [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import time
import warnings

import numpy as np

from amputee_thermal_model import __version__
from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.core.presets import sourced
from amputee_thermal_model.core.solver import simulate_subject

warnings.filterwarnings("ignore")

SESSION_MIN = 35
WARMUP = 2


def cases() -> dict[str, tuple[Geometry, ThermalParameters]]:
    return {"default": (Geometry(), ThermalParameters()), "sourced": sourced()}


def time_case(geometry: Geometry, params: ThermalParameters, repeats: int) -> dict:
    liner = LINER_LIBRARY["silicone_standard"]
    ms = []
    for i in range(WARMUP + repeats):
        t0 = time.perf_counter()
        simulate_subject("RT", "healthy", geometry, liner, params, t_span=(0, SESSION_MIN * 60))
        dt = (time.perf_counter() - t0) * 1e3
        if i >= WARMUP:
            ms.append(dt)
    q25, q50, q75 = np.percentile(ms, [25, 50, 75])
    return {
        "repeats": repeats,
        "median_ms": round(float(q50), 1),
        "iqr_ms": [round(float(q25), 1), round(float(q75), 1)],
        "sessions_per_minute_at_median": int(60_000 // q50),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=20)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    out = {
        "what": f"simulate_subject, one {SESSION_MIN}-min rest-walk-rest session, single process",
        "version": __version__,
        "machine": {
            "processor": platform.processor() or platform.machine(),
            "logical_cores": os.cpu_count(),
            "python": platform.python_version(),
            "system": platform.system(),
        },
        "cases": {},
    }
    for name, (geometry, params) in cases().items():
        r = time_case(geometry, params, a.repeats)
        out["cases"][name] = r
        print(
            f"{name:8s} median {r['median_ms']:.1f} ms (IQR {r['iqr_ms'][0]:.1f}-"
            f"{r['iqr_ms'][1]:.1f}) over {r['repeats']} sessions; "
            f"~{r['sessions_per_minute_at_median']} sessions/min"
        )
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
        print(f"wrote {a.json}")


if __name__ == "__main__":
    main()

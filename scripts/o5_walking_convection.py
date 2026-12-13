"""Evaluation for O5: walking convection at the socket from measured gait (pre-registered).

See docs/hypotheses/O5_walking_convection.md. Derives h_walk_scale from Mathur's
treadmill protocol (belt 0.62 m/s, stance 60 %), a rigid-leg lever for the socket
speed through still air, and two forced-convection correlations combined with
natural convection (3.4 W/m²K). Then runs the model at the sourced values (warm
start, two-parameter refit) with the O4 evaluation.

    python scripts/o5_walking_convection.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import o4_outer_remainders as o4  # noqa: E402

from amputee_thermal_model.core.parameters import Geometry, ThermalParameters  # noqa: E402

BELT_M_S = 0.62  # Mathur thesis 2016, section 3.2
STANCE = 0.60  # Mathur thesis 2016, section 3.3.1
STRIDE_S = (1.6, 1.7)  # read from Mathur thesis Figures 3.7 and 3.8
F_LEVER = (0.45, 0.55, 0.65)  # socket mid-height below the hip, fraction of leg length
H_NATURAL = ThermalParameters().h_socket_base  # 3.4 W/m²K (O2/O3)
T_AIR_C, T_SURF_C = 10.0, 24.0  # Mathur 10 °C chamber; socket surface while walking


def air(t_film_c):
    t = t_film_c + 273.15
    nu = 1.5e-5 * (t / 293.15) ** 1.75
    k = 0.0257 * (t / 293.15) ** 0.85
    return nu, k, 0.71


def h_de_dear(v):
    """Whole-body forced convection, de Dear et al. 1997."""
    return 10.3 * v**0.6


def h_churchill_bernstein(v, d):
    """Cylinder in crossflow, Churchill-Bernstein (all Re·Pr > 0.2)."""
    nu, k, pr = air(0.5 * (T_AIR_C + T_SURF_C))
    re = v * d / nu
    nu_d = (
        0.3
        + 0.62
        * re**0.5
        * pr ** (1 / 3)
        / (1 + (0.4 / pr) ** (2 / 3)) ** 0.25
        * (1 + (re / 282000.0) ** (5 / 8)) ** 0.8
    )
    return nu_d * k / d


def mixed(h_forced):
    """Churchill-Usagi combination of forced and natural convection (n = 3)."""
    return (h_forced**3 + H_NATURAL**3) ** (1 / 3)


def sourced_scale(f, correlation, d):
    v_stance = f * BELT_M_S
    v_swing = f * BELT_M_S * STANCE / (1 - STANCE)
    h = {"de Dear": h_de_dear, "Churchill-Bernstein": lambda v: h_churchill_bernstein(v, d)}[
        correlation
    ]
    h_bar = STANCE * mixed(h(v_stance)) + (1 - STANCE) * mixed(h(v_swing))
    return {
        "f": f,
        "correlation": correlation,
        "v_stance_m_s": v_stance,
        "v_swing_m_s": v_swing,
        "h_walk_w_m2k": h_bar,
        "h_walk_scale": h_bar / H_NATURAL,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/o5_walking_convection.json")
    args = ap.parse_args()
    d = 2 * Geometry().r_socket_out
    stride = [BELT_M_S * t for t in STRIDE_S]
    print(f"socket outer diameter {d:.3f} m; stride length {stride[0]:.2f}-{stride[1]:.2f} m")
    derivation = [
        sourced_scale(f, c, d) for c in ("de Dear", "Churchill-Bernstein") for f in F_LEVER
    ]
    for r in derivation:
        print(
            f"{r['correlation']:20s} f {r['f']:.2f}: v {r['v_stance_m_s']:.2f}/"
            f"{r['v_swing_m_s']:.2f} m/s, h_walk {r['h_walk_w_m2k']:.2f} W/m2K, "
            f"h_walk_scale {r['h_walk_scale']:.2f}"
        )
    scales = [r["h_walk_scale"] for r in derivation]
    central = float(np.mean([r["h_walk_scale"] for r in derivation if r["f"] == 0.55]))
    lo, hi = min(scales), max(scales)
    print(f"sourced h_walk_scale: central {central:.2f}, range {lo:.2f}-{hi:.2f}")
    runs = [
        o4.run(f"h_walk_scale {s:.2f} ({label})", {"h_walk_scale": round(s, 2)}, 0.0, 23.0)
        for label, s in (("low", lo), ("central", central), ("high", hi), ("default", 2.0))
    ]
    for r in runs:
        print(
            f"{r['scenario']:28s} chi2/dof {r['chi2_dof']:.2f} liner RMSE 10C "
            f"{r['liner_rmse_10c']:.2f} | {[round(v, 1) for v in r['liner_10c']]} phases "
            f"{[round(v, 2) for v in r['liner_10c_phases']]}"
        )
    out = {
        "inputs": {
            "belt_m_s": BELT_M_S,
            "stance_fraction": STANCE,
            "stride_s_read_from_figures": STRIDE_S,
            "stride_length_m": stride,
            "f_lever": F_LEVER,
            "h_natural_w_m2k": H_NATURAL,
            "socket_outer_diameter_m": d,
        },
        "derivation": derivation,
        "sourced": {"central": central, "low": lo, "high": hi},
        "runs": runs,
    }
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

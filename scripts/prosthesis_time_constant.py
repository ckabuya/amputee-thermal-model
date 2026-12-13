"""Prosthesis time-constant check against Mathur's bench data (pre-registered).

See docs/hypotheses/P1_prosthesis_time_constant.md. Recreates the bench test of
Mathur's PhD thesis (University of Strathclyde 2016, chapter 4): a sample at
22 °C is placed on a heater at T1, and the time constant is the time for the top
surface to reach 63.2 % of its final rise. The samples use the model's ledger
properties. The top-surface coefficient h is inferred for each stack from that
stack's own measured steady states, so it is not taken from the model.

    python scripts/prosthesis_time_constant.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json

import numpy as np
from scipy.linalg import solve_banded

from amputee_thermal_model.core.parameters import LINER_LIBRARY, MATERIAL_PROPERTIES

T_AIR = 22.0
SOURCES = (30.0, 32.0, 34.0, 36.0, 38.0, 40.0)
GEL = LINER_LIBRARY["polyurethane_gel"]
FOAM = LINER_LIBRARY["pelite_foam_fabric"]
SOCK = MATERIAL_PROPERTIES["socket"]


def layer(material, thickness_m):
    return {"k": material.k, "rho_cp": material.rho * material.cp, "L": thickness_m}


# Mathur thesis, Tables 4.2-4.5: tau (min) and steady top-surface temperature (°C)
# at each source temperature in SOURCES.
STACKS = {
    "Technogel 6 mm": {
        "layers": [layer(GEL, 0.006)],
        "tau": (2.9, 2.9, 2.7, 2.9, 2.7, 2.8),
        "top": (27.5, 29.3, 29.7, 30.0, 32.4, 32.6),
    },
    "Technogel 6 mm + thermoset 4 mm": {
        "layers": [layer(GEL, 0.006), layer(SOCK, 0.004)],
        "tau": (5.3, 5.4, 5.4, 5.2, 5.4, 5.7),
        "top": (27.9, 28.6, 30.5, 32.5, 32.2, 34.1),
        "combined": True,
    },
    "Pe-lite 5 mm": {
        "layers": [layer(FOAM, 0.005)],
        "tau": (1.7, 1.6, 1.5, 1.6, 1.6, 1.7),
        "top": (25.8, 26.9, 28.0, 28.6, 29.4, 30.5),
    },
    "Pe-lite 5 mm + thermoplastic 4.7 mm": {
        "layers": [layer(FOAM, 0.005), layer(SOCK, 0.0047)],
        "tau": (6.7, 6.6, 6.6, 6.7, 6.7, 6.7),
        "top": (25.7, 26.1, 26.7, 27.7, 28.3, 29.4),
        "combined": True,
    },
}


def resistance(layers):
    return sum(ly["L"] / ly["k"] for ly in layers)


def inferred_h(stack):
    """h (W/m²K) from each measured steady state: ratio = 1 / (1 + h R)."""
    R = resistance(stack["layers"])
    return [
        (1.0 / ((top - T_AIR) / (t1 - T_AIR)) - 1.0) / R
        for t1, top in zip(SOURCES, stack["top"], strict=True)
    ]


def _tau_from_series(t, ts, ts_inf):
    frac = (ts - T_AIR) / (ts_inf - T_AIR)
    k = int(np.argmax(frac >= 1.0 - np.exp(-1.0)))
    f0, f1 = frac[k - 1], frac[k]
    return float(t[k - 1] + (t[k] - t[k - 1]) * (1.0 - np.exp(-1.0) - f0) / (f1 - f0))


def tau_resolved(layers, h, t1=34.0, cells=40, dt=0.25, t_end=3600.0):
    """Top-surface 63.2 % time (s) by implicit finite volumes."""
    k = np.concatenate([[ly["k"]] * cells for ly in layers])
    c = np.concatenate([[ly["rho_cp"] * ly["L"] / cells] * cells for ly in layers])
    dx = np.concatenate([[ly["L"] / cells] * cells for ly in layers])
    n = k.size
    r_face = dx[:-1] / (2 * k[:-1]) + dx[1:] / (2 * k[1:])  # between cells
    r_bot = dx[0] / (2 * k[0])
    r_top = dx[-1] / (2 * k[-1]) + 1.0 / h
    g = 1.0 / r_face
    diag = c / dt + np.concatenate([[1 / r_bot], np.zeros(n - 1)]) + np.concatenate([[0], g])
    diag = diag + np.concatenate([g, [1 / r_top]])
    ab = np.zeros((3, n))
    ab[0, 1:], ab[1], ab[2, :-1] = -g, diag, -g
    T = np.full(n, T_AIR)
    times, surf = [0.0], [T_AIR]
    rhs_bc = np.zeros(n)
    rhs_bc[0], rhs_bc[-1] = t1 / r_bot, T_AIR / r_top
    for step in range(1, int(t_end / dt) + 1):
        T = solve_banded((1, 1), ab, c / dt * T + rhs_bc)
        times.append(step * dt)
        surf.append(T[-1] + (T_AIR - T[-1]) * (dx[-1] / (2 * k[-1])) / r_top)
    ts_inf = T_AIR + (t1 - T_AIR) / (1.0 + h * resistance(layers))
    return _tau_from_series(np.array(times), np.array(surf), ts_inf)


def tau_lumped(layers, h, t1=34.0, dt=0.25, t_end=3600.0):
    """The model's lumping: one node per layer at mid-thickness."""
    half = [ly["L"] / (2 * ly["k"]) for ly in layers]
    c = np.array([ly["rho_cp"] * ly["L"] for ly in layers])
    r = [half[0]] + [half[i] + half[i + 1] for i in range(len(layers) - 1)] + [half[-1] + 1 / h]
    n = len(layers)
    A = np.zeros((n, n))
    b = np.zeros(n)
    for i in range(n):
        A[i, i] += 1 / r[i] + 1 / r[i + 1]
        if i > 0:
            A[i, i - 1] -= 1 / r[i]
        if i < n - 1:
            A[i, i + 1] -= 1 / r[i + 1]
    b[0] += t1 / r[0]
    b[-1] += T_AIR / r[-1]
    M = np.diag(c / dt) + A
    T = np.full(n, T_AIR)
    times, surf = [0.0], [T_AIR]
    w = half[-1] / r[-1]
    for step in range(1, int(t_end / dt) + 1):
        T = np.linalg.solve(M, c / dt * T + b)
        times.append(step * dt)
        surf.append(T[-1] + w * (T_AIR - T[-1]))
    ts_inf = T_AIR + (t1 - T_AIR) / (1.0 + h * resistance(layers))
    return _tau_from_series(np.array(times), np.array(surf), ts_inf)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/p1_prosthesis_time_constant.json")
    args = ap.parse_args()
    rows = []
    print("Mathur thesis bench test recreated with ledger properties (tau in min)")
    for name, st in STACKS.items():
        hs = inferred_h(st)
        h_lo, h_mid, h_hi = min(hs), float(np.median(hs)), max(hs)
        res = {h: tau_resolved(st["layers"], h) / 60 for h in (h_lo, h_mid, h_hi)}
        lum = tau_lumped(st["layers"], h_mid) / 60
        band = (min(res.values()) * 0.75, max(res.values()) * 1.25)
        meas = float(np.mean(st["tau"]))
        verdict = (
            "within"
            if band[0] <= meas <= band[1]
            else ("model too fast" if meas > band[1] else "model too slow")
        )
        rows.append(
            {
                "stack": name,
                "combined": bool(st.get("combined", False)),
                "h_inferred": hs,
                "tau_measured_min": list(st["tau"]),
                "tau_resolved_min": {f"h={h:.1f}": v for h, v in res.items()},
                "tau_lumped_min_at_median_h": lum,
                "band_min": band,
                "verdict": verdict,
            }
        )
        print(
            f"  {name:38s} h {h_lo:5.1f}-{h_hi:5.1f} (median {h_mid:4.1f}) | measured {meas:4.2f} | "
            f"resolved {min(res.values()):4.2f}-{max(res.values()):4.2f} | lumped {lum:4.2f} | "
            f"band {band[0]:4.2f}-{band[1]:4.2f} -> {verdict}"
        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

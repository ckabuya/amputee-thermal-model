"""Evaluation for SK1: socks over the liner in the Klute 2014 session (pre-registered).

See docs/hypotheses/SK1_sock_layer.md. The sourced basis of the W1 re-run (cell
E 1, q 0), with each Klute participant's sock (Table 1 ply) as a series
resistance R'' = t / k between liner and socket (``interface_gap_resistance``),
on the Klute study only. The Klute observations are averaged over the nine
participants. Grid: three thickness sets x three conductivities, two joint
cells with W1's walking heat path, and a lumping check against the
finite-volume reference at the largest resistance.

    python scripts/sk1_sock_layer.py [--json out.json] [--skip-lumping]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g4b_fat_node as g4b  # noqa: E402
import g4c_dermis_skin as g4c  # noqa: E402

from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")

SKIN_MM = 2.5  # Gulati 2022 Table 3, lower leg (G4c, as W1)

# Klute et al. 2014, Table 1 (p. 3064), participants 1-9; 0 = no sock.
KLUTE_PLY = (6, 5, 3, 3, 0, 3, 1, 10, 1)

# Thickness under walking stance phase loading (mm), Knit-Rite socks.
THICKNESS_MM = {
    "thin_new": {1: 0.4, 3: 0.7, 5: 0.8},  # Sanders et al. 2012
    "used": {1: 0.5, 3: 0.9, 5: 1.2},  # Cagle et al. 2016 (used socks)
    "thick_new": {1: 0.7, 3: 1.2, 5: 1.5},  # Sanders et al. 2012
}
# Plies not measured as single socks are taken as stacks; stacked socks sum
# (Cagle et al. 2014), which overstates a single sock of the same total ply.
STACKS = {6: (5, 1), 10: (5, 5)}

# Conductivity of the compressed knit (W/mK).
K_LEVELS = {
    "floor": 0.026,  # still air, 300 K (Incropera 7th ed., Table A.4)
    "cotton": 0.06,  # cotton, 300 K (Incropera 7th ed., Table A.3)
    "upper": 0.10,  # textile-fibre range upper end (Vasile et al. 2023)
}

CENTRAL = ("used", "cotton")
CORNER = ("thick_new", "floor")
JOINT = {
    "J1": (CENTRAL, 1.4, 20.0),  # sourced central of socks and of W1
    "J2": (CORNER, 3.9, 55.0),  # generous end of everything
}
KLUTE_WALK = (3.1, 3.0 * 0.7 / 2.306)  # measured, SD from the 95 % CI (t, n = 9)


def sock_thickness_mm(ply: int, table: dict[int, float]) -> float:
    if ply == 0:
        return 0.0
    if ply in table:
        return table[ply]
    return float(sum(table[p] for p in STACKS[ply]))


def resistances(thickness_set: str, k_level: str) -> list[float]:
    """R''_i = t_i / k (m²K/W) for each Klute participant."""
    k = K_LEVELS[k_level]
    return [sock_thickness_mm(p, THICKNESS_MM[thickness_set]) / 1000.0 / k for p in KLUTE_PLY]


def klute_with_socks(R: list[float], base_model):
    """Klute study model averaged over participants, each with their own R''."""
    weights = Counter(round(r, 12) for r in R)

    def model(params, liner_k_scale=1.0):
        total: dict[str, float] = {}
        for r, w in weights.items():
            out = base_model(replace(params, interface_gap_resistance=r), liner_k_scale)
            for key, v in out.items():
                total[key] = total.get(key, 0.0) + w * v
        return {key: v / len(R) for key, v in total.items()}

    return model


def run_cell(name: str, R: list[float] | None, e: float = 1.0, q: float = 0.0,
             loso: bool = False) -> dict:  # fmt: skip
    orig_klute = cal.STUDY_MODELS["klute_2014"]
    base, skin = dict(g4b.BASE), g4b.SKIN_MM
    extra = {
        "q_basal_skin_vol": g4c.DERMIS_Q,
        "skin_exercise_factor": e,
        "interface_friction_w_m2": q,
    }
    try:
        if R is not None:
            cal.STUDY_MODELS["klute_2014"] = klute_with_socks(R, orig_klute)
        g4b.SKIN_MM = SKIN_MM
        g4b.BASE = {**base, **extra}
        r = g4b.run(name, g4b.geometry(g4b.FAT), loso)
    finally:
        cal.STUDY_MODELS["klute_2014"] = orig_klute
        g4b.SKIN_MM, g4b.BASE = skin, base
    R = R or [0.0] * len(KLUTE_PLY)
    r["cell"] = name
    r["skin_exercise_factor"] = e
    r["interface_friction_w_m2"] = q
    r["sock_resistance_m2k_w"] = {"per_participant": R, "mean": float(np.mean(R)),
                                  "max": float(max(R))}  # fmt: skip
    return r


def lumping_check(R: float) -> dict:
    """Klute protocol, sourced geometry, 23 °C, donning: lumped vs reference."""
    import lumping_error_report as ler

    from amputee_thermal_model import LINER_LIBRARY, ActivityProfile, simulate_subject
    from amputee_thermal_model.validation.reference_fd import FDGrid, simulate_fd

    act = ActivityProfile(times_min=np.array([0, 60, 90, 150.0]),
                          activities=np.array([0, 1, 0, 0.0]))  # fmt: skip
    te = np.arange(0.0, 9001.0, 30.0)
    i60, i90 = 120, 180
    out = {}
    for label, r in (("no_sock", 0.0), ("largest_sock", R)):
        g, p = ler.setup("sourced_perfused_split", 23.0, interface_gap_resistance=r)
        liner = LINER_LIBRARY["silicone_standard"]
        lum = simulate_subject(
            "L", "h", g, liner, p, activity=act, t_span=(0, 9000), t_eval=te,
            has_localized=False, initial_state="donning",
        )  # fmt: skip
        ref = simulate_fd(g, liner, p, act, (0, 9000), te, "donning", FDGrid(scale=2))
        wl = float(lum.T_interface_intact[i90] - lum.T_interface_intact[i60])
        wr = float(ref.T_interface[i90] - ref.T_interface[i60])
        e = lum.T_interface_intact - ref.T_interface
        out[label] = {
            "interface_gap_resistance": r,
            "walk_change_lumped_c": wl,
            "walk_change_reference_c": wr,
            "walk_change_error_c": wl - wr,
            "max_abs_error_after_10min_c": float(np.abs(e[te >= 600]).max()),
        }
        print(f"lumping {label:12s} R {r:.4f}: walk lumped {wl:+.3f} reference {wr:+.3f} "
              f"(error {wl - wr:+.3f}); max|e| >10 min {out[label]['max_abs_error_after_10min_c']:.3f}",
              flush=True)  # fmt: skip
    return out


def klute(r: dict) -> dict:
    return {o["key"]: o for o in r["observations"] if o["study"] == "klute_2014"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/sk1_sock_layer.json")
    ap.add_argument("--skip-lumping", action="store_true")
    args = ap.parse_args()

    rows = [run_cell("baseline (no sock)", None)]
    for ts in THICKNESS_MM:
        for kl in K_LEVELS:
            rows.append(run_cell(f"{ts}, k {kl}", resistances(ts, kl),
                                 loso=(ts, kl) == CORNER))  # fmt: skip
    for jn, ((ts, kl), e, q) in JOINT.items():
        rows.append(run_cell(f"{jn}: {ts}, k {kl}, E {e:g}, q {q:g}", resistances(ts, kl),
                             e, q, loso=jn == "J2"))  # fmt: skip

    for r in rows:
        k = klute(r)
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{r['cell']:38s} R'' mean {r['sock_resistance_m2k_w']['mean']:.4f} "
            f"chi2 {r['chi2']:6.2f}{loso} hyp {r['fit']['hyperemia_factor']:.2f} | Klute "
            f"rest {k['rest_end_c']['model']:.2f} (z {k['rest_end_c']['z']:+.2f}) "
            f"walk {k['walk_change_c']['model']:+.2f} (z {k['walk_change_c']['z']:+.2f}) "
            f"rec {k['recovery_change_c']['model']:+.2f} (z {k['recovery_change_c']['z']:+.2f})",
            flush=True,
        )

    lump = None if args.skip_lumping else lumping_check(max(resistances(*CORNER)))

    by = {r["cell"]: r for r in rows}
    base = klute(rows[0])
    cen = klute(by[f"{CENTRAL[0]}, k {CENTRAL[1]}"])
    cor = klute(by[f"{CORNER[0]}, k {CORNER[1]}"])
    j1 = klute(next(r for r in rows if r["cell"].startswith("J1")))
    j2 = klute(next(r for r in rows if r["cell"].startswith("J2")))
    sock_rows = [r for r in rows[1:] if not r["cell"].startswith("J")]
    d_walk = lambda k: k["walk_change_c"]["model"] - base["walk_change_c"]["model"]  # noqa: E731
    d_rest = lambda k: k["rest_end_c"]["model"] - base["rest_end_c"]["model"]  # noqa: E731
    predictions = {
        "P1_central_walk_change_below_0.3": abs(d_walk(cen)) < 0.3,
        "P2_corner_walk_below_2.0": cor["walk_change_c"]["model"] < 2.0,
        "P3_rest_rises_more_than_walk_every_cell": all(
            d_rest(klute(r)) > d_walk(klute(r)) for r in sock_rows
        ),
        "P4_J2_reaches_abs_z_le_1": abs(j2["walk_change_c"]["z"]) <= 1.0,
    }
    if abs(cen["walk_change_c"]["z"]) <= 1.0:
        decision = "D1"
    elif abs(cor["walk_change_c"]["z"]) > 1.0:
        decision = "D2"
    else:
        decision = "D3"
    joint = ("J1" if abs(j1["walk_change_c"]["z"]) <= 1.0
             else "J2 only" if abs(j2["walk_change_c"]["z"]) <= 1.0 else "neither")  # fmt: skip
    guard_ok = lump is None or abs(lump["largest_sock"]["walk_change_error_c"]) <= 0.1
    print(f"predictions {predictions}")
    print(f"decision {decision}; joint cells: {joint}; lumping guard "
          f"{'passed' if guard_ok else 'FAILED (decision suspended)'}")  # fmt: skip

    report = {
        "pre_registration": "docs/hypotheses/SK1_sock_layer.md",
        "klute_ply": KLUTE_PLY,
        "thickness_mm": THICKNESS_MM,
        "stacks": {str(k): v for k, v in STACKS.items()},
        "k_levels_w_mk": K_LEVELS,
        "klute_walk_measured_sd": KLUTE_WALK,
        "rows": rows,
        "lumping_check": lump,
        "predictions": predictions,
        "decision": decision,
        "joint": joint,
        "lumping_guard_passed": guard_ok,
    }
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

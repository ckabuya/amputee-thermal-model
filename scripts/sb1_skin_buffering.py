"""Evaluation for SB1: skin buffering in the Mathur 10 °C session (pre-registered).

See docs/hypotheses/SB1_skin_buffering.md. The sourced basis of the W1 re-run
(cell E 1, q 0) with three coupling levers at the buffering ends of their
sourced ranges, full factorial:

* F1 tissue perfusion: skin 3.23e-3, fat 9.60e-4 1/s (IT'IS V5.0 upper ends);
* F2 tissue conduction: skin k 0.498, fat k 0.24 W/mK (IT'IS V5.0 upper ends);
* F3 subject 1's Mathur liner k 0.085 W/mK (Klute 2007 lowest measured);

plus a joint cell J (F1+F2+F3 with E 1.4, q 20 W/m²). Scored on the 10 °C
first-rest skin change and G2 together.

    python scripts/sb1_skin_buffering.py [--json out.json]
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import warnings
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g3_warm_start as g3  # noqa: E402
import g4b_fat_node as g4b  # noqa: E402
import g4c_dermis_skin as g4c  # noqa: E402

from amputee_thermal_model.core import parameters as par  # noqa: E402
from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")

SKIN_MM = 2.5  # Gulati 2022 Table 3, lower leg (G4c, as W1)
MATHUR_PRE_C = 23.0  # warm start (G3), as W1

F1_PERFUSION = {"perfusion_skin": 3.23e-3, "perfusion_fat": 9.60e-4}  # IT'IS V5.0 upper
F2_CONDUCTION = {"skin": 0.498, "fat": 0.24}  # W/mK, IT'IS V5.0 upper
F3_LINER_K = 0.085  # W/mK, Klute 2007 lowest measured liner
JOINT_WALK = {"skin_exercise_factor": 1.4, "interface_friction_w_m2": 20.0}  # W1 sourced

# Measured (Mathur 2016 targets, mean of subjects 1 and 2) and SD (calibration
# rule: SD of the two subjects floored at 0.5 °C).
TARGETS = {
    "rest1_10c": (-0.02, 0.5),
    "rest1_25c": (0.45, 0.5),
}
SHAPE_10C_MEASURED = -1.67


@contextmanager
def levers(f1: bool, f2: bool, f3: bool):
    """Apply F2 (materials table) and F3 (subject 1's Mathur liner) process-locally."""
    mats = {name: par.MATERIAL_PROPERTIES[name] for name in F2_CONDUCTION}
    subj1 = cal.MATHUR_PROSTHESIS[1]
    try:
        if f2:
            for name, k in F2_CONDUCTION.items():
                par.MATERIAL_PROPERTIES[name] = replace(mats[name], k=k)
        if f3:
            cal.MATHUR_PROSTHESIS[1] = (replace(subj1[0], k=F3_LINER_K), subj1[1])
        yield
    finally:
        for name, m in mats.items():
            par.MATERIAL_PROPERTIES[name] = m
        cal.MATHUR_PROSTHESIS[1] = subj1


def skin_trajectory(theta: dict, geom) -> dict[int, list[float]]:
    """Mathur skin (and liner-sensor) values at 0, 10, 20, 35 min, both ambients."""
    orig = (cal.Geometry, g3.Geometry, dict(cal.MATHUR_START))
    try:
        cal.Geometry = g3.Geometry = lambda: geom  # noqa: E731 - process-local
        cal.MATHUR_START = {"initial_state": "steady_state", "pre_ambient_c": MATHUR_PRE_C}
        out = {}
        for amb in (10, 25):
            liner, skin = g3.mathur_series(theta, amb)
            out[amb] = {"skin": skin, "liner": liner}
        return out
    finally:
        cal.Geometry, g3.Geometry, cal.MATHUR_START = orig[0], orig[1], orig[2]


def run_cell(name: str, f1: bool, f2: bool, f3: bool, walk: dict | None = None,
             loso: bool = False) -> dict:  # fmt: skip
    base, skin_mm = dict(g4b.BASE), g4b.SKIN_MM
    extra = {
        "q_basal_skin_vol": g4c.DERMIS_Q,
        "skin_exercise_factor": 1.0,
        "interface_friction_w_m2": 0.0,
        **(F1_PERFUSION if f1 else {}),
        **(walk or {}),
    }
    try:
        g4b.SKIN_MM = SKIN_MM
        g4b.BASE = {**base, **extra}
        with levers(f1, f2, f3):
            geom = g4b.geometry(g4b.FAT)
            r = g4b.run(name, geom, loso)
            theta = {**g4b.BASE, **r["fit"]}
            traj = skin_trajectory(theta, geom)
    finally:
        g4b.SKIN_MM, g4b.BASE = skin_mm, base
    s10, s25 = traj[10]["skin"], traj[25]["skin"]
    rest1_10, rest2_10 = s10[1] - s10[0], s10[3] - s10[2]
    rest1_25 = s25[1] - s25[0]
    r.update(
        cell=name,
        levers={"F1": f1, "F2": f2, "F3": f3, "walk": walk or {}},
        trajectory=traj,
        rest1_10c=rest1_10,
        rest1_10c_z=(rest1_10 - TARGETS["rest1_10c"][0]) / TARGETS["rest1_10c"][1],
        rest1_25c=rest1_25,
        rest1_25c_z=(rest1_25 - TARGETS["rest1_25c"][0]) / TARGETS["rest1_25c"][1],
        rest2_10c_trajectory=rest2_10,
        shape_10c=rest2_10 - rest1_10,
    )
    return r


def obs(r: dict, key: str) -> dict:
    return next(o for o in r["observations"] if o["key"] == key)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/sb1_skin_buffering.json")
    args = ap.parse_args()

    rows = []
    for f1, f2, f3 in itertools.product((False, True), repeat=3):
        on = [n for n, v in (("F1", f1), ("F2", f2), ("F3", f3)) if v]
        name = "+".join(on) or "baseline"
        rows.append(run_cell(name, f1, f2, f3, loso=(f1 and f2 and f3)))
    rows.append(run_cell("J: F1+F2+F3, E 1.4, q 20", True, True, True, JOINT_WALK, loso=True))

    for r in rows:
        g2, bare = obs(r, "recovery_change_10c"), obs(r, "bare_limb_surface_c")
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        print(
            f"{r['cell']:26s} chi2 {r['chi2']:6.2f}{loso} hyp {r['fit']['hyperemia_factor']:.2f}"
            f" | 10C rest1 {r['rest1_10c']:+.2f} (z {r['rest1_10c_z']:+.2f})"
            f" G2 {g2['model']:+.2f} (z {g2['z']:+.2f}) shape {r['shape_10c']:+.2f}"
            f" | 25C rest1 {r['rest1_25c']:+.2f} | bare {bare['model']:.2f} (z {bare['z']:+.2f})",
            flush=True,
        )
        # The trajectory's final rest must equal the calibration's G2 value.
        assert abs(r["rest2_10c_trajectory"] - g2["model"]) < 1e-6, r["cell"]

    by = {r["cell"]: r for r in rows}
    base, f1 = by["baseline"], by["F1"]
    coupling = [r for r in rows if not r["cell"].startswith("J")]
    corner, joint = by["F1+F2+F3"], rows[-1]

    def both(r):
        return abs(r["rest1_10c_z"]) <= 1 and abs(obs(r, "recovery_change_10c")["z"]) <= 1

    predictions = {
        "P1_F1_moves_rest1_toward_by_0.3": (
            abs(base["rest1_10c"] - TARGETS["rest1_10c"][0])
            - abs(f1["rest1_10c"] - TARGETS["rest1_10c"][0])
        )
        >= 0.3,
        "P2_no_coupling_cell_shape_below_-0.5": all(r["shape_10c"] >= -0.5 for r in coupling),
        "P3_F1_warms_bare_limb": obs(f1, "bare_limb_surface_c")["z"]
        > obs(base, "bare_limb_surface_c")["z"],
        "P4_J_shape_0.3_more_negative_than_corner": joint["shape_10c"] <= corner["shape_10c"] - 0.3,
    }
    decision = "D1" if any(both(r) for r in coupling) else "D2"
    joint_both = both(joint)
    print(f"predictions {predictions}")
    print(f"decision {decision}; joint cell has both |z| <= 1: {joint_both}")

    report = {
        "pre_registration": "docs/hypotheses/SB1_skin_buffering.md",
        "levers": {"F1": F1_PERFUSION, "F2_k_w_mk": F2_CONDUCTION, "F3_liner_k_w_mk": F3_LINER_K,
                   "joint_walk": JOINT_WALK},  # fmt: skip
        "targets": TARGETS,
        "shape_10c_measured": SHAPE_10C_MEASURED,
        "rows": rows,
        "predictions": predictions,
        "decision": decision,
        "joint_both_within_1": joint_both,
    }
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

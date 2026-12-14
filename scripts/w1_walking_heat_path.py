"""Evaluation for W1: the walking heat path on sourced anatomy (pre-registered).

See docs/hypotheses/W1_walking_heat_path.md. The G4c central configuration
(fat node, dermis heat, 2.5 mm skin, perfusion 0.7, A1 central, warm Mathur
start, hyperaemia refitted) on a grid of exercise skin perfusion
(``skin_exercise_factor``, H2.2b) and liner-socket friction
(``interface_friction_w_m2``, H2.4) over their sourced ranges.

    python scripts/w1_walking_heat_path.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import g4b_fat_node as g4b  # noqa: E402
import g4c_dermis_skin as g4c  # noqa: E402

SKIN_MM = 2.5  # Gulati 2022 Table 3, lower leg (G4c)
E_GRID = (1.0, 1.4, 3.9)  # Tew 2010 (1.4); Hoffmann 1995 ceiling (3.9)
Q_GRID = (0.0, 20.0, 55.0)  # W/m², H2.4 sourced range
CORNER = (3.9, 55.0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/w1_walking_heat_path.json")
    args = ap.parse_args()
    rows = []
    base, skin = dict(g4b.BASE), g4b.SKIN_MM
    for e in E_GRID:
        for q in Q_GRID:
            name = f"E {e:g}, q {q:g}"
            extra = {
                "q_basal_skin_vol": g4c.DERMIS_Q,
                "skin_exercise_factor": e,
                "interface_friction_w_m2": q,
            }
            try:
                g4b.SKIN_MM = SKIN_MM
                g4b.BASE = {**base, **extra}
                r = g4b.run(name, g4b.geometry(g4b.FAT), (e, q) == CORNER)
            finally:
                g4b.SKIN_MM, g4b.BASE = skin, base
            rows.append(r)
            obs = {o["study"] + ":" + o["key"]: o for o in r["observations"]}
            kw = obs["klute_2014:walk_change_c"]
            g2 = obs["mathur_2016:recovery_change_10c"]
            bl = obs["ghoseiri_2021:bare_limb_surface_c"]
            loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
            print(
                f"{name:14s} chi2 {r['chi2']:6.2f}{loso} hyp {r['fit']['hyperemia_factor']:.2f}"
                f" | Klute walk {kw['model']:+.2f} (z {kw['z']:+.2f})"
                f" G2 {g2['model']:+.2f} (z {g2['z']:+.2f})"
                f" bare {bl['model']:.2f} (z {bl['z']:+.2f})"
                f" | RMSE 10/25 {r['liner_rmse_10c']:.2f}/{r['liner_rmse_25c']:.2f}",
                flush=True,
            )
            for o in r["observations"]:
                print(
                    f"     {o['study'] + ':' + o['key']:36s} meas {o['measured']:+6.2f} "
                    f"model {o['model']:+6.2f} z {o['z']:+5.2f}",
                    flush=True,
                )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"rows": rows}, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

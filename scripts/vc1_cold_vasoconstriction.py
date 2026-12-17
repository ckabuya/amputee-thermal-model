"""Evaluation for VC1: sourced reflex skin vasoconstriction (pre-registered).

See docs/hypotheses/VC1_cold_vasoconstriction.md. The SB1 baseline (sourced
basis, skin 2.5 mm, dermis heat, warm start 23 °C, A1 central) with the
opt-in reflex multiplier max(0.1, 1 - g * dTsk(t)) on skin perfusion:

* RL g 0.125, RC g 0.181 (central), RH g 0.205 (Yamazaki 2015 slopes);
* RG g 0.25 (RC with a 28 °C reference; generous);
* RJ g 0.181 with W1's sourced walking skin perfusion E 1.4.

Scored on the 10 °C first-rest skin change and G2 together, as SB1.

    python scripts/vc1_cold_vasoconstriction.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sb1_skin_buffering as sb1  # noqa: E402

from amputee_thermal_model.core.parameters import ThermalParameters  # noqa: E402
from amputee_thermal_model.core.solver import skin_reflex_multiplier  # noqa: E402

warnings.filterwarnings("ignore")

CELLS = [
    # name, gain (1/°C), extra parameters, LOSO
    ("R0", 0.0, {}, False),
    ("RL", 0.125, {}, False),
    ("RC", 0.181, {}, True),
    ("RH", 0.205, {}, False),
    ("RG", 0.25, {}, False),
    ("RJ", 0.181, {"skin_exercise_factor": 1.4}, True),
]
TIMES_MIN = (10, 20, 35)
# Post hoc diagnostic, added after the pre-registered run (not pre-registered):
# is the null result only a consequence of the low assumed skin perfusion?
# RC on top of SB1's F1 (skin and fat perfusion at the IT'IS V5.0 upper ends).
POST_HOC = [("F1", 0.0), ("F1+RC", 0.181)]


def reflex_course(gain: float) -> dict[str, float]:
    """r(t) in the 10 °C Mathur session after the 23 °C warm start."""
    p = ThermalParameters(skin_reflex_gain_per_c=gain, pre_ambient_c=sb1.MATHUR_PRE_C,
                          t_ambient=10.0)  # fmt: skip
    return {f"{m}_min": skin_reflex_multiplier(p, m * 60.0) for m in TIMES_MIN}


def run_cell(name: str, gain: float, extra: dict, loso: bool) -> dict:
    walk = {"skin_reflex_gain_per_c": gain, **extra}
    r = sb1.run_cell(name, False, False, False, walk=walk, loso=loso)
    r["gain_per_c"] = gain
    r["reflex_10c"] = reflex_course(gain)
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/vc1_cold_vasoconstriction.json")
    args = ap.parse_args()

    rows = [run_cell(*c) for c in CELLS]
    obs = sb1.obs
    for r in rows:
        g2, bare = obs(r, "recovery_change_10c"), obs(r, "bare_limb_surface_c")
        klute = next(
            o
            for o in r["observations"]
            if o["study"] == "klute_2014" and o["key"] == "walk_change_c"
        )
        rec25 = obs(r, "recovery_change_25c")
        loso = "" if r["loso_sum_z2"] is None else f" LOSO {r['loso_sum_z2']:.1f}"
        rc = r["reflex_10c"]
        print(
            f"{r['cell']:3s} g {r['gain_per_c']:.3f} r(10,20,35) "
            f"{rc['10_min']:.2f}/{rc['20_min']:.2f}/{rc['35_min']:.2f} | chi2 {r['chi2']:6.2f}{loso}"
            f" hyp {r['fit']['hyperemia_factor']:.2f} | 10C rest1 {r['rest1_10c']:+.2f}"
            f" (z {r['rest1_10c_z']:+.2f}) G2 {g2['model']:+.2f} (z {g2['z']:+.2f})"
            f" shape {r['shape_10c']:+.2f} | 25C rest1 {r['rest1_25c']:+.2f}"
            f" rec {rec25['model']:+.2f} | Klute {klute['model']:+.2f} | bare {bare['model']:.2f}"
            f" (z {bare['z']:+.2f})",
            flush=True,
        )
        assert abs(r["rest2_10c_trajectory"] - g2["model"]) < 1e-6, r["cell"]

    by = {r["cell"]: r for r in rows}
    r0, rc = by["R0"], by["RC"]
    reflex = [r for r in rows if r["cell"] != "R0"]
    g2_0, g2_c = obs(r0, "recovery_change_10c")["model"], obs(rc, "recovery_change_10c")["model"]
    m_g2, m_r1 = -1.69, sb1.TARGETS["rest1_10c"][0]

    def both(r):
        return abs(r["rest1_10c_z"]) <= 1 and abs(obs(r, "recovery_change_10c")["z"]) <= 1

    def d25(key_r, key_o):
        a = r0[key_r] if key_o is None else obs(r0, key_o)["model"]
        b = rc[key_r] if key_o is None else obs(rc, key_o)["model"]
        return abs(b - a)

    predictions = {
        "P1_RC_moves_G2_toward_by_0.2": abs(g2_0 - m_g2) - abs(g2_c - m_g2) >= 0.2,
        "P2_RC_rest1_10c_more_negative": rc["rest1_10c"] < r0["rest1_10c"],
        "P3_RC_25c_changes_below_0.1": d25("rest1_25c", None) < 0.1
        and d25(None, "recovery_change_25c") < 0.1,
        "P4_no_cell_shape_at_or_below_-0.5": all(r["shape_10c"] > -0.5 for r in rows),
    }
    decision = "D1" if any(both(r) for r in reflex) else "D2"
    g2_reach = min(obs(r, "recovery_change_10c")["model"] for r in reflex)
    g2_alone = [r["cell"] for r in reflex if abs(obs(r, "recovery_change_10c")["z"]) <= 1]
    print(f"predictions {predictions}")
    print(f"decision {decision}; best G2 {g2_reach:+.2f}; |z(G2)|<=1 alone: {g2_alone}")
    print(
        f"rest1 distance R0 {abs(r0['rest1_10c'] - m_r1):.2f} RC {abs(rc['rest1_10c'] - m_r1):.2f}"
    )

    post_hoc = []
    for name, gain in POST_HOC:
        r = sb1.run_cell(name, True, False, False, walk={"skin_reflex_gain_per_c": gain})
        g2 = obs(r, "recovery_change_10c")
        print(
            f"post hoc {name:6s} chi2 {r['chi2']:6.2f} | 10C rest1 {r['rest1_10c']:+.2f}"
            f" (z {r['rest1_10c_z']:+.2f}) G2 {g2['model']:+.2f} (z {g2['z']:+.2f})"
            f" shape {r['shape_10c']:+.2f}",
            flush=True,
        )
        post_hoc.append(r)

    report = {
        "pre_registration": "docs/hypotheses/VC1_cold_vasoconstriction.md",
        "cells": [{"cell": c[0], "gain_per_c": c[1], "extra": c[2], "loso": c[3]} for c in CELLS],
        "targets": sb1.TARGETS,
        "g2_measured": m_g2,
        "shape_10c_measured": sb1.SHAPE_10C_MEASURED,
        "rows": rows,
        "predictions": predictions,
        "decision": decision,
        "best_g2": g2_reach,
        "g2_within_1_alone": g2_alone,
        "post_hoc_not_preregistered": {
            "question": "RC on top of F1 (IT'IS upper skin and fat perfusion)",
            "rows": post_hoc,
        },
    }
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=float)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

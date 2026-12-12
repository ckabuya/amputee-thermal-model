"""Evaluate hypothesis H2.2a (local skin vasomotor control) as pre-registered.

docs/hypotheses/H2.2_skin_vasomotor.md fixes the rules; this script applies
them and changes nothing in the model defaults:

1. G2: the 10 °C final-rest change, per Mathur session, under protocol O2
   (T = 0.5 °C, U from the site spread) and M1 (reach over the
   pre-registered ranges of D, tau_v and T_ref);
2. contrast: the 25 °C final-rest change must not become cooling beyond the
   O2 tolerance;
3. no calibration observation moves from pass or inconclusive to fail;
4. leave-one-study-out against the baseline.

Both models are recalibrated with the same two parameters (perfusion_scale,
hyperemia_factor). Usage:

    python scripts/h22_evaluation.py [--json out.json] [--quick]
"""

from __future__ import annotations

import argparse
import itertools
import json
import warnings


from amputee_thermal_model.validation import acceptance as acc
from amputee_thermal_model.validation.calibration import (
    calibrate,
    leave_one_study_out,
    predict,
)

warnings.filterwarnings("ignore")

FIT = ["perfusion_scale", "hyperemia_factor"]
LOCAL = {"skin_vasomotor": "local"}
GRID = {
    "vasomotor_doubling_c": (4.5, 7.0, 10.0),
    "vasomotor_tau_s": (300.0, 720.0, 1200.0),
    "vasomotor_t_ref_c": (33.0, 34.0, 35.0),
}
# Mathur 10 °C final-rest change per session and site half-spread (verification §3.1a).
G2_SESSIONS = {"S1": (-1.54, 1.10), "S2": (-1.84, 0.26)}
LEVEL_KEYS = {"rest_end_c", "bare_limb_surface_c"}


def tolerance(key: str) -> float:
    return acc.CRITERIA["O1" if key in LEVEL_KEYS else "O2"].tolerance


def verdicts(residuals: list[dict]) -> dict[str, str]:
    """Protocol verdict per calibration observation, U = k * reported SD."""
    return {
        f"{r['study']}:{r['key']}": acc.verdict(
            r["residual"], tolerance(r["key"]), acc.expanded_uncertainty(r["sd"])
        )
        for r in residuals
    }


def model_value(residuals: list[dict], key: str) -> float:
    return next(r["model"] for r in residuals if r["key"] == key)


def fit(fixed: dict) -> dict:
    cal = calibrate(FIT, fixed=fixed)
    res = predict({**fixed, **cal.values})
    return {
        "fixed": fixed,
        "values": cal.values,
        "at_bound": cal.at_bound,
        "chi2_dof": cal.reduced_chi2,
        "residuals": res,
        "recovery_10c": model_value(res, "recovery_change_10c"),
        "recovery_25c": model_value(res, "recovery_change_25c"),
    }


def loso(fixed: dict) -> float:
    rows = leave_one_study_out(FIT, fixed=fixed)
    return float(sum(t["z"] ** 2 for r in rows for t in r["test"]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/h22_evaluation.json")
    ap.add_argument("--quick", action="store_true", help="nominal values only, no grid")
    args = ap.parse_args()

    base = fit({})
    nominal = fit(dict(LOCAL))
    grid = []
    if not args.quick:
        for vals in itertools.product(*GRID.values()):
            grid.append(fit({**LOCAL, **dict(zip(GRID, vals, strict=True))}))
    loso_base, loso_nom = loso({}), loso(dict(LOCAL))

    # Rule 1: G2 per session (O2 verdict and M1 reach).
    reach = [g["recovery_10c"] for g in [nominal, *grid]]
    lo, hi = min(reach), max(reach)
    rule1 = {}
    for s, (meas, u_site) in G2_SESSIONS.items():
        e = nominal["recovery_10c"] - meas
        rule1[s] = {
            "measured": meas,
            "model_nominal": nominal["recovery_10c"],
            "verdict_O2": acc.verdict(e, tolerance("x"), acc.expanded_uncertainty(u_site)),
            "outside_reach_M1": acc.outside_reach(meas, lo, hi, u_site),
        }
    # Rule 2: the 25 °C final rest must not become cooling beyond T.
    worst_25 = min(g["recovery_25c"] for g in [nominal, *grid])
    rule2 = worst_25 >= -tolerance("x")
    # Rule 3: no observation moves to fail.
    vb, vn = verdicts(base["residuals"]), verdicts(nominal["residuals"])
    new_fails = [k for k in vb if vn[k] == "fail" and vb[k] != "fail"]
    # Rule 4: leave-one-study-out.
    rule4 = loso_nom <= loso_base

    g2_pass = all(r["verdict_O2"] == "pass" for r in rule1.values())
    accepted = g2_pass and rule2 and not new_fails and rule4

    print("H2.2a evaluation (pre-registered rules; model defaults unchanged)\n")
    print(f"{'':26s}{'baseline':>12s}{'H2.2a nominal':>15s}")
    print(
        f"{'fit perfusion_scale':26s}{base['values']['perfusion_scale']:12.3f}"
        f"{nominal['values']['perfusion_scale']:15.3f}"
    )
    print(
        f"{'fit hyperemia_factor':26s}{base['values']['hyperemia_factor']:12.3f}"
        f"{nominal['values']['hyperemia_factor']:15.3f}"
    )
    print(f"{'chi2/dof (in sample)':26s}{base['chi2_dof']:12.2f}{nominal['chi2_dof']:15.2f}")
    print(f"{'LOSO held-out sum z^2':26s}{loso_base:12.2f}{loso_nom:15.2f}")
    print(
        f"{'recovery 10 C (meas -1.69)':26s}{base['recovery_10c']:+12.2f}"
        f"{nominal['recovery_10c']:+15.2f}"
    )
    print(
        f"{'recovery 25 C (meas +0.48)':26s}{base['recovery_25c']:+12.2f}"
        f"{nominal['recovery_25c']:+15.2f}"
    )
    print("\nPer observation (baseline -> H2.2a):")
    for k in vb:
        zb = next(r["z"] for r in base["residuals"] if f"{r['study']}:{r['key']}" == k)
        zn = next(r["z"] for r in nominal["residuals"] if f"{r['study']}:{r['key']}" == k)
        print(f"  {k:36s} z {zb:+6.2f} -> {zn:+6.2f}   {vb[k]:>12s} -> {vn[k]}")
    print(
        f"\nGrid ({len(grid)} settings): 10 C recovery reach [{lo:+.2f}, {hi:+.2f}] C;"
        f" worst 25 C recovery {worst_25:+.2f} C"
    )
    for s, r in rule1.items():
        print(
            f"Rule 1 G2 {s}: measured {r['measured']:+.2f}, model {r['model_nominal']:+.2f}, "
            f"O2 {r['verdict_O2']}, outside reach {r['outside_reach_M1']}"
        )
    print(f"Rule 2 (25 C not cooling beyond 0.5): {'holds' if rule2 else 'violated'}")
    print(
        f"Rule 3 (no new fails): {'holds' if not new_fails else 'violated: ' + ', '.join(new_fails)}"
    )
    print(f"Rule 4 (LOSO not worse): {'holds' if rule4 else 'violated'}")
    print(f"\nH2.2a: {'ACCEPTED' if accepted else 'REJECTED'} under the pre-registered rules")

    report = {
        "baseline": base,
        "nominal": nominal,
        "grid": grid,
        "loso_sum_z2": {"baseline": loso_base, "nominal": loso_nom},
        "rule1_g2": rule1,
        "reach_10c": [lo, hi],
        "rule2_holds": rule2,
        "worst_recovery_25c": worst_25,
        "rule3_new_fails": new_fails,
        "rule4_holds": rule4,
        "accepted": accepted,
    }
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=float)
    print(f"\nwrote {args.json}")


if __name__ == "__main__":
    main()

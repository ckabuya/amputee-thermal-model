"""Post-walk heat budget of the Mathur sessions (diagnostic, not a hypothesis test).

See docs/hypotheses/PW1_post_walk_heat_budget.md. With the warm-start fit of
O4/O5 (default parameters, warm start from 23 °C), it reports for both Mathur
subjects at 10 and 25 °C:
- the heat terms around the end of the walk;
- the post-walk (20 -> 35 min) change of the liner sensor and skin sensor;
- the same changes with one walking heat source switched off at a time,
  with the parameters held fixed: walking convection (h_walk_scale = 1),
  exercise hyperaemia (hyperemia_factor = 1) and walking muscle heat
  (q_walk_muscle_vol = 0).

    python scripts/post_walk_budget.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from amputee_thermal_model.core.parameters import ActivityProfile, Geometry  # noqa: E402
from amputee_thermal_model.core.solver import (  # noqa: E402
    compute_conductances,
    create_ode_system,
    simulate_subject,
)
from amputee_thermal_model.validation import calibration as cal  # noqa: E402

warnings.filterwarnings("ignore")
ACT = ActivityProfile(times_min=np.array([0, 10, 20, 35.0]), activities=np.array([0, 1, 0, 0.0]))
T_EVAL = np.arange(0.0, 35.01, 1.0) * 60.0
COUNTERFACTUALS = {
    "model": {},
    "no walking convection step (h_walk_scale 1)": {"h_walk_scale": 1.0},
    "no hyperaemia (hyperemia_factor 1)": {"hyperemia_factor": 1.0},
    "no walking muscle heat (q_walk 0)": {"q_walk_muscle_vol": 0.0},
}


def simulate(theta, amb, subject, extra):
    liner, socket_m = cal.MATHUR_PROSTHESIS[subject]
    p = replace(cal._params(theta, "mathur_2016"), t_ambient=float(amb), pre_ambient_c=23.0)
    p = replace(p, **extra)
    geom = replace(Geometry(), socket_thickness=socket_m)
    r = simulate_subject(
        "PW", "healthy", geom, liner, p, activity=ACT, t_span=(0.0, 2100.0),
        t_eval=T_EVAL, initial_state="steady_state",
    )  # fmt: skip
    return r, p, geom.with_liner(liner), liner


def heat_terms(r, p, g, liner, minutes):
    c = compute_conductances(g, liner, p)
    ode = create_ode_system(c, liner, p, lambda t: ACT.activity_at(t), True, geometry=g)
    out = {}
    for m in minutes:
        i = int(m)
        y = np.array(
            [r.T_muscle[i], r.T_skin_intact[i], r.T_skin_localized[i], r.T_liner_intact[i],
             r.T_liner_localized[i], r.T_socket[i], r.M_film_intact[i], r.M_film_loc[i],
             r.perfusion_activity[i], r.core_temperature_offset[i]]
        )  # fmt: skip
        h = ode.heat_terms(m * 60.0, y)
        out[f"{m:g} min"] = {
            k: float(h[k])
            for k in ("Q_metabolic", "Q_perfusion", "Q_ambient", "Q_evaporation", "T_arterial")
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/changes/metrics/pw1_post_walk_budget.json")
    args = ap.parse_args()
    with open("docs/changes/metrics/o4_outer_remainders.json", encoding="utf-8") as fh:
        theta = json.load(fh)["rows"][0]["fit"]  # warm-start baseline fit (O4/O5)
    print(f"theta {theta}")
    rows = []
    for amb in (10, 25):
        for subject in (1, 2):
            for name, extra in COUNTERFACTUALS.items():
                r, p, g, liner = simulate(theta, amb, subject, extra)
                row = {
                    "ambient_c": amb,
                    "subject": subject,
                    "case": name,
                    "liner_sensor": [float(r.T_liner_socket_intact[m]) for m in (0, 10, 20, 35)],
                    "skin_sensor": [float(r.T_interface_intact[m]) for m in (0, 10, 20, 35)],
                    "muscle": [float(r.T_muscle[m]) for m in (0, 10, 20, 35)],
                }
                row["liner_post_walk"] = row["liner_sensor"][3] - row["liner_sensor"][2]
                row["skin_post_walk"] = row["skin_sensor"][3] - row["skin_sensor"][2]
                if name == "model":
                    row["heat_terms"] = heat_terms(r, p, g, liner, (18, 20, 22, 34))
                rows.append(row)
                print(
                    f"{amb:2d} C S{subject} {name:44s} liner post-walk "
                    f"{row['liner_post_walk']:+.2f}, skin post-walk {row['skin_post_walk']:+.2f}, "
                    f"muscle {[round(v, 2) for v in row['muscle']]}"
                )
                if name == "model":
                    for k, v in row["heat_terms"].items():
                        print(
                            f"      {k}: Q_amb {v['Q_ambient']:.2f} Q_perf {v['Q_perfusion']:.2f} "
                            f"Q_met {v['Q_metabolic']:.2f} T_art {v['T_arterial']:.2f}"
                        )
    with open(args.json, "w", encoding="utf-8") as fh:
        json.dump({"theta": theta, "rows": rows}, fh, indent=2)
    print(f"wrote {args.json}")


if __name__ == "__main__":
    main()

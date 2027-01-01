"""LC1: lesion contrast in the lumped model against a resolved limb (roadmap 4.2, #101).

Runs the settings fixed in docs/hypotheses/LC1_lesion_contrast.md:

  Part 1: contrast map and cohort cases, lumped settings N0, N1 and N2 against
          the resolved ring (validation.lesion_ring).
  Part 2: the steps from the flat LS1 patch to N1 (curvature, mean, tissue,
          sideways, layers).
  Part 4: classification with N0, N1 and N2.

Guards (exit code 2 on failure, before any result is printed): exact solutions,
flat limit (registered 2 %, whose excess has to be explained; see the amendment
of 2026-12-30), grid and heat balance, the committed LS1 values, the sum of the
steps, unchanged results with the new option off, N0 reproduces Z2 of Z1.

Choices the pre-registration leaves open:
  - "41 mm" is LS1's median strip width, 41.35 mm; the other widths are as written.
  - Humidity is 0.50 (the default) in the map and 0.60 in the cohort cases. At
    steady state the skin film is dry, so it hardly matters.
  - The liner contrast is the layer mean in the ring and in the patch. LS1's
    mid-thickness value is reproduced as well, in the guards.
  - A uniform outer sector exchanges a uniform flux with resolved tissue (see
    validation.lesion_ring).
  - Decision 3: F1 needs both bases, like F2. Decision 2 advises against N2 if
    sideways exchange is one of two compensating steps at any central case.

Provisional: re-run unchanged on the frozen baseline at roadmap 4.1.

Usage:
    python scripts/lc1_lesion_contrast.py [--n 8] [--json out.json]
    python scripts/lc1_lesion_contrast.py --smoke    # checks the code, no results
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ls1_liner_socket_film import (  # noqa: E402
    LESION_TYPES,
    lesion_properties,
    make_patch,
    median_strip_width,
    simulate_split,
    unchanged_when_off,
)
from ml_holdout_report import AMBIENTS, HUMIDITIES  # noqa: E402
from st1_sensor_thermal_effect import guard_z2  # noqa: E402
from z1_predonning_zeroing import (  # noqa: E402
    BENIGN_SD,
    SEEDS,
    evaluate,
    simulate,
    summary,
)

from amputee_thermal_model.core.model import create_default_simulator  # noqa: E402
from amputee_thermal_model.core.parameters import (  # noqa: E402
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.presets import sourced  # noqa: E402
from amputee_thermal_model.core.solver import (  # noqa: E402
    compute_conductances,
    core_temperature_offset_steady,
    create_ode_system,
    prosthesis_steady_state,
    temperature_state_size,
)
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set  # noqa: E402
from amputee_thermal_model.data.sensors import SensorModel  # noqa: E402
from amputee_thermal_model.validation.lesion_ring import (  # noqa: E402
    POSITIONS,
    RING_GRID,
    LesionRing,
    build_ring,
    exact_harmonic,
    ring_contrast,
)
from amputee_thermal_model.validation.liner_socket_patch import (  # noqa: E402
    FILM_GRID,
    Lesion,
    LinerSocketPatch,
)
from amputee_thermal_model.validation.sensor_patch import (  # noqa: E402
    PatchGrid,
    undisturbed_interface,
)

ROOT = Path(__file__).resolve().parents[1]
LS1_JSON = ROOT / "docs/changes/metrics/ls1_liner_socket_film.json"
PRE_LC1_COMMIT = "74c4f4e"  # the pre-registration: the last commit without LC1 code

SETTINGS = {
    "N0": {},
    "N1": {"socket_nodes": 2},
    "N2": {"socket_nodes": 2, "lateral_model": "sector_edge"},
}
STANDARD, ROOM, CENTRAL = "silicone_standard", 20.0, 41
WIDTHS_MM = (23, 32, 41, 56, 71)
CAUSE_WIDTHS_MM = (23, 41, 71)
ROOMS = (10.0, 20.0, 25.0, 30.0)
STRENGTHS = (
    ("pre_ulcer", "perfusion_scale", 2.0),
    ("pre_ulcer", "perfusion_scale", 4.0),
    ("ulcer", "dressing", 0.015),
    ("ulcer", "dressing", 0.045),
)
COHORT_RH = 0.60
Z2 = SensorModel(zeroing_window_min=2.0)
FEATURE_SETS = ("sensor_only", "liner_only")
FLAT_RADIUS = 2.0  # m
DEEP_PATCH_M = 0.10  # muscle depth without the effect of the fixed bottom temperature
GUARD_FLAT_EXPLAINED = 0.005
FLAT_GRID = PatchGrid(growth=0.1, max_cell=5e-3)
KEYS = (*POSITIONS, "liner_mid")

LIMIT_REL, LIMIT_C = 0.20, 0.03
LIMIT_SHARE = 0.9
LIMIT_ACCURACY = 0.03
TIE = 1e-9
GUARD_REL, GUARD_C = 0.02, 1e-3


# --- cases -------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Case:
    label: str
    geometry: Geometry
    liner: str
    params: ThermalParameters
    activity: float = 0.0
    info: dict = dataclasses.field(default_factory=dict)


def lesion_params(properties: dict, width: float, r_skin: float) -> dict:
    return {
        "localized_fraction": width / (2 * math.pi * r_skin),
        "k_skin_loc": properties["k_skin"],
        "loc_perfusion_scale": properties["perfusion_scale"],
        "loc_gap_resistance": properties["dressing"],
    }


def make_case(group, kind, properties, mm, median, **kw) -> Case:
    """A default-geometry (or sourced) case; ``median`` (m) stands for 41 mm."""
    liner, room = kw.get("liner", STANDARD), kw.get("room", ROOM)
    basis, activity = kw.get("basis", "default"), kw.get("activity", 0.0)
    g, p = (Geometry(), ThermalParameters()) if basis == "default" else sourced()
    width = median if mm == CENTRAL else mm / 1000
    p = dataclasses.replace(p, t_ambient=room, **lesion_params(properties, width, g.r_skin_out))
    info = {
        "group": group, "lesion": kind, "mm": mm, "liner": liner, "room": room,
        "basis": basis, "activity": activity, **kw.get("extra", {}),
    }  # fmt: skip
    label = " ".join(str(v) for v in info.values())
    return Case(label, g, liner, p, activity, info)


def map_cases(properties: dict, median: float) -> list[Case]:
    return [
        make_case("map", kind, p, mm, median, liner=liner, room=room)
        for kind, p in properties.items()
        for mm in WIDTHS_MM
        for liner in LINER_LIBRARY
        for room in ROOMS
    ]


def extra_cases(properties: dict, median: float) -> list[Case]:
    out = [
        make_case("strength", kind, {**properties[kind], name: v}, CENTRAL, median, extra={name: v})
        for kind, name, v in STRENGTHS
    ]
    for kind, p in properties.items():
        out.append(make_case("walking", kind, p, CENTRAL, median, activity=1.0))
        out += [
            make_case("sourced", kind, p, mm, median, basis="sourced") for mm in CAUSE_WIDTHS_MM
        ]
    return out


def cohort_cases(runs, basis: str) -> list[Case]:
    """Every lesion subject of the studies in every room."""
    kinds = {v: k for k, v in LESION_TYPES.items()}
    out = []
    for _, sp in runs:
        if sp.condition in kinds and sp.params.rh == COHORT_RH:
            info = {
                "group": "cohort", "lesion": kinds[sp.condition], "subject": sp.subject_id,
                "liner": sp.liner.name, "room": sp.params.t_ambient, "basis": basis,
            }  # fmt: skip
            label = " ".join(str(v) for v in info.values())
            out.append(Case(label, sp.geometry, sp.liner.name, sp.params, 0.0, info))
    return out


# --- the models --------------------------------------------------------------


def lumped_contrast(case: Case, setting: str, evaporation: bool = True) -> dict[str, float]:
    """Steady contrast (localized minus intact) of the lumped model."""
    p = dataclasses.replace(case.params, **SETTINGS[setting])
    if not evaporation:
        p = dataclasses.replace(p, liner_seal_factor=0.0)
    liner, a = LINER_LIBRARY[case.liner], case.activity
    g = case.geometry.with_liner(liner)
    c = compute_conductances(g, liner, p)
    ode = create_ode_system(c, liner, p, lambda _t: a, geometry=g)
    n = temperature_state_size(c)
    T = prosthesis_steady_state(ode, n, 0.0, a)
    y = np.concatenate([T, [0.0, 0.0, a, core_temperature_offset_steady(a, p)]])
    terms = ode.heat_terms(0.0, y)
    T_li, T_ll, T_k = T[3:6]
    T_kl = T[n - 1] if c.split_socket else T_k
    w = c.liner_socket_weight
    return {
        "interface": float(terms["T_interface_loc"] - terms["T_interface_intact"]),
        "liner": float(T_ll - T_li),
        "liner_socket": float((1 - w) * (T_ll - T_li) + w * (T_kl - T_k)),
    }


def grid_changes(label: str, base: dict, fine: dict) -> list[dict]:
    """Change of each contrast on the finer grid."""
    return [
        {"at": f"{label} {k}", "c": abs(fine[k] - v), "rel": abs(fine[k] - v) / max(abs(v), 1e-300)}
        for k, v in base.items()
    ]


def ring_numbers(ring, label: str, tissue="resolved", outer="resolved", refine=True) -> tuple:
    """(contrasts, grid changes, balance error) of one ring variant."""
    base = ring_contrast(ring, tissue, outer)
    changes, balance = [], base["balance_error"]
    if refine:
        fine = ring_contrast(ring, tissue, outer, dataclasses.replace(RING_GRID, refine=2))
        balance = max(balance, fine["balance_error"])
        for kind in ("minus_intact", "minus_no_lesion"):
            changes += grid_changes(f"{label} {tissue}/{outer} {kind}", base[kind], fine[kind])
    return base, changes, balance


def exact_error(ring) -> float:
    """Largest error (°C) without a lesion and with one around the whole limb."""
    model = LesionRing(ring)
    out = 0.0
    for everywhere in (False, True):
        s, e = model.solve(everywhere, everywhere), exact_harmonic(ring, lesion=everywhere)
        ref = e.positions()
        out = max(out, *(abs(s[z][k] - v) for z in ("lesion", "intact") for k, v in ref.items()))
    return out


def harmonic_error(ring) -> float:
    """Largest relative error for a cos(nθ) source, n = 1-5."""
    model = LesionRing(ring)
    out = 0.0
    for n in range(1, 6):
        ref, got = exact_harmonic(ring, n, source=1000.0).positions(), model.response(n, 1000.0)
        out = max(out, *(abs(got[k] / v - 1) for k, v in ref.items()))
    return out


def run_case(case: Case, refine: bool = True) -> dict:
    """The ring and the three lumped settings."""
    ring = build_ring(case.geometry, LINER_LIBRARY[case.liner], case.params, case.activity)
    r, changes, balance = ring_numbers(ring, case.label, refine=refine)
    return {
        **case.info,
        "ring": {k: r["minus_intact"][k] for k in POSITIONS},
        "ring_minus_no_lesion": {k: r["minus_no_lesion"][k] for k in POSITIONS},
        **{s: lumped_contrast(case, s) for s in SETTINGS},
        "guard": {"exact_c": exact_error(ring), "balance": balance, "changes": changes},
    }


def patch_contrast(properties: dict, width: float, grid: PatchGrid = FILM_GRID, depth=None) -> dict:
    """LS1's flat strip, lesion minus no lesion, as the mean over the lesion."""
    m = LinerSocketPatch(
        make_patch(depth=depth), Lesion(width, **properties), shape="strip", grid=grid
    )
    healthy, ill = m.solve(False, False), m.solve(False, True)
    p0, p1 = healthy.depth_profiles(), ill.depth_profiles()
    w = m.A * m.in_lesion / m.A[m.in_lesion].sum()
    out = {k: float(w @ (p1[k] - p0[k])) for k in p0}
    layer = (m.yc > 0) & (m.yc < m.liner_y)
    dy = m.dy * layer / m.dy[layer].sum()
    out["liner"] = float(w @ (ill.T - healthy.T) @ dy)
    return {
        "contrast": out,
        "balance_error": max(healthy.balance_error, ill.balance_error),
    }


def flat_ring(properties: dict, width: float, radius: float) -> dict:
    """The ring with a very large skin radius (m), lesion minus no lesion."""
    g = Geometry()
    g = dataclasses.replace(g, r_muscle_out=radius - g.skin_thickness, r_liner_out=None)
    p = ThermalParameters(t_ambient=ROOM, **lesion_params(properties, width, g.r_skin_out))
    ring = build_ring(g, LINER_LIBRARY[STANDARD], p)
    return ring_contrast(ring, grid=FLAT_GRID)["minus_no_lesion"]


def flat_limit(properties: dict, width: float) -> dict:
    """The registered comparison, and the one that explains its difference.

    At 2 m a curvature effect of about 1 % is left (it halves with every doubling
    of the radius), and the patch's fixed temperature under 40 mm of muscle lowers
    its contrast by about 1 %. Without both, ring and patch must agree.
    """
    near, far = (flat_ring(properties, width, f * FLAT_RADIUS) for f in (1, 2))
    patch = patch_contrast(properties, width)["contrast"]
    deep = patch_contrast(properties, width, depth=DEEP_PATCH_M)["contrast"]
    flat = {k: 2 * far[k] - near[k] for k in KEYS}
    return {
        "ring_2m": near,
        "patch": patch,
        "ring_infinite_radius": flat,
        "patch_100mm": deep,
        "as_registered": all(close(near[k], patch[k]) for k in KEYS),
        "explained": all(abs(flat[k] / deep[k] - 1) < GUARD_FLAT_EXPLAINED for k in KEYS),
    }


# --- Part 2 ------------------------------------------------------------------

VARIANTS = {
    "R": ("resolved", "resolved"),
    "Rs": ("resolved", "sectors"),
    "Rt": ("shared", "resolved"),
    "Rst": ("shared", "sectors"),
}


def steps(patch, ring_no_lesion, R, Rs, Rt, Rst, N1) -> dict[str, float]:
    """The five steps from the patch to N1, and both orders of two of them."""
    tissue = (Rt - R, Rst - Rs)  # first, second
    sideways = (Rs - R, Rst - Rt)
    return {
        "curvature": ring_no_lesion - patch,
        "mean": R - ring_no_lesion,
        "tissue": sum(tissue) / 2,
        "sideways": sum(sideways) / 2,
        "layers": N1 - Rst,
        "tissue_first": {"tissue": tissue[0], "sideways": sideways[1]},
        "sideways_first": {"tissue": tissue[1], "sideways": sideways[0]},
    }


def cause_case(case: Case, properties: dict, width: float, refine: bool = True) -> dict:
    ring = build_ring(case.geometry, LINER_LIBRARY[case.liner], case.params)
    runs = {k: ring_numbers(ring, case.label, *v, refine=refine) for k, v in VARIANTS.items()}
    patch = patch_contrast(properties, width)
    changes = [c for r in runs.values() for c in r[1]]
    balance = max(patch["balance_error"], *(r[2] for r in runs.values()))
    if refine:
        fine = patch_contrast(properties, width, dataclasses.replace(FILM_GRID, refine=2))
        changes += grid_changes(f"{case.label} patch", patch["contrast"], fine["contrast"])
        balance = max(balance, fine["balance_error"])
    N1 = lumped_contrast(case, "N1", evaporation=False)
    with_evaporation = lumped_contrast(case, "N1")
    values = {k: r[0]["minus_intact"] for k, r in runs.items()}
    out = {
        **case.info,
        "width_m": width,
        "patch": patch["contrast"],
        "patch_undisturbed_interface": undisturbed_interface(make_patch())[0],
        "ring_undisturbed_interface": exact_harmonic(ring).positions()["interface"],
        "ring_minus_no_lesion": runs["R"][0]["minus_no_lesion"],
        "variants": values,
        "N1_no_evaporation": N1,
        "evaporation_changes_N1": {k: with_evaporation[k] - N1[k] for k in POSITIONS},
        "steps": {},
        "guard": {"balance": balance, "changes": changes},
    }
    error = 0.0
    for k in POSITIONS:
        s = steps(
            patch["contrast"][k],
            out["ring_minus_no_lesion"][k],
            *(values[v][k] for v in VARIANTS),
            N1[k],
        )
        out["steps"][k] = s
        total = sum(s[x] for x in ("curvature", "mean", "tissue", "sideways", "layers"))
        error = max(error, abs(total - (N1[k] - patch["contrast"][k])))
    out["guard"]["sum_c"] = error
    return out


# --- guards ------------------------------------------------------------------


def numerics_guard(changes: list[dict]) -> dict:
    """Pass: a change below 2 % or below 0.001 °C."""
    bad = [c for c in changes if not (c["rel"] < GUARD_REL or c["c"] < GUARD_C)]
    return {
        "n": len(changes),
        "largest_c": max((c["c"] for c in changes), default=0.0),
        "failures": bad,
        "ok": not bad,
    }


def close(value: float, reference: float) -> bool:
    """The flat limit's tolerance: 2 % or 0.001 °C."""
    d = abs(value - reference)
    return d < GUARD_REL * abs(reference) or d < GUARD_C


def equal_regions_change(runs) -> float:
    """Largest change (°C) N2 makes to a healthy limb whose two regions are equal."""
    sim = create_default_simulator(t_eval_points=200)
    fields = ("T_muscle", "T_skin_intact", "T_skin_localized", "T_liner_intact")
    fields += ("T_liner_localized", "T_socket", "T_liner_socket_intact", "T_liner_socket_loc")
    equal = {"loc_perfusion_scale": 1.0, "k_skin_loc": MATERIAL_PROPERTIES["skin"].k}
    spec = next(sp for _, sp in runs if sp.condition == "healthy" and sp.params.t_ambient == 10.0)
    a, b, c = (
        sim.simulate(
            dataclasses.replace(spec, params=dataclasses.replace(spec.params, **equal, **kw))
        )
        for kw in SETTINGS.values()
    )
    return max(float(np.max(np.abs(getattr(c, f) - getattr(x, f)))) for f in fields for x in (a, b))


def ls1_difference(causes: list[dict], lumped: dict, ls1: dict) -> float:
    """Largest relative difference from the committed LS1 contrasts."""
    strips = {
        s["lesion"]: s["mean"]
        for s in ls1["part2"]["signals"]
        if s["shape"] == "strip" and s["liner"] == STANDARD
    }
    d = []
    for c in causes:
        if c["mm"] == CENTRAL:
            kind, node = c["lesion"], ls1["part1"]["split_node"][c["lesion"]]
            d += [abs(c["patch"][k] / v - 1) for k, v in strips[kind].items()]
            d.append(abs(lumped[kind]["N0"]["liner_socket"] / node["shared"] - 1))
            d.append(abs(lumped[kind]["N1"]["liner_socket"] / node["split"] - 1))
    return max(d)


# --- Part 4 ------------------------------------------------------------------


def classify(runs, feature_set: str, seed: int) -> dict:
    """``run_setting`` of Z1 with sensor Z2, and which features have gaps."""
    fx = FeatureExtractor(signal="interface", sensor_model=Z2, seed=seed)
    df = fx.extract_batch([r for r, _ in runs], [sp for _, sp in runs])
    cols = get_feature_set(feature_set)
    missing = [
        c for c in cols if c not in df or not np.isfinite(df[c].values.astype(float)).all()
    ]  # fmt: skip
    if missing:
        return {"missing": missing}
    res = evaluate(df, cols, 0)
    res["healthy_mean_hotspot_sd_c"] = float(
        df[df.condition == "healthy"].mean_hotspot_diff_c.std()
    )
    return {**res, "missing": missing}


# --- acceptance and decisions ------------------------------------------------


def passes(value: float, ring: float) -> bool:
    d = abs(value - ring)
    return d <= LIMIT_REL * abs(ring) + TIE or d <= LIMIT_C + TIE


def acceptance(cohort: list[dict]) -> dict:
    """{basis: {setting: {position: {lesion: share of cases that pass, "ok": ...}}}}."""
    out = {}
    for basis in sorted({c["basis"] for c in cohort}):
        for setting in SETTINGS:
            for k in POSITIONS:
                row = {}
                for kind in LESION_TYPES:
                    cases = [c for c in cohort if c["basis"] == basis and c["lesion"] == kind]
                    row[kind] = float(np.mean([passes(c[setting][k], c["ring"][k]) for c in cases]))
                row["ok"] = all(row[kind] >= LIMIT_SHARE - TIE for kind in LESION_TYPES)
                out.setdefault(basis, {}).setdefault(setting, {})[k] = row
    return out


def decide_reference(central: dict[str, dict]) -> dict:
    ok = {
        f"{kind} {k}": passes(c["patch"][k], c["ring_minus_no_lesion"][k])
        for kind, c in central.items()
        for k in POSITIONS
    }
    return {"decision": "R1" if all(ok.values()) else "R2", "within_limit": ok}


def shares(tissue: float, sideways: float, layers: float) -> dict[str, float]:
    v = {"tissue": tissue, "sideways": sideways, "layers": layers}
    total = sum(abs(x) for x in v.values())
    return {k: abs(x) / total for k, x in v.items()}


def decide_cause(s: dict) -> dict:
    """One lesion and position."""
    mean = shares(s["tissue"], s["sideways"], s["layers"])
    orders = [shares(**s[o], layers=s["layers"]) for o in ("tissue_first", "sideways_first")]
    main = [
        k
        for k, v in mean.items()
        if v >= 0.5 - TIE and (k == "layers" or all(o[k] >= 0.5 - TIE for o in orders))
    ]
    large = [k for k, v in mean.items() if v >= 0.25 - TIE]
    pairs = [
        [a, b] for i, a in enumerate(large) for b in large[i + 1 :] if s[a] * s[b] < 0
    ]  # fmt: skip
    return {
        "decision": "C1" if main else "C2",
        "main": main[0] if main else None,
        "shares": mean,
        "compensating": pairs,
    }


def decide_correction(accepted: dict, causes: dict) -> dict:
    def everywhere(setting, positions):
        return all(accepted[b][setting][k]["ok"] for b in accepted for k in positions)

    against_n2 = any("sideways" in pair for c in causes.values() for pair in c["compensating"])
    qualifies = {
        "N1": everywhere("N1", POSITIONS),
        "N2": everywhere("N2", POSITIONS) and not against_n2,
    }
    out = {"decision_2_advises_against_N2": against_n2, "qualifies": qualifies}
    if everywhere("N0", ("interface", "liner")):
        return {"decision": "F1", "proposed": None, **out}
    for setting, ok in qualifies.items():
        if ok:
            return {"decision": "F2", "proposed": setting, **out}
    return {"decision": "F3", "proposed": None, **out}


def decide_studies(correction: str, holdout: dict) -> dict:
    """``holdout`` is {feature set: {setting: mean accuracy}}."""
    change = {
        f"{fs} {s}": v[s] - v["N0"] for fs, v in holdout.items() for s in SETTINGS if s != "N0"
    }
    if correction == "F1":
        rule = "S1"
    else:
        small = all(abs(d) <= LIMIT_ACCURACY + TIE for d in change.values())
        rule = "S2" if small else "S3"
    return {"decision": rule, "change": change, "rerun_ST1_contrast": correction != "F1"}


def predictions(out: dict) -> dict:
    """P1-P10 from the result dictionary."""
    central = {c["lesion"]: c for c in out["part2"] if c["mm"] == CENTRAL}
    line = {
        (c["lesion"], c["mm"]): c
        for c in out["part1"]["map"]
        if c["liner"] == STANDARD and c["room"] == ROOM
    }
    pre, ulcer = line[("pre_ulcer", CENTRAL)], line[("ulcer", CENTRAL)]
    ratio = lambda c, s, k: c[s][k] / c["ring"][k]  # noqa: E731
    c = central["pre_ulcer"]
    p1 = c["patch_undisturbed_interface"] - c["ring_undisturbed_interface"]
    p2 = c["ring_minus_no_lesion"]["interface"] / c["patch"]["interface"] - 1
    p3 = {k: ratio(pre, "N1", k) - 1 for k in POSITIONS}
    p4 = {k: ratio(ulcer, "N1", k) - 1 for k in ("liner", "liner_socket")}
    p5 = {k: c["steps"]["interface"][k] for k in ("tissue", "sideways")}
    p6 = {k: central["ulcer"]["steps"]["liner_socket"][k] for k in ("tissue", "sideways", "layers")}
    p7 = {
        f"{kind} {k}": [ratio(line[(kind, mm)], "N1", k) for mm in WIDTHS_MM]
        for kind in LESION_TYPES
        for k in POSITIONS
    }
    p8 = {
        "ulcer_liner_socket": ratio(ulcer, "N2", "liner_socket") - 1,
        "pre_ulcer_interface": ratio(pre, "N2", "interface") - 1,
    }
    p9 = out["acceptance"]["default"]["N0"]["interface"]
    acc = out["holdout_mean"]["sensor_only"]
    p10 = {s: acc[s] - acc["N0"] for s in ("N1", "N2")}

    def item(value, holds):
        return {"value": value, "holds": bool(holds)}

    return {
        "P1_patch_0.5_1.5_warmer": item(p1, 0.5 <= p1 <= 1.5),
        "P2_ring_20_percent_above_patch": item(p2, p2 >= 0.20),
        "P3_N1_pre_ulcer_within_20_percent": item(p3, all(abs(v) <= 0.20 for v in p3.values())),
        "P4_N1_ulcer_over_20_percent_too_large": item(p4, all(v > 0.20 for v in p4.values())),
        "P5_tissue_lowers_sideways_raises": item(p5, p5["tissue"] < 0 < p5["sideways"]),
        "P6_sideways_largest": item(p6, max(p6, key=lambda k: abs(p6[k])) == "sideways"),
        "P7_ratio_falls_with_width": item(
            p7, all(a > b for v in p7.values() for a, b in zip(v[:-1], v[1:], strict=True))
        ),
        "P8_N2_ulcer_ok_pre_ulcer_too_low": item(
            p8, abs(p8["ulcer_liner_socket"]) <= 0.20 and p8["pre_ulcer_interface"] < 0
        ),
        "P9_N0_not_acceptable_at_interface": item(p9, not p9["ok"]),
        "P10_accuracy_change_within_0.03": item(
            p10, all(abs(v) <= LIMIT_ACCURACY + TIE for v in p10.values())
        ),
    }


def decisions(out: dict) -> dict:
    central = {c["lesion"]: c for c in out["part2"] if c["mm"] == CENTRAL}
    causes = {
        f"{kind} {k}": decide_cause(c["steps"][k]) for kind, c in central.items() for k in POSITIONS
    }
    correction = decide_correction(out["acceptance"], causes)
    return {
        "reference": decide_reference(central),
        "cause": causes,
        "correction": correction,
        "studies": decide_studies(correction["decision"], out["holdout_mean"]),
    }


# --- main --------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8, help="subjects per condition")
    ap.add_argument("--cohort-seed", type=int, default=42)
    ap.add_argument("--jobs", type=int, default=-2)
    ap.add_argument("--json")
    ap.add_argument(
        "--smoke",
        action="store_true",
        help="check that the code runs: 4 subjects per condition, no finer grid, "
        "no stop on a guard, no result value printed",
    )
    a = ap.parse_args()
    if a.smoke:
        a.n = 4  # the 6-fold evaluation needs enough subjects
    refine = not a.smoke

    t0 = time.time()
    out = {
        "settings": {
            "n_per_condition": a.n,
            "cohort_seed": a.cohort_seed,
            "ambients": AMBIENTS,
            "humidities": HUMIDITIES,
            "cohort_case_rh": COHORT_RH,
            "benign_sd": BENIGN_SD,
            "sensor_seeds": list(SEEDS),
            "sensor": dataclasses.asdict(Z2),
            "lumped": SETTINGS,
            "widths_mm": WIDTHS_MM,
            "rooms": ROOMS,
            "limit": {"relative": LIMIT_REL, "c": LIMIT_C, "share": LIMIT_SHARE},
            "ring_grid": dataclasses.asdict(RING_GRID),
            "provisional": "current model; re-run unchanged on the frozen baseline (roadmap 4.1)",
        },
        "smoke": a.smoke,
        "guards": {},
        "guard_details": {},
    }
    details = out["guard_details"]

    def say(text):
        if not a.smoke:
            print(text, flush=True)

    def stage(name):
        print(f"[{time.time() - t0:.0f} s] {name}", flush=True)

    def dump():
        if a.json:
            Path(a.json).write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")

    def check(name, ok):
        out["guards"][name] = bool(ok)
        print(f"guard {name}: {'ok' if ok else 'FAILED'}", flush=True)
        if not ok and not a.smoke:
            dump()
            sys.exit(2)

    par = Parallel(n_jobs=a.jobs)
    details["unchanged_when_off"] = unchanged_when_off(PRE_LC1_COMMIT)
    check("unchanged_when_off", details["unchanged_when_off"]["ok"])
    runs = dict(
        zip(
            ("default", "sourced"),
            par(delayed(simulate)(a.n, a.cohort_seed, b) for b in ("default", "sourced")),
            strict=True,
        )
    )
    details["equal_regions_c"] = {b: equal_regions_change(r) for b, r in runs.items()}
    check("equal_regions", all(v < 1e-3 for v in details["equal_regions_c"].values()))
    stage("cohorts done")

    # Parts 1 and 2, with their guards before anything is read from them
    properties, width = lesion_properties(runs["default"]), median_strip_width(runs["default"])
    out["lesions"] = {"properties": properties, "median_strip_width_m": width}
    cases = map_cases(properties, width) + extra_cases(properties, width)
    cases += [c for b, r in runs.items() for c in cohort_cases(r, b)]
    results = par(delayed(run_case)(c, refine) for c in cases)
    stage("ring cases done")
    cause = [
        (make_case("cause", kind, p, mm, width), p, width if mm == CENTRAL else mm / 1000)
        for kind, p in properties.items()
        for mm in CAUSE_WIDTHS_MM
    ]
    out["part2"] = par(delayed(cause_case)(*c, refine) for c in cause)
    stage("cause cases done")

    rings = [
        build_ring(c.geometry, LINER_LIBRARY[c.liner], c.params)
        for c in (
            *(make_case("cause", kind, p, CENTRAL, width) for kind, p in properties.items()),
            make_case(
                "sourced", "pre_ulcer", properties["pre_ulcer"], CENTRAL, width, basis="sourced"
            ),
        )
    ]
    guards = [r.pop("guard") for r in [*results, *out["part2"]]]
    details["exact_c"] = max(x["exact_c"] for x in guards if "exact_c" in x)
    details["harmonics_rel"] = max(harmonic_error(r) for r in rings)
    check("exact_solutions", details["exact_c"] < 1e-3 and details["harmonics_rel"] < 5e-3)
    ls1 = json.loads(LS1_JSON.read_text(encoding="utf-8"))
    details["flat_limit"] = dict(
        zip(
            properties, par(delayed(flat_limit)(p, width) for p in properties.values()), strict=True
        )
    )
    # The registered 2 % is reported; the run stops if its excess is not explained.
    out["guards"]["flat_limit_as_registered"] = all(
        v["as_registered"] for v in details["flat_limit"].values()
    )
    check("flat_limit_explained", all(v["explained"] for v in details["flat_limit"].values()))
    details["numerics"] = numerics_guard([c for x in guards for c in x["changes"]])
    check("grid", details["numerics"]["ok"])
    details["balance"] = max(x["balance"] for x in guards)
    check("heat_balance", details["balance"] < 1e-3)
    details["steps_sum_c"] = max(x["sum_c"] for x in guards if "sum_c" in x)
    check("steps_add_up", details["steps_sum_c"] < 1e-9)
    lumped = {
        r["lesion"]: r
        for r in results
        if r["group"] == "map"
        and (r["mm"], r["liner"], r["room"]) == (CENTRAL, STANDARD, ROOM)
    }  # fmt: skip
    details["ls1_rel"] = ls1_difference(out["part2"], lumped, ls1)
    check("ls1_values", details["ls1_rel"] < 1e-6)
    out["part1"] = {
        group: [r for r in results if r["group"] == group]
        for group in ("map", "strength", "walking", "sourced", "cohort")
    }
    out["acceptance"] = acceptance(out["part1"]["cohort"])
    dump()

    # Part 4
    sets = {
        (b, s): r if s == "N0" else simulate_split(par, r, **SETTINGS[s])
        for b, r in runs.items()
        for s in SETTINGS
    }
    jobs = [("default", s, fs, seed) for s in SETTINGS for fs in FEATURE_SETS for seed in SEEDS]
    jobs += [("sourced", s, fs, 42) for s in SETTINGS for fs in FEATURE_SETS]
    res = par(delayed(classify)(sets[(b, s)], fs, seed) for b, s, fs, seed in jobs)
    out["part4"] = {"default": {}, "sourced": {}}
    for (b, s, fs, seed), r in zip(jobs, res, strict=True):
        out["part4"][b].setdefault(fs, {}).setdefault(s, {"per_seed": {}})["per_seed"][
            str(seed)
        ] = r
    n0 = out["part4"]["default"]["sensor_only"]["N0"]["per_seed"]
    check("no_missing_feature", not any(r["missing"] for r in res))
    check("N0_reproduces_Z2", all(guard_z2(n0[str(seed)], seed) for seed in SEEDS))
    for fs in FEATURE_SETS:
        for entry in out["part4"]["default"][fs].values():
            entry["summary"] = summary(entry["per_seed"])
    out["holdout_mean"] = {
        fs: {s: e["summary"]["holdout"]["mean"] for s, e in out["part4"]["default"][fs].items()}
        for fs in FEATURE_SETS
    }
    stage("classification done")

    out["predictions"] = predictions(out)
    out["decisions"] = decisions(out)
    out["runtime_s"] = time.time() - t0
    say(json.dumps(out["acceptance"], indent=1))
    say(json.dumps(out["holdout_mean"], indent=1))
    for k, v in out["predictions"].items():
        say(f"{k}: {v['holds']}  {v['value']}")
    say(json.dumps(out["decisions"], indent=1))
    dump()
    stage("finished")


if __name__ == "__main__":
    main()

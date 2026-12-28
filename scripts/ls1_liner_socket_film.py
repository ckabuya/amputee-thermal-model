"""LS1: thin-film sensors between liner and socket (roadmap 4.2, #98).

Runs the settings fixed in docs/hypotheses/LS1_liner_socket_film.md:

  Part 1: the lumped liner-socket temperature against the resolved 1-D reference;
          the split socket node against the resolved strip.
  Part 2: lesion contrast at the liner-socket interface, film sizes and builds,
          displaced films and detection probability (resolved patch).
  Part 3: skin temperature from the liner-socket sensor (E1, E2).
  Part 4: flux correction of the ST1 error with a sensor pair.
  Part 5: R_eff of S1a, S5 and the LS1 films here, with and without an air gap.
  Part 6: classification with SK7, LS7, SK9 and PR9.

Guards (exit code 2 on failure; the JSON written so far says what failed):
  unchanged results with both additions off, D (v0.4.0), Z2 (Z1 values), the split
  node's limits, the ST1 values of R_eff, the patch guards, no missing feature.

Choices the pre-registration leaves open: the surface coefficient of E1 is that of
the ST1 patch in the session's room; Part 5 runs S1a and S5 with all four liners
and the films with the standard one; the resolved strip is compared with the split
node as the mean over the lesion; P5 and the displaced films use B0; in Part 4 the
zeroed sensors' own errors enter only through the flux estimate.

Provisional: re-run unchanged on the frozen baseline at roadmap 4.1.

Usage:
    python scripts/ls1_liner_socket_film.py [--n 8] [--json out.json]
    python scripts/ls1_liner_socket_film.py --smoke    # checks the code, no results
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ml_holdout_report import AMBIENTS, HUMIDITIES  # noqa: E402
from st1_sensor_thermal_effect import (  # noqa: E402
    GUARD_ABS_C,
    GUARD_FLUX,
    GUARD_REL,
    PATCH_AMBIENT,
    corners,
    guard_d,
    guard_z2,
    make_sensor,
    patch_inputs,
    solve_case,
)
from z1_predonning_zeroing import (  # noqa: E402
    BENIGN_SD,
    SEEDS,
    evaluate,
    run_setting,
    simulate,
    summary,
)

from amputee_thermal_model.core.model import create_default_simulator  # noqa: E402
from amputee_thermal_model.core.parameters import (  # noqa: E402
    DEFAULT_ACTIVITY,
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.solver import simulate_subject  # noqa: E402
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set  # noqa: E402
from amputee_thermal_model.data.sensors import (  # noqa: E402
    SensorModel,
    interface_heat_flux,
    observe,
    session_rng,
)
from amputee_thermal_model.validation.liner_socket_patch import (  # noqa: E402
    FILM_GRID,
    Lesion,
    detection_probability,
    exact_liner_socket,
    film_contrast,
    film_resistance,
    lesion_signal,
    make_film,
    mean_over_film,
)
from amputee_thermal_model.validation.reference_fd import simulate_fd  # noqa: E402
from amputee_thermal_model.validation.sensor_patch import (  # noqa: E402
    SHAPES,
    PatchGrid,
    SensorLayer,
    build_patch,
)

ROOT = Path(__file__).resolve().parents[1]
ST1_JSON = ROOT / "docs/changes/metrics/st1_sensor_thermal_effect.json"
PRE_LS1_COMMIT = "7629840"  # the pre-registration: the last commit without LS1 code
MM, UM = 1e-3, 1e-6

STANDARD = "silicone_standard"
SIGNAL_AMBIENT = 20.0
COLD_ROOM = 10.0
# Depth of muscle, and the deeper patch of its guard: for the lesion contrasts
# and for R_eff in Part 5 (both amended 2026-12-29, before the run).
CONTRAST_DEPTHS = (40 * MM, 50 * MM)
RESISTANCE_DEPTHS = (40 * MM, 50 * MM)
ST1_DEPTH = 20 * MM  # E1's surface coefficient is that of ST1's patch
# Finer than ST1's grid: a corner of a sensor or film next to the air gap needs it.
PROBE_GRID = PatchGrid(cells=24, growth=0.1)

FILMS_MM = {"F2": 2.0, "F17": 17.1, "F26": 26.4, "F32": 32.0, "F55": 54.7}
SILVER = {"B1": (8.5 * UM, 19.0), "B2": (3.15 * UM, 77.0), "B3": (10.0 * UM, 429.0)}
SUBSTRATES = {
    "75um": SensorLayer(75 * UM, 0.147, 1.63e6),
    "25um": SensorLayer(25 * UM, 0.16, 1.55e6),
    "125um": SensorLayer(125 * UM, 0.12, 1.55e6),
}
FRACTIONS = (0.25, 0.5, 0.75)
LESIONS_MM = (10.0, 20.0, 40.0)
OFFSETS_MM = (0.0, 10.0, 20.0)
DISTANCES = np.linspace(0.0, 20.0, 41) * MM
LESION_TYPES = {"pre_ulcer": "pre_ulcer_hotspot", "ulcer": "ulcer_wound"}
CONTACTS = {
    "K0": (0.0, "liner"),
    "G05_liner": (0.05 * MM, "liner"),
    "G05_socket": (0.05 * MM, "socket"),
    "G5_liner": (0.5 * MM, "liner"),
    "G5_socket": (0.5 * MM, "socket"),
}

LIMIT_ACCURACY = 0.03
LIMIT_CONTRAST = 0.03  # °C
LIMIT_SKIN = 0.8  # °C, Mathur et al. 2016
LIMIT_PROBABILITY = 0.9
TIE = 1e-9
PHASES = ("rest_before", "walking", "rest_after")

Z2 = SensorModel(zeroing_window_min=2.0)
PAIR = dataclasses.replace(Z2, liner_socket_channels=True)
NINE = get_feature_set("sensor_only")
SEVEN = [c for c in NINE if c not in ("mean_skin_liner_grad_c", "loc_skin_liner_diff_mean")]
# setting: (features, source of the skin features, source of the liner features)
SETTINGS = {
    "SK7": (SEVEN, "interface", "liner"),
    "LS7": (SEVEN, "liner_socket", "liner"),
    "SK9": (NINE, "interface", "liner"),
    "PR9": (NINE, "interface", "liner_socket"),
}


# --- films -------------------------------------------------------------------


def builds() -> dict[str, dict]:
    """Every film build: substrate, silver (thickness, k) and the face it is on."""

    def build(substrate="75um", silver=None, faces="liner"):
        return {"substrate": substrate, "silver": silver, "faces": faces}

    out = {"B0": build()}
    for name, (t, k) in SILVER.items():
        out[name] = build(silver=(t, k))
        # Lines, upper limit; the lower limit (across the lines) is B0.
        out |= {f"{name}_f{f:g}": build(silver=(t, f * k)) for f in FRACTIONS}
        out[f"{name}_back"] = build(silver=(t, k), faces="socket")
    for substrate in ("25um", "125um"):
        for name in ("B0", *SILVER):
            out[f"{name}_{substrate}"] = build(substrate, SILVER.get(name))
    return out


BUILDS = builds()
SOLID = ("B0", *SILVER)


def film(size: str, build: str):
    b = BUILDS[build]
    return make_film(FILMS_MM[size] * MM, SUBSTRATES[b["substrate"]], b["silver"], b["faces"])


def conductance(build: str) -> float:
    """k·t of the silver, W/K."""
    s = BUILDS[build]["silver"]
    return s[0] * s[1] if s else 0.0


# --- cohort ------------------------------------------------------------------


def subjects_of(runs) -> list:
    return list({sp.subject_id: sp for _, sp in runs}.values())


def lesion_properties(runs) -> dict[str, dict]:
    """Medians over the cohort's subjects of each lesion condition."""
    out = {}
    for name, condition in LESION_TYPES.items():
        p = [sp.params for sp in subjects_of(runs) if sp.condition == condition]
        out[name] = {
            "k_skin": float(np.median([x.k_skin_loc for x in p])),
            "perfusion_scale": float(np.median([x.loc_perfusion_scale for x in p])),
            "dressing": float(np.median([x.loc_gap_resistance for x in p])),
        }
    return out


def median_strip_width(runs) -> float:
    """Median width at the skin of the cohort's lesion strips (m)."""
    return float(
        np.median(
            [
                2 * math.pi * sp.geometry.r_skin_out * sp.params.localized_fraction
                for sp in subjects_of(runs)
            ]
        )
    )


def simulate_split(par, runs, **changes) -> list:
    """The same sessions with the split socket node."""
    changes = {"socket_nodes": 2, **changes}
    specs = [
        dataclasses.replace(sp, params=dataclasses.replace(sp.params, **changes)) for _, sp in runs
    ]

    def chunk(part):
        sim = create_default_simulator(t_eval_points=200)
        return [(sim.simulate(sp), sp) for sp in part]

    parts = par(delayed(chunk)(specs[i : i + 12]) for i in range(0, len(specs), 12))
    return [r for part in parts for r in part]


# --- guards of the two additions ---------------------------------------------

PROBE = """
import dataclasses, hashlib
import numpy as np
import amputee_thermal_model
from amputee_thermal_model.core.model import create_default_simulator
from amputee_thermal_model.data.features import FeatureExtractor
from amputee_thermal_model.data.sensors import SensorModel, observe, session_rng
from amputee_thermal_model.subjects.generator import SubjectGenerationConfig, VirtualSubjectGenerator
print(amputee_thermal_model.__file__)
sim = create_default_simulator(t_eval_points=200)
models = [SensorModel(), SensorModel(zeroing_window_min=2.0),
          SensorModel(zeroing_window_min=2.0, flux_resistance_max=0.004)]
for basis in ("default", "sourced"):
    gen = VirtualSubjectGenerator(config=SubjectGenerationConfig(basis=basis), seed=42)
    conditions = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]
    for sp in gen.generate_cohort(n_per_condition=1, conditions=conditions):
        sp = dataclasses.replace(sp, params=dataclasses.replace(sp.params, t_ambient=10.0))
        r = sim.simulate(sp)
        h = hashlib.sha256()
        for name, v in sorted(vars(r).items()):
            if isinstance(v, np.ndarray):
                h.update(name.encode() + v.tobytes())
        for m in models:
            f = vars(FeatureExtractor(sensor_model=m, seed=42).extract(r, sp))
            h.update(repr([(k, f[k]) for k in sorted(f)]).encode())
        for v in observe(r, models[1], session_rng(42, sp.subject_id), t_room=10.0).values():
            h.update(np.asarray(v).tobytes())
        print(basis, sp.condition, h.hexdigest())
"""


def probe(source: Path) -> tuple[str, list[str]]:
    """(package file, digests) of simulations and readings with the code in ``source``."""
    env = {**os.environ, "PYTHONPATH": str(source)}
    done = subprocess.run(
        [sys.executable, "-c", PROBE], env=env, capture_output=True, text=True, check=True
    )
    first, *digests = done.stdout.split("\n")
    return first.strip(), [d.strip() for d in digests if d.strip()]


def unchanged_when_off(commit: str = PRE_LS1_COMMIT) -> dict:
    """Bitwise comparison with the code before LS1, taken from git."""
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "old.zip"
        subprocess.run(
            ["git", "-C", str(ROOT), "archive", "--format=zip", "-o", str(archive), commit, "src"],
            check=True,
        )
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        old_file, old = probe(Path(tmp) / "src")
        new_file, new = probe(ROOT / "src")
    return {
        "commit": commit,
        "n": len(new),
        "ok": old_file != new_file and len(new) == 8 and old == new,
    }


def channels_unchanged(runs, seed: int = 42) -> bool:
    """With the liner-socket channels on, the other four are the same bit for bit."""
    for r, sp in runs:
        key = (seed, sp.subject_id, sp.params.t_ambient, sp.params.rh)
        room = sp.params.t_ambient
        off = observe(r, Z2, session_rng(*key), t_room=room)
        on = observe(r, PAIR, session_rng(*key), t_room=room)
        if any(not np.array_equal(v, on[k]) for k, v in off.items()):
            return False
    return True


def split_node_limits(runs) -> dict:
    """Largest difference (°C) from the shared node: with very large sideways
    conduction, and in a limb whose two regions are equal."""
    sim = create_default_simulator(t_eval_points=200)
    fields = ("T_muscle", "T_skin_intact", "T_skin_localized", "T_liner_intact")
    fields += ("T_liner_localized", "T_socket", "T_liner_socket_intact", "T_liner_socket_loc")

    def difference(sp, one, two):
        a, b = (
            sim.simulate(dataclasses.replace(sp, params=dataclasses.replace(sp.params, **kw)))
            for kw in (one, two)
        )
        return max(float(np.max(np.abs(getattr(a, f) - getattr(b, f)))) for f in fields)

    first = {}
    for _, sp in runs:
        if sp.params.t_ambient == COLD_ROOM:
            first.setdefault(sp.condition, sp)
    wide = {"socket_nodes": 2, "socket_lateral_scale": 1e6, "solver_method": "LSODA"}
    equal = {"loc_perfusion_scale": 1.0, "k_skin_loc": MATERIAL_PROPERTIES["skin"].k}
    out = {
        "large_sideways_conduction": max(difference(sp, {}, wide) for sp in first.values()),
        "equal_regions": difference(first["healthy"], equal, {**equal, "socket_nodes": 2}),
    }
    out["ok"] = all(v < 1e-3 for v in out.values())
    return out


# --- patches and their guards ------------------------------------------------


def make_patch(liner: str = STANDARD, ambient: float = SIGNAL_AMBIENT, depth=None):
    params = ThermalParameters(t_ambient=ambient)
    depth = CONTRAST_DEPTHS[0] if depth is None else depth
    return build_patch(LINER_LIBRARY[liner], params=params, muscle_depth=depth)


def with_variants(
    call, liner=STANDARD, ambient=SIGNAL_AMBIENT, grid=FILM_GRID, names=(), depths=CONTRAST_DEPTHS
) -> dict:
    """``call(patch, **numerics)`` as pre-registered, and with each numerical variant."""
    patch = make_patch(liner, ambient, depths[0])
    out = {"base": call(patch, grid=grid)}
    if "grid" in names:
        out["grid"] = call(patch, grid=dataclasses.replace(grid, refine=2))
    if "depth" in names:
        out["depth"] = call(make_patch(liner, ambient, depths[1]), grid=grid)
    if "width" in names:
        out["width"] = call(patch, grid=grid, widen=1.5)
    return out


def changes(base: float, others: dict[str, float], scale: float = 1.0) -> dict:
    """Relative change, and change in °C, of each numerical variant."""
    return {
        name: {"rel": abs(v - base) / max(abs(base), 1e-300), "c": abs(v - base) * scale}
        for name, v in others.items()
    }


def numerics_guard(entries: list[tuple[str, dict]]) -> dict:
    """Pass: a change below 2 % or below 0.001 °C. ``entries`` are (case, changes)."""
    rows = [(case, name, c) for case, ch in entries for name, c in ch.items()]
    out = {"n": len(rows), "failures": []}
    for name in sorted({r[1] for r in rows}):
        case, _, c = max((r for r in rows if r[1] == name), key=lambda r: min(r[2]["rel"], 1e9))
        out[name] = {"worst_rel": c["rel"], "change_c": c["c"], "at": case}
    for case, name, c in rows:
        if not (c["rel"] < GUARD_REL or c["c"] < GUARD_ABS_C):
            out["failures"].append({"case": case, "variant": name, **c})
    out["ok"] = not out["failures"]
    return out


def whole_lesion_error(liner: str, properties: dict, shape: str) -> float:
    """A lesion over the whole patch against the exact layered solution (°C)."""
    patch = make_patch(liner)
    lesion = Lesion(math.inf, **properties)
    exact = exact_liner_socket(patch, lesion=lesion)[0] - exact_liner_socket(patch)[0]
    return float(np.max(np.abs(lesion_signal(patch, lesion, shape)["profile"] - exact)))


def st1_difference(cases, reference) -> dict:
    """Largest relative difference of R_eff at the skin from the committed ST1 values."""
    ref = {(c["patch"], c["type"], c["corner"], c["contact"]): c["R_eff"] for c in reference}
    diff = {
        " ".join(key): abs(c["R_eff"] / ref[key] - 1)
        for c in cases
        for key in [(c["patch"], c["type"], c["corner"], c["contact"])]
    }
    at = max(diff, key=diff.get)
    return {"n": len(diff), "worst": diff[at], "at": at, "ok": diff[at] < 1e-6}


# --- Part 1 ------------------------------------------------------------------


def time_course_error(liner: str, ambient: float) -> dict:
    """Lumped minus resolved liner-socket temperature of a healthy limb."""
    params = ThermalParameters(t_ambient=ambient)
    end = float(DEFAULT_ACTIVITY.times_min[-1]) * 60.0
    t = np.linspace(0.0, end, 71)
    spec = LINER_LIBRARY[liner]
    a = simulate_subject(
        "LS1", "healthy", Geometry(), spec, params, t_span=(0.0, end), t_eval=t, has_localized=False
    )
    b = simulate_fd(Geometry(), spec, params, DEFAULT_ACTIVITY, (0.0, end), t)
    d = a.T_liner_socket_intact - b.T_liner_socket
    late = a.time_min >= 10.0
    return {
        "liner": liner,
        "ambient": ambient,
        "max_abs_after_10min": float(np.max(np.abs(d[late]))),
        "max_abs": float(np.max(np.abs(d))),
        "walk_change_error": float(np.interp(20.0, a.time_min, d) - np.interp(10.0, a.time_min, d)),
    }


def split_node_contrast(properties: dict, width: float, nodes: int = 2) -> float:
    """Steady lumped liner-socket contrast of a strip of this width."""
    g = Geometry()
    params = ThermalParameters(
        t_ambient=SIGNAL_AMBIENT,
        socket_nodes=nodes,
        localized_fraction=width / (2 * math.pi * g.r_skin_out),
        k_skin_loc=properties["k_skin"],
        loc_perfusion_scale=properties["perfusion_scale"],
        loc_gap_resistance=properties["dressing"],
    )
    r = simulate_subject(
        "LS1", "lesion", g, LINER_LIBRARY[STANDARD], params, t_span=(0.0, 60.0),
        t_eval=np.array([0.0, 60.0]), initial_state="steady_state",
    )  # fmt: skip
    return float(r.T_liner_socket_loc[0] - r.T_liner_socket_intact[0])


# --- Part 2 ------------------------------------------------------------------


def signal_case(liner, kind, properties, mm, shape="disc", names=()) -> dict:
    """Contrast without a film; on the standard liner also over displaced films."""
    lesion = Lesion(mm * MM, **properties)
    runs = with_variants(lambda p, **kw: lesion_signal(p, lesion, shape, **kw), liner, names=names)

    def numbers(r):
        out = {f"centre {k}": v for k, v in r["centre"].items()}
        out |= {f"mean {k}": v for k, v in r["mean"].items()}
        if liner == STANDARD and shape == "disc":
            for size, d in FILMS_MM.items():
                for x in DISTANCES:
                    out[f"{size} {x / MM:g}"] = mean_over_film(
                        r["x"], r["profile"], d * MM / 2, x, shape
                    )
        return out

    value = {name: numbers(r) for name, r in runs.items()}
    base = value.pop("base")
    label = f"signal {liner} {kind} {mm:g}mm {shape}"
    out = {
        "liner": liner, "lesion": kind, "mm": mm, "shape": shape,
        "centre": runs["base"]["centre"], "mean": runs["base"]["mean"],
        "guard_undisturbed_c": max(r["guard_undisturbed_c"] for r in runs.values()),
        "guard_balance": max(r["balance_error"] for r in runs.values()),
        "changes": [
            (f"{label} {k}", changes(v, {n: o[k] for n, o in value.items()}))
            for k, v in base.items()
        ],
    }  # fmt: skip
    if liner == STANDARD and shape == "disc":
        out["film_readings"] = {
            size: [base[f"{size} {x / MM:g}"] for x in DISTANCES] for size in FILMS_MM
        }
    return out


def film_case(size, build, kind, properties, mm, names=()) -> dict:
    """A centred film in place."""
    f, lesion = film(size, build), Lesion(mm * MM, **properties)
    runs = with_variants(lambda p, **kw: film_contrast(p, f, lesion, **kw), names=names)
    base = runs["base"]
    others = {n: r["contrast"] for n, r in runs.items() if n != "base"}
    return {
        "film": size, "build": build, "lesion": kind, "mm": mm,
        "contrast": base["contrast"], "skin_change_c": base["skin_change_c"],
        "guard_undisturbed_c": max(r["guard_undisturbed_c"] for r in runs.values()),
        "guard_balance": max(r["balance_error"] for r in runs.values()),
        "changes": [(f"film {size} {build} {kind} {mm:g}mm", changes(base["contrast"], others))],
    }  # fmt: skip


def strip_case(size, build, kind, properties, mm, names=()) -> dict:
    """Displaced film in the strip shape: solved exactly, and from the field alone."""
    f, lesion = film(size, build), Lesion(mm * MM, **properties)
    s = lesion_signal(make_patch(), lesion, "strip")
    rows, change, balance, undisturbed = [], [], 0.0, 0.0
    for offset in OFFSETS_MM:
        runs = with_variants(
            lambda p, d=offset * MM, **kw: film_contrast(p, f, lesion, "strip", d, **kw),
            names=names,
        )
        exact = runs["base"]["contrast"]
        field = mean_over_film(s["x"], s["profile"], f.half_width("strip"), offset * MM, "strip")
        rows.append({"offset_mm": offset, "solved": exact, "field_average": field})
        label = f"strip {size} {build} {kind} {mm:g}mm offset {offset:g}mm"
        others = {n: r["contrast"] for n, r in runs.items() if n != "base"}
        change.append((label, changes(exact, others)))
        balance = max(balance, *(r["balance_error"] for r in runs.values()))
        undisturbed = max(undisturbed, *(r["guard_undisturbed_c"] for r in runs.values()))
    return {
        "film": size, "build": build, "lesion": kind, "mm": mm, "offsets": rows,
        "guard_undisturbed_c": undisturbed, "guard_balance": balance, "changes": change,
    }  # fmt: skip


def detection_table(signals: list[dict], floor: float) -> dict:
    """{size: {lesion: {mm: {E: probability}}}} from the displaced readings."""
    out = {}
    for s in signals:
        if "film_readings" not in s:
            continue
        for size, contrast in s["film_readings"].items():
            row = out.setdefault(size, {}).setdefault(s["lesion"], {})
            row[f"{s['mm']:g}"] = {
                f"{e:g}": detection_probability(DISTANCES, np.array(contrast), e * MM, floor)
                for e in OFFSETS_MM
            }
    return out


# --- Part 3 ------------------------------------------------------------------


def resistances(liner: str, ambient: float) -> tuple[float, float, float]:
    """(liner, socket, surface) per skin area (m²K/W): default geometry, resting surface."""
    spec = LINER_LIBRARY[liner]
    g = Geometry().with_liner(spec)
    r_s, r_l, r_k = g.r_skin_out, g.r_liner_out, g.r_socket_out
    h = make_patch(liner, ambient, ST1_DEPTH).h
    return (
        r_s * math.log(r_l / r_s) / spec.k,
        r_s * math.log(r_k / r_l) / MATERIAL_PROPERTIES["socket"].k,
        r_s / (r_k * h),
    )


def phases(activity: np.ndarray) -> np.ndarray:
    """Phase of each record: 0 rest before walking, 1 walking, 2 rest after it."""
    walking = np.flatnonzero(activity > 0)
    out = np.zeros(len(activity), int)
    out[walking[0] :] = 2
    out[walking] = 1
    return out


def change_over(t_min: np.ndarray, y: np.ndarray, window: float = 5.0) -> np.ndarray:
    """Change over the last ``window`` minutes, or since the start if that is later."""
    return y - np.interp(np.maximum(t_min - window, t_min[0]), t_min, y)


def temperature_table(runs, seed: int) -> pd.DataFrame:
    """One row per record: the E1 estimate, the inputs of E2 and the true value."""
    gains = {}
    rows = []
    for r, sp in runs:
        room = float(sp.params.t_ambient)
        key = (sp.liner.name, room)
        if key not in gains:
            liner, socket, surface = resistances(*key)
            gains[key] = liner / (socket + surface)
        out = observe(r, PAIR, session_rng(seed, sp.subject_id, room, sp.params.rh), t_room=room)
        ls = out["liner_socket_intact"]
        phase = phases(r.activity)
        rows.append(
            pd.DataFrame(
                {
                    "subject": sp.subject_id,
                    "true": r.T_interface_intact,
                    "E1": ls + gains[key] * (ls - room),
                    "ls": ls,
                    "room": room,
                    "trend": change_over(r.time_min, ls),
                    "walking": (phase == 1).astype(float),
                    "phase": phase,
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


def fitted_estimate(table: pd.DataFrame, n_splits: int = 6) -> np.ndarray:
    """E2: ordinary least squares, trained on other subjects."""
    X = np.c_[np.ones(len(table)), table[["E1", "ls", "room", "trend", "walking"]].values]
    y, out = table["true"].values, np.full(len(table), np.nan)
    for train, test in GroupKFold(n_splits).split(X, groups=table["subject"].values):
        out[test] = X[test] @ np.linalg.lstsq(X[train], y[train], rcond=None)[0]
    return out


def temperature_errors(tables: list[pd.DataFrame]) -> dict:
    """95th percentile of the absolute error per estimate and phase, seeds pooled."""
    pooled = pd.concat([t.assign(E2=fitted_estimate(t)) for t in tables], ignore_index=True)
    out = {}
    for name in ("E1", "E2"):
        e = np.abs(pooled[name] - pooled["true"])
        out[name] = {
            p: float(np.percentile(e[pooled.phase == i], 95)) for i, p in enumerate(PHASES)
        }
        out[f"{name}_bias"] = {
            p: float((pooled[name] - pooled["true"])[pooled.phase == i].mean())
            for i, p in enumerate(PHASES)
        }
    return out


# --- Part 4 ------------------------------------------------------------------


def pair_table(runs, seeds) -> pd.DataFrame:
    """Session means: flux, true temperatures and sensor errors at both sites."""
    model = dataclasses.replace(PAIR, overlap_min=1.0, overlap_max=1.0)
    rows = []
    for r, sp in runs:
        q = interface_heat_flux(r, sp.geometry, sp.liner, sp.params)
        true = {
            "skin_i": r.T_interface_intact, "skin_l": r.T_interface_loc,
            "ls_i": r.T_liner_socket_intact, "ls_l": r.T_liner_socket_loc,
        }  # fmt: skip
        names = ("interface_intact", "interface_loc", "liner_socket_intact", "liner_socket_loc")
        for seed in seeds:
            room = float(sp.params.t_ambient)
            rng = session_rng(seed, sp.subject_id, room, sp.params.rh)
            read = observe(r, model, rng, t_room=room)
            row = {"condition": sp.condition, "liner": sp.liner.name}
            row |= {"q_i": np.mean(q["interface_intact"]), "q_l": np.mean(q["interface_loc"])}
            for (k, v), name in zip(true.items(), names, strict=True):
                row[k] = np.mean(v)
                row[f"e_{k}"] = np.mean(read[name] - v)
            rows.append(row)
    return pd.DataFrame(rows)


def contrast_error(t: pd.DataFrame, R_i, R_l, R_nom, R_liner) -> np.ndarray:
    """Error of the lesion contrast (°C) that the sensors' own resistances leave.

    The skin-side sensors read ``-R q`` off; the pair adds ``R_nom q_hat``. The
    sensors' ordinary errors are left out except where they enter ``q_hat``.
    """
    off_i, off_l = -R_i * t.q_i, -R_l * t.q_l
    q_i = (t.skin_i + t.e_skin_i + off_i - t.ls_i - t.e_ls_i) / R_liner
    q_l = (t.skin_l + t.e_skin_l + off_l - t.ls_l - t.e_ls_l) / R_liner
    return np.asarray((off_l + R_nom * q_l) - (off_i + R_nom * q_i), float)


def pair_metrics(t: pd.DataFrame, R0, R1, R_liner, corrected: bool) -> dict[str, np.ndarray]:
    """M2 (equal contact) and M3 (unequal contact) of ST1, per session."""
    R_nom = 0.5 * (R0 + R1) if corrected else 0.0

    def e(a, b):
        return np.abs(contrast_error(t, a, b, R_nom, R_liner))

    return {"M2": np.maximum(e(R0, R0), e(R1, R1)), "M3": np.maximum(e(R0, R1), e(R1, R0))}


def part4(table: pd.DataFrame, st1: dict) -> dict:
    """95th percentiles by sensor type, correction and lesion."""
    ref = {
        (c["patch"], c["type"], c["corner"], c["contact"]): c["R_eff"]
        for c in st1["part1"]["cases"]
    }
    R_liner = table.liner.map({n: resistances(n, PATCH_AMBIENT)[0] for n in LINER_LIBRARY}).values
    out = {}
    for stype in ("S1a", "S5"):
        corner = st1["part2"][stype]["worst"]["M3"]["corner"]
        R = [
            table.liner.map(
                {n: ref[(f"default/{n}", stype, corner, c)] for n in LINER_LIBRARY}
            ).values
            for c in ("K0", "K1")
        ]
        out[stype] = {"corner": corner}
        for when in ("before", "after"):
            m = pair_metrics(table, *R, R_liner, when == "after")
            masks = {k: (table.condition == v).values for k, v in LESION_TYPES.items()}
            masks["all_sessions"] = np.full(len(table), True)
            out[stype][when] = {
                k: {name: float(np.percentile(v[mask], 95)) for name, v in m.items()}
                for k, mask in masks.items()
            }
    return out


def contrast_ratios(runs) -> dict:
    """Median session-mean contrast, and its ratio to the interface, without sensors."""
    out = {}
    for name, condition in LESION_TYPES.items():
        d = [
            {
                "interface": np.mean(r.T_interface_loc - r.T_interface_intact),
                "liner": np.mean(r.T_liner_localized - r.T_liner_intact),
                "liner_socket": np.mean(r.T_liner_socket_loc - r.T_liner_socket_intact),
            }
            for r, sp in runs
            if sp.condition == condition
        ]
        t = pd.DataFrame(d)
        out[name] = {
            "median_c": t.median().to_dict(),
            "median_ratio": t.div(t.interface, axis=0).median().to_dict(),
        }
    return out


# --- Part 5 ------------------------------------------------------------------


def resistance_case(label, sensor, liner, ambient, contact, grid, shapes, names=()) -> dict:
    """R_eff here, for the shape with the larger |R_eff|; with the grid and depth guards."""
    gap, side = CONTACTS[contact]
    best, change, balance, undisturbed = None, [], 0.0, 0.0
    for shape in shapes:
        runs = with_variants(
            lambda p, s=shape, **kw: film_resistance(p, sensor, s, gap, side, **kw),
            liner, ambient, grid, [n for n in names if n != "width"], RESISTANCE_DEPTHS,
        )  # fmt: skip
        r = runs["base"]
        others = {n: v["R_eff"] for n, v in runs.items() if n != "base"}
        change.append(
            (f"R_eff {label} {liner} {contact} {shape}", changes(r["R_eff"], others, GUARD_FLUX))
        )
        balance = max(balance, *(v["balance_error"] for v in runs.values()))
        undisturbed = max(undisturbed, *(v["guard_undisturbed_c"] for v in runs.values()))
        if best is None or abs(r["R_eff"]) > abs(best["R_eff"]):
            best = {"shape": shape, "R_eff": r["R_eff"], "error_c": r["error_c"]}
    return {
        "sensor": label, "liner": liner, "ambient": ambient, "contact": contact, **best,
        "guard_undisturbed_c": undisturbed, "guard_balance": balance, "changes": change,
    }  # fmt: skip


def resistance_jobs() -> list[tuple]:
    probes = [
        (f"{s} {label}", make_sensor(s, kw), liner, PATCH_AMBIENT, contact,
         PROBE_GRID, SHAPES)
        for s in ("S1a", "S5") for label, kw in corners(s).items()
        for liner in LINER_LIBRARY for contact in CONTACTS
    ]  # fmt: skip
    films = [
        (f"{size} {build}", film(size, build), STANDARD, ambient, contact, PROBE_GRID, ("disc",))
        for size in FILMS_MM for build in SOLID
        for ambient in (PATCH_AMBIENT, COLD_ROOM) for contact in CONTACTS
    ]  # fmt: skip
    return probes + films


def gap_changes(cases: list[dict]) -> dict:
    """Change of each film's reading by a 0.5 mm gap in the cold room (°C)."""
    e = {(c["sensor"], c["contact"]): c["error_c"] for c in cases if c["ambient"] == COLD_ROOM}
    films = sorted({s for s, _ in e})
    return {
        side: {s: e[(s, f"G5_{side}")] - e[(s, "K0")] for s in films}
        for side in ("socket", "liner")
    }


# --- Part 6 ------------------------------------------------------------------


def feature_table(runs, setting: str, seed: int) -> pd.DataFrame:
    _, skin, liner = SETTINGS[setting]
    fx = FeatureExtractor(sensor_model=PAIR, seed=seed, skin_source=skin, liner_source=liner)
    return pd.DataFrame([vars(fx.extract(r, sp)) for r, sp in runs])


def classify(runs, setting: str, seed: int) -> dict:
    df = feature_table(runs, setting, seed)
    cols = SETTINGS[setting][0]
    healthy = df[df.condition == "healthy"]["mean_hotspot_diff_c"]
    missing = [c for c in cols if not np.isfinite(df[c].values.astype(float)).all()]
    if missing:
        return {"missing": missing}
    res = evaluate(df, cols, 0)
    res["healthy_mean_hotspot_sd_c"] = float(healthy.std())
    res["healthy_contrasts"] = healthy.tolist()
    res["missing"] = missing
    return res


def detection_floor(per_seed: dict) -> float:
    """95th percentile of the healthy sessions' absolute contrast, seeds pooled."""
    return float(
        np.percentile(
            np.abs(np.concatenate([r["healthy_contrasts"] for r in per_seed.values()])), 95
        )
    )


# --- decisions ---------------------------------------------------------------


def decide_position(acc: dict) -> str:
    if acc["LS7"] >= acc["SK7"] - LIMIT_ACCURACY - TIE:
        return "D1"
    return "D2" if acc["PR9"] >= acc["SK9"] - LIMIT_ACCURACY - TIE else "D3"


def decide_size(table: dict) -> dict:
    ok = [
        size
        for size, t in table.items()
        if all(
            t["pre_ulcer"][mm][e] >= LIMIT_PROBABILITY - TIE
            for mm in ("20", "40")
            for e in ("0", "10")
        )
    ]
    return {"decision": "D1" if "F2" in ok else "D2" if ok else "D3", "acceptable": ok}


def by_build(films: list[dict]) -> dict:
    """{build: {(size, lesion, mm): contrast}}."""
    out = {}
    for c in films:
        out.setdefault(c["build"], {})[(c["film"], c["lesion"], c["mm"])] = c["contrast"]
    return out


def largest_difference(a: dict, b: dict) -> float:
    return max(abs(a[k] - b[k]) for k in b)


def decide_build(films: list[dict]) -> dict:
    """Solid silver against lines, whose limits are B0 and f·k·t."""
    c = by_build(films)
    diff = {
        name: max(
            largest_difference(c[name], c[x])
            for x in ("B0", *(f"{name}_f{f:g}" for f in FRACTIONS))
        )
        for name in SILVER
    }
    ok = {name: d <= LIMIT_CONTRAST + TIE for name, d in diff.items()}
    rule = "D3" if not (ok["B1"] and ok["B2"]) else "D1" if ok["B3"] else "D2"
    out = {"decision": rule, "largest_difference_c": diff}
    if rule == "D2":
        # k·t at which the largest difference from a film without silver reaches the limit.
        names = ["B0", *(n for n in c if n.split("_")[0] in SILVER and "um" not in n)]
        names = [n for n in names if not n.endswith("_back")]
        pts = sorted((conductance(n), largest_difference(c[n], c["B0"])) for n in names)
        kt, d = np.array(pts).T
        i = int(np.argmax(d > LIMIT_CONTRAST))
        out["limit_kt_w_per_k"] = float(
            np.interp(LIMIT_CONTRAST, d[i - 1 : i + 1], kt[i - 1 : i + 1])
        )
    return out


def decide_temperature(errors: dict) -> str:
    for rule, name in (("D1", "E1"), ("D2", "E2")):
        if all(v <= LIMIT_SKIN + TIE for v in errors[name].values()):
            return rule
    return "D3"


def predictions(out: dict) -> dict:
    """P1-P15 from the result dictionary."""
    p1 = max(c["max_abs_after_10min"] for c in out["part1"]["time_course"])
    p2 = {k: v["split"] / v["patch"] - 1 for k, v in out["part1"]["split_node"].items()}
    centre = {
        (s["lesion"], s["mm"]): s["centre"]
        for s in out["part2"]["signals"]
        if s["liner"] == STANDARD and s["shape"] == "disc"
    }
    ratio = {
        mm: centre[("pre_ulcer", mm)]["liner_socket"] / centre[("pre_ulcer", mm)]["interface"]
        for mm in LESIONS_MM
    }
    ulcer = centre[("ulcer", 40.0)]
    c = by_build(out["part2"]["films"])
    f55, f17 = (c["B0"][(s, "pre_ulcer", 20.0)] for s in ("F55", "F17"))
    p6 = max(abs(c[b][k] / v - 1) for b in ("B1", "B2") for k, v in c["B0"].items())
    p7 = {
        k: 1 - c["B3"][("F26", k, 20.0)] / c["B0"][("F26", k, 20.0)] for k in LESION_TYPES
    }  # fmt: skip
    e = out["part3"]
    acc = out["holdout_mean"]
    p4 = out["part4"]["split"]
    m2 = {s: {k: p4[s]["after"][k]["M2"] for k in LESION_TYPES} for s in ("S1a", "S5")}
    m3 = {k: p4["S1a"]["after"][k]["M3"] for k in LESION_TYPES}
    s1a = [
        r["R_eff"]
        for r in out["part5"]["cases"]
        if r["sensor"].startswith("S1a") and r["contact"] == "K0"
    ]
    gap = out["part5"]["gap_change_cold_room_c"]
    basis = {
        "sourced": out["part6"]["sourced"]["LS7"]["holdout"]
        - out["part6"]["sourced"]["SK7"]["holdout"],
        "default": out["part6"]["default"]["LS7"]["per_seed"]["42"]["holdout"]
        - out["part6"]["default"]["SK7"]["per_seed"]["42"]["holdout"],
    }

    def item(value, holds):
        return {"value": value, "holds": bool(holds)}

    return {
        "P1_time_course_within_0.3": item(p1, p1 <= 0.3),
        "P2_split_node_within_20_percent": item(p2, all(abs(v) <= 0.2 for v in p2.values())),
        "P3_ratio_40mm_0.60_0.85_and_10mm_below_0.5": item(
            {f"{k:g}": v for k, v in ratio.items()},
            0.60 <= ratio[40.0] <= 0.85 and ratio[10.0] < 0.5,
        ),
        "P4_ulcer_40mm_reversed_and_larger": item(
            ulcer,
            ulcer["liner_socket"] < 0 and abs(ulcer["liner_socket"]) > abs(ulcer["interface"]),
        ),
        "P5_F55_le_0.06_F17_twice": item({"F55": f55, "F17": f17}, f55 <= 0.06 and f17 >= 2 * f55),
        "P6_printed_silver_within_5_percent": item(p6, p6 <= 0.05),
        "P7_B3_lowers_F26_by_10_percent": item(p7, all(v > 0.10 for v in p7.values())),
        "P8_E1_at_rest_not_walking": item(
            e["E1"], e["E1"]["rest_before"] <= LIMIT_SKIN < e["E1"]["walking"]
        ),
        "P9_E2_all_phases": item(e["E2"], all(v <= LIMIT_SKIN for v in e["E2"].values())),
        "P10_LS7_within_0.03_of_SK7": item(
            acc["LS7"] - acc["SK7"], acc["LS7"] >= acc["SK7"] - LIMIT_ACCURACY - TIE
        ),
        "P11_PR9_within_0.03_of_SK9": item(
            acc["PR9"] - acc["SK9"], abs(acc["PR9"] - acc["SK9"]) <= LIMIT_ACCURACY + TIE
        ),
        "P12_flux_correction": item(
            {"M2": m2, "M3_S1a": m3},
            all(v["pre_ulcer"] <= LIMIT_CONTRAST < v["ulcer"] for v in m2.values())
            and all(v > LIMIT_CONTRAST for v in m3.values()),
        ),
        "P13_S1a_R_eff_negative": item([min(s1a), max(s1a)], max(s1a) < 0),
        "P14_gap_0.5mm_cold_room": item(
            {k: [min(v.values()), max(v.values())] for k, v in gap.items()},
            all(-2.5 <= v <= -1.0 for v in gap["socket"].values())
            and all(0.0 < v < 1.0 for v in gap["liner"].values()),
        ),
        "P15_sourced_same_sign_or_small": item(
            basis,
            np.sign(basis["sourced"]) == np.sign(basis["default"])
            or all(abs(v) <= LIMIT_ACCURACY + TIE for v in basis.values()),
        ),
    }


def decisions(out: dict) -> dict:
    """The four decisions; a failed P1 or P2 withholds those that depend on it."""
    p1 = out["predictions"]["P1_time_course_within_0.3"]["holds"]
    p2 = out["predictions"]["P2_split_node_within_20_percent"]["holds"]
    return {
        "position": decide_position(out["holdout_mean"]) if p2 else "not taken (P2 failed)",
        "size": decide_size(out["part2"]["detection_probability"]),
        "film_build": decide_build(out["part2"]["films"]),
        "skin_temperature": (
            decide_temperature(out["part3"]) if p1 and p2 else "not taken (P1 or P2 failed)"
        ),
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
        help="check that the code runs: 4 subjects per condition, no numerical variants, "
        "no stop on a guard, no result value printed",
    )
    a = ap.parse_args()
    if a.smoke:
        a.n = 4  # the 6-fold evaluation needs enough subjects
    variants = () if a.smoke else ("grid", "depth", "width")

    t0 = time.time()
    out = {
        "settings": {
            "n_per_condition": a.n,
            "ambients": AMBIENTS,
            "humidities": HUMIDITIES,
            "benign_sd": BENIGN_SD,
            "cohort_seed": a.cohort_seed,
            "sensor_seeds": list(SEEDS),
            "sensor": dataclasses.asdict(PAIR),
            "films_mm": FILMS_MM,
            "builds": {k: {**v, "kt_w_per_k": conductance(k)} for k, v in BUILDS.items()},
            "substrates": {k: dataclasses.asdict(v) for k, v in SUBSTRATES.items()},
            "lesions_mm": LESIONS_MM,
            "placement_errors_mm": OFFSETS_MM,
            "contacts": CONTACTS,
            "muscle_depth_m": {"contrast": CONTRAST_DEPTHS, "R_eff": RESISTANCE_DEPTHS},
            "features": {k: v[0] for k, v in SETTINGS.items()},
            "model": "random forest, 200 trees, GroupKFold(6)",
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
        if not ok:
            print(f"GUARD FAILED: {name}", flush=True)
            if not a.smoke:
                dump()
                sys.exit(2)

    par = Parallel(n_jobs=a.jobs)

    # Guards of the two additions, and of the earlier studies
    details["unchanged_when_off"] = unchanged_when_off()
    check("unchanged_when_off", details["unchanged_when_off"]["ok"])
    runs, runs_s = par(delayed(simulate)(a.n, a.cohort_seed, b) for b in ("default", "sourced"))
    check("existing_channels_unchanged", channels_unchanged(runs))
    details["split_node_limits"] = split_node_limits(runs)
    check("split_node_limits", details["split_node_limits"]["ok"])
    jobs = [("D", SensorModel(), 42), *(("Z2", Z2, s) for s in SEEDS)]
    res = par(delayed(run_setting)(runs, model, "sensor_only", s, 0) for _, model, s in jobs)
    check("D_reproduces_v0_4_0", guard_d(res[0]))
    for (_, _, seed), r in zip(jobs[1:], res[1:], strict=True):
        check(f"Z2_reproduces_Z1_seed_{seed}", guard_z2(r, seed))
    st1 = json.loads(ST1_JSON.read_text(encoding="utf-8"))
    skin = par(
        delayed(solve_case)(key, inputs, s, label, kw, contact)
        for key, inputs in patch_inputs().items()
        if key.startswith("default/")
        for s in ("S1a", "S5")
        for label, kw in corners(s).items()
        for contact in ("K0", "K1")
    )
    details["st1"] = st1_difference(skin, st1["part1"]["cases"])
    check("st1_values", details["st1"]["ok"])
    stage("guards of earlier results done")
    dump()

    # Part 2, and the patch guards before anything is read from it
    properties = lesion_properties(runs)
    width = median_strip_width(runs)
    out["lesions"] = {"properties": properties, "median_strip_width_m": width}
    lesions = [(kind, p, mm) for kind, p in properties.items() for mm in LESIONS_MM]
    signals = par(
        delayed(signal_case)(liner, *lesion, "disc", variants)
        for liner in LINER_LIBRARY
        for lesion in lesions
    )
    strips = par(
        delayed(signal_case)(STANDARD, kind, p, width / MM, "strip", variants)
        for kind, p in properties.items()
    )
    stage("signals done")
    films = par(
        delayed(film_case)(size, build, *lesion, variants)
        for size in FILMS_MM
        for build in BUILDS
        for lesion in lesions
    )
    stage("films done")
    displaced = par(
        delayed(strip_case)(size, build, *lesion, variants)
        for size in FILMS_MM
        for build in ("B0", "B3")
        for lesion in lesions
    )
    stage("displaced films done")
    resistance = par(delayed(resistance_case)(*job, variants) for job in resistance_jobs())
    stage("contact cases done")
    cases = [(x, kind, s) for x in LINER_LIBRARY for kind in properties for s in SHAPES]
    whole = par(delayed(whole_lesion_error)(x, properties[kind], s) for x, kind, s in cases)

    contrasts = [*signals, *strips, *films, *displaced]
    everything = [*contrasts, *resistance]
    details["patch"] = {
        "undisturbed_c": max(c["guard_undisturbed_c"] for c in everything),
        "balance": max(c["guard_balance"] for c in everything),
        "whole_lesion_c": max(whole),
    }
    if not a.smoke:
        details["contrast_numerics"] = numerics_guard([x for c in contrasts for x in c["changes"]])
        details["resistance_numerics"] = numerics_guard(
            [x for c in resistance for x in c["changes"]]
        )
    for c in everything:
        del c["changes"]
    out["part2"] = {"signals": [*signals, *strips], "films": films, "displaced_strip": displaced}
    out["part5"] = {"cases": resistance, "gap_change_cold_room_c": gap_changes(resistance)}
    dump()
    check("patch_exact", all(v < 1e-3 for v in details["patch"].values()))
    if not a.smoke:
        for name in ("contrast_numerics", "resistance_numerics"):
            say(json.dumps({k: v for k, v in details[name].items() if k != "failures"}, indent=1))
            check(name, details[name]["ok"])

    # Part 1
    out["part1"] = {
        "time_course": par(
            delayed(time_course_error)(liner, t) for liner in LINER_LIBRARY for t in (10.0, 25.0)
        ),
        "split_node": {
            s["lesion"]: {
                "patch": s["mean"]["liner_socket"],
                "patch_centre": s["centre"]["liner_socket"],
                "split": split_node_contrast(properties[s["lesion"]], width),
                "shared": split_node_contrast(properties[s["lesion"]], width, nodes=1),
            }
            for s in strips
        },
    }
    say(json.dumps(out["part1"], indent=1))
    stage("model checks done")

    # Cohorts with the split node; Part 6
    split, split_s = simulate_split(par, runs), simulate_split(par, runs_s)
    jobs = [(name, seed) for name in SETTINGS for seed in SEEDS]
    res = par(delayed(classify)(split, *job) for job in jobs)
    extra = par(
        delayed(classify)(r, name, 42)
        for r, name in ((split_s, "SK7"), (split_s, "LS7"), (runs, "LS7"))
    )
    check("no_missing_feature", not any(r["missing"] for r in [*res, *extra]))
    acc = {}
    for (name, seed), r in zip(jobs, res, strict=True):
        acc.setdefault(name, {"per_seed": {}})["per_seed"][str(seed)] = r
        say(f"{name} seed {seed}: holdout {r['holdout']:.3f}  CV {r['group_cv_accuracy']:.3f}")
    for entry in acc.values():
        entry["summary"] = summary(entry["per_seed"])
    floor = detection_floor(acc["LS7"]["per_seed"])
    out["part6"] = {
        "default": acc,
        "sourced": {"SK7": extra[0], "LS7": extra[1]},
        "LS7_shared_node_seed_42": extra[2],
    }
    out["holdout_mean"] = {k: v["summary"]["holdout"]["mean"] for k, v in acc.items()}
    out["part2"]["detection_floor_c"] = floor
    out["part2"]["detection_probability"] = detection_table(signals, floor)
    stage("classification done")
    dump()

    # Parts 3 and 4
    out["part3"] = temperature_errors(par(delayed(temperature_table)(split, s) for s in SEEDS))
    tables = par(delayed(pair_table)(r, SEEDS) for r in (split, runs))
    out["part4"] = {k: part4(t, st1) for k, t in zip(("split", "shared"), tables, strict=True)}
    out["contrast_ratios"] = {"split": contrast_ratios(split), "shared": contrast_ratios(runs)}
    for name in ("part3", "part4", "contrast_ratios"):
        say(json.dumps(out[name], indent=1))

    out["predictions"] = predictions(out)
    out["decisions"] = decisions(out)
    out["runtime_s"] = time.time() - t0
    say(json.dumps({"holdout_mean": out["holdout_mean"], **out["decisions"]}, indent=1))
    for k, v in out["predictions"].items():
        say(f"{k}: {v['holds']}  {v['value']}")
    dump()
    stage("finished")


if __name__ == "__main__":
    main()

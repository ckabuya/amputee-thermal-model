"""The LS1 study script (roadmap 4.2, #98): settings, metrics and rules.

Hand-made values only. See docs/hypotheses/LS1_liner_socket_film.md.
"""

import copy
import dataclasses
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY
from amputee_thermal_model.data.sensors import SensorModel

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ls1_liner_socket_film.py"


@pytest.fixture(scope="module")
def ls1():
    spec = importlib.util.spec_from_file_location("ls1_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- settings ----------------------------------------------------------------


def test_settings_match_the_pre_registration(ls1):
    assert ls1.FILMS_MM == {"F2": 2.0, "F17": 17.1, "F26": 26.4, "F32": 32.0, "F55": 54.7}
    kt = {b: ls1.conductance(b) for b in ls1.SOLID}
    assert kt["B0"] == 0.0
    assert kt["B1"] == pytest.approx(1.6e-4, rel=0.02)
    assert kt["B2"] == pytest.approx(2.4e-4, rel=0.02)
    assert kt["B3"] == pytest.approx(4.3e-3, rel=0.01)
    assert (ls1.LESIONS_MM, ls1.OFFSETS_MM) == ((10.0, 20.0, 40.0), (0.0, 10.0, 20.0))
    assert ls1.CONTRAST_DEPTHS == (40e-3, 50e-3)  # amended
    assert ls1.RESISTANCE_DEPTHS == (40e-3, 50e-3)  # amended
    assert ls1.ST1_DEPTH == 20e-3
    assert ls1.SEEDS == (42, 43, 44)
    assert ls1.Z2 == SensorModel(zeroing_window_min=2.0)
    assert ls1.PAIR == dataclasses.replace(ls1.Z2, liner_socket_channels=True)
    assert (ls1.LIMIT_ACCURACY, ls1.LIMIT_CONTRAST, ls1.LIMIT_SKIN) == (0.03, 0.03, 0.8)
    assert len(ls1.SEVEN) == 7 and len(ls1.NINE) == 9
    assert {g for g, _ in ls1.CONTACTS.values()} == {0.0, 0.05e-3, 0.5e-3}


def test_builds(ls1):
    b = ls1.BUILDS
    assert len(b) == 1 + 3 * 5 + 2 * 4
    assert b["B2_f0.25"]["silver"] == (3.15e-6, pytest.approx(0.25 * 77))
    s = ls1.film("F17", "B1")
    assert [x.k for x in s.layers] == [19.0, 0.147]  # silver faces the liner
    assert s.thickness == pytest.approx(83.5e-6)
    assert s.footprint_m2 == pytest.approx(2.3e-4, rel=0.01)
    assert [x.k for x in ls1.film("F17", "B1_back").layers] == [0.147, 19.0]
    assert ls1.film("F2", "B3_25um").layers[1].thickness == pytest.approx(25e-6)


def test_every_contact_case_is_run(ls1):
    jobs = ls1.resistance_jobs()
    probes = [j for j in jobs if j[0].startswith("S")]
    assert len(probes) == (2 + 8) * 4 * 5
    assert len(jobs) - len(probes) == 5 * 4 * 2 * 5


# --- metrics -----------------------------------------------------------------


def test_resistances_are_those_of_the_pre_registration(ls1):
    r = ls1.resistances("silicone_standard", 20.0)
    # Rounded hand arithmetic there; the surface coefficient here is ST1's.
    np.testing.assert_allclose(r, (0.035, 0.023, 0.093), rtol=0.025)


def test_phases_and_trend(ls1):
    act = np.array([0, 0, 1, 1, 0, 0.0])
    assert ls1.phases(act).tolist() == [0, 0, 1, 1, 2, 2]
    t = np.linspace(0, 10, 11)
    d = ls1.change_over(t, 0.2 * t)
    np.testing.assert_allclose(d, 0.2 * np.minimum(t, 5.0))  # since the start at first


def test_fitted_estimate_is_trained_on_other_subjects(ls1):
    rng = np.random.default_rng(0)
    n = 60
    t = pd.DataFrame(rng.normal(size=(6 * n, 5)), columns=["E1", "ls", "room", "trend", "walking"])
    t["subject"] = np.repeat(list("abcdef"), n)
    t["phase"] = np.tile(np.arange(n) % 3, 6)
    t["true"] = 1.0 + 0.5 * t.E1 - 0.2 * t.room
    np.testing.assert_allclose(ls1.fitted_estimate(t), t["true"], atol=1e-9)
    # A subject with its own offset is not learned from itself.
    t.loc[t.subject == "a", "true"] += 10.0
    e = ls1.fitted_estimate(t) - t["true"]
    assert e[t.subject == "a"].mean() < -9.0
    out = ls1.temperature_errors([t])
    assert set(out["E1"]) == set(ls1.PHASES) and out["E2"]["walking"] > 0


def _pair(**kw):
    row = {"q_i": 100.0, "q_l": 90.0, "skin_i": 33.0, "skin_l": 33.4, "ls_i": 29.5, "ls_l": 30.25}
    row |= {f"e_{k}": 0.0 for k in ("skin_i", "skin_l", "ls_i", "ls_l")} | kw
    return pd.DataFrame([row])


def test_flux_correction(ls1):
    R0, R1, R_liner = 0.002, 0.004, 0.035
    before = ls1.pair_metrics(_pair(), R0, R1, R_liner, corrected=False)
    assert before["M2"][0] == pytest.approx(0.004 * 10)  # as in ST1
    assert before["M3"][0] == pytest.approx(max(abs(0.4 - 0.18), abs(0.2 - 0.36)))
    # q_hat = 100 and 90 here: with equal contact at R_nom only R - R_nom is left.
    e = ls1.contrast_error(_pair(), 0.003, 0.003, 0.003, R_liner)
    assert abs(e[0]) < 0.003 * 0.003 * 10 / R_liner + 1e-9
    # The sensors' own errors enter through the flux estimate only.
    noisy = _pair(e_ls_l=-0.35)
    change = ls1.contrast_error(noisy, 0.003, 0.003, 0.003, R_liner) - e
    assert change[0] == pytest.approx(0.003 * 0.35 / R_liner)
    plain = ls1.contrast_error(noisy, 0.003, 0.003, 0.0, R_liner)
    assert plain[0] == pytest.approx(0.03)


def test_detection_floor_and_table(ls1):
    per_seed = {"42": {"healthy_contrasts": [-0.1] * 50}, "43": {"healthy_contrasts": [0.02] * 50}}
    floor = ls1.detection_floor(per_seed)
    assert floor == pytest.approx(0.1)
    falling = (0.2 * (1 - ls1.DISTANCES / 20e-3)).tolist()
    signal = {"lesion": "pre_ulcer", "mm": 20.0, "film_readings": {"F2": falling}}
    row = ls1.detection_table([signal, {"lesion": "x"}], floor)["F2"]["pre_ulcer"]["20"]
    assert row["0"] == 1.0 and row["20"] == pytest.approx(0.25, abs=1e-3)


def test_numerics_guard(ls1):
    ok = ls1.changes(1.0, {"grid": 1.019, "depth": 0.99})
    near_zero = ls1.changes(1e-5, {"grid": 9e-4})  # below 0.001 °C
    g = ls1.numerics_guard([("a", ok), ("b", near_zero)])
    assert g["ok"] and g["n"] == 3
    g = ls1.numerics_guard([("a", ok), ("c", ls1.changes(1.0, {"depth": 1.021}))])
    assert not g["ok"] and [f["case"] for f in g["failures"]] == ["c"]
    # R_eff is judged by the change of the reading at 130 W/m².
    r = ls1.changes(1e-4, {"grid": 1.07e-4}, ls1.GUARD_FLUX)
    assert r["grid"]["c"] == pytest.approx(9.1e-4)


def test_st1_guard_catches_a_change(ls1):
    reference = json.loads(ls1.ST1_JSON.read_text(encoding="utf-8"))["part1"]["cases"]
    case = next(c for c in reference if c["type"] == "S1a" and c["contact"] == "K0")
    assert ls1.st1_difference([case], reference)["ok"]
    assert not ls1.st1_difference([{**case, "R_eff": 1.001 * case["R_eff"]}], reference)["ok"]


def test_lesion_medians_and_strip_width(ls1):
    def run(sid, condition, k, scale, dressing, alpha):
        p = SimpleNamespace(
            k_skin_loc=k, loc_perfusion_scale=scale, loc_gap_resistance=dressing,
            localized_fraction=alpha,
        )  # fmt: skip
        g = SimpleNamespace(r_skin_out=0.045)
        return None, SimpleNamespace(subject_id=sid, condition=condition, params=p, geometry=g)

    a = run("a", "pre_ulcer_hotspot", 0.40, 2.0, 0.0, 0.10)
    runs = [a, a, a]  # sessions of one subject count once
    runs += [run("b", "pre_ulcer_hotspot", 0.44, 4.0, 0.0, 0.20)]
    runs += [run("c", "ulcer_wound", 0.30, 2.0, 0.03, 0.15)]
    p = ls1.lesion_properties(runs)
    assert p["pre_ulcer"] == pytest.approx({"k_skin": 0.42, "perfusion_scale": 3.0, "dressing": 0})
    assert p["ulcer"]["dressing"] == 0.03
    assert ls1.median_strip_width(runs) == pytest.approx(2 * math.pi * 0.045 * 0.15)


# --- decisions ---------------------------------------------------------------


@pytest.mark.parametrize(
    "ls7, pr9, rule", [(0.47, 0.1, "D1"), (0.469, 0.52, "D2"), (0.469, 0.519, "D3")]
)
def test_position(ls1, ls7, pr9, rule):
    acc = {"SK7": 0.50, "LS7": ls7, "SK9": 0.55, "PR9": pr9}
    assert ls1.decide_position(acc) == rule


def test_size(ls1):
    def table(p):
        return {"pre_ulcer": {mm: {"0": 1.0, "10": p, "20": 0.0} for mm in ("10", "20", "40")}}

    good, bad = table(0.9), table(0.89)
    good["pre_ulcer"]["10"]["0"] = 0.0  # takes no part
    assert ls1.decide_size({"F2": good, "F17": bad}) == {"decision": "D1", "acceptable": ["F2"]}
    assert ls1.decide_size({"F2": bad, "F17": good}) == {"decision": "D2", "acceptable": ["F17"]}
    assert ls1.decide_size({"F2": bad, "F17": bad})["decision"] == "D3"


def _films(ls1, slope=0.0):
    """Contrast falling linearly with k·t, the same for every size and lesion."""
    return [
        {"film": s, "build": b, "lesion": k, "mm": mm, "contrast": 0.3 - slope * ls1.conductance(b)}
        for s in ls1.FILMS_MM
        for b in ls1.BUILDS
        for k in ls1.LESION_TYPES
        for mm in ls1.LESIONS_MM
    ]


def test_film_build(ls1):
    assert ls1.decide_build(_films(ls1, 0.0))["decision"] == "D1"
    d2 = ls1.decide_build(_films(ls1, 20.0))  # B3 loses 0.086 °C
    assert d2["decision"] == "D2"
    assert d2["limit_kt_w_per_k"] == pytest.approx(0.03 / 20.0, rel=1e-6)
    assert ls1.decide_build(_films(ls1, 200.0))["decision"] == "D3"


@pytest.mark.parametrize("e1, e2, rule", [(0.8, 0.1, "D1"), (0.81, 0.8, "D2"), (0.9, 0.9, "D3")])
def test_skin_temperature(ls1, e1, e2, rule):
    errors = {"E1": {"walking": e1, "rest": 0.1}, "E2": {"walking": e2, "rest": 0.1}}
    assert ls1.decide_temperature(errors) == rule


# --- predictions -------------------------------------------------------------


@pytest.fixture
def result(ls1):
    """A result in which every prediction holds."""

    def signal(kind, mm, interface, liner_socket):
        centre = {"interface": interface, "liner_mid": 0.0, "liner_socket": liner_socket}
        return {
            "liner": ls1.STANDARD, "shape": "disc", "lesion": kind, "mm": mm, "centre": centre
        }  # fmt: skip

    signals = [signal("pre_ulcer", mm, 0.4, r * 0.4) for mm, r in ((10, 0.4), (20, 0.6), (40, 0.7))]
    signals += [signal("ulcer", mm, 0.5, -0.9) for mm in ls1.LESIONS_MM]
    films = _films(ls1, 15.0)
    for c in films:
        if c["film"] == "F55":
            c["contrast"] *= 0.05 / 0.3
    per_seed = {"per_seed": {"42": {"holdout": 0.50}}}
    m = {k: {"M2": v, "M3": 0.1} for k, v in (("pre_ulcer", 0.01), ("ulcer", 0.05))}
    return {
        "part1": {
            "time_course": [{"max_abs_after_10min": 0.2}],
            "split_node": {k: {"split": 0.11, "patch": 0.1} for k in ls1.LESION_TYPES},
        },
        "part2": {
            "signals": signals,
            "films": films,
            "detection_probability": {
                s: {"pre_ulcer": {mm: {"0": 1.0, "10": 1.0} for mm in ("20", "40")}}
                for s in ls1.FILMS_MM
            },
        },
        "part3": {
            "E1": {"rest_before": 0.5, "walking": 0.9, "rest_after": 0.9},
            "E2": {"rest_before": 0.5, "walking": 0.6, "rest_after": 0.6},
        },
        "part4": {"split": {s: {"after": copy.deepcopy(m)} for s in ("S1a", "S5")}},
        "part5": {
            "cases": [{"sensor": "S1a k=1", "contact": "K0", "R_eff": -0.001}],
            "gap_change_cold_room_c": {"socket": {"F2 B0": -1.5}, "liner": {"F2 B0": 0.5}},
        },
        "part6": {
            "default": {"LS7": copy.deepcopy(per_seed), "SK7": copy.deepcopy(per_seed)},
            "sourced": {"LS7": {"holdout": 0.50}, "SK7": {"holdout": 0.51}},
        },
        "holdout_mean": {"SK7": 0.5, "LS7": 0.49, "SK9": 0.52, "PR9": 0.51},
    }


def test_every_prediction_can_hold(ls1, result):
    p = ls1.predictions(result)
    assert len(p) == 15 and all(v["holds"] is True for v in p.values()), {
        k: v for k, v in p.items() if not v["holds"]
    }
    json.dumps(p, default=float)


def _set(*path, value):
    def change(r):
        for k in path[:-1]:
            r = r[k]
        r[path[-1]] = value

    return change


def _contrast(film, build, value):
    def change(r):
        for c in r["part2"]["films"]:
            if c["film"] == film and c["build"] == build:
                c["contrast"] = value

    return change


@pytest.mark.parametrize(
    "number, change",
    [
        (1, _set("part1", "time_course", 0, "max_abs_after_10min", value=0.31)),
        (2, _set("part1", "split_node", "ulcer", "split", value=0.121)),
        (3, _set("part2", "signals", 0, "centre", "liner_socket", value=0.21)),
        (4, _set("part2", "signals", 5, "centre", "liner_socket", value=-0.4)),
        (5, _contrast("F55", "B0", 0.061)),
        (6, _contrast("F17", "B2", 0.28)),
        (7, _contrast("F26", "B3", 0.29)),
        (8, _set("part3", "E1", "walking", value=0.7)),
        (9, _set("part3", "E2", "rest_after", value=0.9)),
        (10, _set("holdout_mean", "LS7", value=0.46)),
        (11, _set("holdout_mean", "PR9", value=0.56)),
        (12, _set("part4", "split", "S5", "after", "pre_ulcer", "M2", value=0.04)),
        (13, _set("part5", "cases", 0, "R_eff", value=0.001)),
        (14, _set("part5", "gap_change_cold_room_c", "liner", "F2 B0", value=1.2)),
        (15, _set("part6", "sourced", "LS7", "holdout", value=0.40)),
    ],
)
def test_every_prediction_can_fail(ls1, result, number, change):
    change(result)
    failed = [k for k, v in ls1.predictions(result).items() if not v["holds"]]
    assert f"P{number}" in {k.split("_")[0] for k in failed}


def test_failed_checks_withhold_the_decisions(ls1, result):
    result["predictions"] = ls1.predictions(result)
    d = ls1.decisions(result)
    assert (d["position"], d["size"]["decision"], d["skin_temperature"]) == ("D1", "D1", "D2")
    result["predictions"]["P1_time_course_within_0.3"]["holds"] = False
    d = ls1.decisions(result)
    assert d["position"] == "D1" and d["skin_temperature"].startswith("not taken")
    result["predictions"]["P2_split_node_within_20_percent"]["holds"] = False
    d = ls1.decisions(result)
    assert d["position"].startswith("not taken") and d["film_build"]["decision"] in ("D1", "D2")


# --- one real case of each patch job, with generic lesions -------------------


def test_patch_jobs_return_what_the_guards_read(ls1):
    generic = {"k_skin": 0.40, "perfusion_scale": 1.5, "dressing": 0.0}
    s = ls1.signal_case(ls1.STANDARD, "pre_ulcer", generic, 14.0, names=("width",))
    f = ls1.film_case("F2", "B1", "pre_ulcer", generic, 14.0)
    d = ls1.strip_case("F2", "B0", "pre_ulcer", generic, 14.0)
    job = next(j for j in ls1.resistance_jobs() if j[0] == "F2 B0" and j[4] == "G05_socket")
    r = ls1.resistance_case(*job)
    for case in (s, f, d, r):
        assert case["guard_undisturbed_c"] < 1e-3 and case["guard_balance"] < 1e-3
    assert ls1.numerics_guard(s["changes"])["ok"]
    assert len(s["film_readings"]["F17"]) == len(ls1.DISTANCES)
    # A small film without silver reads the undisturbed field, in place or displaced.
    assert f["contrast"] == pytest.approx(s["film_readings"]["F2"][0], rel=0.05)
    for row in d["offsets"]:
        assert row["solved"] == pytest.approx(row["field_average"], abs=2e-3)
    assert ls1.whole_lesion_error("pelite_foam_fabric", generic, "disc") < 1e-3


def test_time_course_check_runs(ls1):
    e = ls1.time_course_error("silicone_standard", 25.0)
    assert e["max_abs"] >= e["max_abs_after_10min"] > 0
    assert set(LINER_LIBRARY) >= {e["liner"]}

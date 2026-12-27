"""The ST1 study script (roadmap 4.2, #91): sensor table, metrics and rules.

See docs/hypotheses/ST1_sensor_thermal_effect.md.
"""

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "st1_sensor_thermal_effect.py"


@pytest.fixture(scope="module")
def st1():
    spec = importlib.util.spec_from_file_location("st1_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_combination_of_bracket_ends_is_run(st1):
    n = {s: len(st1.corners(s)) for s in st1.TYPES}
    assert n == {"S1a": 2, "S1b": 2, "S2": 4, "S3": 16, "S4": 4, "S5": 8}


def test_sensor_table_matches_the_pre_registration(st1):
    def all_of(stype):
        return [st1.make_sensor(stype, kw) for kw in st1.corners(stype).values()]

    for stype, t in (("S1a", 0.8e-3), ("S1b", 2.03e-3), ("S2", 1.2e-3)):
        for s in all_of(stype):
            assert s.thickness == pytest.approx(t)
            assert s.width == pytest.approx(t)
            assert s.depth == pytest.approx(t / 2)
    assert all(s.footprint_m2 == pytest.approx(0.8e-3 * 9.5e-3) for s in all_of("S1a"))
    for s in all_of("S3"):  # junction on the skin, unheated tape outside
        assert s.depth == pytest.approx(s.layers[0].thickness / 2)
        assert s.footprint_m2 == pytest.approx(math.pi * s.layers[0].thickness ** 2 / 4)
        assert not s.layers[1].heated
    for s in all_of("S4"):  # carrier on the skin, element 0.10 mm into the IC
        assert s.depth == pytest.approx(s.layers[0].thickness + 0.10e-3)
        assert s.layers[1].k == 2.1 and not s.layers[0].heated
    assert {s.depth / s.thickness for s in all_of("S5")} == {0.0, 1.0}  # both faces


def test_error_metrics(st1):
    m = st1.error_metrics(0.002, -0.003, 0.01, np.array([100.0]), np.array([90.0]))
    assert m["M1"][0] == pytest.approx(0.3 + 0.01)
    assert m["M2"][0] == pytest.approx(0.03)
    assert m["M3"][0] == pytest.approx(max(abs(-0.27 - 0.2), abs(0.18 + 0.3)))
    # The same contact at both sites leaves only the contrast in flux.
    same = st1.error_metrics(0.002, 0.002, 0.0, np.array([100.0]), np.array([90.0]))
    assert same["M3"][0] == pytest.approx(same["M2"][0])


@pytest.mark.parametrize(
    "m1, m2, m3, rule, bias",
    [(0.15, 0.03, 0.03, "D1", False), (0.2, 0.03, 0.04, "D2", True), (0.1, 0.04, 0.0, "D3", False)],
)
def test_decision_rules(st1, m1, m2, m3, rule, bias):
    d = st1.decide({"M1": {"p95": m1}, "M2": {"p95": m2}, "M3": {"p95": m3}}, 100.0)
    assert d["decision"] == rule
    assert d["absolute_bias_must_be_stated"] is bias
    assert ("max_contact_spread_of_R_eff_m2K_W" in d) == (rule == "D2")
    if rule == "D2":
        assert d["max_contact_spread_of_R_eff_m2K_W"] == pytest.approx(3e-4)


def test_guard_references(st1):
    assert st1.REFERENCE_D == {"group_cv_accuracy": 0.518, "holdout": 0.448}
    assert st1.guard_d({"group_cv_accuracy": 0.5182, "holdout": 0.4479})
    assert not st1.guard_d({"group_cv_accuracy": 0.520, "holdout": 0.448})
    good = {"holdout": 0.5442708333333334, "group_cv_accuracy": 0.5807291666666666}
    assert not st1.guard_z2({**good, "liner_holdout_mean": 0.0, "healthy_mean_hotspot_sd_c": 0}, 42)


def test_patch_guards_catch_a_failure(st1):
    def case(depth, change_c):
        shape = {
            "guard_undisturbed_c": 0.0,
            "guard_balance": 0.0,
            "guard_grid_rel": 0.0,
            "guard_grid_rel_c": 0.0,
            "guard_depth_rel": depth,
            "guard_depth_rel_c": change_c,
        }
        shapes = dict.fromkeys(st1.SHAPES, shape)
        return {"patch": "p", "type": "S4", "corner": "c", "contact": "K0", "shapes": shapes}

    body = [{"case": "x", "rel_error": 0.001}]
    assert st1.patch_guards([case(0.019, 0.01)], body)["ok"]
    g = st1.patch_guards([case(0.0, 0.0), case(0.021, 0.0011)], body)
    assert not g["ok"] and len(g["guard_depth_rel"]["failures"]) == 2
    # Near a zero of R_eff the change in the reading decides, and it is listed.
    g = st1.patch_guards([case(0.5, 0.0009)], body)
    assert g["ok"] and len(g["guard_depth_rel"]["passed_on_absolute_change"]) == 2
    assert not st1.patch_guards([case(0.0, 0.0)], [{"case": "x", "rel_error": 0.006}])["ok"]


def test_metal_junctions_get_the_finer_grid(st1):
    kws = st1.corners("S3").values()
    cells = {kw["k"]: st1.grid_for(st1.make_sensor("S3", kw)).cells for kw in kws}
    assert cells == {0.15: 12, 23.0: 200}
    assert all(
        st1.grid_for(st1.make_sensor(s, kw)).cells == 12
        for s in st1.TYPES
        if s != "S3"
        for kw in st1.corners(s).values()
    )

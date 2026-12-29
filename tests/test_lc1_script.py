"""The LC1 study script: settings, steps, guards and decision rules on
hand-made values. See docs/hypotheses/LC1_lesion_contrast.md."""

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import lc1_lesion_contrast as lc1  # noqa: E402

LS1 = json.loads(lc1.LS1_JSON.read_text(encoding="utf-8"))
PROPS, MEDIAN = LS1["lesions"]["properties"], LS1["lesions"]["median_strip_width_m"]
KINDS = ("pre_ulcer", "ulcer")


def test_cases_match_the_pre_registration():
    cases = lc1.map_cases(PROPS, MEDIAN)
    assert len(cases) == 160 and len({c.label for c in cases}) == 160
    assert {c.info["mm"] for c in cases} == {23, 32, 41, 56, 71}
    assert {c.info["room"] for c in cases} == {10.0, 20.0, 25.0, 30.0}
    extra = lc1.extra_cases(PROPS, MEDIAN)
    groups = [c.info["group"] for c in extra]
    assert [groups.count(g) for g in ("strength", "walking", "sourced")] == [4, 2, 6]
    strengths = [(c.params.loc_perfusion_scale, c.params.loc_gap_resistance) for c in extra[:4]]
    assert [s[0] for s in strengths[:2]] == [2.0, 4.0]
    assert [s[1] for s in strengths[2:]] == [0.015, 0.045]
    assert lc1.SETTINGS["N0"] == {} and lc1.Z2.zeroing_window_min == 2.0
    assert (lc1.LIMIT_REL, lc1.LIMIT_C, lc1.LIMIT_SHARE) == (0.20, 0.03, 0.9)


def test_lumped_contrast_reproduces_ls1():
    for kind in KINDS:
        case = lc1.make_case("map", kind, PROPS[kind], 41, MEDIAN)
        node = LS1["part1"]["split_node"][kind]
        for setting, name in (("N0", "shared"), ("N1", "split")):
            got = lc1.lumped_contrast(case, setting)["liner_socket"]
            assert got == pytest.approx(node[name], rel=1e-6)


def test_patch_reproduces_ls1():
    strip = next(s for s in LS1["part2"]["signals"] if s["shape"] == "strip")
    got = lc1.patch_contrast(PROPS[strip["lesion"]], MEDIAN)["contrast"]
    for k, v in strip["mean"].items():
        assert got[k] == pytest.approx(v, rel=1e-6)


def test_steps_add_up_in_both_orders():
    s = lc1.steps(1.0, 1.5, 1.4, 1.9, 1.1, 1.7, 1.75)
    names = ("curvature", "mean", "tissue", "sideways", "layers")
    assert sum(s[k] for k in names) == pytest.approx(0.75)
    for order in ("tissue_first", "sideways_first"):
        assert sum(s[order].values()) == pytest.approx(1.7 - 1.4)
    assert s["tissue"] == pytest.approx(-0.25) and s["sideways"] == pytest.approx(0.55)


def test_acceptance_limit():
    assert lc1.passes(1.2, 1.0) and not lc1.passes(1.21, 1.0)
    assert lc1.passes(0.04, 0.01) and not lc1.passes(0.05, 0.01)
    assert lc1.passes(-0.8, -1.0) and not lc1.passes(0.5, -0.5)


def _cohort(fail=0, basis="default", setting="N1"):
    good = dict.fromkeys(lc1.POSITIONS, 1.0)
    out = []
    for kind in KINDS:
        for i in range(32):
            c = {"basis": basis, "lesion": kind, "ring": good}
            c |= dict.fromkeys(lc1.SETTINGS, good)
            if kind == "ulcer" and i < fail:
                c[setting] = dict.fromkeys(good, 2.0)
            out.append(c)
    return out


def test_acceptance_needs_29_of_32_for_each_lesion():
    assert lc1.acceptance(_cohort(3))["default"]["N1"]["liner"]["ok"]
    r = lc1.acceptance(_cohort(4))["default"]
    assert not r["N1"]["liner"]["ok"] and r["N1"]["liner"]["pre_ulcer"] == 1.0
    assert r["N0"]["liner"]["ok"]


def _step(tissue, sideways, layers, spread=0.0):
    return {
        "tissue": tissue,
        "sideways": sideways,
        "layers": layers,
        "tissue_first": {"tissue": tissue - spread, "sideways": sideways + spread},
        "sideways_first": {"tissue": tissue + spread, "sideways": sideways - spread},
    }


def test_cause_rules():
    r = lc1.decide_cause(_step(0.1, 0.8, 0.1))
    assert (r["decision"], r["main"], r["compensating"]) == ("C1", "sideways", [])
    # Not in both orders.
    assert lc1.decide_cause(_step(0.4, 0.55, 0.05, spread=0.1))["decision"] == "C2"
    r = lc1.decide_cause(_step(-0.4, 0.5, 0.0))
    assert r["main"] == "sideways" and r["compensating"] == [["tissue", "sideways"]]
    assert lc1.decide_cause(_step(0.1, 0.1, -0.8))["main"] == "layers"
    assert lc1.decide_cause(_step(-0.2, 0.8, 0.0))["compensating"] == []


def _accepted(**ok):
    return {
        b: {
            s: {k: {"ok": ok.get(s, False)} for k in lc1.POSITIONS} for s in lc1.SETTINGS
        }
        for b in ("default", "sourced")
    }  # fmt: skip


def test_correction_rules():
    free, tied = {"x": {"compensating": []}}, {"x": {"compensating": [["tissue", "sideways"]]}}
    f1 = _accepted(N0=True)
    f1["sourced"]["N0"]["liner_socket"]["ok"] = False  # known to be wrong; not judged
    assert lc1.decide_correction(f1, free)["decision"] == "F1"
    f1["sourced"]["N0"]["liner"]["ok"] = False
    assert lc1.decide_correction(f1, free)["decision"] == "F3"
    r = lc1.decide_correction(_accepted(N1=True, N2=True), tied)
    assert (r["decision"], r["proposed"]) == ("F2", "N1")
    r = lc1.decide_correction(_accepted(N2=True), free)
    assert (r["decision"], r["proposed"]) == ("F2", "N2")
    assert lc1.decide_correction(_accepted(N2=True), tied)["decision"] == "F3"


def test_study_rules():
    def acc(d):
        return {"sensor_only": {"N0": 0.5, "N1": 0.5, "N2": 0.5 + d}}

    assert lc1.decide_studies("F1", acc(0.1))["decision"] == "S1"
    assert lc1.decide_studies("F3", acc(-0.03))["decision"] == "S2"
    r = lc1.decide_studies("F3", acc(-0.031))
    assert r["decision"] == "S3" and r["rerun_ST1_contrast"]


def test_reference_rule():
    def case(v):
        x = dict.fromkeys(lc1.POSITIONS, v)
        return {k: {"patch": x, "ring_minus_no_lesion": dict.fromkeys(x, 1.0)} for k in KINDS}

    assert lc1.decide_reference(case(0.85))["decision"] == "R1"
    assert lc1.decide_reference(case(0.75))["decision"] == "R2"


def _result():
    """Made-up numbers with which every prediction holds."""

    def position(a, b, c):
        return dict(zip(lc1.POSITIONS, (a, b, c), strict=True))

    ring = position(1.0, 1.0, 1.0)
    rows = []
    for kind, top in (("pre_ulcer", 1.15), ("ulcer", 1.4)):
        for i, mm in enumerate(lc1.WIDTHS_MM):
            n1 = position(*[top - 0.05 * (i - 2)] * 3)
            rows.append(
                {"lesion": kind, "mm": mm, "liner": lc1.STANDARD, "room": lc1.ROOM,
                 "ring": ring, "N0": n1, "N1": n1, "N2": position(0.9, 0.9, 0.9)}
            )  # fmt: skip
    cause = {
        "mm": 41,
        "patch": position(0.45, 0.4, 0.3),
        "ring_minus_no_lesion": position(0.7, 0.6, 0.5),
        "patch_undisturbed_interface": 33.0,
        "ring_undisturbed_interface": 32.0,
        "steps": {k: _step(-0.2, 0.4, 0.05) for k in lc1.POSITIONS},
    }
    return {
        "part1": {"map": rows},
        "part2": [{**copy.deepcopy(cause), "lesion": k} for k in KINDS],
        "acceptance": {"default": {"N0": {"interface": {"ok": False}}}},
        "holdout_mean": {"sensor_only": {"N0": 0.518, "N1": 0.514, "N2": 0.50}},
    }


def _row(out, kind, mm=41):
    return next(c for c in out["part1"]["map"] if (c["lesion"], c["mm"]) == (kind, mm))


BREAK = {
    "P1": lambda o: o["part2"][0].update(ring_undisturbed_interface=32.8),
    "P2": lambda o: o["part2"][0]["ring_minus_no_lesion"].update(interface=0.5),
    "P3": lambda o: _row(o, "pre_ulcer")["N1"].update(liner=1.25),
    "P4": lambda o: _row(o, "ulcer")["N1"].update(liner=1.1),
    "P5": lambda o: o["part2"][0]["steps"]["interface"].update(tissue=0.1),
    "P6": lambda o: o["part2"][1]["steps"]["liner_socket"].update(layers=-0.5),
    "P7": lambda o: _row(o, "ulcer", 71)["N1"].update(interface=2.0),
    "P8": lambda o: _row(o, "pre_ulcer")["N2"].update(interface=1.01),
    "P9": lambda o: o["acceptance"]["default"]["N0"]["interface"].update(ok=True),
    "P10": lambda o: o["holdout_mean"]["sensor_only"].update(N2=0.45),
}


def test_every_prediction_can_hold():
    p = lc1.predictions(_result())
    assert len(p) == 10 and all(v["holds"] for v in p.values()), p


@pytest.mark.parametrize("name", BREAK)
def test_every_prediction_can_fail(name):
    out = _result()
    BREAK[name](out)
    p = lc1.predictions(out)
    assert not next(v["holds"] for k, v in p.items() if k.startswith(name + "_"))


def test_numerics_guard():
    ok = [{"at": "a", "c": 0.0005, "rel": 0.5}, {"at": "b", "c": 0.01, "rel": 0.01}]
    assert lc1.numerics_guard(ok)["ok"]
    r = lc1.numerics_guard([*ok, {"at": "c", "c": 0.002, "rel": 0.03}])
    assert not r["ok"] and [x["at"] for x in r["failures"]] == ["c"]


def test_one_real_case_and_one_real_decomposition():
    case = lc1.make_case("cause", "pre_ulcer", PROPS["pre_ulcer"], 23, MEDIAN)
    r = lc1.run_case(case, refine=False)
    assert r["guard"]["exact_c"] < 1e-3 and set(r["ring"]) == set(lc1.POSITIONS)
    c = lc1.cause_case(case, PROPS["pre_ulcer"], 0.023, refine=False)
    assert c["guard"]["sum_c"] < 1e-9
    assert c["variants"]["R"]["liner"] == r["ring"]["liner"]
    assert max(abs(v) for v in c["evaporation_changes_N1"].values()) < 0.01

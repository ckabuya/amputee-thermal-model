"""The MA1 study script (roadmap 4.2, #92): settings, metrics and rules.

Hand-made values only. See docs/hypotheses/MA1_motion_artefacts.md.
"""

import copy
import dataclasses
import importlib.util
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY
from amputee_thermal_model.data.sensors import SensorModel
from amputee_thermal_model.ml.classifier import ModelConfig
from amputee_thermal_model.ml.evaluation import domain_shift_test

SMALL = ModelConfig(model_type="rf", n_splits=6, n_estimators=10)  # same folds, quicker
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ma1_motion_artefacts.py"
DR = {
    f: {name: {"delta_R": r} for name in LINER_LIBRARY} for f, r in (("0.05", 0.001), ("0.5", 0.01))
}


@pytest.fixture(scope="module")
def ma1():
    spec = importlib.util.spec_from_file_location("ma1_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --- settings ----------------------------------------------------------------


def test_settings_match_the_pre_registration(ma1):
    z2 = SensorModel(zeroing_window_min=2.0)
    expected = {
        "N1": {"spike_probability": 0.05, "spike_sd": 0.5},
        "N2": {"spike_probability": 0.20, "spike_sd": 2.0},
        "L1": {"lift_resistance": 0.001},
        "L2": {"lift_resistance": 0.01},
        "LP1": {"lift_resistance": 0.001, "lift_persistent": True},
        "LP2": {"lift_resistance": 0.01, "lift_persistent": True},
        "M1": {"loss_probability": 0.05},
        "M2": {"loss_probability": 0.20},
        "M3": {"gap_min": 5.0},
        "M4": {"interface_failure": True},
    }
    expected["C1"] = {**expected["N1"], **expected["L1"], **expected["M1"]}
    expected["C2"] = {**expected["N2"], **expected["LP2"], **expected["M2"]}
    assert set(ma1.ARTEFACTS) == set(expected)
    for name, fields in expected.items():
        got = ma1.sensor_for(ma1.Z2, name, "silicone_standard", DR)
        assert got == dataclasses.replace(z2, **fields), name
    assert ma1.D == SensorModel() and ma1.Z2 == z2
    assert ma1.sensor_for(ma1.D, None, "silicone_standard", {}) == SensorModel()
    assert (ma1.LIMIT_COST, ma1.LIMIT_RHO, ma1.SEEDS) == (0.03, 0.33, (42, 43, 44))


def test_groups_leave_out_the_combinations(ma1):
    in_groups = [s for settings in ma1.GROUPS.values() for s in settings]
    assert sorted(in_groups) == sorted(set(ma1.ARTEFACTS) - {"C1", "C2"})
    assert len(ma1.SENSOR_FEATURES) == 7
    assert ma1.CLASSIFIER == ModelConfig(model_type="rf", n_splits=6, n_estimators=200)


# --- lift-off resistance -----------------------------------------------------


def test_lift_resistance_is_the_largest_difference_per_liner(ma1):
    def case(patch, stype, corner, contact, R):
        return {
            "patch": patch, "type": stype, "corner": corner, "contact": contact, "R_eff": R
        }  # fmt: skip

    a, b = "default/x", "sourced/x"
    cases = [
        case(a, "S1a", "k=1", "K0", 0.002),
        case(a, "S1a", "k=1", "K2_0.05mm", 0.003),
        case(a, "S1a", "k=1", "K2_0.5mm", 0.010),
        case(a, "S5", "t=1", "K0", -0.001),
        case(a, "S5", "t=1", "K2_0.05mm", 0.001),
        case(a, "S5", "t=1", "K2_0.5mm", 0.006),
        case(b, "S5", "t=1", "K0", 0.0),
        case(b, "S5", "t=1", "K2_0.5mm", 0.004),
    ]
    out = ma1.lift_resistances(cases)
    assert out["default"]["0.05"]["x"] == {"delta_R": pytest.approx(0.002), "at": "S5 t=1"}
    assert out["default"]["0.5"]["x"] == {"delta_R": pytest.approx(0.008), "at": "S1a k=1"}
    assert out["sourced"]["0.5"]["x"]["delta_R"] == pytest.approx(0.004)


def test_st1_values_are_reproduced_and_a_change_is_caught(ma1):
    """One real corner against the committed ST1 file, both contacts."""
    reference = json.loads(ma1.ST1_JSON.read_text(encoding="utf-8"))["part1"]["cases"]
    key, inp = "default/silicone_standard", ma1.patch_inputs()["default/silicone_standard"]
    label, kw = next(iter(ma1.corners("S1a").items()))
    cases = [
        {**ma1.solve_case(key, inp, "S1a", label, kw, contact), "contact": name}
        for name, contact in (("K0", "K0"), ("K2_0.05mm", "K2"))
    ]
    got = ma1.st1_differences(cases, reference)
    assert got["ok"] and got["n"] == 2
    cases[1]["R_eff"] *= 1.001
    assert not ma1.st1_differences(cases, reference)["ok"]


# --- metrics -----------------------------------------------------------------


def _table(seed=0, n_subjects=12):
    rng = np.random.default_rng(seed)
    rows = [
        {
            "subject_id": f"s{i}",
            "condition": ("a", "b")[i % 2],
            "t_ambient_c": t,
            "rh": rh,
            "x": (i % 2) + rng.normal(0, 0.8),
            "z": rng.normal(),
        }
        for i in range(n_subjects)
        for t in (10.0, 20.0, 30.0)
        for rh in (0.4, 0.8)
    ]
    return pd.DataFrame(rows)


def test_shifted_holdout_uses_the_folds_of_the_matched_one(ma1):
    df = _table()
    with joblib.parallel_backend("threading"):  # no worker processes for a tiny table
        matched = domain_shift_test(df, ["x", "z"], model_config=SMALL)["test_accuracy"].mean()
    assert 0.5 < matched < 1.0
    assert ma1.shifted_holdout(df, df, ["x", "z"], SMALL) == pytest.approx(matched, abs=1e-12)


def test_shifted_holdout_tests_on_the_second_table(ma1):
    clean = _table()
    clean["x"] = (clean.condition == "b").astype(float)
    swapped = clean.assign(x=1.0 - clean.x)
    assert ma1.shifted_holdout(clean, clean, ["x"], SMALL) == 1.0
    assert ma1.shifted_holdout(clean, swapped, ["x"], SMALL) == 0.0
    with pytest.raises(ValueError, match="different sessions"):
        ma1.shifted_holdout(clean, clean.iloc[::-1], ["x"])


def test_disturbance_ratio(ma1):
    clean = pd.DataFrame({"condition": list("aabb"), "x": [0.0, 2.0, 10.0, 14.0]})
    sd = ma1.within_sd(clean, ["x"])
    assert sd["x"] == pytest.approx(np.sqrt((2.0 + 8.0) / 2))  # condition means removed
    moved = clean.assign(x=clean.x + [1.0, -1.0, 1.0, -1.0])
    assert ma1.disturbance(moved, clean, sd, ["x"])["x"] == pytest.approx(1 / np.sqrt(5))
    assert ma1.disturbance(clean, clean, sd, ["x"])["x"] == 0.0


def test_missing_features_are_found(ma1):
    df = pd.DataFrame({c: [1.0, 2.0] for c in [*ma1.COLS, *ma1.OTHER_FEATURES]})
    assert ma1.missing_features(df) == []
    df.loc[1, "rec_slope_c_per_min"] = np.nan
    assert ma1.missing_features(df) == ["rec_slope_c_per_min"]


# --- decision and predictions ------------------------------------------------


def _costs(ma1, **changes):
    """Costs of 0.01 everywhere; ``changes`` maps setting to (standard, robust)."""
    return {
        p: {
            s: dict.fromkeys(("matched", "shifted", "counts"), changes.get(s, (0.01, 0.01))[i])
            for s in ma1.ARTEFACTS
        }
        for i, p in enumerate(ma1.PROCESSINGS)
    }


def test_the_larger_cost_counts(ma1):
    c = ma1.cost(0.5, 0.48, 0.45)
    assert c == {k: pytest.approx(v) for k, v in
                 (("matched", 0.02), ("shifted", 0.05), ("counts", 0.05))}  # fmt: skip


def test_decision_rules(ma1):
    costs = _costs(ma1, N2=(0.06, 0.03), LP2=(0.10, 0.08), M2=(0.03, 0.05), C2=(0.3, 0.3))
    out = ma1.decide(costs, 0.0)
    assert {g: d["decision"] for g, d in out.items()} == {
        "spikes": "D2",
        "lift_off": "D3",
        "missing_samples": "D1",  # exactly at the limit, and standard decides
        "sensor_failure": "D1",
    }
    assert out["lift_off"]["fails"] == {"standard": ["LP2"], "robust": ["LP2"]}
    assert out["spikes"]["passes"]["standard"] == ["N1"]
    # Robust processing that costs too much on clean data is not recommended.
    worse = ma1.decide(costs, 0.031)
    assert worse["spikes"]["decision"] == "D3" and worse["missing_samples"]["decision"] == "D1"


def test_robust_features_must_pass_every_setting(ma1):
    rho = {
        p: {s: dict.fromkeys(ma1.SENSOR_FEATURES, 0.1) for s in ma1.ARTEFACTS}
        for p in ma1.PROCESSINGS
    }
    rho["standard"]["LP2"]["delta_total_c"] = 0.34
    rho["standard"]["L1"]["rec_slope_c_per_min"] = 0.33
    out = ma1.robust_features(rho)
    assert set(ma1.SENSOR_FEATURES) - set(out["lift_off"]["standard"]) == {"delta_total_c"}
    assert out["lift_off"]["robust"] == out["spikes"]["standard"] == ma1.SENSOR_FEATURES


def _prediction_input(ma1):
    """Values for which all eleven predictions hold."""
    costs = _costs(ma1, N2=(0.06, 0.03), LP2=(0.10, 0.08), M4=(0.05, 0.02), C2=(0.20, 0.1))
    rho = {"standard": {s: dict.fromkeys(ma1.SENSOR_FEATURES, 0.1) for s in ma1.ARTEFACTS}}
    for s in ("N2", "L2"):
        rho["standard"][s]["hotspot_diff_walk_change"] = 2.0
    rho["standard"]["LP2"]["mean_hotspot_diff_c"] = 0.8
    return {
        "costs": costs,
        "rho": rho,
        "unzeroed": {"D": 0.45, "C2": 0.40},
        "sourced": {"Z2": 0.55, "C2": 0.45},
        "default_42": {"Z2": 0.54, "C2": 0.34},
    }


def test_predictions_hold_on_values_made_to_fit(ma1):
    out = ma1.predictions(**_prediction_input(ma1))
    assert [k.split("_")[0] for k in out] == [f"P{i}" for i in range(1, 12)]
    assert all(p["holds"] for p in out.values()), {k for k, p in out.items() if not p["holds"]}


@pytest.mark.parametrize(
    "number, path, value",
    [
        (1, ("costs", "standard", "M2", "counts"), 0.021),
        (2, ("costs", "standard", "M3", "counts"), 0.031),
        (3, ("costs", "standard", "N1", "counts"), 0.021),
        (3, ("costs", "robust", "N2", "counts"), 0.031),
        (4, ("costs", "standard", "LP1", "counts"), 0.031),
        (5, ("costs", "standard", "LP2", "counts"), 0.05),
        (5, ("costs", "robust", "LP2", "counts"), 0.05),
        (6, ("rho", "standard", "L2", "delta_total_c"), 3.0),
        (7, ("rho", "standard", "N2", "mean_hotspot_diff_c"), 0.34),
        (7, ("rho", "standard", "LP2", "mean_hotspot_diff_c"), 0.33),
        (8, ("costs", "standard", "M4", "counts"), 0.03),
        (9, ("costs", "standard", "L2", "shifted"), 0.0),
        (10, ("unzeroed", "C2"), 0.25),
        (11, ("sourced", "C2"), 0.46),
        (11, ("sourced", "C2"), 0.75),
    ],
)
def test_each_prediction_can_fail(ma1, number, path, value):
    args = copy.deepcopy(_prediction_input(ma1))
    target = args
    for k in path[:-1]:
        target = target[k]
    target[path[-1]] = value
    failed = {k.split("_")[0] for k, p in ma1.predictions(**args).items() if not p["holds"]}
    assert failed == {f"P{number}"}

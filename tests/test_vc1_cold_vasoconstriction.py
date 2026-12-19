"""VC1: cell gains follow the pre-registration and the ledger, R0 equals the SB1
baseline, and the reflex course matches the pre-registered arithmetic."""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from amputee_thermal_model.validation import calibration as cal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
_spec = importlib.util.spec_from_file_location(
    "vc1_cold_vasoconstriction", ROOT / "scripts" / "vc1_cold_vasoconstriction.py"
)
vc1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vc1)

SB1_METRICS = ROOT / "docs" / "changes" / "metrics" / "sb1_skin_buffering.json"


def test_gains_match_preregistration_and_ledger():
    gains = {name: g for name, g, _, _ in vc1.CELLS}
    assert gains == {"R0": 0.0, "RL": 0.125, "RC": 0.181, "RH": 0.205, "RG": 0.25, "RJ": 0.181}
    # RG: RC with a 28 °C reference, 0.181 * 18 / 13, rounded as pre-registered.
    assert gains["RG"] == pytest.approx(0.181 * 18 / 13, abs=0.001)
    with open(ROOT / "docs" / "parameters.csv", encoding="utf-8") as fh:
        row = next(r for r in csv.DictReader(fh) if r["id"] == "skin_reflex_gain_per_c")
    assert float(row["lit_value"]) == gains["RC"]
    assert float(row["lit_low"]) == gains["RL"]
    assert float(row["lit_high"]) == gains["RH"]
    assert dict(vc1.CELLS[-1][2]) == {"skin_exercise_factor": 1.4}  # W1 sourced E


def test_reflex_course_matches_preregistered_arithmetic():
    # "r = 0.50, 0.36 and 0.20" at 10, 20 and 35 min for the central gain.
    rc = vc1.reflex_course(0.181)
    assert rc["10_min"] == pytest.approx(0.50, abs=0.005)
    assert rc["20_min"] == pytest.approx(0.36, abs=0.005)
    assert rc["35_min"] == pytest.approx(0.20, abs=0.005)
    assert vc1.reflex_course(0.0) == {"10_min": 1.0, "20_min": 1.0, "35_min": 1.0}


def _chi2_with_current_sds(ref):
    """χ² of a committed reference row, re-weighted with the registry's current SDs.

    The model values are pinned; χ² depends on the SDs, which changed when the
    Peery SDs were derived from the paper's Table 2 (#74).
    """
    sd = {(o.study, o.key): o.sd for o in cal.OBSERVATIONS}
    return sum(
        ((o["model"] - o["measured"]) / sd[(o["study"], o["key"])]) ** 2
        for o in ref["observations"]
    )


def test_r0_equals_sb1_baseline(monkeypatch):
    monkeypatch.chdir(ROOT)
    ref = json.loads(SB1_METRICS.read_text(encoding="utf-8"))["rows"][0]
    assert ref["cell"] == "baseline"
    r = vc1.run_cell("R0", 0.0, {}, False)
    assert r["chi2"] == pytest.approx(_chi2_with_current_sds(ref), abs=1e-6)
    want = {(o["study"], o["key"]): o["model"] for o in ref["observations"]}
    for o in r["observations"]:
        assert o["model"] == pytest.approx(want[(o["study"], o["key"])], abs=1e-6)
    assert r["rest1_10c"] == pytest.approx(ref["rest1_10c"], abs=1e-9)
    assert r["shape_10c"] == pytest.approx(ref["shape_10c"], abs=1e-9)

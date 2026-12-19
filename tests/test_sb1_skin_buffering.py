"""SB1: lever values follow the ledger's sourced ranges, the baseline reproduces
the W1 re-run, the trajectory's final rest equals the calibration's G2 value,
and every patched module state is restored."""

import csv
import importlib.util
import json
from pathlib import Path

import pytest

from amputee_thermal_model.core import parameters as par
from amputee_thermal_model.validation import calibration as cal

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sb1_skin_buffering", ROOT / "scripts" / "sb1_skin_buffering.py"
)
sb1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb1)

W1_RERUN = ROOT / "docs" / "changes" / "metrics" / "rerun_s1" / "w1_walking_heat_path.json"


def _ledger() -> dict[str, dict]:
    with open(ROOT / "docs" / "parameters.csv", encoding="utf-8") as fh:
        return {row["id"]: row for row in csv.DictReader(fh)}


def test_levers_are_upper_ends_of_ledger_ranges():
    led = _ledger()
    assert sb1.F1_PERFUSION["perfusion_skin"] == pytest.approx(
        float(led["perfusion_skin"]["lit_high"])
    )
    assert sb1.F1_PERFUSION["perfusion_fat"] == pytest.approx(
        float(led["perfusion_fat"]["lit_high"])
    )
    assert sb1.F2_CONDUCTION["skin"] == pytest.approx(float(led["skin_k"]["lit_high"]))
    assert sb1.F2_CONDUCTION["fat"] == pytest.approx(float(led["fat_k"]["lit_high"]))
    assert sb1.F3_LINER_K == pytest.approx(float(led["liner_pelite_foam_fabric_k"]["lit_low"]))


def test_targets_match_mathur_derivation():
    ses = json.loads(
        (ROOT / "docs" / "changes" / "metrics" / "mathur_2016_targets.json").read_text(
            encoding="utf-8"
        )
    )["sessions"]
    for amb in (10, 25):
        mean = (ses[f"s1_{amb}c"]["rest_change_c"] + ses[f"s2_{amb}c"]["rest_change_c"]) / 2
        # Pre-registered to two decimals (25 °C: 0.445 -> 0.45).
        assert sb1.TARGETS[f"rest1_{amb}c"][0] == pytest.approx(mean, abs=0.006)


def test_levers_restore_module_state():
    mats = dict(par.MATERIAL_PROPERTIES)
    subj1 = cal.MATHUR_PROSTHESIS[1]
    with sb1.levers(True, True, True):
        assert par.MATERIAL_PROPERTIES["skin"].k == sb1.F2_CONDUCTION["skin"]
        assert par.MATERIAL_PROPERTIES["fat"].k == sb1.F2_CONDUCTION["fat"]
        assert cal.MATHUR_PROSTHESIS[1][0].k == sb1.F3_LINER_K
        assert cal.MATHUR_PROSTHESIS[2][0].k == pytest.approx(0.085)  # Pe-lite unchanged
    assert dict(par.MATERIAL_PROPERTIES) == mats
    assert cal.MATHUR_PROSTHESIS[1] is subj1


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


def test_baseline_reproduces_w1_rerun(monkeypatch):
    monkeypatch.chdir(ROOT)
    ref = json.loads(W1_RERUN.read_text(encoding="utf-8"))["rows"][0]
    r = sb1.run_cell("baseline", False, False, False)
    assert r["chi2"] == pytest.approx(_chi2_with_current_sds(ref), abs=1e-6)
    want = {(o["study"], o["key"]): o["model"] for o in ref["observations"]}
    for o in r["observations"]:
        assert o["model"] == pytest.approx(want[(o["study"], o["key"])], abs=1e-6)
    g2 = sb1.obs(r, "recovery_change_10c")["model"]
    assert r["rest2_10c_trajectory"] == pytest.approx(g2, abs=1e-6)
    assert r["rest1_10c"] == pytest.approx(-0.907, abs=0.005)  # quoted in the pre-registration

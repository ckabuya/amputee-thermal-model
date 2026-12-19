"""SK1: sock resistances follow the pre-registered sources, the participant
average is exact, the no-sock cell reproduces the W1 re-run, and the Klute
study model is restored afterwards."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from amputee_thermal_model.validation import calibration as cal

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sk1_sock_layer", ROOT / "scripts" / "sk1_sock_layer.py"
)
sk1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sk1)

W1_RERUN = ROOT / "docs" / "changes" / "metrics" / "rerun_s1" / "w1_walking_heat_path.json"


def test_klute_table1_ply():
    # Klute et al. 2014, Table 1: eight of nine wore socks; participant 5 none.
    assert sk1.KLUTE_PLY == (6, 5, 3, 3, 0, 3, 1, 10, 1)
    assert sum(p > 0 for p in sk1.KLUTE_PLY) == 8


def test_thickness_and_stacks():
    used = sk1.THICKNESS_MM["used"]
    assert sk1.sock_thickness_mm(0, used) == 0.0
    assert sk1.sock_thickness_mm(3, used) == 0.9
    assert sk1.sock_thickness_mm(6, used) == pytest.approx(1.2 + 0.5)  # 5 + 1
    assert sk1.sock_thickness_mm(10, used) == pytest.approx(2.4)  # 5 + 5
    # New thick socks are thicker than used ones, which are thicker than thin.
    for ply in (1, 3, 5):
        t = [sk1.THICKNESS_MM[s][ply] for s in ("thin_new", "used", "thick_new")]
        assert t == sorted(t)


def test_resistance_table():
    R = sk1.resistances(*sk1.CENTRAL)
    assert R[4] == 0.0
    assert np.mean(R) == pytest.approx(0.0167, abs=1e-4)
    corner = sk1.resistances(*sk1.CORNER)
    assert max(corner) == pytest.approx(3.0e-3 / 0.026)
    assert np.mean(corner) == pytest.approx(0.0500, abs=1e-4)
    # Still air is the floor of k: no cell is more resistive than the corner.
    for ts in sk1.THICKNESS_MM:
        for kl in sk1.K_LEVELS:
            assert max(sk1.resistances(ts, kl)) <= max(corner) + 1e-12


def test_participant_average_is_exact():
    calls = []

    def fake(params, liner_k_scale=1.0):
        calls.append(params.interface_gap_resistance)
        return {"x": params.interface_gap_resistance}

    R = sk1.resistances(*sk1.CORNER)
    out = sk1.klute_with_socks(R, fake)(cal._params({}, "klute_2014"))
    assert out["x"] == pytest.approx(np.mean(R))
    assert len(calls) == len(set(round(r, 12) for r in R))  # duplicates simulated once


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


def test_baseline_reproduces_w1_rerun_and_restores_state(monkeypatch):
    monkeypatch.chdir(ROOT)
    ref = json.loads(W1_RERUN.read_text(encoding="utf-8"))["rows"][0]
    orig = cal.STUDY_MODELS["klute_2014"]
    r = sk1.run_cell("baseline", None)
    assert r["chi2"] == pytest.approx(_chi2_with_current_sds(ref), abs=1e-6)
    want = {(o["study"], o["key"]): o["model"] for o in ref["observations"]}
    for o in r["observations"]:
        assert o["model"] == pytest.approx(want[(o["study"], o["key"])], abs=1e-6)
    sk1.run_cell("sock", sk1.resistances(*sk1.CENTRAL))
    assert cal.STUDY_MODELS["klute_2014"] is orig

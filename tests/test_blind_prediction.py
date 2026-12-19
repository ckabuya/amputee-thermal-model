"""Blind prediction pipeline (roadmap 3.3, docs/blind_prediction.md).

Synthetic "measurements" made from the frozen prediction test the scoring: the
model's own trace with small noise must pass; an offset must fail the level and
be classed outside the reach; a reversed trend must fail with a wrong sign. The
record must be sealed: any change to it stops the scoring.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner

from amputee_thermal_model.cli.main import cli
from amputee_thermal_model.validation import acceptance as acc
from amputee_thermal_model.validation import blind

ROOT = Path(__file__).resolve().parents[1]

DESC = {
    "name": "test_article",
    "params": {"t_ambient": 23.0, "rh": 0.5},
    "liner": "silicone_standard",
    "initial_state": "donning",
    "protocol": [
        {"phase": "rest", "minutes": 8, "activity": 0},
        {"phase": "active", "minutes": 10, "activity": 1},
        {"phase": "rest", "minutes": 12, "activity": 0},
    ],
    "t_step_s": 20,
    "uncertain": [{"target": "params.t_ambient", "sd": 0.3}],
    "n_envelope": 8,
    "seed": 2,
    "u_sensor_c": 0.05,
}


@pytest.fixture(scope="module")
def record_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("blind") / "pred"
    mp = pytest.MonkeyPatch()
    mp.setattr(blind, "git_commit", lambda: {"commit": "abc123", "dirty": False})
    blind.freeze(DESC, out)
    mp.undo()
    return out


def _measured(record_dir, offset=0.0, flip_active=False, repeats=3, sensors=2, dt_s=10.0,
              noise=0.02, seed=0):  # fmt: skip
    tr = pd.read_csv(record_dir / "traces.csv")
    rec = json.loads((record_dir / "prediction.json").read_text(encoding="utf-8"))
    pre = rec["donning"]["pre_donning_c"]
    rng = np.random.default_rng(seed)
    rows = []
    for r in range(repeats):
        for s in range(sensors):
            t = np.arange(-2.0, 30.0 + 1e-9, dt_s / 60.0)
            y = np.interp(t, tr["time_min"], tr["central_c"])
            y[t < 0] = pre
            if flip_active:
                m = (t >= 8) & (t <= 18)
                y[m] = y[m][0] - (y[m] - y[m][0])  # mirror the active-phase response
                y[t > 18] = y[m][-1]
            y = y + offset + rng.normal(0, noise, len(t))
            rows += [
                {"time_min": a, "repeat": f"r{r}", "sensor": f"s{s}", "temperature_c": b}
                for a, b in zip(t, y, strict=True)
            ]
    return pd.DataFrame(rows)


def _row(report, phase_prefix, cid):
    return next(
        r
        for r in report["results"]
        if r["phase"].startswith(phase_prefix) and r["observable"] == cid
    )


# --- observables -----------------------------------------------------------------


def test_observables_of_a_linear_and_an_exponential_series():
    phases = blind._phases({"protocol": [
        {"phase": "a", "minutes": 10, "activity": 0},
        {"phase": "b", "minutes": 30, "activity": 1},
    ]})  # fmt: skip
    t = np.arange(0, 40.0001, 1 / 6)
    y = np.where(t <= 10, 30.0 + 0.1 * t, 0.0)
    tau = 6.0
    later = t >= 10
    y[later] = 35.0 + (31.0 - 35.0) * np.exp(-(t[later] - 10) / tau)
    obs = blind.phase_observables(t, y, phases)
    assert obs[0]["O3"] == pytest.approx(0.1, abs=1e-9)
    assert obs[0]["O1"] == pytest.approx(30.5, abs=1e-6)
    # Last-minute mean minus first-minute mean: 0.1 * (10 - 1).
    assert obs[0]["O2"] == pytest.approx(0.9, abs=1e-6)
    assert obs[1]["O6"] == pytest.approx(tau, rel=1e-3)
    assert obs[1]["O6_fit_ok"]


def test_shape_rmse_ignores_an_offset():
    phases = blind._phases({"protocol": [
        {"phase": "a", "minutes": 5, "activity": 0},
        {"phase": "b", "minutes": 5, "activity": 1},
    ]})  # fmt: skip
    t = np.linspace(0, 10, 121)
    y = 30 + np.sin(t)
    out = blind.shape_rmse(t, y + 2.0, t, y, phases)
    assert out[0] == pytest.approx(0.0, abs=1e-12) and out[1] == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize(
    "change, message",
    [
        ({"uncertain": [{"target": "params.no_such", "sd": 1}]}, "unknown uncertain target"),
        ({"uncertain": [{"target": "liner.k", "sd": 1, "low": 2, "high": 1}]}, "low > high"),
        ({"params": {"no_such": 1}}, "invalid description"),
        ({"protocol": []}, "invalid description"),
        ({"signal": "core"}, "invalid description"),
        ({"initial_state": "warm"}, "invalid description"),
    ],
)
def test_invalid_descriptions(change, message):
    with pytest.raises(blind.BlindError, match=message):
        blind.resolve_description({**DESC, **change})


# --- freeze ----------------------------------------------------------------------


def test_record_is_complete_and_sealed(record_dir):
    rec = blind.load_record(record_dir)
    assert rec["protocol"]["version"] == acc.PROTOCOL_VERSION
    assert rec["model"]["commit"] == "abc123"
    assert rec["description_sha256"] == blind.description_hash(rec["description"])
    assert rec["initial_state"] == "donning"
    assert [p["phase"]["phase"] for p in rec["phases"]] == ["rest", "active", "rest"]
    for p in rec["phases"]:
        for cid in ("O1", "O2", "O3", "O4"):
            o = p["observables"][cid]
            assert o["low"] <= o["high"] and o["u_model"] >= 0
    assert rec["donning"]["predicted"] is not None
    statuses = {r["parameter"]: r["status"] for r in rec["parameters"]}
    assert statuses["params.t_ambient"] == "experiment"
    assert statuses["params.perfusion_scale"] in {"sourced", "calibrated", "assumed", "input"}
    assert statuses["liner.k"] == "library"


def test_freeze_never_overwrites(record_dir):
    with pytest.raises(blind.BlindError, match="never overwritten"):
        blind.freeze(DESC, record_dir, allow_dirty=True)


def test_freeze_refuses_a_dirty_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(blind, "git_commit", lambda: {"commit": "abc", "dirty": True})
    with pytest.raises(blind.BlindError, match="uncommitted"):
        blind.freeze(DESC, tmp_path / "x")
    assert not (tmp_path / "x").exists()


def test_a_changed_record_is_refused(record_dir, tmp_path):
    import shutil

    copy = tmp_path / "copy"
    shutil.copytree(record_dir, copy)
    rec = json.loads((copy / "prediction.json").read_text(encoding="utf-8"))
    rec["phases"][0]["observables"]["O1"]["predicted"] += 0.5
    (copy / "prediction.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    with pytest.raises(blind.BlindError, match="does not match the manifest"):
        blind.score(copy, _measured(record_dir))


def test_a_record_from_another_protocol_version_is_refused(record_dir, monkeypatch):
    monkeypatch.setattr(acc, "PROTOCOL_VERSION", "9.9")
    with pytest.raises(blind.BlindError, match="protocol"):
        blind.load_record(record_dir)


# --- score -----------------------------------------------------------------------


def test_the_models_own_trace_passes(record_dir, tmp_path):
    report = blind.score(record_dir, _measured(record_dir), tmp_path / "rep")
    assert report["counts"]["fail"] == 0
    for prefix in ("1", "2", "3"):
        for cid in ("O1", "O2", "O4"):
            assert _row(report, prefix, cid)["verdict"] == "pass", (prefix, cid)
    assert _row(report, "donning", "O5")["verdict"] == "pass"
    assert (tmp_path / "rep" / "report.json").exists()
    md = (tmp_path / "rep" / "report.md").read_text(encoding="utf-8")
    assert "No combined score" in md and "## Record manifest" in md


def test_an_offset_fails_the_level_only(record_dir):
    report = blind.score(record_dir, _measured(record_dir, offset=3.0))
    o1 = _row(report, "2", "O1")
    assert o1["verdict"] == "fail"
    assert any("M1" in c for c in o1["classes"])
    # A change and a shape do not see an offset.
    assert _row(report, "2", "O2")["verdict"] == "pass"
    assert _row(report, "2", "O4")["verdict"] == "pass"


def test_a_reversed_response_fails_with_the_wrong_sign(record_dir):
    report = blind.score(record_dir, _measured(record_dir, flip_active=True))
    o2 = _row(report, "2", "O2")
    assert o2["verdict"] == "fail"
    assert any("M3" in c for c in o2["classes"])


def test_slope_uncertainty_is_spread_over_the_phase(record_dir):
    report = blind.score(record_dir, _measured(record_dir))
    o3 = _row(report, "2", "O3")
    assert o3["u_sensor"] == pytest.approx(DESC["u_sensor_c"] / 10.0)
    assert o3["tolerance"] == pytest.approx(acc.slope_tolerance(10.0))


def test_data_requirements_are_reported(record_dir):
    report = blind.score(record_dir, _measured(record_dir, repeats=2, sensors=1, dt_s=30.0))
    checks = {c["check"]: c["ok"] for c in report["requirements"]}
    assert checks["at least 3 repeats"] is False
    assert checks["at least two sensors at the same level"] is False
    assert checks["sampling interval 10 s or shorter"] is False


def test_measured_data_need_the_columns(record_dir):
    with pytest.raises(blind.BlindError, match="columns"):
        blind.score(record_dir, pd.DataFrame({"time_min": [0], "temperature_c": [30]}))


# --- CLI and example -------------------------------------------------------------


def test_cli_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(blind, "git_commit", lambda: {"commit": "abc", "dirty": False})
    desc = tmp_path / "desc.json"
    desc.write_text(json.dumps(DESC), encoding="utf-8")
    r = CliRunner().invoke(cli, ["blind", "freeze", str(desc), "-o", str(tmp_path / "pred")])
    assert r.exit_code == 0, r.output
    assert "Archive this record" in r.output
    _measured(tmp_path / "pred").to_csv(tmp_path / "m.csv", index=False)
    r = CliRunner().invoke(
        cli,
        [
            "blind",
            "score",
            str(tmp_path / "pred"),
            str(tmp_path / "m.csv"),
            "-o",
            str(tmp_path / "rep"),
        ],
    )
    assert r.exit_code == 0, r.output
    assert "fail 0" in r.output


def test_example_description_is_valid_and_generic():
    path = ROOT / "examples" / "blind_prediction" / "example_description.json"
    desc = json.loads(path.read_text(encoding="utf-8"))
    blind.resolve_description(desc)
    assert "phantom" not in path.read_text(encoding="utf-8").lower()

"""Browser pages and their endpoints (roadmap 3.6 step 2).

The page at ``/`` builds a spec from forms and uses ``/api/form``,
``/api/generate``, ``/api/jobs/<id>`` (progress), ``.../preview``,
``.../summary`` and ``/api/download/<id>/bundle``. The key property: a dataset
made in the browser is the one the CLI and Python make from the same spec.
"""

from __future__ import annotations

import io
import json
import time
import zipfile

import pandas as pd
import pytest

pytest.importorskip("flask")

from click.testing import CliRunner  # noqa: E402

from amputee_thermal_model.cli.main import cli  # noqa: E402
from amputee_thermal_model.data.bundle import BUNDLE_FILES, build_dataset  # noqa: E402
from amputee_thermal_model.data.spec import POPULATION_MEANS, resolve_spec  # noqa: E402
from amputee_thermal_model.ledger import read_ledger, status_tag  # noqa: E402
from amputee_thermal_model.web import app as web  # noqa: E402

# What the page sends for a small sourced cohort with a custom session.
BROWSER_SPEC = {
    "basis": "sourced",
    "n_per_condition": 2,
    "seed": 5,
    "conditions": ["healthy", "ulcer_wound"],
    "ambient_temps": [10, 25],
    "humidities": [0.35],
    "activity": "rest_walk_rest",
    "activity_minutes": [5, 10, 15],
    "t_eval_points": 60,
    "liners": ["silicone_standard", "pelite_foam_fabric"],
    "socket_thickness_mean_m": 0.005,
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(web.app.config, "OUTPUT_ROOT", str(tmp_path))
    monkeypatch.setitem(web.app.config, "FILE_ROOT", str(tmp_path))
    web.jobs.clear()
    web._frames.clear()
    web.app.config["TESTING"] = True
    with web.app.test_client() as c:
        yield c
    web.jobs.clear()
    web._frames.clear()


def _run(client, spec, timeout=120.0):
    r = client.post("/api/generate", json=spec)
    assert r.status_code == 200, r.get_json()
    job_id = r.get_json()["job_id"]
    seen = []
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").get_json()
        seen.append(job["progress"])
        if job["status"] != "running":
            assert job["status"] == "completed", job
            return job_id, job, seen
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def _csv(client, url) -> pd.DataFrame:
    r = client.get(url)
    assert r.status_code == 200
    df = pd.read_csv(io.BytesIO(r.data))
    r.close()
    return df


def _equal(a, b):
    pd.testing.assert_frame_equal(
        a.reset_index(drop=True), b.reset_index(drop=True), check_dtype=False, atol=1e-9
    )


# --- page --------------------------------------------------------------------------


def test_page_and_assets_are_served(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    r.close()
    assert "Synthetic residual-limb temperature data" in html
    for asset in ("/static/app.js", "/static/style.css"):
        assert asset in html
        a = client.get(asset)
        assert a.status_code == 200
        a.close()


def test_form_metadata_comes_from_the_ledger(client):
    meta = client.get("/api/form").get_json()
    assert meta["defaults"] == resolve_spec({})
    for key, (ledger_id, _) in POPULATION_MEANS.items():
        row = read_ledger()[ledger_id]
        p = meta["population"][key]
        assert p["status"] == status_tag(ledger_id)
        assert (p["minimum"], p["maximum"]) == (float(row["pop_min"]), float(row["pop_max"]))
        assert p["default"] == float(row["pop_mean"])
    assert meta["population"]["r_muscle_out_mean_m"]["fixed_by_sourced"]
    assert not meta["population"]["length_mean_m"]["fixed_by_sourced"]
    assert meta["sourced_preset"]["hyperemia_factor"]["status"] == "calibrated"
    assert meta["sourced_preset"]["perfusion_scale"]["status"] == "sourced"
    assert meta["caps"]["total_runs"] == web.MAX_TOTAL_RUNS
    assert "synthetic" in meta["statement"]


# --- browser dataset == CLI == Python ----------------------------------------------


def test_browser_dataset_equals_cli_and_python(client, tmp_path):
    job_id, job, seen = _run(client, BROWSER_SPEC)
    assert job["progress"] == 100
    assert seen == sorted(seen)  # progress never goes backwards
    web_feat = _csv(client, f"/api/download/{job_id}/features")
    web_ts = _csv(client, f"/api/download/{job_id}/timeseries")

    py = build_dataset(BROWSER_SPEC, tmp_path / "py")
    _equal(web_feat, py["features"])
    _equal(web_ts, py["timeseries"])

    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(BROWSER_SPEC), encoding="utf-8")
    out = tmp_path / "cli"
    r = CliRunner().invoke(cli, ["generate", "--spec", str(spec_path), "-o", str(out)])
    assert r.exit_code == 0, r.output
    _equal(web_feat, pd.read_csv(out / "features.csv"))
    _equal(web_ts, pd.read_csv(out / "timeseries.csv"))


def test_bundle_download_is_a_zip_with_metadata(client):
    job_id, _, _ = _run(client, BROWSER_SPEC)
    r = client.get(f"/api/download/{job_id}/bundle")
    assert r.status_code == 200
    assert "amputee_thermal_dataset_" in r.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(r.data)) as zf:
        assert sorted(zf.namelist()) == sorted(BUNDLE_FILES)
        meta = json.loads(zf.read("metadata.json"))
    r.close()
    assert meta["synthetic"] is True
    assert meta["spec"] == resolve_spec(BROWSER_SPEC)
    assert meta["basis"] == "sourced" and meta["seed"] == 5
    for kind in ("subjects", "metadata"):
        d = client.get(f"/api/download/{job_id}/{kind}")
        assert d.status_code == 200
        d.close()


# --- preview and summary -----------------------------------------------------------


def test_preview_returns_runs_and_series(client):
    job_id, job, _ = _run(client, BROWSER_SPEC)
    p = client.get(f"/api/jobs/{job_id}/preview").get_json()
    assert len(p["runs"]) == job["result"]["n_runs"] == 8
    assert set(p["series"]) == {"interface", "skin", "liner"}
    for values in p["series"].values():
        assert len(values) == len(p["time_min"]) == 60
    assert p["time_min"][-1] == pytest.approx(30.0)
    last = client.get(f"/api/jobs/{job_id}/preview?run=7").get_json()
    assert last["run"] == p["runs"][7]
    # The preview is the stored time series of that run.
    ts = _csv(client, f"/api/download/{job_id}/timeseries")
    run = last["run"]
    sel = ts[(ts.subject_id == run["subject_id"]) & (ts.t_ambient_c == run["t_ambient_c"])]
    assert last["series"]["interface"] == pytest.approx(list(sel["T_interface_intact_c"]), abs=1e-4)


@pytest.mark.parametrize("query", ["?run=8", "?run=-1", "?run=x"])
def test_preview_rejects_bad_run_index(client, query):
    job_id, _, _ = _run(client, BROWSER_SPEC)
    assert client.get(f"/api/jobs/{job_id}/preview{query}").status_code == 400


def test_preview_and_summary_need_a_completed_job(client):
    assert client.get("/api/jobs/nope/preview").status_code == 404
    assert client.get("/api/jobs/nope/summary").status_code == 404
    web.jobs["busy"] = {"status": "running", "progress": 10, "result": None}
    assert client.get("/api/jobs/busy/preview").status_code == 404


def test_summary_by_condition(client):
    job_id, _, _ = _run(client, BROWSER_SPEC)
    s = client.get(f"/api/jobs/{job_id}/summary").get_json()
    assert s["conditions"] == ["healthy", "ulcer_wound"]
    feat = _csv(client, f"/api/download/{job_id}/features")
    for row in s["features"]:
        for cond, stats in row["by_condition"].items():
            col = feat.loc[feat.condition == cond, row["feature"]]
            assert stats["n"] == len(col) == 4
            assert stats["mean"] == pytest.approx(col.mean(), abs=1e-4)
            assert stats["sd"] == pytest.approx(col.std(ddof=1), abs=1e-4)


# --- guardrails --------------------------------------------------------------------


def test_run_cap(client, monkeypatch):
    monkeypatch.setattr(web, "MAX_TOTAL_RUNS", 7)
    r = client.post("/api/generate", json=BROWSER_SPEC)
    assert r.status_code == 400
    assert "Total runs (8) exceeds limit (7)" in r.get_json()["error"]


def test_session_length_cap(client):
    r = client.post("/api/generate", json={**BROWSER_SPEC, "activity_minutes": [60, 60, 60]})
    assert r.status_code == 400
    assert "Session length (180 min)" in r.get_json()["error"]


def test_running_jobs_cap(client):
    for i in range(web.MAX_RUNNING_JOBS):
        web.jobs[f"busy{i}"] = {"status": "running", "progress": 0, "result": None}
    r = client.post("/api/generate", json=BROWSER_SPEC)
    assert r.status_code == 429


def test_spec_errors_are_400(client):
    r = client.post("/api/generate", json={**BROWSER_SPEC, "skin_thickness_mean_m": 0.004})
    assert r.status_code == 400
    assert "sourced basis fixes" in r.get_json()["error"]


def test_form_lists_conditions_in_the_default_order(client):
    # The page builds the condition list in this order; an untouched form must
    # send the default spec, whose condition order fixes the random draws.
    meta = client.get("/api/form").get_json()
    defaults = meta["defaults"]["conditions"]
    listed = [c for c in meta["conditions"] if c in defaults]
    assert listed == defaults

"""Ready-made datasets (roadmap 3.6 step 3).

Pins that each entry is a valid spec within the web limits, that a build is
cached under the model version and the spec, that a new version or spec is
built afresh, and that the web page, the CLI and Python give the same data.
"""

from __future__ import annotations

import io
import json
import time
import zipfile

import pandas as pd
import pytest
from click.testing import CliRunner

from amputee_thermal_model.cli.main import cli
from amputee_thermal_model.data import catalog
from amputee_thermal_model.data.bundle import BUNDLE_FILES, build_dataset

TINY = {
    "title": "Tiny",
    "description": "Two subjects, one room.",
    "caveat": "Test entry.",
    "spec": {
        "basis": "sourced",
        "n_per_condition": 1,
        "conditions": ["healthy", "ulcer_wound"],
        "ambient_temps": [15.0],
        "humidities": [0.5],
        "t_eval_points": 50,
        "seed": 9,
    },
}


@pytest.fixture
def tiny(monkeypatch):
    monkeypatch.setitem(catalog.CATALOG, "tiny", json.loads(json.dumps(TINY)))
    return "tiny"


def _equal(a, b):
    pd.testing.assert_frame_equal(
        a.reset_index(drop=True), b.reset_index(drop=True), check_dtype=False, atol=1e-9
    )


# --- entries ---------------------------------------------------------------------


def test_entries_are_valid_and_within_the_web_limits():
    pytest.importorskip("flask")
    from amputee_thermal_model.web import app as web

    assert set(catalog.CATALOG) == {"condition_comparison", "liner_comparison", "cold_room_session"}
    for name in catalog.CATALOG:
        item = catalog.entry(name)
        assert item["title"] and item["description"] and item["caveat"]
        assert web.check_caps(item["spec"]) is None, name
        assert item["spec"]["basis"] == "sourced"


def test_cold_room_entry_names_its_gap():
    item = catalog.entry("cold_room_session")
    assert item["spec"]["ambient_temps"] == [10.0]
    assert "G2" in item["caveat"]


# --- cache and version pin -------------------------------------------------------


def test_cache_key_pins_version_and_spec(tiny, monkeypatch):
    key = catalog.cache_key(tiny)
    assert key.startswith(f"tiny-v{catalog.__version__}-")
    monkeypatch.setattr(catalog, "__version__", "9.9.9")
    assert catalog.cache_key(tiny).startswith("tiny-v9.9.9-")
    monkeypatch.undo()
    monkeypatch.setitem(catalog.CATALOG, "tiny", {**TINY, "spec": {**TINY["spec"], "seed": 10}})
    assert catalog.cache_key("tiny") != key


def test_build_is_cached_and_reused(tiny, tmp_path, monkeypatch):
    assert catalog.cached(tmp_path, tiny) is None
    folder = catalog.build(tmp_path, tiny)
    assert folder == catalog.cache_dir(tmp_path, tiny)
    assert catalog.cached(tmp_path, tiny) == folder
    for name in (*BUNDLE_FILES, "dataset.zip"):
        assert (folder / name).exists()
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    assert meta["catalog"] == {"name": "tiny", "title": "Tiny", "caveat": "Test entry."}
    # No partial folders left behind.
    assert [p.name for p in folder.parent.iterdir()] == [folder.name]

    def boom(*a, **k):
        raise AssertionError("rebuilt a cached dataset")

    monkeypatch.setattr(catalog, "build_dataset", boom)
    assert catalog.build(tmp_path, tiny) == folder


def test_a_new_model_version_is_built_afresh(tiny, tmp_path, monkeypatch):
    old = catalog.build(tmp_path, tiny)
    monkeypatch.setattr(catalog, "__version__", "9.9.9")
    assert catalog.cached(tmp_path, tiny) is None
    # A folder renamed by hand to the new key still fails the version check.
    fake = catalog.cache_dir(tmp_path, tiny)
    old.rename(fake)
    assert catalog.cached(tmp_path, tiny) is None


def test_failed_build_leaves_no_folder(tiny, tmp_path, monkeypatch):
    def fail(spec, out, **k):
        out.mkdir(parents=True)
        (out / "timeseries.csv").write_text("x", encoding="utf-8")
        raise RuntimeError("solver failed")

    monkeypatch.setattr(catalog, "build_dataset", fail)
    with pytest.raises(RuntimeError):
        catalog.build(tmp_path, tiny)
    assert list((tmp_path / "catalog").iterdir()) == []


# --- same data everywhere --------------------------------------------------------


def test_cli_catalog_equals_python_and_cache(tmp_path):
    name = "cold_room_session"
    out = tmp_path / "cli"
    r = CliRunner().invoke(cli, ["catalog", name, "-o", str(out)])
    assert r.exit_code == 0, r.output
    folder = catalog.build(tmp_path / "web", name)
    py = build_dataset(catalog.entry(name)["spec"], tmp_path / "py")
    for f in ("features.csv", "timeseries.csv", "subjects.csv"):
        _equal(pd.read_csv(out / f), pd.read_csv(folder / f))
    _equal(pd.read_csv(out / "features.csv"), py["features"])


def test_cli_catalog_lists_and_rejects_unknown():
    r = CliRunner().invoke(cli, ["catalog"])
    assert r.exit_code == 0
    for name in catalog.CATALOG:
        assert name in r.output
    r = CliRunner().invoke(cli, ["catalog", "nope"])
    assert r.exit_code != 0 and "unknown dataset" in r.output


# --- web -------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("flask")
    from amputee_thermal_model.web import app as web

    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(web.app.config, "OUTPUT_ROOT", str(tmp_path))
    monkeypatch.setitem(web.app.config, "FILE_ROOT", str(tmp_path))
    web.jobs.clear()
    web._frames.clear()
    web._catalog_jobs.clear()
    with web.app.test_client() as c:
        yield c, web
    web.jobs.clear()
    web._frames.clear()
    web._catalog_jobs.clear()


def _wait(c, job_id, timeout=120.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = c.get(f"/api/jobs/{job_id}").get_json()
        if job["status"] != "running":
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_web_lists_the_catalog(client):
    c, _ = client
    data = c.get("/api/catalog").get_json()
    assert [d["name"] for d in data["datasets"]] == list(catalog.CATALOG)
    assert not any(d["cached"] for d in data["datasets"])
    assert all(d["runs"] > 0 and d["caveat"] for d in data["datasets"])


def test_web_builds_once_then_serves_the_cache(client, tiny, tmp_path):
    c, _ = client
    r = c.post(f"/api/catalog/{tiny}").get_json()
    assert r["status"] == "running" and r["cached"] is False
    job = _wait(c, r["job_id"])
    assert job["status"] == "completed", job
    assert job["result"]["catalog"]["name"] == tiny
    assert job["result"]["n_runs"] == 2

    again = c.post(f"/api/catalog/{tiny}").get_json()
    assert again["status"] == "completed" and again["cached"] is True
    assert {d["name"]: d["cached"] for d in c.get("/api/catalog").get_json()["datasets"]}[tiny]

    # Preview, summary and downloads work as for any job, and match the cache.
    jid = again["job_id"]
    assert len(c.get(f"/api/jobs/{jid}/preview").get_json()["runs"]) == 2
    assert c.get(f"/api/jobs/{jid}/summary").status_code == 200
    z = c.get(f"/api/download/{jid}/bundle")
    with zipfile.ZipFile(io.BytesIO(z.data)) as zf:
        assert json.loads(zf.read("metadata.json"))["catalog"]["name"] == tiny
    z.close()
    f = c.get(f"/api/download/{jid}/features")
    web_feat = pd.read_csv(io.BytesIO(f.data))
    f.close()
    _equal(web_feat, pd.read_csv(catalog.cache_dir(tmp_path, tiny) / "features.csv"))


def test_web_joins_a_running_build(client, tiny):
    c, web = client
    web.jobs["busy"] = {"status": "running", "progress": 40, "result": None}
    web._catalog_jobs[tiny] = "busy"
    r = c.post(f"/api/catalog/{tiny}").get_json()
    assert r["job_id"] == "busy"


def test_web_unknown_dataset_and_job_cap(client, tiny):
    c, web = client
    assert c.post("/api/catalog/nope").status_code == 404
    for i in range(web.MAX_RUNNING_JOBS):
        web.jobs[f"busy{i}"] = {"status": "running", "progress": 0, "result": None}
    assert c.post(f"/api/catalog/{tiny}").status_code == 429

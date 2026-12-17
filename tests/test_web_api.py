"""Flask web API (roadmap 3.6, step 1): every endpoint, its validation and
guardrails, and that a dataset made through the API equals one made in Python."""

from __future__ import annotations

import os
import time

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("flask")

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator  # noqa: E402
from amputee_thermal_model.core.parameters import (  # noqa: E402
    LINER_LIBRARY,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.data.generator import DatasetConfig, DatasetGenerator  # noqa: E402
from amputee_thermal_model.subjects.generator import CONDITION_PARAMS  # noqa: E402
from amputee_thermal_model.web import app as web  # noqa: E402

SMALL = {
    "n_per_condition": 1,
    "conditions": ["healthy"],
    "ambient_temps": [20],
    "humidities": [0.5],
    "t_eval_points": 50,
    "seed": 7,
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(web.app.config, "OUTPUT_ROOT", str(tmp_path))
    monkeypatch.setitem(web.app.config, "FILE_ROOT", str(tmp_path))
    web.jobs.clear()
    web.app.config["TESTING"] = True
    with web.app.test_client() as c:
        yield c
    web.jobs.clear()


def _wait(client, job_id, timeout=120.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        job = client.get(f"/api/jobs/{job_id}").get_json()
        if job["status"] != "running":
            return job
        time.sleep(0.2)
    raise AssertionError("job did not finish")


# --- read-only endpoints -------------------------------------------------------


def test_health_reports_version(client):
    from amputee_thermal_model import __version__

    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok", "version": __version__}


def test_liners_match_library(client):
    liners = client.get("/api/liners").get_json()["liners"]
    assert set(liners) == set(LINER_LIBRARY)
    for name, spec in LINER_LIBRARY.items():
        assert liners[name]["k"] == spec.k
        assert liners[name]["thickness_m"] == spec.thickness_m


def test_conditions_and_feature_sets(client):
    conds = client.get("/api/conditions").get_json()["conditions"]
    # Every condition the subject generator has priors for, comorbid ones included.
    assert set(conds) == set(CONDITION_PARAMS)
    sets = client.get("/api/feature_sets").get_json()["feature_sets"]
    assert {"sensor_only", "liner_only", "all"} <= set(sets)


# --- /api/simulate -------------------------------------------------------------


def test_simulate_defaults_equal_library_defaults(client):
    r = client.post("/api/simulate", json={"t_eval_points": 50})
    assert r.status_code == 200, r.get_json()
    out = r.get_json()
    spec = SubjectSpec(
        subject_id="API_SUBJECT",
        condition="healthy",
        geometry=Geometry(),
        liner=LINER_LIBRARY["silicone_standard"],
        params=ThermalParameters(),
    )
    ref = create_default_simulator(t_eval_points=50).simulate(spec)
    np.testing.assert_allclose(out["T_skin_mean_c"], ref.mean_skin(), rtol=0, atol=1e-9)
    np.testing.assert_allclose(out["T_liner_mean_c"], ref.mean_liner(), rtol=0, atol=1e-9)
    assert len(out["time_min"]) == 50


def test_simulate_accepts_condition_and_subject_id(client):
    r = client.post(
        "/api/simulate",
        json={"t_eval_points": 50, "condition": "pre_ulcer_hotspot", "subject_id": "S9"},
    )
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["condition"] == "pre_ulcer_hotspot"
    assert r.get_json()["subject_id"] == "S9"


@pytest.mark.parametrize(
    "body",
    [
        {"t_ambient": 99},
        {"liner": "no_such_liner"},
        {"t_eval_points": 10_000},
        {"unknown_field": 1},
        {"condition": "not_a_condition"},
    ],
)
def test_simulate_rejects_invalid_input(client, body):
    r = client.post("/api/simulate", json=body)
    assert r.status_code == 400
    assert "error" in r.get_json()


# --- /api/generate, jobs and downloads ------------------------------------------


def test_generate_job_completes_and_equals_python(client, tmp_path):
    r = client.post("/api/generate", json=SMALL)
    assert r.status_code == 200
    job = _wait(client, r.get_json()["job_id"])
    assert job["status"] == "completed", job
    feat = client.get(f"/api/download/{r.get_json()['job_id']}/features")
    assert feat.status_code == 200
    api_feat = pd.read_csv(pd.io.common.BytesIO(feat.data))
    feat.close()

    # Floats, as the CLI and the spec pass them: the sensor-noise stream is keyed
    # on str(t_ambient), so 20 and 20.0 draw different noise (known issue).
    cfg = DatasetConfig(
        n_per_condition=1, conditions=["healthy"], ambient_temps=[20.0], humidities=[0.5],
        t_eval_points=50, output_dir=str(tmp_path / "py"),
    )  # fmt: skip
    _, py_feat = DatasetGenerator(config=cfg, seed=7).generate()
    pd.testing.assert_frame_equal(
        api_feat.reset_index(drop=True),
        py_feat.reset_index(drop=True),
        check_dtype=False,
        atol=1e-9,
    )
    # Outputs stay under the configured root, not the working directory of the code.
    assert str(tmp_path) in job["result"]["features_path"]


def test_generate_rejects_too_many_subjects(client, monkeypatch):
    # 50 per condition is allowed, but not across all six conditions.
    body = {"n_per_condition": 50, "conditions": list(CONDITION_PARAMS)}
    r = client.post("/api/generate", json=body)
    assert r.status_code == 400
    assert "Total subjects (300) exceeds limit (200)" in r.get_json()["error"]
    monkeypatch.setattr(web, "MAX_TOTAL_SUBJECTS", 1)
    body = {**SMALL, "conditions": ["healthy", "diabetic_vascular"]}
    r = client.post("/api/generate", json=body)
    assert r.status_code == 400
    assert "exceeds limit" in r.get_json()["error"]


@pytest.mark.parametrize(
    "body", [{"n_per_condition": 0}, {"activity": "dance"}, {"humidities": [2.0]}, {"x": 1}]
)
def test_generate_rejects_invalid_input(client, body):
    assert client.post("/api/generate", json=body).status_code == 400


def test_unknown_job_and_download_errors(client):
    assert client.get("/api/jobs/nope").status_code == 404
    assert client.get("/api/download/nope/features").status_code == 404
    r = client.post("/api/generate", json=SMALL)
    job_id = r.get_json()["job_id"]
    _wait(client, job_id)
    assert client.get(f"/api/download/{job_id}/bogus").status_code == 400
    assert client.get(f"/api/download/{job_id}/features.parquet").status_code == 404


# --- model endpoints: input validation and path confinement ---------------------


def test_predict_requires_features(client):
    assert client.post("/api/predict", json={}).status_code == 400


# "C:/Windows" is an absolute path only on Windows; on POSIX it is a relative
# folder name inside the root and is correctly allowed.
OUTSIDE = ["/etc", "..", "../outside"] + (["C:/Windows"] if os.name == "nt" else [])


@pytest.mark.parametrize("endpoint", ["/api/predict", "/api/calibrate", "/api/conformal"])
@pytest.mark.parametrize("path", OUTSIDE)
def test_model_and_data_paths_are_confined_to_the_file_root(client, endpoint, path):
    body = {"model_path": path}
    if endpoint == "/api/predict":
        body["features"] = {"a": 1.0}
    else:
        body["data_dir"] = "."
    r = client.post(endpoint, json=body)
    assert r.status_code == 400
    assert "outside" in r.get_json()["error"]


def test_data_dir_is_confined_too(client):
    r = client.post("/api/calibrate", json={"model_path": ".", "data_dir": "../x"})
    assert r.status_code == 400
    assert "outside" in r.get_json()["error"]


# --- documented examples stay valid ---------------------------------------------


def test_documented_curl_bodies_validate():
    import json
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    schemas = {"generate": web.GENERATE_SCHEMA, "simulate": web.SIMULATE_SCHEMA}
    pat = re.compile(r"/api/(generate|simulate)[^\n]*\n(?:[^\n]*\n)?\s*-d '(\{[^']*\})'")
    found = 0
    for doc in ("README.md", "docs/index.md", "docs/api_reference.md"):
        for endpoint, body in pat.findall((root / doc).read_text(encoding="utf-8")):
            assert web.validate_json(json.loads(body), schemas[endpoint]) is None, (doc, body)
            found += 1
    assert found >= 4

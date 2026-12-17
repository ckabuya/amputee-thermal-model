"""
Flask web API for the amputee thermal model.

Provides REST endpoints for dataset generation, simulation, and inference,
and the browser pages for dataset generation at ``/`` (roadmap 3.6).
"""

import json
import math
import os
import threading
import uuid
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, request, send_file
from jsonschema import ValidationError, validate

from .. import __version__
from ..core.model import SubjectSpec, create_default_simulator
from ..core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from ..core.presets import SOURCED_PARAMETERS, SOURCED_PROVENANCE
from ..data import catalog
from ..data.bundle import CONCEPT_DOI, RELEASE_DOIS, SYNTHETIC_STATEMENT, build_dataset
from ..data.features import LINER_ONLY_FEATURES, SENSOR_ONLY_FEATURES, get_feature_set
from ..data.spec import (
    POPULATION_MEANS,
    SOURCED_FIXED,
    SPEC_DEFAULTS,
    SPEC_SCHEMA,
    SpecError,
    n_runs,
    resolve_spec,
    session_minutes,
)
from ..ledger import read_ledger, status_tag
from ..ml.classifier import ThermalClassifier
from ..subjects.generator import CONDITION_PARAMS

app = Flask(__name__)
# Keep insertion order in JSON: the page lists conditions and liners in the
# order the spec uses, so an untouched form sends the default spec.
app.json.sort_keys = False
# Where dataset jobs write their files, and the only tree from which model and
# data directories may be read (/api/predict, /api/calibrate, /api/conformal).
# Both default to the working directory at start-up; override with the
# environment variables or app.config.
app.config.setdefault("OUTPUT_ROOT", os.environ.get("AMPUTEE_WEB_OUTPUT_ROOT", os.getcwd()))
app.config.setdefault("FILE_ROOT", os.environ.get("AMPUTEE_WEB_FILE_ROOT", os.getcwd()))

CONDITIONS = list(CONDITION_PARAMS)

# Global state for async jobs
jobs = {}
# Loaded time series and features of completed jobs, for the preview.
_frames: dict[str, dict[str, pd.DataFrame]] = {}
_jobs_lock = threading.Lock()
# Catalogue entry name -> id of the job building it, so a dataset is built once.
_catalog_jobs: dict[str, str] = {}

# The dataset spec shared with the CLI and Python (data/spec.py).
GENERATE_SCHEMA = SPEC_SCHEMA

SIMULATE_SCHEMA = {
    "type": "object",
    "properties": {
        "length": {"type": "number", "minimum": 0.05, "maximum": 0.30},
        "r_muscle_out": {"type": "number", "minimum": 0.02, "maximum": 0.08},
        "skin_thickness": {"type": "number", "minimum": 0.001, "maximum": 0.02},
        "socket_thickness": {"type": "number", "minimum": 0.001, "maximum": 0.015},
        "liner": {"type": "string", "enum": list(LINER_LIBRARY.keys())},
        "t_ambient": {"type": "number", "minimum": -20, "maximum": 50},
        "rh": {"type": "number", "minimum": 0, "maximum": 1},
        "q_basal_muscle_vol": {"type": "number", "minimum": 0, "maximum": 10000},
        "q_walk_muscle_vol": {"type": "number", "minimum": 0, "maximum": 10000},
        "perfusion_scale": {"type": "number", "minimum": 0.1, "maximum": 3.0},
        "hotspot_heat_w": {"type": "number", "minimum": 0, "maximum": 10},
        "loc_gap_resistance": {"type": "number", "minimum": 0, "maximum": 10},
        "localized_fraction": {"type": "number", "minimum": 0, "maximum": 0.5},
        "t_eval_points": {"type": "integer", "minimum": 50, "maximum": 500},
        "condition": {"type": "string", "enum": CONDITIONS},
        "subject_id": {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,64}$"},
    },
    "additionalProperties": False,
}

PREDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "model_path": {"type": "string"},
        "features": {"anyOf": [{"type": "object"}, {"type": "array", "items": {"type": "object"}}]},
        "return_proba": {"type": "boolean"},
        "conformal_alpha": {"type": "number", "minimum": 0.01, "maximum": 0.5},
    },
    "required": ["features"],
    "additionalProperties": False,
}

# Security limits
MAX_N_PER_CONDITION = 50
MAX_TOTAL_SUBJECTS = 200
MAX_T_EVAL_POINTS = 500
MAX_TOTAL_RUNS = 2000  # subjects x rooms x humidities
MAX_SESSION_MIN = 120.0
MAX_RUNNING_JOBS = 2

# Features shown in the preview summary: (column, label, unit). With the
# interface signal the "skin_*" features are the interface sensor readings.
SUMMARY_FEATURES = [
    ("skin_t0_c", "Interface sensor at start", "°C"),
    ("skin_max_c", "Interface sensor maximum", "°C"),
    ("delta_total_c", "Interface change over the session", "°C"),
    ("walk_ramp_c_per_min", "Rise rate while walking", "°C/min"),
    ("rec_slope_c_per_min", "Slope in the final rest", "°C/min"),
    ("mean_hotspot_diff_c", "Lesion-site minus intact site, mean", "°C"),
]
PREVIEW_SERIES = {
    "interface": "T_interface_intact_c",
    "skin": "T_skin_intact_c",
    "liner": "T_liner_intact_c",
}


CONDITION_DESCRIPTIONS = {
    "healthy": "Normal vascular and metabolic function",
    "diabetic_vascular": "Reduced perfusion from diabetes/PAD",
    "pre_ulcer_hotspot": "Localized inflammation/pre-ulcer hotspot",
    "ulcer_wound": "Open wound/ulcer with altered thermal properties",
    "diabetic_pre_ulcer": "Reduced perfusion with a pre-ulcer hotspot",
    "diabetic_ulcer": "Reduced perfusion with an open wound",
}


def create_app():
    """Create and configure the Flask app."""
    return app


class OutsideRootError(ValueError):
    """A client-supplied path that resolves outside the configured file root."""


def confined_path(path: str, root_key: str = "FILE_ROOT") -> Path:
    """Resolve ``path`` against the configured root and refuse anything outside it.

    Model directories are loaded with joblib (pickle), which can execute code,
    so a client must not be able to point the server at an arbitrary directory.
    """
    root = Path(app.config[root_key]).resolve()
    if Path(path).is_absolute() or Path(path).drive:
        raise OutsideRootError(f"path {path!r} is outside the server's file root")
    full = (root / path).resolve()
    if full != root and root not in full.parents:
        raise OutsideRootError(f"path {path!r} is outside the server's file root")
    return full


def validate_json(data: dict, schema: dict):
    """Validate JSON against schema."""
    try:
        validate(instance=data, schema=schema)
        return None
    except ValidationError as e:
        return str(e)


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "version": __version__})


@app.route("/api/liners", methods=["GET"])
def list_liners():
    """List available liner types."""
    liners = {}
    for name, spec in LINER_LIBRARY.items():
        liners[name] = {
            "k": spec.k,
            "rho": spec.rho,
            "cp": spec.cp,
            "thickness_m": spec.thickness_m,
            "moisture_escape_factor": spec.moisture_escape_factor,
        }
    return jsonify({"liners": liners})


@app.route("/api/conditions", methods=["GET"])
def list_conditions():
    """List available pathology conditions."""
    return jsonify({"conditions": {c: CONDITION_DESCRIPTIONS.get(c, c) for c in CONDITIONS}})


def check_caps(spec: dict) -> str | None:
    """The guardrail a resolved spec breaks, or None."""
    subjects = spec["n_per_condition"] * len(spec["conditions"])
    if spec["n_per_condition"] > MAX_N_PER_CONDITION:
        return f"n_per_condition ({spec['n_per_condition']}) exceeds limit ({MAX_N_PER_CONDITION})"
    if subjects > MAX_TOTAL_SUBJECTS:
        return f"Total subjects ({subjects}) exceeds limit ({MAX_TOTAL_SUBJECTS})"
    if n_runs(spec) > MAX_TOTAL_RUNS:
        return f"Total runs ({n_runs(spec)}) exceeds limit ({MAX_TOTAL_RUNS})"
    if session_minutes(spec) > MAX_SESSION_MIN:
        return f"Session length ({session_minutes(spec):g} min) exceeds limit ({MAX_SESSION_MIN:g})"
    if spec["t_eval_points"] > MAX_T_EVAL_POINTS:
        return f"t_eval_points exceeds limit ({MAX_T_EVAL_POINTS})"
    return None


@app.route("/api/generate", methods=["POST"])
def generate_dataset():
    """Generate a synthetic dataset from a spec (async); see data/spec.py."""
    data = request.get_json(silent=True)
    data = {} if data is None else data
    try:
        spec = resolve_spec(data)
    except SpecError as e:
        return jsonify({"error": f"Invalid input: {e}"}), 400

    cap = check_caps(spec)
    if cap:
        return jsonify({"error": cap}), 400

    with _jobs_lock:
        running = sum(1 for j in jobs.values() if j["status"] == "running")
        if running >= MAX_RUNNING_JOBS:
            return jsonify({"error": f"{running} jobs are running; try again later"}), 429
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "running", "progress": 0, "result": None}

    out_dir = Path(app.config["OUTPUT_ROOT"]).resolve() / f"data_{job_id}"

    def on_progress(done: int, total: int):
        # Simulation is most of the work; features and files take the rest.
        jobs[job_id]["progress"] = int(95 * done / max(total, 1))

    def run_generation():
        try:
            built = build_dataset(spec, out_dir, progress=on_progress)
            paths = built["paths"]
            ts_df, feat_df = built["timeseries"], built["features"]
            _frames[job_id] = {"timeseries": ts_df, "features": feat_df}
            parquet_paths = {
                k: str(paths[f"{k}_parquet"])
                for k in ("timeseries", "features")
                if f"{k}_parquet" in paths
            }
            jobs[job_id] = {
                "status": "completed",
                "progress": 100,
                "result": {
                    "n_subjects": len(feat_df["subject_id"].unique()),
                    "n_runs": len(feat_df),
                    "n_timeseries_rows": len(ts_df),
                    "basis": spec["basis"],
                    "seed": spec["seed"],
                    "timeseries_path": str(paths["timeseries"]),
                    "features_path": str(paths["features"]),
                    "subjects_path": str(paths["subjects"]),
                    "metadata_path": str(paths["metadata"]),
                    "bundle_path": str(paths["bundle"]),
                    "parquet_paths": parquet_paths,
                },
            }
        except Exception as e:
            jobs[job_id] = {"status": "failed", "progress": 0, "error": str(e)}

    thread = threading.Thread(target=run_generation, daemon=True)
    thread.start()

    return jsonify({"job_id": job_id, "status": "running", "spec": spec})


def _folder_result(folder: Path) -> dict:
    """The job result of a finished bundle folder, from its metadata."""
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    return {
        "n_subjects": meta["counts"]["subjects"],
        "n_runs": meta["counts"]["runs"],
        "n_timeseries_rows": meta["counts"]["timeseries_rows"],
        "basis": meta["basis"],
        "seed": meta["seed"],
        "catalog": meta.get("catalog"),
        "timeseries_path": str(folder / "timeseries.csv"),
        "features_path": str(folder / "features.csv"),
        "subjects_path": str(folder / "subjects.csv"),
        "metadata_path": str(folder / "metadata.json"),
        "bundle_path": str(folder / "dataset.zip"),
        "parquet_paths": {},
    }


@app.route("/api/catalog", methods=["GET"])
def list_catalog():
    """Ready-made datasets, with whether this model version has them cached."""
    root = Path(app.config["OUTPUT_ROOT"]).resolve()
    items = []
    for name in catalog.CATALOG:
        item = catalog.entry(name)
        item["cached"] = catalog.cached(root, name) is not None
        items.append(item)
    return jsonify({"version": __version__, "datasets": items})


@app.route("/api/catalog/<name>", methods=["POST"])
def open_catalog(name: str):
    """A job for a ready-made dataset: completed at once if cached, else built."""
    if name not in catalog.CATALOG:
        return jsonify({"error": f"Unknown dataset: {name}"}), 404
    root = Path(app.config["OUTPUT_ROOT"]).resolve()
    spec = catalog.entry(name)["spec"]

    with _jobs_lock:
        building = _catalog_jobs.get(name)
        if building in jobs and jobs[building]["status"] == "running":
            return jsonify({"job_id": building, "status": "running", "spec": spec})
        hit = catalog.cached(root, name)
        job_id = str(uuid.uuid4())
        if hit is not None:
            jobs[job_id] = {"status": "completed", "progress": 100, "result": _folder_result(hit)}
            return jsonify({"job_id": job_id, "status": "completed", "cached": True, "spec": spec})
        running = sum(1 for j in jobs.values() if j["status"] == "running")
        if running >= MAX_RUNNING_JOBS:
            return jsonify({"error": f"{running} jobs are running; try again later"}), 429
        jobs[job_id] = {"status": "running", "progress": 0, "result": None}
        _catalog_jobs[name] = job_id

    def on_progress(done: int, total: int):
        jobs[job_id]["progress"] = int(95 * done / max(total, 1))

    def run_build():
        try:
            folder = catalog.build(root, name, progress=on_progress)
            jobs[job_id] = {
                "status": "completed",
                "progress": 100,
                "result": _folder_result(folder),
            }
        except Exception as e:
            jobs[job_id] = {"status": "failed", "progress": 0, "error": str(e)}

    threading.Thread(target=run_build, daemon=True).start()
    return jsonify({"job_id": job_id, "status": "running", "cached": False, "spec": spec})


@app.route("/api/jobs/<job_id>", methods=["GET"])
def get_job(job_id: str):
    """Get job status."""
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(jobs[job_id])


def _completed_frames(job_id: str):
    """The data frames of a completed job, or None."""
    if job_id not in jobs or jobs[job_id]["status"] != "completed":
        return None
    if job_id not in _frames:
        result = jobs[job_id]["result"]
        _frames[job_id] = {
            "timeseries": pd.read_csv(result["timeseries_path"]),
            "features": pd.read_csv(result["features_path"]),
        }
    return _frames[job_id]


def _finite(values) -> list:
    return [None if not math.isfinite(float(v)) else round(float(v), 4) for v in values]


@app.route("/api/jobs/<job_id>/preview", methods=["GET"])
def preview_job(job_id: str):
    """Runs of a completed job, and the time series of one run (``?run=<index>``)."""
    frames = _completed_frames(job_id)
    if frames is None:
        return jsonify({"error": "Job not found or not completed"}), 404
    feat = frames["features"]
    runs = [
        {"index": i, "subject_id": r.subject_id, "condition": r.condition,
         "t_ambient_c": float(r.t_ambient_c), "rh": float(r.rh), "liner_type": r.liner_type}
        for i, r in enumerate(feat.itertuples(index=False))
    ]  # fmt: skip
    try:
        index = int(request.args.get("run", 0))
    except ValueError:
        return jsonify({"error": "run must be an integer"}), 400
    if not 0 <= index < len(runs):
        return jsonify({"error": f"run must be between 0 and {len(runs) - 1}"}), 400
    run = runs[index]
    ts = frames["timeseries"]
    sel = ts[
        (ts["subject_id"] == run["subject_id"])
        & (ts["t_ambient_c"] == run["t_ambient_c"])
        & (ts["rh"] == run["rh"])
    ]
    series = {name: _finite(sel[col]) for name, col in PREVIEW_SERIES.items() if col in sel}
    return jsonify(
        {
            "runs": runs,
            "run": run,
            "time_min": _finite(sel["time_min"]),
            "activity": _finite(sel["activity"]),
            "series": series,
        }
    )


@app.route("/api/jobs/<job_id>/summary", methods=["GET"])
def summarize_job(job_id: str):
    """Mean, SD and count of selected features per condition."""
    frames = _completed_frames(job_id)
    if frames is None:
        return jsonify({"error": "Job not found or not completed"}), 404
    feat = frames["features"]
    rows = []
    for column, label, unit in SUMMARY_FEATURES:
        if column not in feat:
            continue
        by = feat.groupby("condition", sort=False)[column]
        rows.append(
            {
                "feature": column,
                "label": label,
                "unit": unit,
                "by_condition": {
                    cond: {
                        "mean": _finite([g.mean()])[0],
                        "sd": _finite([g.std(ddof=1) if len(g) > 1 else 0.0])[0],
                        "n": int(g.count()),
                    }
                    for cond, g in by
                },
            }
        )
    return jsonify({"conditions": list(dict.fromkeys(feat["condition"])), "features": rows})


def _ledger_field(param_id: str) -> dict:
    row = read_ledger()[param_id]
    return {
        "ledger_id": param_id,
        "symbol": row["symbol"],
        "description": row["description"],
        "unit": row["unit"],
        "status": status_tag(param_id),
        "source": row["source"],
    }


@app.route("/api/form", methods=["GET"])
def form_metadata():
    """Everything the generation page needs: defaults, limits, ledger status tags."""
    population = {}
    for key, (ledger_id, _) in POPULATION_MEANS.items():
        row = read_ledger()[ledger_id]
        population[key] = {
            **_ledger_field(ledger_id),
            "default": float(row["pop_mean"]),
            "sd": float(row["pop_sd"]),
            "minimum": SPEC_SCHEMA["properties"][key]["minimum"],
            "maximum": SPEC_SCHEMA["properties"][key]["maximum"],
            "fixed_by_sourced": key in SOURCED_FIXED,
        }
    preset = {
        name: {
            "value": value,
            "source": SOURCED_PROVENANCE.get(name, ""),
            "status": "calibrated" if SOURCED_PROVENANCE.get(name, "").startswith("calibrated")
            else "sourced",
        }
        for name, value in SOURCED_PARAMETERS.items()
    }  # fmt: skip
    for name in ("r_muscle_out", "fat_thickness", "skin_thickness"):
        preset[name] = {"value": None, "source": SOURCED_PROVENANCE[name], "status": "sourced"}
    return jsonify(
        {
            "version": __version__,
            "doi_version": RELEASE_DOIS.get(__version__),
            "doi_concept": CONCEPT_DOI,
            "statement": SYNTHETIC_STATEMENT,
            "defaults": SPEC_DEFAULTS,
            "schema": SPEC_SCHEMA,
            "population": population,
            "room": {
                "t_ambient": _ledger_field("t_ambient"),
                "rh": _ledger_field("rh"),
            },
            "conditions": {c: CONDITION_DESCRIPTIONS.get(c, c) for c in CONDITIONS},
            "liners": {
                name: {"k": spec.k, "thickness_m": spec.thickness_m,
                       "moisture_escape_factor": spec.moisture_escape_factor}
                for name, spec in LINER_LIBRARY.items()
            },  # fmt: skip
            "sourced_preset": preset,
            "caps": {
                "n_per_condition": MAX_N_PER_CONDITION,
                "total_subjects": MAX_TOTAL_SUBJECTS,
                "total_runs": MAX_TOTAL_RUNS,
                "session_min": MAX_SESSION_MIN,
                "t_eval_points": MAX_T_EVAL_POINTS,
                "running_jobs": MAX_RUNNING_JOBS,
            },
        }
    )


@app.route("/", methods=["GET"])
def index():
    """The dataset generation page."""
    return app.send_static_file("index.html")


@app.route("/api/simulate", methods=["POST"])
def simulate_subject():
    """Run single subject simulation."""
    data = request.get_json() or {}

    # Validate input
    error = validate_json(data, SIMULATE_SCHEMA)
    if error:
        return jsonify({"error": f"Invalid input: {error}"}), 400

    try:
        # Unset fields keep the library defaults, so the API cannot drift from them.
        geo_keys = ("length", "r_muscle_out", "skin_thickness", "socket_thickness")
        geometry = Geometry(**{k: data[k] for k in geo_keys if k in data})

        liner_name = data.get("liner", "silicone_standard")
        if liner_name not in LINER_LIBRARY:
            return jsonify({"error": f"Unknown liner: {liner_name}"}), 400
        liner = LINER_LIBRARY[liner_name]

        param_keys = (
            "t_ambient", "rh", "q_basal_muscle_vol", "q_walk_muscle_vol", "perfusion_scale",
            "hotspot_heat_w", "loc_gap_resistance", "localized_fraction",
        )  # fmt: skip
        params = ThermalParameters(**{k: data[k] for k in param_keys if k in data})

        # Create subject spec
        spec = SubjectSpec(
            subject_id=data.get("subject_id", "API_SUBJECT"),
            condition=data.get("condition", "healthy"),
            geometry=geometry,
            liner=liner,
            params=params,
        )

        # Simulate
        sim = create_default_simulator(t_eval_points=data.get("t_eval_points", 200))
        result = sim.simulate(spec)

        # Return key time series
        return jsonify(
            {
                "subject_id": spec.subject_id,
                "condition": spec.condition,
                "time_min": result.time_min.tolist(),
                "activity": result.activity.tolist(),
                "T_muscle_c": result.T_muscle.tolist(),
                "T_skin_intact_c": result.T_skin_intact.tolist(),
                "T_skin_localized_c": result.T_skin_localized.tolist(),
                "T_liner_intact_c": result.T_liner_intact.tolist(),
                "T_liner_localized_c": result.T_liner_localized.tolist(),
                "T_socket_c": result.T_socket.tolist(),
                "T_skin_mean_c": result.mean_skin().tolist(),
                "T_liner_mean_c": result.mean_liner().tolist(),
                "hotspot_diff_c": result.hotspot_diff().tolist(),
                "skin_liner_grad_c": result.skin_liner_grad().tolist(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/predict", methods=["POST"])
def predict():
    """Make prediction using trained model."""
    data = request.get_json() or {}

    # Validate input
    error = validate_json(data, PREDICT_SCHEMA)
    if error:
        return jsonify({"error": f"Invalid input: {error}"}), 400

    try:
        model_path = str(confined_path(data.get("model_path", "./models")))
    except OutsideRootError as e:
        return jsonify({"error": str(e)}), 400
    features = data.get("features")
    return_proba = data.get("return_proba", False)
    conformal_alpha = data.get("conformal_alpha", None)

    if features is None:
        return jsonify({"error": "Features required"}), 400

    try:
        clf = ThermalClassifier.load(model_path)
        feature_cols = clf.feature_cols

        # Convert features to DataFrame
        if isinstance(features, dict):
            features = [features]
        feat_df = pd.DataFrame(features)

        # Ensure all required columns present
        missing = [c for c in feature_cols if c not in feat_df.columns]
        if missing:
            return jsonify({"error": f"Missing features: {missing}"}), 400

        # Make predictions with optional probabilities and conformal sets
        result = clf.predict(
            feat_df, feature_cols, return_proba=return_proba, conformal_alpha=conformal_alpha
        )

        response = {"predictions": result[0].tolist()}

        if return_proba:
            proba = result[1]
            response["probabilities"] = proba.tolist()
            response["classes"] = (
                clf.model.classes_.tolist() if hasattr(clf.model, "classes_") else []
            )

        if conformal_alpha is not None:
            conformal_sets = result[-1]  # Last element is conformal sets
            response["conformal_sets"] = conformal_sets
            response["conformal_alpha"] = conformal_alpha

        return jsonify(response)

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/feature_sets", methods=["GET"])
def list_feature_sets():
    """List available feature sets."""
    sets = {
        "sensor_only": SENSOR_ONLY_FEATURES,
        "liner_only": LINER_ONLY_FEATURES,
        "basic_sensor": get_feature_set("basic_sensor"),
        "extended_sensor": get_feature_set("extended_sensor"),
        "all": get_feature_set("all"),
    }
    return jsonify({"feature_sets": sets})


@app.route("/api/calibrate", methods=["POST"])
def calibrate_model():
    """Calibrate model probabilities using held-out data."""
    data = request.get_json() or {}

    try:
        model_path = str(confined_path(data.get("model_path", "./models")))
        data_dir = str(confined_path(data.get("data_dir", "./data")))
    except OutsideRootError as e:
        return jsonify({"error": str(e)}), 400
    feature_set = data.get("feature_set", "sensor_only")
    method = data.get("method", "isotonic")
    cv_folds = data.get("cv_folds", 3)

    try:
        # Load features
        feat_path = Path(data_dir) / f"features_{feature_set}.csv"
        if not feat_path.exists():
            return jsonify({"error": f"Feature file not found: {feat_path}"}), 404

        feat_df = pd.read_csv(feat_path)

        # Load classifier
        clf = ThermalClassifier.load(model_path)
        feature_cols = clf.feature_cols

        # Calibrate
        clf.calibrate(feat_df, feature_cols, method=method, cv=cv_folds)

        # Save calibrated model
        cal_path = Path(model_path) / "calibrated"
        clf.save(str(cal_path))

        return jsonify(
            {
                "status": "calibrated",
                "method": method,
                "cv_folds": cv_folds,
                "saved_to": str(cal_path),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/conformal", methods=["POST"])
def compute_conformal():
    """Compute conformal prediction thresholds."""
    data = request.get_json() or {}

    try:
        model_path = str(confined_path(data.get("model_path", "./models")))
        data_dir = str(confined_path(data.get("data_dir", "./data")))
    except OutsideRootError as e:
        return jsonify({"error": str(e)}), 400
    feature_set = data.get("feature_set", "sensor_only")
    calibration_fraction = data.get("calibration_fraction", 0.2)
    alpha = data.get("alpha", 0.1)

    try:
        # Load features
        feat_path = Path(data_dir) / f"features_{feature_set}.csv"
        if not feat_path.exists():
            return jsonify({"error": f"Feature file not found: {feat_path}"}), 404

        feat_df = pd.read_csv(feat_path)

        # Load classifier
        clf = ThermalClassifier.load(model_path)
        feature_cols = clf.feature_cols

        # Compute conformal scores
        clf.compute_conformal_scores(
            feat_df, feature_cols, calibration_fraction=calibration_fraction
        )
        threshold = clf.get_conformal_threshold(alpha)

        # Save
        clf.save(model_path)

        return jsonify(
            {
                "status": "conformal_computed",
                "alpha": alpha,
                "threshold": threshold,
                "coverage": 1 - alpha,
                "calibration_samples": len(clf.conformal_scores),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/download/<job_id>/<file_type>", methods=["GET"])
def download_file(job_id: str, file_type: str):
    """Download generated dataset files."""
    if job_id not in jobs or jobs[job_id]["status"] != "completed":
        return jsonify({"error": "Job not found or not completed"}), 404

    result = jobs[job_id]["result"]

    download_name = None
    if file_type == "timeseries":
        path = result["timeseries_path"]
    elif file_type == "features":
        path = result["features_path"]
    elif file_type in ("subjects", "metadata", "bundle"):
        path = result[f"{file_type}_path"]
        if file_type == "bundle":
            download_name = f"amputee_thermal_dataset_{job_id[:8]}.zip"
    elif file_type == "timeseries.parquet":
        path = result.get("parquet_paths", {}).get("timeseries")
        if not path:
            return jsonify({"error": "Parquet not available for this job"}), 404
    elif file_type == "features.parquet":
        path = result.get("parquet_paths", {}).get("features")
        if not path:
            return jsonify({"error": "Parquet not available for this job"}), 404
    else:
        return jsonify({"error": "Unknown file type"}), 400

    if not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404

    # Absolute path: Flask resolves a relative one against the package folder.
    return send_file(Path(path).resolve(), as_attachment=True, download_name=download_name)


def main():
    """Entry point for web server."""
    import click

    click.echo("Starting Amputee Thermal Model Web API on 127.0.0.1:5000...")
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()

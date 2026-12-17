"""
Flask web API for the amputee thermal model.

Provides REST endpoints for dataset generation, simulation, and inference.
"""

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
from ..data.features import LINER_ONLY_FEATURES, SENSOR_ONLY_FEATURES, get_feature_set
from ..data.generator import DatasetConfig, DatasetGenerator
from ..ml.classifier import ThermalClassifier

app = Flask(__name__)
# Where dataset jobs write their files, and the only tree from which model and
# data directories may be read (/api/predict, /api/calibrate, /api/conformal).
# Both default to the working directory at start-up; override with the
# environment variables or app.config.
app.config.setdefault("OUTPUT_ROOT", os.environ.get("AMPUTEE_WEB_OUTPUT_ROOT", os.getcwd()))
app.config.setdefault("FILE_ROOT", os.environ.get("AMPUTEE_WEB_FILE_ROOT", os.getcwd()))

CONDITIONS = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]

# Global state for async jobs
jobs = {}

# JSON schemas for input validation
GENERATE_SCHEMA = {
    "type": "object",
    "properties": {
        "n_per_condition": {"type": "integer", "minimum": 1, "maximum": 50},
        "ambient_temps": {
            "type": "array",
            "items": {"type": "number", "minimum": -20, "maximum": 50},
            "minItems": 1,
            "maxItems": 10,
        },
        "humidities": {
            "type": "array",
            "items": {"type": "number", "minimum": 0, "maximum": 1},
            "minItems": 1,
            "maxItems": 10,
        },
        "conditions": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": CONDITIONS,
            },
            "minItems": 1,
            "maxItems": 4,
        },
        "activity": {
            "type": "string",
            "enum": ["rest_walk_rest", "continuous_walk", "intermittent"],
        },
        "t_eval_points": {"type": "integer", "minimum": 50, "maximum": 500},
        "seed": {"type": "integer", "minimum": 0, "maximum": 2**32 - 1},
        "export_parquet": {"type": "boolean"},
    },
    "additionalProperties": False,
}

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
    conditions = {
        "healthy": "Normal vascular and metabolic function",
        "diabetic_vascular": "Reduced perfusion from diabetes/PAD",
        "pre_ulcer_hotspot": "Localized inflammation/pre-ulcer hotspot",
        "ulcer_wound": "Open wound/ulcer with altered thermal properties",
    }
    return jsonify({"conditions": conditions})


@app.route("/api/generate", methods=["POST"])
def generate_dataset():
    """Generate synthetic dataset (async)."""
    data = request.get_json() or {}

    # Validate input
    error = validate_json(data, GENERATE_SCHEMA)
    if error:
        return jsonify({"error": f"Invalid input: {error}"}), 400

    # Parse parameters with security limits
    n_per_condition = min(data.get("n_per_condition", 12), MAX_N_PER_CONDITION)
    ambient_temps = data.get("ambient_temps", [10, 20, 25, 30])
    humidities = data.get("humidities", [0.35, 0.60, 0.85])
    conditions = data.get(
        "conditions", ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]
    )
    activity = data.get("activity", "rest_walk_rest")
    t_eval_points = min(data.get("t_eval_points", 200), MAX_T_EVAL_POINTS)
    seed = data.get("seed", 42)
    export_parquet = data.get("export_parquet", False)

    # Check total subjects limit
    total_subjects = n_per_condition * len(conditions)
    if total_subjects > MAX_TOTAL_SUBJECTS:
        return (
            jsonify(
                {"error": f"Total subjects ({total_subjects}) exceeds limit ({MAX_TOTAL_SUBJECTS})"}
            ),
            400,
        )

    # Create job ID
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "running", "progress": 0, "result": None}

    out_dir = Path(app.config["OUTPUT_ROOT"]).resolve() / f"data_{job_id}"

    # Run in background thread
    def run_generation():
        try:
            config = DatasetConfig(
                n_per_condition=n_per_condition,
                ambient_temps=ambient_temps,
                humidities=humidities,
                conditions=conditions,
                activity_profile=activity,
                t_eval_points=t_eval_points,
                output_dir=str(out_dir),
                save_timeseries=True,
                save_features=True,
            )
            gen = DatasetGenerator(config=config, seed=seed)
            ts_df, feat_df = gen.generate()

            # Save to temp files
            tmpdir = out_dir
            tmpdir.mkdir(parents=True, exist_ok=True)
            ts_path = tmpdir / "timeseries.csv"
            feat_path = tmpdir / "features.csv"
            ts_df.to_csv(ts_path, index=False)
            feat_df.to_csv(feat_path, index=False)

            # Optional Parquet export
            if export_parquet:
                try:
                    ts_parquet = tmpdir / "timeseries.parquet"
                    feat_parquet = tmpdir / "features.parquet"
                    ts_df.to_parquet(ts_parquet, index=False)
                    feat_df.to_parquet(feat_parquet, index=False)
                    parquet_paths = {"timeseries": str(ts_parquet), "features": str(feat_parquet)}
                except ImportError:
                    parquet_paths = {}
            else:
                parquet_paths = {}

            jobs[job_id] = {
                "status": "completed",
                "progress": 100,
                "result": {
                    "n_subjects": len(feat_df["subject_id"].unique()),
                    "n_runs": len(feat_df),
                    "n_timeseries_rows": len(ts_df),
                    "timeseries_path": str(ts_path),
                    "features_path": str(feat_path),
                    "parquet_paths": parquet_paths,
                },
            }
        except Exception as e:
            jobs[job_id] = {"status": "failed", "progress": 0, "error": str(e)}

    thread = threading.Thread(target=run_generation)
    thread.start()

    return jsonify({"job_id": job_id, "status": "running"})


@app.route("/api/jobs/<job_id>", methods=["GET"])
def get_job(job_id: str):
    """Get job status."""
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(jobs[job_id])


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

    if file_type == "timeseries":
        path = result["timeseries_path"]
    elif file_type == "features":
        path = result["features_path"]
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
    return send_file(Path(path).resolve(), as_attachment=True)


def main():
    """Entry point for web server."""
    import click

    click.echo("Starting Amputee Thermal Model Web API on 127.0.0.1:5000...")
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()

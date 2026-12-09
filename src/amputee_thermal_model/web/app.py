"""
Flask web API for the amputee thermal model.

Provides REST endpoints for dataset generation, simulation, and inference.
"""

from flask import Flask, request, jsonify, send_file
import numpy as np
import pandas as pd
import tempfile
import os
import threading
import uuid
from pathlib import Path
from dataclasses import asdict

from ..data.generator import DatasetGenerator, DatasetConfig
from ..data.features import get_feature_set, SENSOR_ONLY_FEATURES
from ..ml.classifier import ThermalClassifier, ModelConfig, HierarchicalClassifier
from ..subjects.generator import VirtualSubjectGenerator, SubjectGenerationConfig
from ..core.model import ThermalSimulator, SubjectSpec, create_default_simulator
from ..core.parameters import ThermalParameters, Geometry, LinerSpec, LINER_LIBRARY, ActivityProfile


app = Flask(__name__)

# Global state for async jobs
jobs = {}


def create_app():
    """Create and configure the Flask app."""
    return app


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "version": "0.1.0"})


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

    # Parse parameters
    n_per_condition = data.get("n_per_condition", 12)
    ambient_temps = data.get("ambient_temps", [10, 20, 25, 30])
    humidities = data.get("humidities", [0.35, 0.60, 0.85])
    conditions = data.get("conditions", ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"])
    activity = data.get("activity", "rest_walk_rest")
    t_eval_points = data.get("t_eval_points", 200)
    seed = data.get("seed", 42)

    # Create job ID
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "running", "progress": 0, "result": None}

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
                output_dir=f"./data_{job_id}",
                save_timeseries=True,
                save_features=True,
            )
            gen = DatasetGenerator(config=config, seed=seed)
            ts_df, feat_df = gen.generate()

            # Save to temp files
            tmpdir = Path(f"./data_{job_id}")
            tmpdir.mkdir(parents=True, exist_ok=True)
            ts_path = tmpdir / "timeseries.csv"
            feat_path = tmpdir / "features.csv"
            ts_df.to_csv(ts_path, index=False)
            feat_df.to_csv(feat_path, index=False)

            jobs[job_id] = {
                "status": "completed",
                "progress": 100,
                "result": {
                    "n_subjects": len(feat_df["subject_id"].unique()),
                    "n_runs": len(feat_df),
                    "n_timeseries_rows": len(ts_df),
                    "timeseries_path": str(ts_path),
                    "features_path": str(feat_path),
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

    # Parse subject specification
    try:
        geometry = Geometry(
            length=data.get("length", 0.14),
            r_muscle_out=data.get("r_muscle_out", 0.040),
            skin_thickness=data.get("skin_thickness", 0.005),
            socket_thickness=data.get("socket_thickness", 0.004),
        )

        liner_name = data.get("liner", "silicone_standard")
        if liner_name not in LINER_LIBRARY:
            return jsonify({"error": f"Unknown liner: {liner_name}"}), 400
        liner = LINER_LIBRARY[liner_name]

        params = ThermalParameters(
            t_ambient=data.get("t_ambient", 25.0),
            rh=data.get("rh", 0.5),
            q_basal_muscle_vol=data.get("q_basal_muscle_vol", 700.0),
            q_walk_muscle_vol=data.get("q_walk_muscle_vol", 2800.0),
            perfusion_scale=data.get("perfusion_scale", 1.0),
            hotspot_heat_w=data.get("hotspot_heat_w", 0.0),
            loc_gap_resistance=data.get("loc_gap_resistance", 0.0),
            localized_fraction=data.get("localized_fraction", 0.15),
        )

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
        return jsonify({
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
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/predict", methods=["POST"])
def predict():
    """Make prediction using trained model."""
    data = request.get_json() or {}

    model_path = data.get("model_path", "./models")
    features = data.get("features")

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

        predictions = clf.predict(feat_df, feature_cols)

        return jsonify({
            "predictions": predictions.tolist(),
            "classes": clf.model.classes_.tolist() if hasattr(clf.model, "classes_") else [],
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/feature_sets", methods=["GET"])
def list_feature_sets():
    """List available feature sets."""
    sets = {
        "sensor_only": SENSOR_ONLY_FEATURES,
        "basic_sensor": get_feature_set("basic_sensor"),
        "extended_sensor": get_feature_set("extended_sensor"),
        "all": get_feature_set("all"),
    }
    return jsonify({"feature_sets": sets})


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
    else:
        return jsonify({"error": "Unknown file type"}), 400

    if not os.path.exists(path):
        return jsonify({"error": "File not found"}), 404

    return send_file(path, as_attachment=True)


def main():
    """Entry point for web server."""
    import click
    click.echo("Starting Amputee Thermal Model Web API...")
    app.run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()
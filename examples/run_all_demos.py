#!/usr/bin/env python
"""
One-Command Showcase: Run All Four Demo Examples

This script runs all four proof-of-concept examples in sequence and saves
publication-ready figures to ./assets/demos/

Usage:
    python examples/run_all_demos.py

Expected runtime: ~30-60 seconds (depends on virtual cohort generation)
Output: ./assets/demos/01_physics_fidelity.png
        ./assets/demos/02_liner_fit_tradeoff.png
        ./assets/demos/03_early_hotspot_sensor_placement.png
        ./assets/demos/04_streaming_edge_inference.png
        ./assets/demos/sample_telemetry.json
"""

import os
import subprocess
import sys
import time
from pathlib import Path

# Force single-threaded joblib to avoid multiprocessing issues on Windows
os.environ["LOKY_MAX_CPU_COUNT"] = "1"
os.environ["JOBLIB_MULTIPROCESSING"] = "0"


def run_example(script_name: str, description: str) -> bool:
    """Run a single example script and return success status."""
    script_path = Path(__file__).parent / script_name

    if not script_path.exists():
        return False

    start = time.time()
    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=180,  # 3 minute timeout per example
        )
        time.time() - start

        if result.returncode == 0:
            # Print last few lines of output
            lines = result.stdout.strip().split("\n")
            for line in lines[-5:]:
                if line.strip():
                    pass
            return True
        else:
            return False

    except subprocess.TimeoutExpired:
        return False
    except Exception:
        return False


def main():

    examples = [
        (
            "01_physics_proof_mathur_klute.py",
            "Physics Fidelity Proof - Mathur 2016 & Klute 2014 Benchmarks",
        ),
        ("02_liner_and_fit_tradeoff.py", "Prosthetic Liner & Socket Fit Design Trade-Offs"),
        (
            "03_early_hotspot_and_sensor_placement.py",
            "Early Hotspot Detection & Wearable Sensor Placement",
        ),
        ("04_streaming_edge_inference.py", "Streaming Edge / IoT Telemetry Simulation"),
    ]

    results = []
    total_start = time.time()

    for script, desc in examples:
        success = run_example(script, desc)
        results.append((script, desc, success))

    time.time() - total_start

    # Summary

    all_passed = True
    for _script, _desc, success in results:
        if not success:
            all_passed = False

    if all_passed:
        output_dir = Path("./assets/demos")
        for _f in sorted(output_dir.glob("*.png")):
            pass
        if (output_dir / "sample_telemetry.json").exists():
            pass
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()

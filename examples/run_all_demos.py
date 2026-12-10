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

import subprocess
import sys
import time
import os
from pathlib import Path

# Force single-threaded joblib to avoid multiprocessing issues on Windows
os.environ['LOKY_MAX_CPU_COUNT'] = '1'
os.environ['JOBLIB_MULTIPROCESSING'] = '0'


def run_example(script_name: str, description: str) -> bool:
    """Run a single example script and return success status."""
    script_path = Path(__file__).parent / script_name
    
    if not script_path.exists():
        print(f"  [FAIL] {script_name} not found")
        return False
    
    print(f"\n{'='*60}")
    print(f"Running: {description}")
    print(f"Script:  {script_name}")
    print(f"{'='*60}")
    
    start = time.time()
    try:
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=180,  # 3 minute timeout per example
        )
        elapsed = time.time() - start
        
        if result.returncode == 0:
            print(f"  [OK] Completed in {elapsed:.1f}s")
            # Print last few lines of output
            lines = result.stdout.strip().split('\n')
            for line in lines[-5:]:
                if line.strip():
                    print(f"    {line}")
            return True
        else:
            print(f"  [FAIL] Failed after {elapsed:.1f}s")
            print(f"    Error: {result.stderr[:500]}")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"  [FAIL] Timed out after 120s")
        return False
    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        return False


def main():
    print("=" * 60)
    print("AMPUTEE THERMAL MODEL - PROOF-OF-CONCEPT PORTFOLIO")
    print("Running All Four Demo Examples")
    print("=" * 60)
    
    examples = [
        ("01_physics_proof_mathur_klute.py", 
         "Physics Fidelity Proof - Mathur 2016 & Klute 2014 Benchmarks"),
        ("02_liner_and_fit_tradeoff.py", 
         "Prosthetic Liner & Socket Fit Design Trade-Offs"),
        ("03_early_hotspot_and_sensor_placement.py", 
         "Early Hotspot Detection & Wearable Sensor Placement"),
        ("04_streaming_edge_inference.py", 
         "Streaming Edge / IoT Telemetry Simulation"),
    ]
    
    results = []
    total_start = time.time()
    
    for script, desc in examples:
        success = run_example(script, desc)
        results.append((script, desc, success))
    
    total_elapsed = time.time() - total_start
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total runtime: {total_elapsed:.1f}s")
    print()
    
    all_passed = True
    for script, desc, success in results:
        status = "[PASS]" if success else "[FAIL]"
        print(f"  {status}  {script}")
        if not success:
            all_passed = False
    
    print()
    if all_passed:
        print("*** ALL EXAMPLES COMPLETED SUCCESSFULLY! ***")
        print()
        print("Generated figures in ./assets/demos/:")
        output_dir = Path("./assets/demos")
        for f in sorted(output_dir.glob("*.png")):
            print(f"  - {f.name}")
        if (output_dir / "sample_telemetry.json").exists():
            print(f"  - sample_telemetry.json")
    else:
        print("WARNING: Some examples failed. Check output above for details.")
        sys.exit(1)
    
    print()
    print("Next steps:")
    print("  1. View figures in ./assets/demos/")
    print("  2. Embed in README.md results gallery")
    print("  3. Use sample_telemetry.json for hardware integration")
    print("  4. Run individual examples with: python examples/01_physics_proof_mathur_klute.py")


if __name__ == "__main__":
    main()
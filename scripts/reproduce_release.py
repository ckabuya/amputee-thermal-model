"""Regenerate every published number of a release from one pinned commit (v0.2.0 P2.5).

Runs, in order, every script and example whose output is quoted in README.md,
CHANGELOG.md, docs/ or the paper drafts. Output goes to
docs/changes/metrics/release_v<version>/:

- one JSON file per report script;
- one .log file with the full output of each command;
- manifest.json with the commit, tree state, versions, commands, exit codes
  and run times.

Documentation quotes numbers only from this directory.

The code tree (src/, scripts/, examples/, pyproject.toml) must be clean, so the
manifest's commit fully determines the code. ``--allow-dirty`` overrides this
for trial runs; the manifest then records ``"dirty": true``.

Usage:
    python scripts/reproduce_release.py [--only NAME ...] [--allow-dirty]
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_PATHS = ["src", "scripts", "examples", "pyproject.toml"]


def _version() -> str:
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version"):
            return line.split("=")[1].strip().strip('"')
    raise RuntimeError("no version in pyproject.toml")


def steps(out: Path) -> list[tuple[str, list[str]]]:
    py = sys.executable
    j = lambda name: str(out / f"{name}.json")  # noqa: E731
    return [
        ("tests", [py, "-m", "pytest", "-q", "-p", "no:cacheprovider"]),
        (
            "validate",
            [
                py,
                "-c",
                "from amputee_thermal_model.cli.main import cli; cli()",
                "validate",
                "--output",
                str(ROOT / "validation_results.json"),
                "--allow-fail",
                "cv_beats_permutation",
                "--allow-fail",
                "unseen_climate_shift",
            ],
        ),
        ("physics_baseline", [py, "scripts/physics_baseline.py", "--json", j("physics_baseline")]),
        ("calibration", [py, "scripts/calibration_report.py", "--json", j("calibration")]),
        ("lumping", [py, "scripts/lumping_error_report.py", "--json", j("lumping")]),
        ("mathur_targets", [py, "scripts/derive_mathur_targets.py", "--json", j("mathur_targets")]),
        (
            "mathur_trajectories",
            [py, "scripts/mathur_trajectory_report.py", "--json", j("mathur_trajectories")],
        ),
        ("ml_holdout", [py, "scripts/ml_holdout_report.py", "--json", j("ml_holdout")]),
        ("sensitivity", [py, "scripts/sensitivity_report.py", "--json", j("sensitivity")]),
        ("runtime", [py, "scripts/runtime_benchmark.py", "--json", j("runtime")]),
        ("basic_simulation", [py, "examples/basic_simulation.py"]),
        ("generate_virtual_cohort", [py, "examples/generate_virtual_cohort.py"]),
        ("train_and_evaluate", [py, "examples/train_and_evaluate.py"]),
        ("benchmark_validation", [py, "examples/benchmark_validation.py"]),
        ("demos", [py, "examples/run_all_demos.py"]),
    ]


def scrub_paths(text: str, root: Path, home: Path) -> str:
    """Replace the repository and home directories with placeholders, in both
    slash styles, so archived logs carry no local paths."""
    for path, tag in ((root, "<repo>"), (home, "<home>")):
        for form in {str(path), path.as_posix()}:
            text = text.replace(form, tag)
    return text


def manifest_command(cmd: list[str], root: Path, home: Path) -> list[str]:
    """Command as recorded in the manifest: the interpreter by name only, and
    every argument with local paths replaced, as in the logs."""
    return [Path(c).name if c == sys.executable else scrub_paths(c, root, home) for c in cmd]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="run only these steps")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args()

    dirty = bool(git("status", "--porcelain", "--", *CODE_PATHS))
    if dirty and not a.allow_dirty:
        sys.exit("code tree is dirty (src/, scripts/, examples/, pyproject.toml): commit first")

    out = ROOT / "docs" / "changes" / "metrics" / f"release_v{_version()}"
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"steps": {}}
    manifest.update(
        {
            "version": _version(),
            "commit": git("rev-parse", "HEAD"),
            "dirty": dirty,
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                p: metadata.version(p)
                for p in ("numpy", "scipy", "pandas", "scikit-learn", "matplotlib")
            },
        }
    )

    env = dict(os.environ, PYTHONIOENCODING="utf-8", MPLBACKEND="Agg")
    for name, cmd in steps(out):
        if a.only and name not in a.only:
            continue
        t0 = time.time()
        print(
            f"[{name}] {' '.join(Path(c).name if c == sys.executable else c for c in cmd)}",
            flush=True,
        )
        with open(out / f"{name}.log", "w", encoding="utf-8") as log:
            rc = subprocess.run(
                cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT
            ).returncode
        log_path = out / f"{name}.log"
        log_path.write_text(
            scrub_paths(log_path.read_text(encoding="utf-8", errors="replace"), ROOT, Path.home()),
            encoding="utf-8",
        )
        dt = time.time() - t0
        manifest["steps"][name] = {
            "command": manifest_command(cmd, ROOT, Path.home()),
            "exit_code": rc,
            "seconds": round(dt, 1),
            "commit": manifest["commit"],
            "dirty": dirty,
        }
        print(f"    exit {rc} in {dt:.0f} s", flush=True)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

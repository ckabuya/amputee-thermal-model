"""Build a dataset from a spec and package it with its metadata (roadmap 3.6).

:func:`build_dataset` is the one code path behind the web interface and
``amputee-thermal generate --spec``. It writes, in ``output_dir``:

* ``timeseries.csv``: model temperatures over time, one row per run and time;
* ``features.csv``: run-level features from the skin-liner interface, seen
  through the sensor model;
* ``subjects.csv``: every geometry, liner and thermal parameter of each
  virtual subject;
* ``metadata.json``: model version and commit, physics basis and preset,
  seed, the resolved spec, the population and sensor models, the DOI, and the
  statement that the data are synthetic;
* ``README.txt`` and ``dataset.zip`` (all of the above in one file).
"""

from __future__ import annotations

import json
import subprocess  # nosec B404 - fixed git command, no shell, no user input
import zipfile
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .. import __version__
from ..core.parameters import Geometry, ThermalParameters
from ..core.presets import SOURCED_PARAMETERS, SOURCED_PROVENANCE
from .generator import DatasetGenerator
from .spec import config_from_spec, resolve_spec, session_minutes

REPOSITORY = "https://github.com/ckabuya/amputee-thermal-model"
CONCEPT_DOI = "10.5281/zenodo.25097430"
RELEASE_DOIS = {
    "0.2.0": "10.5281/zenodo.25097431",
    "0.3.0": "10.5281/zenodo.25129903",
    "0.4.0": "10.5281/zenodo.25308924",
}

SYNTHETIC_STATEMENT = (
    "These data are synthetic. They were computed by amputee-thermal-model, a lumped "
    "bioheat model of a transtibial residual limb in a prosthetic socket; nothing was "
    "measured on people. The condition differences come from assumed priors, not from "
    "patient data. The model has open gaps against published measurements "
    "(docs/limitations.md, section 6): on the sourced basis the bare limb after 30 min "
    "seated is about 2.1 °C too warm (G4), the 30 min walking rise is about a third "
    "of the measured one (G1), and the post-walk cooling in a 10 °C room is about "
    "half the measured one (G2). Use the data to develop and test methods, not as "
    "evidence about patients."
)

FILES = {
    "timeseries.csv": "Model temperatures (degC) over time, one row per run and time point. "
    "True model states, without sensor error.",
    "features.csv": "Run-level features from the skin-liner interface, seen through the "
    "sensor model. Feature names keep the 10/20/35 min labels of the standard session; "
    "with activity_minutes they mean walk onset, walk end and session end.",
    "subjects.csv": "Every geometry, liner and thermal parameter of each virtual subject "
    "(room temperature and humidity are set per run, see features.csv).",
    "metadata.json": "This description.",
    "README.txt": "Plain-text summary.",
}

BUNDLE_FILES = ("timeseries.csv", "features.csv", "subjects.csv", "metadata.json", "README.txt")


def git_commit() -> dict:
    """The commit of the source checkout the package runs from, if any."""
    package = Path(__file__).resolve().parents[1]
    try:
        top = subprocess.run(  # nosec B603 B607 - fixed arguments
            ["git", "rev-parse", "--show-toplevel"],
            cwd=package,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout.strip()
        if not top or Path(top).resolve() != package.parents[1]:
            return {"commit": None, "dirty": None}
        commit = subprocess.run(  # nosec B603 B607 - fixed arguments
            ["git", "rev-parse", "HEAD"],
            cwd=package,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout.strip()
        status = subprocess.run(  # nosec B603 B607 - fixed arguments
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=package,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "dirty": None}
    return {"commit": commit, "dirty": bool(status.strip())}


def subjects_table(subjects) -> pd.DataFrame:
    """One row per subject: every geometry, liner and thermal parameter."""
    rows = []
    for s in subjects:
        row = {"subject_id": s.subject_id, "condition": s.condition}
        row.update({f"geometry.{k}": v for k, v in asdict(s.geometry).items()})
        row.update({f"liner.{k}": v for k, v in asdict(s.liner).items()})
        params = asdict(s.params)
        params.pop("t_ambient")
        params.pop("rh")
        row.update({f"params.{k}": v for k, v in params.items()})
        rows.append(row)
    return pd.DataFrame(rows)


def dataset_metadata(spec: dict, config, n_subjects: int, n_runs: int) -> dict:
    """Everything needed to identify and reproduce a dataset (no local paths)."""
    spec = resolve_spec(spec)
    sourced = spec["basis"] == "sourced"
    return {
        "title": "Synthetic residual-limb temperature dataset (amputee-thermal-model)",
        "synthetic": True,
        "statement": SYNTHETIC_STATEMENT,
        "limitations": f"{REPOSITORY}/blob/main/docs/limitations.md (section 6)",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": {
            "package": "amputee-thermal-model",
            "version": __version__,
            **git_commit(),
            "repository": REPOSITORY,
            "doi_version": RELEASE_DOIS.get(__version__),
            "doi_concept": CONCEPT_DOI,
        },
        "basis": spec["basis"],
        "preset": (
            {"values": dict(SOURCED_PARAMETERS), "sources": dict(SOURCED_PROVENANCE)}
            if sourced
            else None
        ),
        "seed": spec["seed"],
        "spec": spec,
        "counts": {"subjects": n_subjects, "runs": n_runs},
        "session": {
            "activity": spec["activity"],
            "minutes": session_minutes(spec),
            "phases_min": spec["activity_minutes"],
            "t_eval_points": spec["t_eval_points"],
            "initial_state": "resting steady state with the prosthesis on",
        },
        "feature_signal": config.feature_signal,
        "sensor_model": asdict(config.sensor_model),
        "subject_population": asdict(config.subject_config),
        "code_defaults": {
            "geometry": asdict(Geometry()),
            "thermal": asdict(ThermalParameters()),
        },
        "files": FILES,
        "reproduce": "amputee-thermal generate --spec metadata.json --output-dir <dir>",
    }


def readme_text(metadata: dict) -> str:
    """The plain-text README that goes in the zip."""
    model = metadata["model"]
    lines = [
        metadata["title"],
        "",
        metadata["statement"],
        "",
        f"Model: {model['package']} {model['version']}"
        + (f", commit {model['commit']}" if model["commit"] else ""),
        f"Cite: doi:{model['doi_version'] or model['doi_concept']}"
        + ("" if model["doi_version"] else " (concept DOI, all versions)"),
        f"Physics basis: {metadata['basis']}; seed {metadata['seed']}",
        f"Subjects: {metadata['counts']['subjects']}; runs: {metadata['counts']['runs']}",
        "",
        "Files:",
        *[f"  {name}: {text}" for name, text in metadata["files"].items()],
        "",
        f"Reproduce: {metadata['reproduce']}",
        "",
    ]
    return "\n".join(lines)


def build_dataset(
    spec: dict | None,
    output_dir: str | Path,
    progress: Callable[[int, int], None] | None = None,
    catalog_entry: dict | None = None,
) -> dict:
    """Generate the dataset a spec describes and write the bundle to ``output_dir``.

    ``catalog_entry`` (name, title, caveat) is recorded in the metadata of a
    ready-made dataset (data/catalog.py). Returns the resolved spec, the data
    frames and the written paths.
    """
    spec = resolve_spec(spec)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    config, seed = config_from_spec(spec, output_dir=str(out))
    gen = DatasetGenerator(config=config, seed=seed)
    ts_df, feat_df = gen.generate(progress=progress)
    subj_df = subjects_table(gen.subjects)
    metadata = dataset_metadata(spec, config, len(subj_df), len(feat_df))
    metadata["counts"]["timeseries_rows"] = len(ts_df)
    if catalog_entry is not None:
        metadata["catalog"] = dict(catalog_entry)

    paths = {
        "timeseries": out / "timeseries.csv",
        "features": out / "features.csv",
        "subjects": out / "subjects.csv",
        "metadata": out / "metadata.json",
        "readme": out / "README.txt",
    }
    ts_df.to_csv(paths["timeseries"], index=False)
    feat_df.to_csv(paths["features"], index=False)
    subj_df.to_csv(paths["subjects"], index=False)
    paths["metadata"].write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    paths["readme"].write_text(readme_text(metadata), encoding="utf-8")

    if spec["export_parquet"]:
        try:
            ts_df.to_parquet(out / "timeseries.parquet", index=False)
            feat_df.to_parquet(out / "features.parquet", index=False)
            paths["timeseries_parquet"] = out / "timeseries.parquet"
            paths["features_parquet"] = out / "features.parquet"
        except ImportError:
            pass

    paths["bundle"] = out / "dataset.zip"
    with zipfile.ZipFile(paths["bundle"], "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in BUNDLE_FILES:
            zf.write(out / name, arcname=name)

    return {
        "spec": spec,
        "metadata": metadata,
        "timeseries": ts_df,
        "features": feat_df,
        "subjects": subj_df,
        "paths": paths,
    }


def spec_from_file(path: str | Path) -> dict:
    """Read a spec, or the spec inside a bundle's ``metadata.json``."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("spec"), dict) and "model" in data:
        return data["spec"]
    return data


__all__ = [
    "BUNDLE_FILES",
    "CONCEPT_DOI",
    "RELEASE_DOIS",
    "SYNTHETIC_STATEMENT",
    "build_dataset",
    "dataset_metadata",
    "git_commit",
    "readme_text",
    "spec_from_file",
    "subjects_table",
]

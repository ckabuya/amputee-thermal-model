"""Ready-made datasets (roadmap 3.6, step 3).

Each entry is an ordinary dataset spec (data/spec.py) with a title, a
description and a caveat, so the CLI (``amputee-thermal catalog NAME``), the
web page and Python give the same data. A built dataset is cached on disk in
a folder named after the entry, the model version and a hash of the resolved
spec: a new model version or a changed spec gets a new folder and is built
afresh, so a cached dataset never outlives the model that made it.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

from .. import __version__
from ..core.parameters import LINER_LIBRARY
from .bundle import BUNDLE_FILES, build_dataset
from .spec import STANDARD_CONDITIONS, n_runs, resolve_spec

CATALOG: dict[str, dict] = {
    "condition_comparison": {
        "title": "Condition comparison",
        "description": (
            "Ten virtual subjects for each of the four standard conditions on the sourced "
            "basis, in a 20 °C and a 25 °C room at 50 % humidity, standard rest–walk–rest "
            "session, realistic sensors."
        ),
        "caveat": ("The condition differences come from assumed priors, not from patient data."),
        "spec": {
            "basis": "sourced",
            "n_per_condition": 10,
            "conditions": STANDARD_CONDITIONS,
            "ambient_temps": [20.0, 25.0],
            "humidities": [0.5],
            "seed": 2026,
        },
    },
    "liner_comparison": {
        "title": "Liner comparison",
        "description": (
            "Twenty healthy and twenty pre-ulcer subjects on the sourced basis, each given "
            "one of the four library liners at random in equal shares, in a 25 °C room at "
            "35 % and 85 % humidity."
        ),
        "caveat": (
            "Liners are assigned at random, so the groups are near, not exactly, equal in "
            "size. Liner properties other than conductivity are assumed (parameter ledger)."
        ),
        "spec": {
            "basis": "sourced",
            "n_per_condition": 20,
            "conditions": ["healthy", "pre_ulcer_hotspot"],
            "ambient_temps": [25.0],
            "humidities": [0.35, 0.85],
            "liners": list(LINER_LIBRARY),
            "seed": 2027,
        },
    },
    "cold_room_session": {
        "title": "Cold-room session",
        "description": (
            "Twelve healthy and twelve diabetic-vascular subjects on the sourced basis in a "
            "10 °C room at 50 % humidity, standard rest–walk–rest session. Each session "
            "starts at the resting steady state in the cold room."
        ),
        "caveat": (
            "Against the one published 10 °C session (Mathur et al. 2016), the model's "
            "post-walk cooling is about half the measured one (gap G2, limitations.md "
            "section 6). The arterial cold response of the sourced "
            "basis is inactive, because the sessions start in equilibrium with the room."
        ),
        "spec": {
            "basis": "sourced",
            "n_per_condition": 12,
            "conditions": ["healthy", "diabetic_vascular"],
            "ambient_temps": [10.0],
            "humidities": [0.5],
            "seed": 2028,
        },
    },
}


def entry(name: str) -> dict:
    """A catalogue entry with its resolved spec; KeyError if unknown."""
    item = CATALOG[name]
    spec = resolve_spec(item["spec"])
    return {
        "name": name,
        "title": item["title"],
        "description": item["description"],
        "caveat": item["caveat"],
        "spec": spec,
        "subjects": spec["n_per_condition"] * len(spec["conditions"]),
        "runs": n_runs(spec),
    }


def cache_key(name: str) -> str:
    """Folder name: entry, model version and a hash of the resolved spec."""
    spec = entry(name)["spec"]
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:12]
    return f"{name}-v{__version__}-{digest}"


def cache_dir(root: str | Path, name: str) -> Path:
    return Path(root) / "catalog" / cache_key(name)


def cached(root: str | Path, name: str) -> Path | None:
    """The cached build of ``name`` for this model version, or None."""
    folder = cache_dir(root, name)
    if not all((folder / f).exists() for f in (*BUNDLE_FILES, "dataset.zip")):
        return None
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    if meta["model"]["version"] != __version__ or meta["spec"] != entry(name)["spec"]:
        return None
    return folder


def build(
    root: str | Path,
    name: str,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Build ``name`` into the cache (or reuse it) and return its folder."""
    hit = cached(root, name)
    if hit is not None:
        return hit
    item = entry(name)
    final = cache_dir(root, name)
    final.parent.mkdir(parents=True, exist_ok=True)
    # Build beside the target and move it in, so a half-written folder is
    # never taken for a finished one.
    partial = final.parent / f".{final.name}.{uuid.uuid4().hex[:8]}.partial"
    try:
        build_dataset(
            item["spec"],
            partial,
            progress=progress,
            catalog_entry={k: item[k] for k in ("name", "title", "caveat")},
        )
        if final.exists():
            shutil.rmtree(final)
        partial.rename(final)
    finally:
        if partial.exists():
            shutil.rmtree(partial, ignore_errors=True)
    return final


__all__ = ["CATALOG", "build", "cache_dir", "cache_key", "cached", "entry"]

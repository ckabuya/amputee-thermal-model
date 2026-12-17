"""Read the parameter ledger shipped with the package (roadmap 1.2, 3.6).

``parameter_ledger.csv`` is a copy of ``docs/parameters.csv``, written by
``scripts/build_parameter_ledger.py`` and checked against it by the test suite,
so that an installed package can show each parameter's status and limits.
"""

from __future__ import annotations

import csv
import io
from functools import lru_cache
from importlib import resources

# Evidence column -> status tag shown to users.
STATUS_TAGS = {"S": "sourced", "C": "calibrated", "A": "assumed", "-": "input"}


@lru_cache(maxsize=1)
def read_ledger() -> dict[str, dict[str, str]]:
    """Ledger rows keyed by parameter id (the code field name)."""
    text = resources.files("amputee_thermal_model").joinpath("parameter_ledger.csv")
    rows = csv.DictReader(io.StringIO(text.read_text(encoding="utf-8")))
    return {row["id"]: row for row in rows}


def status_tag(param_id: str) -> str:
    """``sourced``, ``calibrated``, ``assumed`` or ``input`` for a ledger id."""
    return STATUS_TAGS.get(read_ledger()[param_id]["evidence"], "assumed")


def population_range(param_id: str) -> tuple[float, float]:
    """The ledger's population bounds (``pop_min``, ``pop_max``) for an id."""
    row = read_ledger()[param_id]
    return float(row["pop_min"]), float(row["pop_max"])


__all__ = ["STATUS_TAGS", "population_range", "read_ledger", "status_tag"]

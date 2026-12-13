"""The parameter ledger (docs/parameters.csv) must agree with the code (roadmap 1.2).

If a default, population prior, calibration bound or sensitivity range changes in
the code, update docs/parameters.csv, then run
``python scripts/build_parameter_ledger.py`` to regenerate docs/parameters.md.
"""

from __future__ import annotations

import dataclasses
import importlib.util
from pathlib import Path

import pytest

from amputee_thermal_model.core import parameters as params_mod
from amputee_thermal_model.core import solver as solver_mod
from amputee_thermal_model.subjects.generator import SubjectGenerationConfig
from amputee_thermal_model.validation.calibration import PARAMETER_BOUNDS
from amputee_thermal_model.validation.sensitivity import DEFAULT_FACTORS

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location(
    "build_parameter_ledger", ROOT / "scripts" / "build_parameter_ledger.py"
)
ledger = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ledger)

ROWS = ledger.read_rows()
BY_ID = {r["id"]: r for r in ROWS}

NAMESPACE = {
    "P": params_mod,
    "S": solver_mod,
    "TP": params_mod.ThermalParameters(),
    "GEO": params_mod.Geometry(),
}

# ThermalParameters floats that are numerical settings or legacy switches, not
# physical parameters.
NOT_PHYSICAL = {"rtol", "atol", "max_step", "lateral_conductance_s"}

ROLES = {
    "fixed",
    "population",
    "population (by condition)",
    "calibrated",
    "calibrated (one fit)",
    "calibration bound",
    "sensitivity",
    "scenario",
}


def _close(a: float, b: float) -> bool:
    return a == pytest.approx(b, rel=1e-12, abs=0.0)


def test_ids_unique():
    assert len(BY_ID) == len(ROWS)


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_default_matches_code(row):
    value = eval(row["code"], {}, NAMESPACE)  # noqa: S307 - trusted repo file
    if row["default"] == "":  # optional parameter, off by default (e.g. pre_ambient_c)
        assert value is None, row["code"]
        return
    assert _close(float(row["default"]), float(value)), row["code"]


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_role_and_evidence_vocabulary(row):
    roles = {x.strip() for x in row["role"].split(";")}
    assert roles <= ROLES, roles - ROLES
    assert row["evidence"] in {"S", "C", "A", "S/A", "-"}


def test_population_priors_match_generator():
    cfg = SubjectGenerationConfig()
    rows = [r for r in ROWS if r["pop_code"]]
    assert rows
    for r in rows:
        c = r["pop_code"]
        assert _close(float(r["pop_mean"]), getattr(cfg, f"{c}_mean")), r["id"]
        assert _close(float(r["pop_sd"]), getattr(cfg, f"{c}_std")), r["id"]
        if r["pop_min"]:
            assert _close(float(r["pop_min"]), getattr(cfg, f"{c}_min")), r["id"]
            assert _close(float(r["pop_max"]), getattr(cfg, f"{c}_max")), r["id"]
        else:
            assert not hasattr(cfg, f"{c}_min"), f"{r['id']}: generator has bounds"


def test_calibration_bounds_match():
    in_ledger = {r["factor"] or r["id"]: r for r in ROWS if r["cal_low"]}
    assert set(in_ledger) == set(PARAMETER_BOUNDS)
    for name, (lo, hi) in PARAMETER_BOUNDS.items():
        assert _close(float(in_ledger[name]["cal_low"]), lo), name
        assert _close(float(in_ledger[name]["cal_high"]), hi), name


def test_sensitivity_ranges_match():
    in_ledger = {r["factor"]: r for r in ROWS if r["sens_low"]}
    assert set(in_ledger) == {f.name for f in DEFAULT_FACTORS}
    for f in DEFAULT_FACTORS:
        assert _close(float(in_ledger[f.name]["sens_low"]), f.low), f.name
        assert _close(float(in_ledger[f.name]["sens_high"]), f.high), f.name


def test_every_physical_parameter_is_in_the_ledger():
    codes = {r["code"] for r in ROWS}
    for fld in dataclasses.fields(params_mod.ThermalParameters):
        if fld.type in ("float", float) and fld.name not in NOT_PHYSICAL:
            assert f"TP.{fld.name}" in codes, fld.name
    for name in params_mod.LINER_LIBRARY:
        for attr in ("k", "rho", "cp", "thickness_m", "moisture_escape_factor"):
            assert f"P.LINER_LIBRARY['{name}'].{attr}" in codes, (name, attr)


def test_markdown_is_up_to_date():
    expected = ledger.render(ROWS)
    actual = ledger.MD_PATH.read_text(encoding="utf-8")
    assert actual == expected, "run: python scripts/build_parameter_ledger.py"

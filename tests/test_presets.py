"""Sourced preset: reproduces the headline (G4c central, re-run after S1)
configuration and leaves the code defaults unchanged."""

import json
from dataclasses import fields
from pathlib import Path

import numpy as np
import pytest

from amputee_thermal_model.core import Geometry, ThermalParameters, presets
from amputee_thermal_model.validation import calibration as cal

ROOT = Path(__file__).resolve().parents[1]
G4C = ROOT / "docs" / "changes" / "metrics" / "rerun_s1" / "g4c_dermis_skin.json"


@pytest.fixture(scope="module")
def g4c():
    return json.loads(G4C.read_text(encoding="utf-8"))["rows"][0]


def test_geometry_matches_g4c_central(g4c):
    g = presets.sourced_geometry()
    ref = g4c["geometry_mm"]
    assert g.r_muscle_out * 1e3 == pytest.approx(ref["muscle_radius"], abs=1e-9)
    assert g.fat_thickness * 1e3 == pytest.approx(ref["fat"], abs=1e-9)
    assert g.skin_thickness * 1e3 == pytest.approx(ref["skin"], abs=1e-9)
    assert g.r_skin_out * 1e3 == pytest.approx(presets.SOURCED_OUTER_RADIUS_MM)


def test_parameters_match_g4c_central(g4c):
    p = presets.sourced_parameters()
    for k, v in g4c["fixed"].items():
        assert getattr(p, k) == v
    assert p.hyperemia_factor == pytest.approx(g4c["fit"]["hyperemia_factor"], abs=1e-6)


def test_reproduces_g4c_central_observables(g4c, monkeypatch):
    geom, params = presets.sourced()
    monkeypatch.setattr(cal, "Geometry", lambda: geom)
    monkeypatch.setattr(
        cal, "MATHUR_START", {"initial_state": "steady_state", "pre_ambient_c": 23.0}
    )
    theta = {k: getattr(params, k) for k in presets.SOURCED_PARAMETERS}
    got = {f"{o['study']}:{o['key']}": o["model"] for o in cal.predict(theta)}
    want = {f"{o['study']}:{o['key']}": o["model"] for o in g4c["observations"]}
    assert got.keys() == want.keys()
    np.testing.assert_allclose([got[k] for k in want], list(want.values()), atol=1e-6)


def test_defaults_unchanged():
    assert Geometry().fat_thickness == 0.0
    assert Geometry().r_muscle_out == 0.040
    p = ThermalParameters()
    assert p.perfusion_scale == 1.0
    assert p.arterial_cold_coeff == 0.0
    assert p.hyperemia_factor == 4.0


def test_every_value_has_provenance():
    names = {f.name for f in fields(ThermalParameters)}
    assert set(presets.SOURCED_PARAMETERS) <= names
    assert set(presets.SOURCED_PARAMETERS) <= set(presets.SOURCED_PROVENANCE)
    for k in ("r_muscle_out", "fat_thickness", "skin_thickness"):
        assert k in presets.SOURCED_PROVENANCE


def test_overrides():
    p = presets.sourced_parameters(perfusion_scale=1.2, t_ambient=10.0)
    assert p.perfusion_scale == 1.2 and p.t_ambient == 10.0
    assert p.q_basal_skin_vol == presets.SOURCED_PARAMETERS["q_basal_skin_vol"]
    with pytest.raises(TypeError):
        presets.sourced_parameters(not_a_field=1.0)
    g = presets.sourced_geometry(socket_thickness=0.005)
    assert g.socket_thickness == 0.005


def test_fat_area_keeps_outer_radius():
    lo = presets.sourced_geometry(fat_area_mm2=0.0)
    hi = presets.sourced_geometry(fat_area_mm2=3260.3)
    assert lo.fat_thickness == pytest.approx(0.0, abs=1e-15)
    assert hi.fat_thickness > presets.sourced_geometry().fat_thickness
    for g in (lo, hi):
        assert g.r_skin_out * 1e3 == pytest.approx(45.0)
    with pytest.raises(ValueError):
        presets.sourced_geometry(fat_area_mm2=-1.0)
    with pytest.raises(ValueError):
        presets.sourced_geometry(skin_thickness_mm=50.0)

"""SA1: the sourced-basis sensitivity evaluation reproduces G4c central and
leaves the calibration module's process state unchanged."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from amputee_thermal_model.validation import calibration as cal
from amputee_thermal_model.validation import sensitivity as sens

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sa1_sourced_sensitivity", ROOT / "scripts" / "sa1_sourced_sensitivity.py"
)
sa1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sa1)

REF = ROOT / "docs" / "changes" / "metrics" / "rerun_s1" / "g4c_dermis_skin.json"


def test_central_reproduces_g4c_rerun():
    ref = json.loads(REF.read_text(encoding="utf-8"))["rows"][0]
    assert ref["fixed"] == sa1.SOURCED_FIXED
    assert ref["fit"]["hyperemia_factor"] == pytest.approx(sa1.CENTRAL_HYPEREMIA, abs=1e-6)
    want = {f"{o['study']}:{o['key']}": o["model"] for o in ref["observations"]}
    got = sa1.evaluate(sa1.central())
    np.testing.assert_allclose(got, [want[k] for k in sens.OUTPUTS], atol=1e-6)


def test_geometry_matches_g4c_central():
    ref = json.loads(REF.read_text(encoding="utf-8"))["rows"][0]["geometry_mm"]
    g = sa1.geometry(sa1.FAT)
    assert g.r_muscle_out * 1e3 == pytest.approx(ref["muscle_radius"], abs=1e-9)
    assert g.fat_thickness * 1e3 == pytest.approx(ref["fat"], abs=1e-9)
    assert g.skin_thickness * 1e3 == pytest.approx(ref["skin"], abs=1e-9)
    # Outer tissue radius is fixed; more fat means a smaller muscle core.
    lo, hi = sa1.geometry(sa1.FAT - sa1.FAT_SD), sa1.geometry(sa1.FAT + sa1.FAT_SD)
    for x in (lo, hi):
        assert (x.r_muscle_out + x.fat_thickness + x.skin_thickness) * 1e3 == pytest.approx(45.0)
    assert lo.fat_thickness < g.fat_thickness < hi.fat_thickness


def test_process_state_restored():
    start, geom = dict(cal.MATHUR_START), cal.Geometry
    sa1.evaluate({"hyperemia_factor": 2.0, "fat_area_mm2": 1000.0})
    assert cal.MATHUR_START == start
    assert cal.Geometry is geom


def test_factor_box():
    names = [f.name for f in sa1.FACTORS]
    assert len(names) == len(set(names)) == len(sens.DEFAULT_FACTORS) + 5
    assert sa1.FACTORS[: len(sens.DEFAULT_FACTORS)] == sens.DEFAULT_FACTORS
    for f in sa1.FACTORS:
        assert f.low < f.high
    # Each sourced-only factor's range contains its central (headline) value.
    central = {"fat_area_mm2": sa1.FAT, "skin_exercise_factor": 1.0,
               "interface_friction_w_m2": 0.0, **sa1.SOURCED_FIXED}  # fmt: skip
    for f in sa1.SOURCED_FACTORS:
        assert f.low <= central[f.name] <= f.high


def test_fat_area_changes_bare_limb_monotonically():
    """More fat insulates the skin from the perfused core: cooler bare limb."""
    j = sens.OUTPUTS.index("ghoseiri_2021:bare_limb_surface_c")
    t = [sa1.evaluate({"fat_area_mm2": a})[j] for a in (500.0, 1862.9, 3200.0)]
    assert t[0] > t[1] > t[2]

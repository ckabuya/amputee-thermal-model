"""DE1: cells and measured values follow the pre-registration, and the basis
reproduces the sourced bare-limb value of the calibration."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
_spec = importlib.util.spec_from_file_location(
    "de1_distal_end_reference", ROOT / "scripts" / "de1_distal_end_reference.py"
)
de1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(de1)


def test_cells_and_targets_match_preregistration():
    assert de1.CELLS == [("E0", 0.25, 1.0), ("ES", 0.13, 1.0), ("ER", 0.25, 2.0)]
    assert de1.ROWS == (0.25, 0.5, 0.75)
    assert de1.MEASURED_ROWS == {"proximal": 28.3, "middle": 28.0, "distal": 26.9}
    assert de1.DEFICIT_MEASURED == pytest.approx(28.0 - 26.9)
    assert (de1.GRAND_MEAN, de1.GRAND_SD) == (27.7, 0.83)


def test_basis_reproduces_sourced_bare_limb():
    geom, params = de1.basis()
    assert geom.skin_thickness == pytest.approx(0.0025)
    assert de1.lumped_bare_limb(geom, params) == pytest.approx(29.81, abs=0.005)  # RS1/SB1

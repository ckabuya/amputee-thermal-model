"""2-D distal-end reference (DE1): agreement with the 1-D reference away from
the end, grid convergence, energy balance and the effect of the distal face."""

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.validation import reference_2d as r2
from amputee_thermal_model.validation import reference_fd as fd

GEOM = Geometry(r_muscle_out=0.0283, fat_thickness=0.0142, skin_thickness=0.0025)
PARAMS = ThermalParameters(t_ambient=23.0, perfusion_scale=0.7)


@pytest.fixture(scope="module")
def one_d():
    return fd.bare_limb_surface_temperature(GEOM, LINER_LIBRARY["silicone_standard"], PARAMS)


def test_insulated_end_reproduces_1d_reference_at_mid_limb(one_d):
    res = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.25, insulated_end=True))
    assert r2.side_surface_at(res, 0.125) == pytest.approx(one_d, abs=0.002)


def test_open_end_cools_only_near_the_end(one_d):
    res = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.25))
    assert r2.side_surface_at(res, 0.05) == pytest.approx(one_d, abs=0.002)
    assert res["side_surface_c"][-1] < one_d - 0.1  # the last side cell feels the end
    assert res["end_surface_c"].min() < one_d


def test_grid_convergence():
    a = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.13))
    b = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.13, grid=r2.Grid2D(scale=2)))
    for f in (0.25, 0.5, 0.75):
        assert r2.side_surface_at(a, f * 0.13) == pytest.approx(
            r2.side_surface_at(b, f * 0.13), abs=0.005
        )


def test_larger_end_area_cools_the_end_more():
    a = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.25))
    b = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.25, end_area_factor=2.0))
    assert np.all(b["end_surface_c"] < a["end_surface_c"])


def test_rejects_too_short_or_tapered():
    with pytest.raises(ValueError):
        r2.build_model(GEOM, PARAMS, 0.01)
    with pytest.raises(ValueError):
        r2.build_model(Geometry(distal_taper_ratio=0.8), PARAMS, 0.25)


@pytest.mark.parametrize("insulated", [True, False])
def test_energy_balance(insulated):
    res = r2.solve_steady(r2.build_model(GEOM, PARAMS, 0.13, insulated_end=insulated))
    assert res["Q_tissue_w"] == pytest.approx(res["Q_surface_w"], rel=1e-6)

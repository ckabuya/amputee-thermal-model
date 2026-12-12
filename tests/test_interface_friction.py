"""Liner-socket friction heat, hypothesis 2.4 (off by default)."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.core.solver import compute_conductances, create_ode_system

FRIC = ThermalParameters(interface_friction_w_m2=20.0)


def _ode(params, has_localized, activity=1.0, doffed=False):
    geom = Geometry().with_liner(LINER_LIBRARY["silicone_standard"])
    liner = LINER_LIBRARY["silicone_standard"]
    c = compute_conductances(geom, liner, params)
    return create_ode_system(
        c,
        liner,
        params,
        lambda _t: activity,
        has_localized,
        geometry=geom,
        doffed_fn=lambda _t: doffed,
    )


@pytest.mark.parametrize("has_localized", [True, False])
def test_energy_identity_includes_friction(has_localized):
    params = FRIC if has_localized else replace(FRIC, k_skin_loc=0.42)
    ode = _ode(params, has_localized)
    rng = np.random.default_rng(2)
    n = ode.n_temp
    for _ in range(20):
        y = np.concatenate([rng.uniform(25, 37, n), rng.uniform(0, 0.02, 2), [1.0, 0.2]])
        dy = ode(0.0, y)
        t = ode.heat_terms(0.0, y)
        rhs = t["Q_metabolic"] + t["Q_perfusion"] + t["Q_friction"] - t["Q_evaporation"]
        rhs -= t["Q_ambient"]
        assert float(ode.capacitances @ dy[:n]) == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_friction_power_equals_flux_times_area():
    ode = _ode(FRIC, True, activity=0.5)
    y = np.concatenate([np.full(ode.n_temp, 32.0), [0.0, 0.0, 0.5, 0.0]])
    q = ode.heat_terms(0.0, y)["Q_friction"]
    assert q == pytest.approx(20.0 * 0.5 * ode.skin_area_m2, rel=1e-12)


@pytest.mark.parametrize("activity,doffed", [(0.0, False), (1.0, True)])
def test_no_friction_at_rest_or_doffed(activity, doffed):
    ode = _ode(FRIC, True, activity=activity, doffed=doffed)
    y = np.concatenate([np.full(ode.n_temp, 32.0), [0.0, 0.0, activity, 0.0]])
    assert ode.heat_terms(0.0, y)["Q_friction"] == 0.0


def test_default_is_off():
    ode = _ode(ThermalParameters(), True)
    y = np.concatenate([np.full(ode.n_temp, 32.0), [0.0, 0.0, 1.0, 0.0]])
    assert ode.heat_terms(0.0, y)["Q_friction"] == 0.0

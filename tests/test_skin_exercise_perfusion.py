"""Exercise-driven skin perfusion, hypothesis 2.2b (off by default)."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.core.solver import (
    compute_conductances,
    create_ode_system,
    skin_exercise_multiplier,
)

SKIN = ThermalParameters(skin_exercise_factor=3.0)


def _ode(params, has_localized=True, activity=1.0):
    geom = Geometry().with_liner(LINER_LIBRARY["silicone_standard"])
    liner = LINER_LIBRARY["silicone_standard"]
    c = compute_conductances(geom, liner, params)
    return create_ode_system(c, liner, params, lambda _t: activity, has_localized, geometry=geom)


def test_multiplier_is_linear_in_lagged_activity():
    assert skin_exercise_multiplier(0.0, SKIN) == 1.0
    assert skin_exercise_multiplier(0.5, SKIN) == pytest.approx(2.0)
    assert skin_exercise_multiplier(1.0, SKIN) == pytest.approx(3.0)
    assert skin_exercise_multiplier(2.0, SKIN) == pytest.approx(3.0)


def test_default_is_off():
    assert skin_exercise_multiplier(1.0, ThermalParameters()) == 1.0


@pytest.mark.parametrize("has_localized", [True, False])
def test_energy_identity_holds(has_localized):
    params = SKIN if has_localized else replace(SKIN, k_skin_loc=0.42)
    ode = _ode(params, has_localized)
    rng = np.random.default_rng(5)
    n = ode.n_temp
    for _ in range(20):
        y = np.concatenate([rng.uniform(25, 37, n), rng.uniform(0, 0.02, 2), [0.7, 0.2]])
        dy = ode(0.0, y)
        t = ode.heat_terms(0.0, y)
        rhs = t["Q_metabolic"] + t["Q_perfusion"] + t["Q_friction"] - t["Q_evaporation"]
        rhs -= t["Q_ambient"]
        assert float(ode.capacitances @ dy[:n]) == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_skin_perfusion_heat_scales_with_multiplier():
    # Skin colder than arterial blood: perfusion warms it, more so with E > 1.
    q = {}
    for name, params in (("off", ThermalParameters()), ("on", SKIN)):
        ode = _ode(params)
        y = np.concatenate([np.full(ode.n_temp, 30.0), [0.0, 0.0, 1.0, 0.0]])
        y[0] = 37.0  # muscle at arterial temperature contributes ~nothing extra
        q[name] = ode.heat_terms(0.0, y)["Q_perfusion"]
    assert q["on"] > q["off"]


def test_no_effect_at_rest():
    out = []
    for params in (ThermalParameters(), SKIN):
        ode = _ode(params, activity=0.0)
        y_rest = np.concatenate([np.full(ode.n_temp, 32.0), [0.0, 0.0, 0.0, 0.0]])
        out.append(ode(0.0, y_rest))
    np.testing.assert_allclose(out[0], out[1], rtol=0, atol=0)

"""Reflex skin vasoconstriction in a cold session, VC1 (off by default)."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.core.solver import (
    SKIN_REFLEX_DROP_C,
    SKIN_REFLEX_TIMES_MIN,
    compute_conductances,
    create_ode_system,
    skin_reflex_multiplier,
)

# Mathur 10 °C session after the 23 °C warm start, central gain (VC1).
COLD = ThermalParameters(skin_reflex_gain_per_c=0.181, pre_ambient_c=23.0, t_ambient=10.0)


def _ode(params, has_localized=True, activity=0.0):
    geom = Geometry().with_liner(LINER_LIBRARY["silicone_standard"])
    liner = LINER_LIBRARY["silicone_standard"]
    c = compute_conductances(geom, liner, params)
    return create_ode_system(c, liner, params, lambda _t: activity, has_localized, geometry=geom)


def test_table_is_monotone_and_starts_at_zero():
    assert SKIN_REFLEX_DROP_C[0] == 0.0
    assert len(SKIN_REFLEX_TIMES_MIN) == len(SKIN_REFLEX_DROP_C)
    assert all(b > a for a, b in zip(SKIN_REFLEX_DROP_C, SKIN_REFLEX_DROP_C[1:]))


def test_hand_values_from_preregistration():
    # (23 - 10)/16 = 0.8125 of the Inoue drop: 2.76, 3.56, 4.44 °C at 10, 20, 35 min.
    for t_min, drop in ((10, 3.40), (20, 4.38), (35, 5.46)):
        expect = 1.0 - 0.181 * 0.8125 * drop
        assert skin_reflex_multiplier(COLD, t_min * 60.0) == pytest.approx(expect, abs=1e-12)
    assert skin_reflex_multiplier(COLD, 600.0) == pytest.approx(0.50, abs=0.005)
    assert skin_reflex_multiplier(COLD, 2100.0) == pytest.approx(0.20, abs=0.005)
    # Linear interpolation between table times; held beyond 60 min.
    mid = 1.0 - 0.181 * 0.8125 * (3.40 + 3.93) / 2
    assert skin_reflex_multiplier(COLD, 12.5 * 60.0) == pytest.approx(mid, abs=1e-12)
    assert skin_reflex_multiplier(COLD, 7200.0) == skin_reflex_multiplier(COLD, 3600.0)


def test_off_cases():
    assert skin_reflex_multiplier(ThermalParameters(), 1200.0) == 1.0  # default gain 0
    assert skin_reflex_multiplier(COLD, None) == 1.0  # steady state
    assert skin_reflex_multiplier(COLD, 0.0) == 1.0  # session start
    assert skin_reflex_multiplier(replace(COLD, t_ambient=25.0), 1200.0) == 1.0  # warmer room
    assert skin_reflex_multiplier(replace(COLD, pre_ambient_c=None), 1200.0) == 1.0


def test_floor():
    strong = replace(COLD, skin_reflex_gain_per_c=1.0)
    assert skin_reflex_multiplier(strong, 2100.0) == pytest.approx(0.1)
    assert skin_reflex_multiplier(replace(strong, skin_reflex_min=0.3), 2100.0) == pytest.approx(
        0.3
    )


@pytest.mark.parametrize("has_localized", [True, False])
def test_energy_identity_holds(has_localized):
    params = COLD if has_localized else replace(COLD, k_skin_loc=0.42)
    ode = _ode(params, has_localized)
    rng = np.random.default_rng(11)
    n = ode.n_temp
    for _ in range(20):
        y = np.concatenate([rng.uniform(25, 37, n), rng.uniform(0, 0.02, 2), [0.3, 0.1]])
        t = float(rng.uniform(0, 3000))
        dy = ode(t, y)
        h = ode.heat_terms(t, y)
        rhs = h["Q_metabolic"] + h["Q_perfusion"] + h["Q_friction"] - h["Q_evaporation"]
        rhs -= h["Q_ambient"]
        assert float(ode.capacitances @ dy[:n]) == pytest.approx(rhs, rel=1e-9, abs=1e-9)


def test_reflex_lowers_perfusion_heat():
    # Skin colder than arterial blood gains less perfusion heat as the reflex
    # deepens (A1 is off, so only the reflex changes with time).
    ode = _ode(COLD)
    y = np.concatenate([np.full(ode.n_temp, 30.0), [0.0, 0.0, 0.0, 0.0]])
    y[0] = 37.0
    h0, h1 = ode.heat_terms(0.0, y), ode.heat_terms(2100.0, y)
    assert h0["skin_reflex_multiplier"] == 1.0
    assert h1["skin_reflex_multiplier"] == pytest.approx(skin_reflex_multiplier(COLD, 2100.0))
    assert h1["Q_perfusion"] < h0["Q_perfusion"]

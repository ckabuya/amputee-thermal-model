"""v0.2.0 P2.2: Morris and Sobol sensitivity analysis."""

import numpy as np
import pytest

from amputee_thermal_model.validation.calibration import OBSERVATIONS, predict
from amputee_thermal_model.validation.sensitivity import (
    DEFAULT_FACTORS,
    OUTPUTS,
    Factor,
    evaluate,
    morris_indices,
    morris_sample,
    reach,
    run_morris,
    run_sobol,
    saltelli_sample,
)

PI = np.pi
ISHIGAMI = tuple(Factor(f"x{i}", -PI, PI, "test") for i in (1, 2, 3))


def ishigami(theta, a=7.0, b=0.1):
    x1, x2, x3 = theta["x1"], theta["x2"], theta["x3"]
    return np.array([np.sin(x1) + a * np.sin(x2) ** 2 + b * x3**4 * np.sin(x1)])


def ishigami_exact(a=7.0, b=0.1):
    v1 = 0.5 * (1 + b * PI**4 / 5) ** 2
    v2 = a**2 / 8
    v13 = b**2 * PI**8 * (1 / 18 - 1 / 50)
    v = v1 + v2 + v13
    return np.array([v1, v2, 0.0]) / v, np.array([v1 + v13, v2, v13]) / v


def test_sobol_recovers_ishigami_indices():
    """Analytic: S1 = (0.314, 0.442, 0), ST = (0.558, 0.442, 0.244)."""
    res = run_sobol(ISHIGAMI, n=4096, func=ishigami, n_boot=50)
    s1, st = ishigami_exact()
    np.testing.assert_allclose(res["S1"][:, 0], s1, atol=0.03)
    np.testing.assert_allclose(res["ST"][:, 0], st, atol=0.03)
    # The bootstrap intervals cover the exact values.
    for key, exact in (("S1", s1), ("ST", st)):
        lo, hi = res[f"{key}_ci"][:, :, 0]
        assert np.all(lo - 0.01 <= exact) and np.all(exact <= hi + 0.01)
    assert res["n_runs"] == 4096 * 5


def test_morris_is_exact_for_a_linear_model():
    factors = tuple(Factor(f"x{i}", 0.0, 1.0, "test") for i in range(4))
    c = np.array([3.0, -1.0, 0.5, 0.0])

    def lin(theta):
        return np.array([sum(c[i] * theta[f"x{i}"] for i in range(4))])

    res = run_morris(factors, r=10, func=lin)
    np.testing.assert_allclose(res["mu"][:, 0], c, atol=1e-12)
    np.testing.assert_allclose(res["mu_star"][:, 0], np.abs(c), atol=1e-12)
    np.testing.assert_allclose(res["sigma"][:, 0], 0.0, atol=1e-12)


def test_morris_flags_interaction_through_sigma():
    factors = tuple(Factor(f"x{i}", 0.0, 1.0, "test") for i in range(3))
    res = run_morris(factors, r=30, func=lambda t: np.array([t["x0"] * t["x1"]]))
    assert res["sigma"][0, 0] > 0.1 and res["sigma"][1, 0] > 0.1
    assert res["mu_star"][2, 0] == pytest.approx(0.0)


def test_morris_trajectories_change_one_factor_per_step():
    X = morris_sample(k=5, r=8, seed=3)
    assert X.shape == (8, 6, 5)
    assert X.min() >= 0.0 and X.max() <= 1.0
    for traj in X:
        steps = np.diff(traj, axis=0)
        assert np.all((np.abs(steps) > 1e-12).sum(axis=1) == 1)
        np.testing.assert_allclose(np.abs(steps).sum(axis=1), 2.0 / 3.0)
        # every factor moves exactly once
        assert sorted(np.argmax(np.abs(steps), axis=1)) == list(range(5))
    out = morris_indices(X, X[:, :, :1] * 2.0)
    np.testing.assert_allclose(out["mu"][:, 0], [2.0, 0, 0, 0, 0], atol=1e-12)


def test_saltelli_sample_requires_power_of_two():
    A, B = saltelli_sample(3, 64)
    assert A.shape == B.shape == (64, 3)
    with pytest.raises(ValueError, match="power of two"):
        saltelli_sample(3, 100)


def test_factor_ranges_are_documented_and_contain_defaults():
    from amputee_thermal_model import ThermalParameters

    p = ThermalParameters()
    for f in DEFAULT_FACTORS:
        assert f.low < f.high and f.source
        default = 1.0 if f.name == "liner_k_scale" else getattr(p, f.name)
        assert f.low <= default <= f.high, f.name


def test_evaluate_matches_calibration_predictions_at_defaults():
    vals = evaluate({})
    pred = {f"{r['study']}:{r['key']}": r["model"] for r in predict()}
    assert len(OUTPUTS) == len(OBSERVATIONS)
    np.testing.assert_allclose(vals, [pred[o] for o in OUTPUTS], atol=1e-12)


def test_liner_conductivity_scale_acts_on_the_socket_studies():
    base = evaluate({}, ["klute_2014:rest_end_c", "ghoseiri_2021:bare_limb_surface_c"])
    half = evaluate(
        {"liner_k_scale": 0.6}, ["klute_2014:rest_end_c", "ghoseiri_2021:bare_limb_surface_c"]
    )
    assert half[0] > base[0]  # a more insulating liner keeps the skin warmer
    assert half[1] == pytest.approx(base[1])  # bare limb: no liner


def test_reach_reports_extremes_and_argmax():
    factors = (Factor("a", 0.0, 2.0, "t"),)
    U = np.array([[0.0], [0.5], [1.0]])
    Y = np.array([[1.0], [3.0], [2.0]])
    out = reach(Y, U, factors)
    assert out[0]["min"] == 1.0 and out[0]["max"] == 3.0
    assert out[0]["argmax"] == {"a": 1.0}

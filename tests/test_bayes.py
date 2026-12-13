"""Grid Bayesian calibration (roadmap 2.5)."""

import numpy as np
import pytest

from amputee_thermal_model.validation.bayes import (
    GridEvaluation,
    evaluate_grid,
    leave_one_study_out_posterior,
    posterior_summary,
)
from amputee_thermal_model.validation.calibration import Observation


def _linear_grid(n=201, sd=(0.2, 0.3), meas=(1.0, 2.0)):
    """Two observations that each read one parameter directly: y1 = a, y2 = b."""
    a = np.linspace(-1.0, 3.0, n)
    b = np.linspace(0.0, 4.0, n)
    obs = (
        Observation("s1", "y1", meas[0], sd[0], 5, "synthetic", "-"),
        Observation("s2", "y2", meas[1], sd[1], 5, "synthetic", "-"),
    )
    model = np.stack(np.meshgrid(a, b, indexing="ij"), axis=-1)
    return GridEvaluation(("a", "b"), (a, b), obs, model, {})


def test_linear_gaussian_posterior_matches_analytic():
    s = posterior_summary(_linear_grid(), draws=40000)
    pa, pb = s["parameters"]["a"], s["parameters"]["b"]
    assert pa["mean"] == pytest.approx(1.0, abs=0.01)
    assert pb["mean"] == pytest.approx(2.0, abs=0.01)
    assert pa["sd"] == pytest.approx(0.2, rel=0.03)
    assert pb["sd"] == pytest.approx(0.3, rel=0.03)
    assert pa["q95"] == pytest.approx([1.0 - 1.96 * 0.2, 1.0 + 1.96 * 0.2], abs=0.03)
    # Predictive adds the observation scatter: sd sqrt(2) for y1.
    lo, hi = s["observations"][0]["predictive_95"]
    assert (hi - lo) / 2 == pytest.approx(1.96 * 0.2 * np.sqrt(2), rel=0.05)
    assert all(o["measured_inside_predictive_95"] for o in s["observations"])


def test_held_out_study_is_not_in_the_likelihood():
    s = posterior_summary(_linear_grid(), held_out="s2")
    assert [o["in_likelihood"] for o in s["observations"]] == [True, False]
    # b is now informed by nothing: its posterior is the uniform prior on [0, 4].
    pb = s["parameters"]["b"]
    assert pb["mean"] == pytest.approx(2.0, abs=0.01)
    assert pb["sd"] == pytest.approx(4.0 / np.sqrt(12), rel=0.02)
    assert pb["mass_at_bound"]["low"] == pytest.approx(1 / 201, rel=0.01)


def test_loso_covers_each_study_once():
    out = leave_one_study_out_posterior(_linear_grid())
    assert [r["held_out"] for r in out] == ["s1", "s2"]


def test_mass_at_bound_flags_a_truncated_posterior():
    s = posterior_summary(_linear_grid(meas=(-1.5, 2.0)))  # a below its lower bound
    assert s["parameters"]["a"]["mass_at_bound"]["low"] > 0.05


def test_real_model_small_grid_runs():
    grid = evaluate_grid(n=3, studies=["ghoseiri_2021"])
    assert grid.model.shape == (3, 3, 1)
    s = posterior_summary(grid, draws=1000)
    assert set(s["parameters"]) == {"perfusion_scale", "hyperemia_factor"}
    assert np.isfinite(s["observations"][0]["model_mean"])

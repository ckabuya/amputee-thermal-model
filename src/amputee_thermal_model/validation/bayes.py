"""Grid Bayesian calibration with posterior predictive intervals (roadmap 2.5).

Only the calibrated parameters get a posterior; every other parameter stays
at its ledger value (``fixed``). With two calibrated parameters the posterior
is evaluated exactly on a regular grid. That needs no sampler, no extra
dependency, and gives the same answer on every run.

Model:
    prior       uniform over ``calibration.PARAMETER_BOUNDS`` (the physiological
                bounds used by the least-squares calibration)
    likelihood  independent Gaussians, z = (model - measured) / sd per observation,
                with sd the between-subject SD of each observation (the same
                weights as the least-squares fit), so log L = -chi²/2
    predictive  for each observation, the model value at parameters drawn from
                the posterior, plus a N(0, sd²) draw for a new subject or study
                mean. Two intervals are reported: parameter uncertainty only
                ("model"), and including that scatter ("predictive").

Leave-one-study-out reuses the same grid of model evaluations: the posterior
for each held-out study drops that study's terms from the likelihood.

The prior is a hard box. When posterior mass piles up at a bound, the
interval is truncated by the prior, not by the data; ``mass_at_bound``
reports it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .calibration import OBSERVATIONS, PARAMETER_BOUNDS, STUDY_MODELS, Observation, predict


@dataclass
class GridEvaluation:
    """Model values on a parameter grid: ``model[i, j, k]`` is observation k."""

    param_names: tuple[str, str]
    axes: tuple[np.ndarray, np.ndarray]
    observations: tuple[Observation, ...]
    model: np.ndarray
    fixed: dict

    def z(self) -> np.ndarray:
        meas = np.array([o.value for o in self.observations])
        sd = np.array([o.sd for o in self.observations])
        return (self.model - meas) / sd


def evaluate_grid(
    param_names: Sequence[str] = ("perfusion_scale", "hyperemia_factor"),
    n: int = 41,
    fixed: dict | None = None,
    bounds: dict[str, tuple[float, float]] | None = None,
    observations: Sequence[Observation] = OBSERVATIONS,
    studies: Sequence[str] | None = None,
) -> GridEvaluation:
    """Evaluate every observation on an ``n x n`` grid inside the bounds."""
    if len(param_names) != 2:
        raise ValueError("the grid posterior is implemented for two parameters")
    fixed = dict(fixed or {})
    bounds = {**PARAMETER_BOUNDS, **(bounds or {})}
    studies = list(studies or STUDY_MODELS)
    obs = tuple(o for o in observations if o.study in studies)
    axes = tuple(np.linspace(*bounds[p], n) for p in param_names)
    model = np.empty((n, n, len(obs)))
    index = {(o.study, o.key): k for k, o in enumerate(obs)}
    for i, a in enumerate(axes[0]):
        for j, b in enumerate(axes[1]):
            theta = {**fixed, param_names[0]: float(a), param_names[1]: float(b)}
            for r in predict(theta, studies, obs):
                model[i, j, index[(r["study"], r["key"])]] = r["model"]
    return GridEvaluation(tuple(param_names), axes, obs, model, fixed)


def _weights(grid: GridEvaluation, use: np.ndarray) -> np.ndarray:
    chi2 = np.sum(grid.z()[..., use] ** 2, axis=-1)
    logw = -0.5 * (chi2 - chi2.min())
    w = np.exp(logw)
    return w / w.sum()


def _quantiles(values: np.ndarray, weights: np.ndarray, qs=(0.025, 0.5, 0.975)) -> list[float]:
    order = np.argsort(values)
    cdf = np.cumsum(weights[order])
    return [float(values[order][min(np.searchsorted(cdf, q), len(cdf) - 1)]) for q in qs]


def _predictive(grid, w, k, rng, draws):
    flat_w = w.ravel()
    model_k = grid.model[..., k].ravel()
    sd = grid.observations[k].sd
    idx = rng.choice(flat_w.size, size=draws, p=flat_w)
    pred = model_k[idx] + rng.normal(0.0, sd, size=draws)
    lo_m, med_m, hi_m = _quantiles(model_k, flat_w)
    lo_p, hi_p = np.quantile(pred, [0.025, 0.975])
    return {
        "model_mean": float(np.sum(flat_w * model_k)),
        "model_95": [lo_m, hi_m],
        "predictive_95": [float(lo_p), float(hi_p)],
    }


def posterior_summary(
    grid: GridEvaluation,
    held_out: str | None = None,
    draws: int = 20000,
    seed: int = 0,
) -> dict:
    """Posterior of the parameters and predictive intervals per observation.

    With ``held_out`` the likelihood omits that study; its observations are then
    out-of-sample predictions.
    """
    rng = np.random.default_rng(seed)
    use = np.array([o.study != held_out for o in grid.observations])
    w = _weights(grid, use)
    out = {"held_out": held_out, "parameters": {}, "observations": []}
    for ax, name in enumerate(grid.param_names):
        marg = w.sum(axis=1 - ax)
        vals = grid.axes[ax]
        mean = float(np.sum(marg * vals))
        out["parameters"][name] = {
            "mean": mean,
            "sd": float(np.sqrt(np.sum(marg * (vals - mean) ** 2))),
            "q95": [_quantiles(vals, marg)[0], _quantiles(vals, marg)[2]],
            "mass_at_bound": {"low": float(marg[0]), "high": float(marg[-1])},
        }
    i, j = np.unravel_index(np.argmax(w), w.shape)
    out["map"] = {
        grid.param_names[0]: float(grid.axes[0][i]),
        grid.param_names[1]: float(grid.axes[1][j]),
    }
    for k, o in enumerate(grid.observations):
        p = _predictive(grid, w, k, rng, draws)
        lo, hi = p["predictive_95"]
        out["observations"].append(
            {
                "study": o.study,
                "key": o.key,
                "measured": o.value,
                "sd": o.sd,
                "in_likelihood": bool(use[k]),
                **p,
                "measured_inside_predictive_95": bool(lo <= o.value <= hi),
            }
        )
    return out


def leave_one_study_out_posterior(grid: GridEvaluation, **kw) -> list[dict]:
    """Posterior predictive for each study when it is left out of the likelihood."""
    studies = sorted({o.study for o in grid.observations})
    return [posterior_summary(grid, held_out=s, **kw) for s in studies]

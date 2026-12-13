"""Global sensitivity analysis: Morris screening and Sobol indices (v0.2.0 P2.2).

Which uncertain inputs control the quantities the model is compared with, and
can any combination inside the stated ranges reproduce the measurements?

* **Morris elementary effects** (Morris 1991; mu* of Campolongo et al. 2007):
  cheap screening. ``mu_star`` is the mean absolute change of the output when
  one factor moves by Δ = 2/3 of its range, expressed per full range;
  ``sigma`` (spread of the effects) flags non-linearity or interaction.
* **Sobol indices** with Saltelli sampling: first-order ``S1`` (Saltelli et al.
  2010 estimator) and total ``ST`` (Jansen 1999 estimator), with bootstrap
  confidence intervals. ``ST ≈ 0`` means the factor can be fixed without
  changing the output variance; ``ST − S1`` measures interaction.
* **Reach**: the minimum and maximum of each output over all samples, i.e.
  whether the measured value is attainable inside the factor box at all.

The estimators are implemented here with NumPy and ``scipy.stats.qmc`` (no
SALib dependency) and are verified against the Ishigami function, whose
indices are known analytically (tests/test_sensitivity.py).

Factor ranges are documented per factor (``Factor.source``): the
calibration's physiological bounds where they exist, otherwise stated
assumptions. Factors are sampled uniformly. The model outputs are the
calibration observables of ``validation.calibration`` (study conditions,
protocols and initial states as there).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

import numpy as np
from scipy.stats import qmc

from ..core.parameters import ThermalParameters
from .calibration import OBSERVATIONS, STUDY_CONDITIONS, STUDY_MODELS


@dataclass(frozen=True)
class Factor:
    """One uncertain input, sampled uniformly on [low, high]."""

    name: str
    low: float
    high: float
    source: str

    def scale(self, u: np.ndarray) -> np.ndarray:
        return self.low + np.asarray(u) * (self.high - self.low)


# ThermalParameters fields, plus ``liner_k_scale`` (multiplies the liner
# conductivity of every study).
DEFAULT_FACTORS: tuple[Factor, ...] = (
    Factor("perfusion_scale", 0.3, 2.0, "calibration bound (P2.1)"),
    Factor("hyperemia_factor", 1.0, 8.0, "calibration bound; 8x intact leg, Mortensen 2007"),
    Factor("hyperemia_tau_s", 10.0, 60.0, "17-28 s measured (MacDonald 1998), widened"),
    Factor("arterial_flow_exponent", 0.0, 2.0, "calibration bound (P0.5 assumption n = 1)"),
    Factor("t_arterial", 34.0, 36.5, "ASSUMED range around 35 °C resting arterial"),
    Factor("q_basal_muscle_vol", 350.0, 1400.0, "ASSUMED: default 700 W/m3, x0.5 to x2"),
    Factor("q_walk_muscle_vol", 1000.0, 8000.0, "calibration bound"),
    Factor("h_base", 3.0, 12.0, "exposed skin; calibration bound (still indoor air)"),
    Factor("h_socket_base", 3.0, 12.0, "socket surface; still air 3.3-4.6 to moving indoor air"),
    Factor("h_walk_scale", 1.0, 3.0, "ASSUMED: default 2"),
    Factor("core_rise_walk_c", 0.0, 1.0, "calibration bound (P1.6)"),
    Factor("core_tau_s", 300.0, 1800.0, "ASSUMED: default 900 s, x1/3 to x2"),
    Factor("interface_gap_resistance", 0.0, 0.01, "ASSUMED: 0 to ~0.25 mm air gap"),
    Factor("liner_k_scale", 0.6, 1.5, "liner library spans 0.085-0.18 W/m K"),
)

OUTPUTS: tuple[str, ...] = tuple(f"{o.study}:{o.key}" for o in OBSERVATIONS)


def evaluate(theta: dict[str, float], outputs: Sequence[str] = OUTPUTS) -> np.ndarray:
    """Model value of each output for one factor setting (``study:key`` names)."""
    theta = dict(theta)
    liner_k_scale = float(theta.pop("liner_k_scale", 1.0))
    studies = sorted({o.split(":")[0] for o in outputs})
    values: dict[str, float] = {}
    for study in studies:
        cond = STUDY_CONDITIONS[study]
        params = replace(ThermalParameters(), t_ambient=cond["t_ambient"], rh=cond["rh"], **theta)
        for key, v in STUDY_MODELS[study](params, liner_k_scale=liner_k_scale).items():
            values[f"{study}:{key}"] = v
    return np.array([values[o] for o in outputs])


def _evaluate_unit(
    U: np.ndarray,
    factors: Sequence[Factor],
    func: Callable[[dict[str, float]], np.ndarray],
) -> np.ndarray:
    rows = []
    for u in U:
        theta = {f.name: float(f.scale(x)) for f, x in zip(factors, u, strict=True)}
        rows.append(np.atleast_1d(func(theta)))
    return np.array(rows)


# ---------------------------------------------------------------- Morris


def morris_sample(k: int, r: int, levels: int = 4, seed: int = 0) -> np.ndarray:
    """``r`` one-at-a-time trajectories in the unit cube, shape (r, k+1, k).

    Grid {0, 1/(p-1), ..., 1} with p = ``levels`` (even); step
    Δ = p / (2(p-1)). Each trajectory starts at a random grid point and
    changes the factors in random order by +Δ or -Δ (whichever stays in the
    cube).
    """
    rng = np.random.default_rng(seed)
    delta = levels / (2.0 * (levels - 1))
    grid = np.arange(levels) / (levels - 1)
    out = np.empty((r, k + 1, k))
    for t in range(r):
        x = rng.choice(grid, size=k)
        out[t, 0] = x
        for j, i in enumerate(rng.permutation(k)):
            x = x.copy()
            x[i] = x[i] + delta if x[i] + delta <= 1.0 + 1e-12 else x[i] - delta
            out[t, j + 1] = x
    return out


def morris_indices(X: np.ndarray, Y: np.ndarray) -> dict[str, np.ndarray]:
    """Elementary effects from trajectories ``X`` (r, k+1, k) and outputs
    ``Y`` (r, k+1, m). Effects are per unit of normalised range, so ``mu_star``
    is in output units per full factor range."""
    r, kp1, k = X.shape
    m = Y.shape[2]
    ee = np.empty((r, k, m))
    for t in range(r):
        for j in range(k):
            dx = X[t, j + 1] - X[t, j]
            i = int(np.argmax(np.abs(dx)))
            ee[t, i] = (Y[t, j + 1] - Y[t, j]) / dx[i]
    return {
        "mu": ee.mean(axis=0),
        "mu_star": np.abs(ee).mean(axis=0),
        "sigma": ee.std(axis=0, ddof=1) if r > 1 else np.zeros((k, m)),
        "effects": ee,
    }


def run_morris(
    factors: Sequence[Factor] = DEFAULT_FACTORS,
    r: int = 20,
    seed: int = 0,
    func: Callable[[dict[str, float]], np.ndarray] = evaluate,
) -> dict:
    k = len(factors)
    X = morris_sample(k, r, seed=seed)
    Y = _evaluate_unit(X.reshape(-1, k), factors, func).reshape(r, k + 1, -1)
    res = morris_indices(X, Y)
    res["Y"] = Y.reshape(-1, Y.shape[2])
    res["X"] = X.reshape(-1, k)
    return res


# ---------------------------------------------------------------- Sobol


def saltelli_sample(k: int, n: int, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Matrices A and B (n, k) from one scrambled Sobol sequence in 2k dims."""
    if n & (n - 1):
        raise ValueError("n must be a power of two (Sobol sequence balance)")
    base = qmc.Sobol(d=2 * k, scramble=True, seed=seed).random(n)
    return base[:, :k], base[:, k:]


def sobol_indices(
    fA: np.ndarray, fB: np.ndarray, fAB: np.ndarray, n_boot: int = 200, seed: int = 0
) -> dict[str, np.ndarray]:
    """S1 (Saltelli 2010) and ST (Jansen 1999) with bootstrap 95 % intervals.

    ``fA``, ``fB``: (n, m); ``fAB``: (k, n, m), where AB_i is A with column i
    taken from B.
    """

    def est(idx):
        a, b, ab = fA[idx], fB[idx], fAB[:, idx]
        var = np.var(np.concatenate([a, b]), axis=0, ddof=1)
        var = np.where(var > 0, var, np.nan)
        s1 = np.mean(b[None] * (ab - a[None]), axis=1) / var
        st = 0.5 * np.mean((a[None] - ab) ** 2, axis=1) / var
        return s1, st

    n = fA.shape[0]
    s1, st = est(np.arange(n))
    rng = np.random.default_rng(seed)
    boots = [est(rng.integers(0, n, n)) for _ in range(n_boot)]
    s1_b = np.array([b[0] for b in boots])
    st_b = np.array([b[1] for b in boots])
    return {
        "S1": s1,
        "ST": st,
        "S1_ci": np.nanpercentile(s1_b, [2.5, 97.5], axis=0),
        "ST_ci": np.nanpercentile(st_b, [2.5, 97.5], axis=0),
    }


def run_sobol(
    factors: Sequence[Factor] = DEFAULT_FACTORS,
    n: int = 256,
    seed: int = 0,
    func: Callable[[dict[str, float]], np.ndarray] = evaluate,
    n_boot: int = 200,
) -> dict:
    """n (k + 2) model runs."""
    k = len(factors)
    A, B = saltelli_sample(k, n, seed)
    fA = _evaluate_unit(A, factors, func)
    fB = _evaluate_unit(B, factors, func)
    fAB = np.empty((k, n, fA.shape[1]))
    for i in range(k):
        AB = A.copy()
        AB[:, i] = B[:, i]
        fAB[i] = _evaluate_unit(AB, factors, func)
    res = sobol_indices(fA, fB, fAB, n_boot=n_boot, seed=seed)
    allY = np.concatenate([fA, fB, fAB.reshape(-1, fA.shape[1])])
    allU = np.concatenate([A, B, *[np.where(np.arange(k) == i, B, A) for i in range(k)]])
    res.update({"Y": allY, "U": allU, "n_runs": n * (k + 2)})
    return res


def reach(Y: np.ndarray, U: np.ndarray, factors: Sequence[Factor]) -> list[dict]:
    """Minimum and maximum of each output over the samples, with the factor
    setting that attains the maximum."""
    out = []
    for j in range(Y.shape[1]):
        i_max = int(np.argmax(Y[:, j]))
        out.append(
            {
                "min": float(Y[:, j].min()),
                "max": float(Y[:, j].max()),
                "argmax": {f.name: float(f.scale(U[i_max, c])) for c, f in enumerate(factors)},
            }
        )
    return out

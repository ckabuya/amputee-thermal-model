"""Calibration against verified published observations (v0.2.0 P2.1).

v0.1.x fitted three parameters to three points of one benchmark (zero degrees
of freedom) and reported the RMSE of that fit as validation. This module
instead:

1. keeps a registry of **verified** observations, each with a measured value,
   an uncertainty (between-subject SD) and its provenance;
2. fits a small set of shared physiological parameters by weighted least
   squares on z-residuals ``(model - measured) / SD``;
3. reports degrees of freedom, parameters that end on a bound, and the
   parameter covariance and correlation matrix from the Jacobian;
4. predicts each study from a fit to the *other* studies
   (leave-one-study-out), which is the honest test of predictive skill.

All studies share one physiology (the fitted parameters plus defaults); only
the documented study conditions (ambient, protocol, initial state) differ.
Observations whose provenance is unconfirmed are not used. Mathur 2016 was
added in P2.1a once its targets were derived from the raw files.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.optimize import least_squares

from ..core.parameters import LINER_LIBRARY, ActivityProfile, Geometry, ThermalParameters
from ..core.solver import (
    SKIN_EMISSIVITY,
    bare_limb_steady_state,
    compute_conductances,
    convective_coefficient,
    exposed_surface_loss,
    simulate_subject,
)
from ..subjects.profiles import MATHUR_PROSTHESIS


@dataclass(frozen=True)
class Observation:
    """One published, verified measurement."""

    study: str
    key: str
    value: float  # °C (absolute) or °C change
    sd: float  # between-subject SD of the quantity (°C)
    n: int
    source: str  # citation and where in the paper the number comes from
    doi: str
    sd_derivation: str = "reported"


# Klute 2014: the SDs of the changes are derived from the reported 95 % CIs of
# the mean change, SD = sqrt(n) * half-width / t(0.975, n-1), n = 9, t = 2.306.
_T_8 = 2.306

# Peery 2005 Table 2: per-subject mean skin temperature (°C, mean of the 14
# sites) in the first minute after donning, the last minute of the 15-min rest
# and the last minute of the 10-min walk, subjects 1-5. The SDs of the two
# changes are the between-subject SDs of the per-subject differences (n = 5).
# Until v0.4.0 they were assumed (0.5 °C), because the abstract gives none.
_PEERY_DONNING = (30.5, 31.1, 32.6, 32.6, 30.0)
_PEERY_REST_END = (30.7, 32.0, 33.2, 33.9, 30.7)
_PEERY_WALK_END = (32.0, 32.6, 33.7, 35.7, 31.3)


def _sd_of_change(before: Sequence[float], after: Sequence[float]) -> float:
    """Sample SD of per-subject changes, rounded to 0.01 °C."""
    return round(float(np.std(np.subtract(after, before), ddof=1)), 2)


OBSERVATIONS: tuple[Observation, ...] = (
    Observation(
        "klute_2014", "rest_end_c", 31.0, 1.5, 9,
        "Klute et al. 2014, doi:10.1007/s11999-014-3741-4, abstract: 31.0 ± 1.5 °C at end "
        "of 60-min seated rest (mean of 16 sites)",
        doi="10.1007/s11999-014-3741-4",
    ),
    Observation(
        "klute_2014", "walk_change_c", 3.1, 3.0 * 0.7 / _T_8, 9,
        "Klute 2014 abstract: +3.1 °C after 30-min treadmill walk, 95 % CI 2.4-3.8",
        doi="10.1007/s11999-014-3741-4",
        sd_derivation="from 95 % CI of the mean change (t, n = 9)",
    ),
    Observation(
        "klute_2014", "recovery_change_c", -0.9, 3.0 * 0.35 / _T_8, 9,
        "Klute 2014 abstract: -0.9 °C after 60-min seated rest, 95 % CI 0.5-1.2",
        doi="10.1007/s11999-014-3741-4",
        sd_derivation="from 95 % CI of the mean change (t, n = 9)",
    ),
    Observation(
        "peery_2005", "rest_change_c", 0.8, _sd_of_change(_PEERY_DONNING, _PEERY_REST_END), 5,
        "Peery et al. 2005, doi:10.1682/jrrd.2004.01.0013, abstract and Table 2: +0.8 °C "
        "after donning and 15-min seated rest (14 sites, n = 5)",
        doi="10.1682/jrrd.2004.01.0013",
        sd_derivation="from Table 2 per-subject means: SD of the 5 changes, donning to rest end",
    ),
    Observation(
        "peery_2005", "walk_change_c", 0.9, _sd_of_change(_PEERY_REST_END, _PEERY_WALK_END), 5,
        "Peery 2005 abstract: total +1.7 °C after a further 10-min walk, so +0.9 °C from the "
        "rest end to the walk end (Table 2: 32.2 to 33.1 °C, including the 3-min transfer)",
        doi="10.1682/jrrd.2004.01.0013",
        sd_derivation="from Table 2 per-subject means: SD of the 5 changes, rest end to walk end",
    ),
    Observation(
        "ghoseiri_2021", "bare_limb_surface_c", 27.7, 0.83, 8,
        "Ghoseiri et al. 2021, doi:10.33137/cpoj.v4i1.35070: 27.73 (SD 0.83) °C, bare "
        "residual limb after 30 min seated without prosthesis, 23 °C room (12 sites, n = 8)",
        doi="10.33137/cpoj.v4i1.35070",
    ),
    # Mathur 2016 (v0.2.0 P2.1a): derived from the raw Strathclyde files by
    # scripts/derive_mathur_targets.py; mean of the two subjects. Changes only:
    # the absolute levels differ by up to 5 °C between sessions of the same
    # subject and the pre-protocol history is undocumented. SD = SD of the two
    # subjects, floored at 0.5 °C (two values cannot estimate a spread).
    *(
        Observation(
            "mathur_2016", key, value, max(0.5, sd2), 2,
            f"Mathur et al. 2016 data, doi:10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8: "
            f"{label}, subjects 1 and 2 = {pair}",
            doi="10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8",
            sd_derivation="SD of 2 subjects, floored at 0.5 °C",
        )
        for key, value, sd2, pair, label in (
            ("walk_change_10c", 0.25, 0.76, "-0.29 / +0.78",
             "10 °C, change over the 10-min walk (last minute 9-10 -> 19-20 min)"),
            ("recovery_change_10c", -1.69, 0.21, "-1.54 / -1.84",
             "10 °C, change over the 15-min final rest (19-20 -> 34-35 min)"),
            ("walk_change_25c", 1.43, 0.31, "+1.21 / +1.65",
             "25 °C, change over the 10-min walk"),
            ("recovery_change_25c", 0.48, 0.75, "+1.01 / -0.05",
             "25 °C, change over the 15-min final rest"),
        )
    ),
)  # fmt: skip

# Study conditions. Peery 2005 does not report the room temperature or humidity
# (checked in the full text); 23 °C is assumed, the same as Klute's laboratory.
STUDY_CONDITIONS = {
    "klute_2014": {"t_ambient": 23.0, "rh": 0.50, "assumed": ()},
    "peery_2005": {"t_ambient": 23.0, "rh": 0.50, "assumed": ("t_ambient", "rh")},
    "ghoseiri_2021": {"t_ambient": 23.0, "rh": 0.50, "assumed": ("rh",)},
    # Two chamber ambients (10 and 25 °C, set in the study model), 40 % RH.
    "mathur_2016": {"t_ambient": 25.0, "rh": 0.40, "assumed": ("initial_state",)},
}

# Physiological bounds for the parameters that may be calibrated.
PARAMETER_BOUNDS = {
    "perfusion_scale": (0.3, 2.0),  # resting perfusion relative to the default
    "hyperemia_factor": (1.0, 8.0),  # Mortensen 2007: ~8x leg blood flow (intact leg)
    "h_base": (3.0, 12.0),  # still-air indoor convection, W/m²K
    "q_walk_muscle_vol": (1000.0, 8000.0),  # W/m³
    "arterial_flow_exponent": (0.0, 2.0),
    # P1.6: steady core rise at activity 1 (°C); 1 °C is generous for slow walking.
    "core_rise_walk_c": (0.0, 1.0),
}


def _params(theta: dict[str, float], study: str) -> ThermalParameters:
    cond = STUDY_CONDITIONS[study]
    return replace(ThermalParameters(), t_ambient=cond["t_ambient"], rh=cond["rh"], **theta)


def _scaled_liner(liner, liner_k_scale: float):
    """Liner with its conductivity scaled (sensitivity analysis, P2.2)."""
    return liner if liner_k_scale == 1.0 else replace(liner, k=liner.k * liner_k_scale)


def _interface_series(
    times, levels, params, liner=None, initial_state="donning", liner_k_scale=1.0,
    socket_thickness=None,
):  # fmt: skip
    liner = _scaled_liner(liner or LINER_LIBRARY["silicone_standard"], liner_k_scale)
    act = ActivityProfile(times_min=np.array(times, float), activities=np.array(levels, float))
    end = times[-1] * 60.0
    geom = Geometry()
    if socket_thickness is not None:
        geom = replace(geom, socket_thickness=socket_thickness)
    r = simulate_subject(
        "CAL", "healthy", geom, liner, params, activity=act, t_span=(0.0, end),
        t_eval=np.arange(0.0, end + 1.0, 30.0), initial_state=initial_state,
    )  # fmt: skip
    return lambda m: float(r.T_interface_intact[int(np.argmin(np.abs(r.time_min - m)))])


def _klute(params, liner_k_scale=1.0):
    at = _interface_series([0, 60, 90, 150], [0, 1, 0, 0], params, liner_k_scale=liner_k_scale)
    return {
        "rest_end_c": at(60),
        "walk_change_c": at(90) - at(60),
        "recovery_change_c": at(150) - at(90),
    }


def _peery(params, liner_k_scale=1.0):
    at = _interface_series([0, 15, 25], [0, 1, 1], params, liner_k_scale=liner_k_scale)
    return {"rest_change_c": at(15) - at(0), "walk_change_c": at(25) - at(15)}


def _ghoseiri(params, liner_k_scale=1.0):
    # Bare limb: the liner does not enter the heat balance (argument for symmetry).
    liner = LINER_LIBRARY["silicone_standard"]
    g = Geometry().with_liner(liner)
    c = compute_conductances(g, liner, params)
    T_s = bare_limb_steady_state(g, c, params)[1]
    _, T_surf = exposed_surface_loss(
        T_s, c.R_skin_surf_intact, c.A_skin_intact, convective_coefficient(params, 0.0), params,
        SKIN_EMISSIVITY,
    )  # fmt: skip
    return {"bare_limb_surface_c": float(T_surf)}


# Each subject's own liner and socket (thesis Table 3.1); see subjects.profiles.
_MATHUR_LINER = MATHUR_PROSTHESIS[1][0]


# Start of the Mathur sessions (gap G3). Default: equilibrium with the
# prosthesis on at the chamber ambient, as in v0.3.0. Set "pre_ambient_c" to
# start from a warmer room (the liner read 28-30 °C at t0 in the 10 °C chamber);
# "initial_state" "donning" then means a fresh donning in that room.
MATHUR_START: dict = {"initial_state": "steady_state", "pre_ambient_c": None}


def _mathur(params, liner_k_scale=1.0):
    # Pre-protocol history is not reported (Mathur et al. 2016 give the
    # instrumentation and donning sequence but not where or when); see MATHUR_START.
    # The observations are means of the two subjects, so each subject is
    # simulated with their own prosthesis and the changes are averaged.
    out = {}
    for amb in (10, 25):
        p = replace(params, t_ambient=float(amb), pre_ambient_c=MATHUR_START["pre_ambient_c"])
        walk, rec = [], []
        for liner, socket_m in MATHUR_PROSTHESIS.values():
            at = _interface_series(
                [0, 10, 20, 35], [0, 1, 0, 0], p, liner=liner,
                initial_state=MATHUR_START["initial_state"], liner_k_scale=liner_k_scale,
                socket_thickness=socket_m,
            )  # fmt: skip
            walk.append(at(20) - at(10))
            rec.append(at(35) - at(20))
        out[f"walk_change_{amb}c"] = float(np.mean(walk))
        out[f"recovery_change_{amb}c"] = float(np.mean(rec))
    return out


STUDY_MODELS: dict[str, Callable[[ThermalParameters], dict[str, float]]] = {
    "klute_2014": _klute,
    "peery_2005": _peery,
    "ghoseiri_2021": _ghoseiri,
    "mathur_2016": _mathur,
}


def predict(
    theta: dict[str, float] | None = None,
    studies: Sequence[str] | None = None,
    observations: Sequence[Observation] = OBSERVATIONS,
) -> list[dict]:
    """Model prediction, residual and z-score for each observation."""
    theta = theta or {}
    studies = list(studies or STUDY_MODELS)
    out = []
    for study in studies:
        pred = STUDY_MODELS[study](_params(theta, study))
        for ob in observations:
            if ob.study != study:
                continue
            res = pred[ob.key] - ob.value
            out.append(
                {
                    "study": study,
                    "key": ob.key,
                    "measured": ob.value,
                    "sd": ob.sd,
                    "model": pred[ob.key],
                    "residual": res,
                    "z": res / ob.sd,
                }
            )
    return out


@dataclass
class CalibrationResult:
    param_names: list[str]
    values: dict[str, float]
    at_bound: dict[str, bool]
    train_studies: list[str]
    n_obs: int
    dof: int
    chi2: float
    covariance: np.ndarray
    correlation: np.ndarray
    std_error: dict[str, float]
    condition_number: float
    residuals: list[dict] = field(default_factory=list)
    success: bool = True
    message: str = ""
    fixed: dict = field(default_factory=dict)

    @property
    def reduced_chi2(self) -> float:
        return self.chi2 / self.dof if self.dof > 0 else float("nan")


def calibrate(
    param_names: Sequence[str],
    train_studies: Sequence[str] | None = None,
    x0: Sequence[float] | None = None,
    bounds: dict[str, tuple[float, float]] | None = None,
    observations: Sequence[Observation] = OBSERVATIONS,
    fixed: dict | None = None,
) -> CalibrationResult:
    """Weighted least squares on z-residuals over ``train_studies``.

    ``fixed`` holds parameter settings applied in every evaluation but not
    fitted, for example a model option under test (roadmap 2.2). They are
    returned in ``CalibrationResult.fixed``.

    The covariance is ``s² (JᵀJ)⁻¹`` with J the Jacobian of the z-residuals
    and ``s² = χ²/dof`` (taken as 1 when dof ≤ 0, in which case the result
    is not a fit but an interpolation and is flagged as such).
    """
    param_names = list(param_names)
    fixed = dict(fixed or {})
    train_studies = list(train_studies or STUDY_MODELS)
    bounds = {**PARAMETER_BOUNDS, **(bounds or {})}
    lo = np.array([bounds[p][0] for p in param_names])
    hi = np.array([bounds[p][1] for p in param_names])
    defaults = ThermalParameters()
    if x0 is None:
        x0 = [getattr(defaults, p) for p in param_names]
    x0 = np.clip(np.asarray(x0, float), lo, hi)
    scale = np.where(hi > lo, hi - lo, 1.0)

    def residuals(u):
        theta = {**fixed, **dict(zip(param_names, lo + u * scale, strict=True))}
        return np.array([r["z"] for r in predict(theta, train_studies, observations)])

    sol = least_squares(
        residuals, (x0 - lo) / scale, bounds=(0.0, 1.0), x_scale=1.0, diff_step=1e-3
    )
    x = lo + sol.x * scale
    theta = dict(zip(param_names, x, strict=True))
    res = predict({**fixed, **theta}, train_studies, observations)
    n_obs = len(res)
    dof = n_obs - len(param_names)
    chi2 = float(sum(r["z"] ** 2 for r in res))
    J = sol.jac / scale[None, :]  # d z / d theta
    JTJ = J.T @ J
    s2 = chi2 / dof if dof > 0 else 1.0
    cov = s2 * np.linalg.pinv(JTJ)
    se = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = cov / np.outer(se, se)
    tol = 0.01  # within 1 % of the range counts as on the bound
    at_bound = {
        p: bool(sol.x[i] <= tol or sol.x[i] >= 1.0 - tol) for i, p in enumerate(param_names)
    }
    sv = np.linalg.svd(J, compute_uv=False)
    cond = float(sv.max() / sv.min()) if sv.min() > 0 else float("inf")
    return CalibrationResult(
        param_names=param_names,
        values=theta,
        at_bound=at_bound,
        train_studies=train_studies,
        n_obs=n_obs,
        dof=dof,
        chi2=chi2,
        covariance=cov,
        correlation=corr,
        std_error=dict(zip(param_names, se, strict=True)),
        condition_number=cond,
        residuals=res,
        success=bool(sol.success),
        message=str(sol.message),
        fixed=fixed,
    )


def leave_one_study_out(
    param_names: Sequence[str],
    studies: Sequence[str] | None = None,
    observations: Sequence[Observation] = OBSERVATIONS,
    fixed: dict | None = None,
) -> list[dict]:
    """Fit on all studies but one; predict the held-out study."""
    studies = list(studies or STUDY_MODELS)
    out = []
    for held in studies:
        train = [s for s in studies if s != held]
        cal = calibrate(param_names, train, observations=observations, fixed=fixed)
        test = predict({**cal.fixed, **cal.values}, [held], observations)
        out.append(
            {
                "held_out": held,
                "fit": cal.values,
                "at_bound": cal.at_bound,
                "train_dof": cal.dof,
                "train_chi2": cal.chi2,
                "test": test,
                "test_rms_z": float(np.sqrt(np.mean([t["z"] ** 2 for t in test]))),
            }
        )
    return out

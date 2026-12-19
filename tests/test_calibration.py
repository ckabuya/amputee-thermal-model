"""v0.2.0 P2.1: calibration against verified observations, cross-prediction."""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.validation import calibration as cal
from amputee_thermal_model.validation.benchmarks import fit_to_benchmark
from amputee_thermal_model.validation.calibration import (
    OBSERVATIONS,
    PARAMETER_BOUNDS,
    STUDY_CONDITIONS,
    STUDY_MODELS,
    calibrate,
    leave_one_study_out,
    predict,
)

TWO = ["perfusion_scale", "hyperemia_factor"]


def _synthetic(theta):
    """Observations equal to the model's own predictions at ``theta``."""
    pred = {(r["study"], r["key"]): r["model"] for r in predict(theta)}
    return tuple(replace(o, value=pred[(o.study, o.key)]) for o in OBSERVATIONS)


def test_registry_is_verified_and_documented():
    assert {o.study for o in OBSERVATIONS} == set(STUDY_MODELS) == set(STUDY_CONDITIONS)
    for o in OBSERVATIONS:
        assert o.sd > 0 and o.n > 0
        assert o.doi.startswith("10.") and o.source
    # Mathur 2016 enters only as changes derived from the raw files (P2.1a).
    mathur = [o for o in OBSERVATIONS if o.study == "mathur_2016"]
    assert {o.key for o in mathur} == {
        "walk_change_10c",
        "recovery_change_10c",
        "walk_change_25c",
        "recovery_change_25c",
    }
    assert all(o.sd >= 0.5 and o.n == 2 for o in mathur)
    # Every SD says where it comes from; none is assumed any more.
    for o in OBSERVATIONS:
        assert not o.sd_derivation.startswith("ASSUMED")


def test_peery_sd_derived_from_table_2():
    """Peery 2005 Table 2 per-subject means give the SDs of the two changes."""
    peery = {o.key: o for o in OBSERVATIONS if o.study == "peery_2005"}
    # Donning -> rest end: 0.2, 0.9, 0.6, 1.3, 0.7 °C.
    assert peery["rest_change_c"].sd == pytest.approx(0.40, abs=1e-9)
    # Rest end -> walk end: 1.3, 0.6, 0.5, 1.8, 0.6 °C.
    assert peery["walk_change_c"].sd == pytest.approx(0.57, abs=1e-9)
    # The table's per-subject changes agree with the published means (rounding).
    rest = np.subtract(cal._PEERY_REST_END, cal._PEERY_DONNING).mean()
    walk = np.subtract(cal._PEERY_WALK_END, cal._PEERY_REST_END).mean()
    assert rest == pytest.approx(peery["rest_change_c"].value, abs=0.1)
    assert walk == pytest.approx(peery["walk_change_c"].value, abs=0.1)


def test_klute_sd_derived_from_confidence_interval():
    walk = next(o for o in OBSERVATIONS if o.study == "klute_2014" and o.key == "walk_change_c")
    # 95 % CI 2.4-3.8, n = 9: SD = sqrt(9) * 0.7 / t(0.975, 8)
    assert walk.sd == pytest.approx(3 * 0.7 / 2.306, rel=1e-9)


def test_default_predictions_have_expected_structure():
    rows = predict()
    assert len(rows) == len(OBSERVATIONS)
    for r in rows:
        assert r["residual"] == pytest.approx(r["model"] - r["measured"])
        assert r["z"] == pytest.approx(r["residual"] / r["sd"])


def test_calibration_recovers_known_parameters():
    """The machinery returns the parameters that generated the data."""
    truth = {"perfusion_scale": 0.7, "hyperemia_factor": 5.0}
    cal = calibrate(TWO, observations=_synthetic(truth))
    for k, v in truth.items():
        assert cal.values[k] == pytest.approx(v, rel=2e-2), k
    assert cal.chi2 < 1e-3
    assert cal.dof == len(OBSERVATIONS) - 2
    assert not any(cal.at_bound.values())
    np.testing.assert_allclose(cal.correlation, cal.correlation.T, atol=1e-12)
    np.testing.assert_allclose(np.diag(cal.correlation), 1.0, atol=1e-9)


def test_bound_hit_is_flagged():
    truth = {"perfusion_scale": 0.7, "hyperemia_factor": 5.0}
    cal = calibrate(TWO, observations=_synthetic(truth), bounds={"hyperemia_factor": (1.0, 3.0)})
    assert cal.at_bound["hyperemia_factor"]


def test_leave_one_study_out_holds_out_each_study():
    truth = {"perfusion_scale": 0.7, "hyperemia_factor": 5.0}
    out = leave_one_study_out(TWO, observations=_synthetic(truth))
    assert [r["held_out"] for r in out] == list(STUDY_MODELS)
    for r in out:
        assert all(t["study"] == r["held_out"] for t in r["test"])
        # With noise-free synthetic data the held-out study is predicted.
        assert r["test_rms_z"] < 0.1


def test_parameter_bounds_are_physiological():
    lo, hi = PARAMETER_BOUNDS["hyperemia_factor"]
    assert lo == 1.0 and hi == 8.0  # 8x: leg blood flow in exercise (Mortensen 2007)


def test_fit_to_benchmark_reports_zero_dof():
    """v0.1.x: three parameters on three points of one benchmark."""
    with pytest.warns(UserWarning, match="dof = 0"):
        out = fit_to_benchmark(
            "klute_2014_baseline",
            ["h_base", "q_walk_muscle_vol", "perfusion_scale"],
            [7.0, 3000.0, 1.0],
            [(3.0, 12.0), (1000.0, 8000.0), (0.3, 2.0)],
        )
    assert out["n_observations"] == 3
    assert out["dof"] == 0
    assert set(out["at_bound"]) == {"h_base", "q_walk_muscle_vol", "perfusion_scale"}


@pytest.mark.xfail(
    strict=True,
    reason=(
        "v0.2.0 P2.1/P2.1a: without Mathur the fit puts resting perfusion (x0.30) "
        "and hyperemia (x8) on their bounds; with Mathur (P2.1a) it lands inside "
        "(x0.41, x4.9) but chi2/dof = 4.1: the model under-predicts the walking "
        "rise (Klute 30 min, Mathur 25 °C) and cannot produce the 1.7 °C "
        "post-walk cooling at 10 °C. Evidence of a missing mechanism, not a "
        "calibration problem. P1.6 rejected the leading candidate (exercise rise "
        "of core temperature): chi2/dof 4.06 with it, and a free core rise goes "
        "to its 1 °C bound without improving the fit. Strict: remove when a fit "
        "is inside the bounds with chi2/dof < 2."
    ),
)
def test_population_fit_is_physiological_and_adequate():
    cal = calibrate(TWO)
    assert not any(cal.at_bound.values())
    assert cal.reduced_chi2 < 2.0


def test_mathur_uses_each_subjects_own_prosthesis():
    """Mathur thesis 2016, Table 3.1: subject 2 wore a 5 mm Pe-lite foam liner."""
    from dataclasses import replace

    import numpy as np

    from amputee_thermal_model.validation import calibration as cal

    (l1, s1), (l2, s2) = cal.MATHUR_PROSTHESIS[1], cal.MATHUR_PROSTHESIS[2]
    assert (l1.name, l1.thickness_m, s1) == ("technogel_6mm", 0.006, 0.004)
    assert (l2.name, l2.thickness_m, s2) == ("pelite_5mm", 0.005, 0.0047)
    params = replace(cal._params({}, "mathur_2016"), t_ambient=10.0)
    per = []
    for liner, socket_m in (cal.MATHUR_PROSTHESIS[1], cal.MATHUR_PROSTHESIS[2]):
        at = cal._interface_series(
            [0, 10, 20, 35], [0, 1, 0, 0], params, liner=liner,
            initial_state="steady_state", socket_thickness=socket_m,
        )  # fmt: skip
        per.append(at(35) - at(20))
    assert cal._mathur(cal._params({}, "mathur_2016"))["recovery_change_10c"] == (
        pytest.approx(float(np.mean(per)), abs=1e-12)
    )

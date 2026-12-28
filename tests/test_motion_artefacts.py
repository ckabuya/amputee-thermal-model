"""Motion artefacts, dropouts and robust processing (roadmap 4.2, MA1, #92).

Hand-made artefacts only. See docs/hypotheses/MA1_motion_artefacts.md.
"""

import dataclasses
from types import SimpleNamespace

import numpy as np
import pytest

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator
from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.data.features import (
    SENSOR_ONLY_FEATURES,
    FeatureExtractor,
    fill_missing,
    point_value,
    running_median,
)
from amputee_thermal_model.data.sensors import (
    CHANNELS,
    FLUX_CHANNELS,
    SensorModel,
    interface_heat_flux,
    observe,
    session_rng,
)
from amputee_thermal_model.validation.sensor_patch import (
    LIFT_FILM_M,
    Sensor,
    SensorLayer,
    build_patch,
    one_dimensional,
    solve_patch,
    undisturbed_interface,
)

LINER = LINER_LIBRARY["silicone_standard"]
WALK = (10.0, 20.0)
T = np.linspace(0.0, 35.0, 200)
WALKING = np.arange(200)[58:115]  # the 57 walking samples of the pre-registration
EXACT = SensorModel(0.0, 0.0, 0.0, 0.0, 1.0, 1.0)  # no other sensor error
Z2 = SensorModel(zeroing_window_min=2.0)
KINDS = {
    "spikes": {"spike_probability": 0.2, "spike_sd": 2.0},
    "lift": {"lift_resistance": 0.02},
    "persistent": {"lift_resistance": 0.02, "lift_persistent": True},
    "loss": {"loss_probability": 0.2},
    "gap": {"gap_min": 5.0},
    "failure": {"interface_failure": True},
}
FLUX = {"interface_intact": np.full(200, 100.0), "interface_loc": np.full(200, 60.0)}


def _with(base, *kinds):
    fields = {}
    for kind in kinds:
        fields.update(KINDS[kind])
    return dataclasses.replace(base, **fields)


def _result(temps=(33.0, 33.4, 31.0, 31.2)):
    a, b, c, d = (np.full(T.size, v) for v in temps)
    return SimpleNamespace(
        time_min=T,
        T_interface_intact=a,
        T_interface_loc=b,
        T_skin_intact=a,
        T_skin_localized=b,
        T_liner_intact=c,
        T_liner_localized=d,
    )


def _observe(model, key=0, result=None):
    result = _result() if result is None else result
    return observe(result, model, session_rng(1, "s", key), t_room=20.0, flux=FLUX, walk_min=WALK)


@pytest.fixture(scope="module")
def session():
    params = ThermalParameters(t_ambient=10.0, loc_perfusion_scale=2.0, localized_fraction=0.2)
    spec = SubjectSpec("s1", "pre_ulcer_hotspot", Geometry(), LINER, params)
    return create_default_simulator(t_eval_points=200).simulate(spec), spec


# --- sensor model ------------------------------------------------------------


def _st1_observe(result, model, rng, t_room, flux):
    """The sensor model as it was before MA1 (draw order and arithmetic)."""

    def quantise(y):
        return np.round(np.asarray(y) / model.resolution) * model.resolution

    o = rng.uniform(model.overlap_min, model.overlap_max)
    true = {
        "interface_intact": result.T_interface_intact,
        "interface_loc": o * result.T_interface_loc + (1 - o) * result.T_interface_intact,
        "liner_intact": result.T_liner_intact,
        "liner_loc": o * result.T_liner_localized + (1 - o) * result.T_liner_intact,
    }
    t_h = (result.time_min - result.time_min[0]) / 60.0
    y, b = {}, {}
    for name in CHANNELS:
        b[name] = rng.normal(0.0, model.offset_sd)
        y[name] = (
            true[name]
            + b[name]
            + rng.normal(0.0, model.drift_sd_c_per_h) * t_h
            + rng.normal(0.0, model.white_sd, size=t_h.shape)
        )
    b_hat = dict.fromkeys(CHANNELS, 0.0)
    if model.zeroing_window_min > 0:
        for name in CHANNELS:
            g = rng.normal(0.0, model.zeroing_gradient_sd)
            e = rng.normal(0.0, model.white_sd, size=model.zeroing_samples)
            b_hat[name] = float(np.mean(quantise(t_room + g + b[name] + e)))
        common = float(np.mean(list(b_hat.values())))
        b_hat = {k: v - common for k, v in b_hat.items()}
    if model.has_flux_error:
        R = rng.uniform(model.flux_resistance_min, model.flux_resistance_max, size=2)
        q_i = flux["interface_intact"]
        y["interface_intact"] = y["interface_intact"] - R[0] * q_i
        y["interface_loc"] = y["interface_loc"] - R[1] * (
            o * flux["interface_loc"] + (1 - o) * q_i
        )
    return {name: quantise(y[name]) - b_hat[name] for name in CHANNELS}


@pytest.mark.parametrize(
    "model",
    [SensorModel(), Z2, dataclasses.replace(Z2, flux_resistance_max=0.003)],
    ids=["default", "zeroed", "zeroed+flux"],
)
def test_artefacts_off_reproduces_previous_model_bit_for_bit(model):
    assert not model.has_artefacts
    for key in range(5):
        new = _observe(model, key)
        old = _st1_observe(_result(), model, session_rng(1, "s", key), 20.0, FLUX)
        for name in CHANNELS:
            np.testing.assert_array_equal(new[name], old[name])


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_artefacts_leave_every_other_draw_unchanged(kind):
    base = dataclasses.replace(Z2, flux_resistance_max=0.003)
    a, b = _observe(base), _observe(_with(base, kind))
    np.testing.assert_array_equal(a["_zeroing_estimate"], b["_zeroing_estimate"])
    np.testing.assert_array_equal(a["_flux_resistance"], b["_flux_resistance"])
    assert a["_overlap"] == b["_overlap"]
    for name in CHANNELS:  # before walking only missing samples can differ
        seen = np.isfinite(b[name][:58])
        np.testing.assert_array_equal(a[name][:58][seen], b[name][:58][seen])


def test_every_setting_shares_the_artefact_draws():
    """A combination is the sum of its parts, so comparisons are paired."""
    both = _observe(_with(EXACT, "spikes", "persistent", "loss"))
    clean = _observe(EXACT)
    spikes, lift, loss = (_observe(_with(EXACT, k)) for k in ("spikes", "persistent", "loss"))
    for name in CHANNELS:
        expected = clean[name] + (spikes[name] - clean[name]) + (lift[name] - clean[name])
        lost = np.isnan(loss[name])
        np.testing.assert_array_equal(np.isnan(both[name]), lost)
        np.testing.assert_allclose(both[name][~lost], expected[~lost], atol=1e-12)


def test_spikes_hit_walking_samples_only_with_the_given_size():
    clean = _observe(EXACT)
    errors = []
    for key in range(100):
        out = _observe(_with(EXACT, "spikes"), key)
        e = np.array([out[n] - clean[n] for n in CHANNELS])
        rest = np.setdiff1d(np.arange(200), WALKING)
        assert np.all(e[:, rest] == 0)
        errors.append(e[:, WALKING])
    errors = np.array(errors)
    hits = errors != 0
    assert hits.mean() == pytest.approx(0.2, abs=0.01)
    assert errors[hits].std() == pytest.approx(2.0, rel=0.03)
    assert abs(errors[hits].mean()) < 0.06
    # Channels are hit independently.
    assert np.mean(hits[:, 0] & hits[:, 1]) == pytest.approx(0.04, abs=0.01)


@pytest.mark.parametrize("kind, last", [("lift", 115), ("persistent", 200)])
def test_lift_off_follows_the_flux_during_its_window(kind, last):
    o = 0.6
    base = dataclasses.replace(EXACT, overlap_min=o, overlap_max=o)
    clean, out = _observe(base), _observe(_with(base, kind))
    d = out["_lift_fraction"]
    window = (np.arange(200) >= 58) & (np.arange(200) < last)
    for i, (name, q) in enumerate(
        (("interface_intact", 100.0), ("interface_loc", o * 60.0 + (1 - o) * 100.0))
    ):
        np.testing.assert_allclose(
            out[name] - clean[name], np.where(window, -0.02 * d[i] * q, 0.0), atol=1e-12
        )
    for name in ("liner_intact", "liner_loc"):  # embedded sensors keep their contact
        np.testing.assert_array_equal(out[name], clean[name])


def test_lifted_fractions_are_uniform_and_independent():
    d = np.array([_observe(_with(EXACT, "lift"), k)["_lift_fraction"] for k in range(300)])
    assert 0.0 <= d.min() < 0.05 and 0.95 < d.max() <= 1.0
    assert np.abs(d.mean(axis=0) - 0.5).max() < 0.06
    assert abs(np.corrcoef(d.T)[0, 1]) < 0.15


def test_isolated_loss_removes_whole_packets():
    lost = []
    for key in range(50):
        out = _observe(_with(EXACT, "loss"), key)
        nan = np.array([np.isnan(out[n]) for n in CHANNELS])
        assert np.all(nan == nan[0])
        lost.append(nan[0])
    lost = np.array(lost)
    assert lost.mean() == pytest.approx(0.2, abs=0.02)
    assert lost[:, :58].any() and lost[:, 115:].any()  # the whole session


def test_gap_is_five_minutes_within_walking():
    starts = []
    for key in range(100):
        out = _observe(_with(EXACT, "gap"), key)
        nan = np.array([np.isnan(out[n]) for n in CHANNELS])
        assert np.all(nan == nan[0])
        k = np.flatnonzero(nan[0])
        assert np.all(np.diff(k) == 1) and k.size in (28, 29)  # 300 s / 10.55 s
        assert T[k[0]] >= 10.0 and T[k[-1]] <= 20.0
        starts.append(T[k[0]])
    assert min(starts) < 10.5 and max(starts) > 14.5


def test_failure_silences_one_interface_sensor_for_good():
    which, times = [], []
    for key in range(200):
        out = _observe(_with(EXACT, "failure"), key)
        failed = [n for n in CHANNELS if np.isnan(out[n]).any()]
        assert len(failed) <= 1 and set(failed) <= set(FLUX_CHANNELS)
        if failed:
            k = np.flatnonzero(np.isnan(out[failed[0]]))
            assert k[-1] == 199 and np.all(np.diff(k) == 1) and T[k[0]] >= 10.0
            which.append(failed[0])
            times.append(T[k[0]])
    assert len(which) > 190  # only a failure after the last sample shows nothing
    assert 0.4 < np.mean([w == "interface_loc" for w in which]) < 0.6
    assert min(times) < 11.0 and max(times) > 34.0


def test_additive_artefacts_come_before_quantisation():
    m = _with(SensorModel(), "spikes", "lift")
    for name in CHANNELS:
        steps = _observe(m)[name] / m.resolution
        np.testing.assert_array_equal(steps, np.round(steps))


@pytest.mark.parametrize(
    "fields",
    [
        {"spike_probability": 1.1, "spike_sd": 1.0},
        {"spike_probability": 0.1},
        {"spike_sd": 1.0},
        {"spike_probability": 0.1, "spike_sd": float("inf")},
        {"lift_resistance": -0.001},
        {"lift_resistance": float("nan")},
        {"loss_probability": 1.0},
        {"loss_probability": -0.1},
        {"gap_min": -1.0},
    ],
)
def test_invalid_artefact_settings_are_refused(fields):
    with pytest.raises(ValueError):
        SensorModel(**fields)


def test_artefacts_refuse_missing_input():
    rng = session_rng(0, "r")
    with pytest.raises(ValueError, match="walk_min"):
        observe(_result(), _with(EXACT, "loss"), rng)
    with pytest.raises(ValueError, match="flux"):
        observe(_result(), _with(EXACT, "lift"), rng, walk_min=WALK)
    with pytest.raises(ValueError, match="interface"):
        observe(_result(), _with(EXACT, "lift"), rng, "skin", flux=FLUX, walk_min=WALK)
    with pytest.raises(ValueError, match="gap"):
        observe(_result(), _with(EXACT, "gap"), rng, walk_min=(10.0, 13.0))


# --- film thickness of the patch model ---------------------------------------


def _sensor():
    return Sensor((SensorLayer(0.8e-3, 0.4, 2e6),), 0.8e-3 * 9.5e-3, 0.8e-3)


def test_default_film_is_the_st1_film():
    patch = build_patch(LINER)
    a = solve_patch(patch, _sensor(), contact="K2")
    assert a == solve_patch(patch, _sensor(), contact="K2", lift_film=0.05e-3)
    assert LIFT_FILM_M == 0.05e-3
    # The other contacts have no film.
    k0 = solve_patch(patch, _sensor(), contact="K0")
    assert k0 == solve_patch(patch, _sensor(), contact="K0", lift_film=0.5e-3)
    with pytest.raises(ValueError, match="lift_film"):
        solve_patch(patch, _sensor(), contact="K2", lift_film=0.0)


def test_thicker_film_adds_error():
    patch = build_patch(LINER)
    R = [
        solve_patch(patch, _sensor(), contact="K2", lift_film=d).R_eff
        for d in (0.05e-3, 0.2e-3, 0.5e-3)
    ]
    assert R[0] < R[1] < R[2]


def test_wide_sensor_on_a_thick_film_reaches_the_layered_solution():
    patch, d, t = build_patch(LINER), 0.5e-3, 1e-3
    s = Sensor((SensorLayer(t, 1.0, 2e6),), 0.6**2, 0.6)
    r = solve_patch(patch, s, "strip", "K2", lateral=0.31, lift_film=d)
    air = dataclasses.replace(patch.liner, thickness=d, k=0.026)
    half = dataclasses.replace(patch.liner, thickness=t / 2, k=1.0)
    thin = dataclasses.replace(patch.liner, thickness=patch.liner.thickness - d - t)
    T1 = one_dimensional(patch, (*patch.tissue, air, half, half, thin, patch.socket))["T"]
    T_if, q = undisturbed_interface(patch)
    assert r.R_eff == pytest.approx(-(T1[len(patch.tissue) + 2] - T_if) / q, rel=0.05)


# --- processing --------------------------------------------------------------

NAN = np.nan


def test_fill_missing():
    t = np.array([0.0, 1.0, 2.0, 4.0, 5.0])
    np.testing.assert_allclose(
        fill_missing(t, np.array([NAN, 1.0, NAN, 4.0, NAN])), [1.0, 1.0, 2.0, 4.0, 4.0]
    )
    y = np.arange(5.0)
    assert fill_missing(t, y) is y
    with pytest.raises(ValueError, match="no valid"):
        fill_missing(t, np.full(5, NAN))


def test_running_median():
    y = np.array([1.0, 9.0, 2.0, 3.0, NAN, 4.0, 50.0])
    np.testing.assert_array_equal(
        running_median(y), [2.0, 2.5, 2.5, 3.5, NAN, 4.0, 27.0]
    )


def test_point_value():
    y = np.array([1.0, 2.0, 30.0, 4.0, 5.0, 6.0, NAN, NAN, 9.0])
    assert point_value(y, 0) == 4.0  # the first five
    assert point_value(y, 5) == 5.0  # the five ending there
    assert point_value(y, 8) == 6.0  # records 4 to 8, valid ones only
    gap = np.array([1.0, 2.0, *[NAN] * 8, 7.0])
    assert point_value(gap, 7) == 7.0 and point_value(gap, 6) == 7.0  # nearest valid
    with pytest.raises(ValueError, match="no valid"):
        point_value(np.full(9, NAN), 4)


def _features(session, model, **kw):
    result, spec = session
    return FeatureExtractor(sensor_model=model, seed=42, **kw).extract(result, spec)


def test_standard_processing_is_the_default(session):
    assert _features(session, Z2) == _features(session, Z2, processing="standard")
    with pytest.raises(ValueError, match="processing"):
        FeatureExtractor(processing="fancy")


def test_robust_processing_changes_only_the_sensor_features(session):
    fine = dataclasses.replace(Z2, resolution=0.0)  # no equal values by rounding
    a, b = (_features(session, fine, processing=p).__dict__ for p in ("standard", "robust"))
    changed = {k for k in a if a[k] != b[k]}
    assert changed == set(SENSOR_ONLY_FEATURES) - {"t_ambient_c", "rh"}


def test_robust_processing_is_accurate_without_errors(session):
    """On exact readings the two kinds of processing agree closely."""
    a, b = (_features(session, EXACT, processing=p).__dict__ for p in ("standard", "robust"))
    for name in SENSOR_ONLY_FEATURES:
        tol = 0.02 if name.endswith("per_min") else 0.05
        assert b[name] == pytest.approx(a[name], abs=tol), name


def test_robust_processing_resists_spikes(session):
    """A few large outliers move the standard features but not the robust ones."""

    def change(processing):
        result, spec = session
        clean = _features(session, EXACT, processing=processing).__dict__
        y = result.T_interface_loc.copy()
        y[[60, 75, 90, 114]] += 20.0
        out = dataclasses.replace(result, T_interface_loc=y)
        hit = _features((out, spec), EXACT, processing=processing).__dict__
        return {
            k: abs(hit[k] - clean[k]) for k in ("mean_hotspot_diff_c", "hotspot_diff_walk_change")
        }

    std, rob = change("standard"), change("robust")
    assert std["mean_hotspot_diff_c"] == pytest.approx(4 * 20 / 200)
    assert std["hotspot_diff_walk_change"] == pytest.approx(20.0)
    assert rob["mean_hotspot_diff_c"] < 0.01
    assert rob["hotspot_diff_walk_change"] < 0.1


def test_failed_sensor_holds_its_value_or_its_difference(session):
    """Standard holds the failed channel; robust holds the difference."""
    result, spec = session
    model = _with(EXACT, "failure")
    fx = FeatureExtractor(sensor_model=model, seed=42)
    rng = session_rng(42, spec.subject_id, spec.params.t_ambient, spec.params.rh)
    ch = observe(result, model, rng, walk_min=WALK)
    skin, loc = ch["interface_intact"], ch["interface_loc"]
    assert np.isnan(skin).any() or np.isnan(loc).any()
    n = int(np.isfinite(skin + loc).sum())
    hold = np.minimum(np.arange(200), n - 1)
    failed_intact = np.isnan(skin).any()
    expected = (loc - skin[hold]) if failed_intact else (loc[hold] - skin)
    assert fx.extract(result, spec).mean_hotspot_diff_c == pytest.approx(np.mean(expected))
    rob = FeatureExtractor(sensor_model=model, seed=42, processing="robust")
    diff = (result.T_interface_loc - result.T_interface_intact)[hold]
    assert rob.extract(result, spec).mean_hotspot_diff_c == pytest.approx(np.mean(diff), abs=0.01)


@pytest.mark.parametrize("processing", ["standard", "robust"])
def test_no_feature_is_missing(session, processing):
    model = _with(Z2, *(k for k in KINDS if k != "lift"))
    for seed in range(20):
        f = FeatureExtractor(sensor_model=model, seed=seed, processing=processing)
        values = [v for v in f.extract(*session).__dict__.values() if not isinstance(v, str)]
        assert np.isfinite(values).all()


def test_walking_artefacts_leave_delta_total_unchanged(session):
    clean = _features(session, Z2).delta_total_c
    for kind in ("spikes", "lift"):
        assert _features(session, _with(Z2, kind)).delta_total_c == clean
    fine = dataclasses.replace(Z2, resolution=0.0)  # the lift may be below one step
    moved = _features(session, _with(fine, "persistent")).delta_total_c
    assert moved != _features(session, fine).delta_total_c


def test_extractor_passes_the_flux_for_lift_off(session):
    result, spec = session
    m = _with(EXACT, "persistent")
    q = interface_heat_flux(result, spec.geometry, spec.liner, spec.params)["interface_intact"]
    rng = session_rng(42, spec.subject_id, spec.params.t_ambient, spec.params.rh)
    flux = interface_heat_flux(result, spec.geometry, spec.liner, spec.params)
    d = observe(result, m, rng, flux=flux, walk_min=WALK)["_lift_fraction"][0]
    change = _features(session, m).delta_total_c - _features(session, EXACT).delta_total_c
    assert change == pytest.approx(-0.02 * d * q[-1])


def test_simulation_nan_is_not_hidden(session):
    """Only the sensor model's own missing samples are filled."""
    result, spec = session
    y = result.T_interface_loc.copy()
    y[100] = NAN
    bad = dataclasses.replace(result, T_interface_loc=y)
    assert np.isnan(_features((bad, spec), Z2).mean_hotspot_diff_c)

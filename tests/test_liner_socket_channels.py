"""Liner-socket sensor channels, LS1 (opt-in).

See docs/hypotheses/LS1_liner_socket_film.md.
"""

import dataclasses

import numpy as np
import pytest

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator
from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.data.features import FeatureExtractor, get_feature_set
from amputee_thermal_model.data.sensors import (
    CHANNELS,
    LINER_SOCKET_CHANNELS,
    SensorModel,
    interface_heat_flux,
    observe,
    session_rng,
)
from amputee_thermal_model.validation.reference_fd import FDGrid, simulate_fd

LINER = LINER_LIBRARY["silicone_standard"]
NOISELESS = SensorModel(0.0, 0.0, 0.0, 0.0, 1.0, 1.0, liner_socket_channels=True)
SENSOR_FEATURES = [
    "delta_total_c",
    "walk_ramp_c_per_min",
    "rec_slope_c_per_min",
    "mean_hotspot_diff_c",
    "hotspot_diff_walk_change",
]


@pytest.fixture(scope="module")
def session():
    params = ThermalParameters(
        t_ambient=10.0, loc_gap_resistance=0.02, loc_perfusion_scale=2.0, socket_nodes=2
    )
    spec = SubjectSpec("s1", "ulcer_wound", Geometry(), LINER, params)
    return create_default_simulator(t_eval_points=60).simulate(spec), spec


def _on(model):
    return dataclasses.replace(model, liner_socket_channels=True)


@pytest.mark.parametrize(
    "model",
    [
        SensorModel(),
        SensorModel(zeroing_window_min=2.0),
        SensorModel(zeroing_window_min=2.0, flux_resistance_min=-0.001, flux_resistance_max=0.004),
    ],
)
def test_existing_channels_do_not_change(session, model):
    result, sp = session
    flux = interface_heat_flux(result, sp.geometry, sp.liner, sp.params)
    a = observe(result, model, session_rng(42, "s"), t_room=10.0, flux=flux)
    b = observe(result, _on(model), session_rng(42, "s"), t_room=10.0, flux=flux)
    for name in a:
        np.testing.assert_array_equal(a[name], b[name], err_msg=name)
    assert set(b) - set(a) == set(LINER_SOCKET_CHANNELS)
    assert not SensorModel().liner_socket_channels


@pytest.mark.parametrize("overlap", [0.0, 0.6, 1.0])
def test_noiseless_channels_read_the_liner_socket_surface(session, overlap):
    result, _ = session
    m = dataclasses.replace(NOISELESS, overlap_min=overlap, overlap_max=overlap)
    out = observe(result, m, session_rng(1, "s"))
    i, loc = result.T_liner_socket_intact, result.T_liner_socket_loc
    np.testing.assert_allclose(out["liner_socket_intact"], i)
    np.testing.assert_allclose(out["liner_socket_loc"], overlap * loc + (1 - overlap) * i)


def test_the_new_channels_are_zeroed_as_their_own_group(session):
    result, _ = session
    quiet = dataclasses.replace(NOISELESS, offset_sd=0.15)
    raw = observe(result, quiet, session_rng(3, "z"))
    z = observe(
        result, dataclasses.replace(quiet, zeroing_window_min=2.0), session_rng(3, "z"), t_room=10.0
    )
    # Without noise the group's differential offsets vanish, its mean remains.
    e = [float(np.mean(z[n] - getattr(result, "T_" + n))) for n in LINER_SOCKET_CHANNELS]
    assert e[0] == pytest.approx(e[1], abs=1e-9)
    e4 = [z["interface_intact"][0] - result.T_interface_intact[0]]
    assert abs(e[0] - e4[0]) > 1e-6  # not the mean of the other group
    assert len(z["_zeroing_estimate"]) == len(CHANNELS)
    assert raw["liner_socket_intact"].shape == z["liner_socket_intact"].shape


def test_error_statistics_match_the_model(session):
    result, _ = session
    m = SensorModel(overlap_min=1.0, liner_socket_channels=True)
    e = np.array(
        [
            np.mean(
                observe(result, m, session_rng(9, k))["liner_socket_intact"]
                - result.T_liner_socket_intact
            )
            for k in range(400)
        ]
    )
    # offset, plus drift averaged over a 35-min session
    sd = np.hypot(0.15, 0.1 * 35 / 60 / 2)
    assert e.std() == pytest.approx(sd, rel=0.12) and abs(e.mean()) < 0.03


def test_feature_sources(session):
    result, sp = session
    base = FeatureExtractor(sensor_model=NOISELESS).extract(result, sp)
    ls = FeatureExtractor(sensor_model=NOISELESS, skin_source="liner_socket").extract(result, sp)
    pair = FeatureExtractor(sensor_model=NOISELESS, liner_source="liner_socket").extract(result, sp)
    i, loc = result.T_liner_socket_intact, result.T_liner_socket_loc
    assert ls.mean_hotspot_diff_c == pytest.approx(np.mean(loc - i))
    assert ls.delta_total_c == pytest.approx(i[-1] - i[0])
    # The pair changes the two gradients only, among the sensor_only features.
    changed = {c for c in get_feature_set("sensor_only") if getattr(pair, c) != getattr(base, c)}
    assert changed == {"mean_skin_liner_grad_c", "loc_skin_liner_diff_mean"}
    assert pair.mean_skin_liner_grad_c == pytest.approx(np.mean(result.T_interface_intact - i))
    # Same arithmetic: a result whose interface is the liner-socket surface.
    swapped = dataclasses.replace(result, T_interface_intact=i, T_interface_loc=loc)
    ref = FeatureExtractor(sensor_model=NOISELESS).extract(swapped, sp)
    for name in SENSOR_FEATURES:
        assert getattr(ls, name) == pytest.approx(getattr(ref, name), abs=1e-12), name


def test_refused_combinations(session):
    result, _ = session
    with pytest.raises(ValueError, match="artefacts"):
        SensorModel(loss_probability=0.1, liner_socket_channels=True)
    for kw in ({"skin_source": "liner"}, {"liner_source": "interface"}):
        with pytest.raises(ValueError, match="source"):
            FeatureExtractor(sensor_model=NOISELESS, **kw)
    with pytest.raises(ValueError, match="liner_socket_channels"):
        FeatureExtractor(skin_source="liner_socket")
    with pytest.raises(ValueError, match="robust"):
        FeatureExtractor(sensor_model=NOISELESS, liner_source="liner_socket", processing="robust")
    bare = dataclasses.replace(result, T_liner_socket_loc=None)
    with pytest.raises(ValueError, match="liner-socket"):
        observe(bare, NOISELESS, session_rng(0, "r"))


def test_reference_liner_socket_temperature():
    """The resolved value is the liner's outer face: flux is continuous there."""
    act = ActivityProfile(times_min=np.array([0.0, 5.0]), activities=np.array([0.0, 1.0]))
    r = simulate_fd(
        Geometry(), LINER, ThermalParameters(t_ambient=10.0), act, (0.0, 600.0),
        np.array([0.0, 600.0]), grid=FDGrid(muscle=6, skin=3, liner=4, socket=3),
    )  # fmt: skip
    # At steady state the profile is logarithmic in both layers.
    T, x, n = r.profiles[0], np.log(r.r_centres), 6 + 3
    slope = (T[n + 3] - T[n]) / (x[n + 3] - x[n])
    r_l = 0.045 + LINER.thickness_m
    assert r.T_liner_socket[0] == pytest.approx(T[n] + slope * (np.log(r_l) - x[n]), abs=1e-6)
    assert np.all(r.T_liner_socket < r.T_liner) and np.all(r.T_liner_socket > r.T_socket)

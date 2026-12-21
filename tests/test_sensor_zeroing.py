"""Pre-donning zeroing in the sensor model (roadmap 4.2, Z1, #89).

See docs/hypotheses/Z1_predonning_zeroing.md.
"""

from types import SimpleNamespace

import numpy as np
import pytest

from amputee_thermal_model.data.sensors import CHANNELS, SensorModel, observe, session_rng


def _result(n=50, temps=(33.0, 33.4, 31.0, 31.2)):
    t = np.linspace(0.0, 35.0, n)
    a, b, c, d = (np.full(n, v) for v in temps)
    return SimpleNamespace(
        time_min=t,
        T_interface_intact=a,
        T_interface_loc=b,
        T_skin_intact=a,
        T_skin_localized=b,
        T_liner_intact=c,
        T_liner_localized=d,
    )


def _old_observe(result, model, rng):
    """The sensor model as it was before Z1 (draw order and arithmetic)."""
    true = {
        "interface_intact": result.T_interface_intact.copy(),
        "interface_loc": result.T_interface_loc.copy(),
        "liner_intact": result.T_liner_intact.copy(),
        "liner_loc": result.T_liner_localized.copy(),
    }
    o = rng.uniform(model.overlap_min, model.overlap_max)
    true["interface_loc"] = o * true["interface_loc"] + (1 - o) * true["interface_intact"]
    true["liner_loc"] = o * true["liner_loc"] + (1 - o) * true["liner_intact"]
    t_h = (result.time_min - result.time_min[0]) / 60.0
    out = {}
    for name in CHANNELS:
        y = (
            true[name]
            + rng.normal(0.0, model.offset_sd)
            + rng.normal(0.0, model.drift_sd_c_per_h) * t_h
            + rng.normal(0.0, model.white_sd, size=t_h.shape)
        )
        out[name] = np.round(y / model.resolution) * model.resolution
    return out


def test_zeroing_off_reproduces_previous_model_bit_for_bit():
    res = _result()
    m = SensorModel()
    for key in range(5):
        new = observe(res, m, session_rng(42, "s", key, 0.5))
        old = _old_observe(res, m, session_rng(42, "s", key, 0.5))
        for name in CHANNELS:
            np.testing.assert_array_equal(new[name], old[name])


def test_zeroing_subtracts_its_estimate_from_the_unzeroed_channels():
    res = _result()
    off = observe(res, SensorModel(), session_rng(1, "x"))
    on = observe(res, SensorModel(zeroing_window_min=2.0), session_rng(1, "x"), t_room=23.0)
    b_hat = on["_zeroing_estimate"]
    assert abs(float(np.sum(b_hat))) < 1e-12  # relative estimates sum to zero
    for i, name in enumerate(CHANNELS):
        np.testing.assert_allclose(on[name], off[name] - b_hat[i], atol=1e-12)


def test_exact_zeroing_removes_differential_offsets():
    # No noise, no quantisation, no drift: after zeroing, the four channels of a
    # uniform limb differ only by their true temperatures.
    m = SensorModel(
        white_sd=0.0,
        offset_sd=0.3,
        drift_sd_c_per_h=0.0,
        resolution=0.0,
        overlap_min=1.0,
        zeroing_window_min=1.0,
    )
    res = _result(temps=(33.0, 33.0, 33.0, 33.0))
    out = observe(res, m, session_rng(7, "y"), t_room=20.0)
    levels = [out[n][0] for n in CHANNELS]
    assert np.ptp(levels) < 1e-12
    # The common offset remains (the channels are not pulled to 33 °C).
    assert abs(levels[0] - 33.0) > 1e-6


def test_long_window_shrinks_residual_offset_differences():
    def spread(window):
        m = SensorModel(drift_sd_c_per_h=0.0, overlap_min=1.0, zeroing_window_min=window)
        res = _result(temps=(33.0, 33.0, 33.0, 33.0))
        d = []
        for k in range(200):
            out = observe(res, m, session_rng(3, "z", k), t_room=23.0)
            d.append(np.mean(out["interface_loc"]) - np.mean(out["interface_intact"]))
        return float(np.std(d))

    unzeroed = 0.15 * np.sqrt(2)
    short, long_ = spread(0.5), spread(10.0)
    assert short < 0.25 * unzeroed
    assert long_ < short


def test_bench_gradient_leaves_a_residual():
    m = SensorModel(
        white_sd=0.0,
        offset_sd=0.2,
        drift_sd_c_per_h=0.0,
        resolution=0.0,
        overlap_min=1.0,
        zeroing_window_min=2.0,
        zeroing_gradient_sd=0.1,
    )
    res = _result(temps=(33.0, 33.0, 33.0, 33.0))
    d = [
        observe(res, m, session_rng(5, "g", k), t_room=23.0)["interface_loc"][0]
        - observe(res, m, session_rng(5, "g", k), t_room=23.0)["interface_intact"][0]
        for k in range(300)
    ]
    # Residual = g_loc - g_intact, SD 0.1 * sqrt(2).
    assert 0.1 < np.std(d) < 0.18


def test_ideal_model_ignores_zeroing():
    res = _result()
    out = observe(res, SensorModel.ideal())
    np.testing.assert_array_equal(out["interface_loc"], res.T_interface_loc)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"zeroing_window_min": -1.0},
        {"zeroing_gradient_sd": -0.1},
        {"zeroing_rate_hz": 0.0},
        {"zeroing_window_min": 0.001},
    ],
)
def test_invalid_zeroing_settings_are_refused(kwargs):
    with pytest.raises(ValueError):
        SensorModel(**kwargs)


def test_zeroing_needs_the_room_temperature():
    with pytest.raises(ValueError, match="t_room"):
        observe(_result(), SensorModel(zeroing_window_min=2.0), session_rng(0, "r"))


def test_zeroing_sample_count():
    assert SensorModel(zeroing_window_min=2.0).zeroing_samples == 60
    assert SensorModel(zeroing_window_min=5.0, zeroing_rate_hz=1.0).zeroing_samples == 300


def test_ablation_has_zeroing_row_e():
    import dataclasses
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "ml_holdout_report.py"
    spec = importlib.util.spec_from_file_location("ml_holdout_report", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    d, e = mod.SETTINGS["D_overlap"], mod.SETTINGS["E_zeroing"]
    assert list(mod.SETTINGS)[-1] == "E_zeroing"
    assert e["signal"] == d["signal"] and e["benign_sd"] == d["benign_sd"]
    assert e["sensor"] == dataclasses.replace(d["sensor"], zeroing_window_min=2.0)

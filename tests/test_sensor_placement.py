"""Fixed sensor-lesion overlap and the PL1 settings (roadmap 4.2, PL1, #90).

See docs/hypotheses/PL1_sensor_placement.md.
"""

import dataclasses
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from amputee_thermal_model.data.sensors import SensorModel, observe, session_rng

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "pl1_sensor_placement.py"


def _result(n=40, temps=(33.0, 33.8, 31.0, 31.4)):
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


def _noiseless(o):
    return SensorModel(0.0, 0.0, 0.0, 0.0, o, o)


@pytest.mark.parametrize("o", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_fixed_overlap_mixes_lesion_and_intact(o):
    out = observe(_result(), _noiseless(o), session_rng(1, "s"))
    if o < 1.0:  # o = 1 with no error is SensorModel.ideal(), which returns the true channels
        assert float(out["_overlap"]) == o
    np.testing.assert_allclose(out["interface_loc"], o * 33.8 + (1 - o) * 33.0)
    np.testing.assert_allclose(out["liner_loc"], o * 31.4 + (1 - o) * 31.0)
    np.testing.assert_allclose(out["interface_intact"], 33.0)


def test_zero_overlap_hides_the_lesion():
    out = observe(_result(), _noiseless(0.0), session_rng(1, "s"))
    np.testing.assert_array_equal(out["interface_loc"], out["interface_intact"])
    np.testing.assert_array_equal(out["liner_loc"], out["liner_intact"])


def test_fixed_overlap_keeps_the_other_draws():
    """A fixed overlap changes only the overlap; the offsets and noise of D remain."""
    res = _result()
    d = observe(res, SensorModel(), session_rng(42, "s", 20.0, 0.6))
    f = observe(res, SensorModel(overlap_min=1.0, overlap_max=1.0), session_rng(42, "s", 20.0, 0.6))
    np.testing.assert_array_equal(d["interface_intact"], f["interface_intact"])
    np.testing.assert_array_equal(d["liner_intact"], f["liner_intact"])


def _script():
    spec = importlib.util.spec_from_file_location("pl1_sensor_placement", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pl1_settings_match_the_preregistration():
    mod = _script()
    assert mod.SETTINGS["D"] == SensorModel()
    for name, o in {"O100": 1.0, "O75": 0.75, "O50": 0.5, "O25": 0.25, "O0": 0.0}.items():
        s = mod.SETTINGS[name]
        assert (s.overlap_min, s.overlap_max) == (o, o)
        assert dataclasses_equal_except_overlap(s, SensorModel())
    assert mod.ALPHAS == (0.02, 0.05, 0.08, 0.15, 0.25, 0.35)
    assert mod.zeroed(SensorModel()).zeroing_window_min == 2.0


def dataclasses_equal_except_overlap(a, b):
    da, db = dataclasses.asdict(a), dataclasses.asdict(b)
    for k in ("overlap_min", "overlap_max"):
        da.pop(k)
        db.pop(k)
    return da == db

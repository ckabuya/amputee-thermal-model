"""v0.2.0 P2.4: sensor observation model and leakage-free holdouts."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from amputee_thermal_model.data.features import FeatureExtractor
from amputee_thermal_model.data.sensors import SensorModel, observe, session_rng
from amputee_thermal_model.ml.classifier import ModelConfig, ThermalClassifier, make_pipeline
from amputee_thermal_model.ml.evaluation import domain_shift_test


def _fake_result(n=200):
    t = np.linspace(0.0, 35.0, n)
    base = 32.0 + 0.1 * t
    return SimpleNamespace(
        time_min=t,
        T_skin_intact=base,
        T_skin_localized=base + 1.0,
        T_interface_intact=base - 0.5,
        T_interface_loc=base + 0.3,
        T_liner_intact=base - 2.0,
        T_liner_localized=base - 1.6,
    )


class TestSensorModel:
    def test_ideal_returns_exact_interface_or_skin(self):
        r = _fake_result()
        ch = observe(r, SensorModel.ideal())
        np.testing.assert_array_equal(ch["interface_intact"], r.T_interface_intact)
        np.testing.assert_array_equal(ch["interface_loc"], r.T_interface_loc)
        ch = observe(r, SensorModel.ideal(), signal="skin")
        np.testing.assert_array_equal(ch["interface_loc"], r.T_skin_localized)
        np.testing.assert_array_equal(ch["liner_intact"], r.T_liner_intact)

    def test_white_noise_and_quantisation(self):
        r = _fake_result(4000)
        m = SensorModel(
            white_sd=0.05,
            offset_sd=0,
            drift_sd_c_per_h=0,
            resolution=0.0625,
            overlap_min=1,
            overlap_max=1,
        )
        y = observe(r, m, np.random.default_rng(0))["interface_intact"]
        np.testing.assert_allclose(y / 0.0625, np.round(y / 0.0625), atol=1e-9)
        res = y - r.T_interface_intact
        assert abs(res.mean()) < 0.005
        # white 0.05 combined with uniform quantisation error (step²/12)
        assert res.std() == pytest.approx(np.hypot(0.05, 0.0625 / np.sqrt(12)), rel=0.08)

    def test_offset_and_drift_are_per_session(self):
        r = _fake_result()
        m = SensorModel(
            white_sd=0,
            offset_sd=0.15,
            drift_sd_c_per_h=0.1,
            resolution=0,
            overlap_min=1,
            overlap_max=1,
        )
        res = observe(r, m, np.random.default_rng(1))["interface_intact"] - r.T_interface_intact
        slope, icept = np.polyfit(r.time_min / 60.0, res, 1)
        np.testing.assert_allclose(res, icept + slope * r.time_min / 60.0, atol=1e-12)
        assert icept != 0 and slope != 0

    def test_partial_overlap_mixes_lesion_and_intact(self):
        r = _fake_result()
        m = SensorModel(0, 0, 0, 0, overlap_min=0.5, overlap_max=0.5)
        ch = observe(r, m, np.random.default_rng(2))
        np.testing.assert_allclose(
            ch["interface_loc"], 0.5 * (r.T_interface_loc + r.T_interface_intact)
        )
        np.testing.assert_allclose(ch["liner_loc"], 0.5 * (r.T_liner_localized + r.T_liner_intact))

    def test_session_rng_is_order_independent(self):
        a = session_rng(42, "HEA_000", 10.0, 0.35).normal()
        b = session_rng(42, "HEA_000", 10.0, 0.35).normal()
        c = session_rng(42, "HEA_001", 10.0, 0.35).normal()
        assert a == b and a != c

    def test_invalid_settings_raise(self):
        with pytest.raises(ValueError):
            SensorModel(white_sd=-1)
        with pytest.raises(ValueError):
            SensorModel(overlap_min=0.8, overlap_max=0.5)
        with pytest.raises(ValueError):
            observe(_fake_result(), SensorModel())  # needs an rng
        with pytest.raises(ValueError):
            FeatureExtractor(signal="muscle")


@pytest.fixture(scope="module")
def run():
    from amputee_thermal_model.core.model import create_default_simulator
    from amputee_thermal_model.subjects.generator import VirtualSubjectGenerator

    spec = VirtualSubjectGenerator(seed=4).generate_subject("HEA_000", "healthy", 20.0, 0.5)
    return create_default_simulator(t_eval_points=80).simulate(spec), spec


class TestFeaturesFromSensors:
    def test_legacy_option_reproduces_skin_node_features(self, run):
        result, spec = run
        f = FeatureExtractor(signal="skin", sensor_model=SensorModel.ideal()).extract(result, spec)
        assert f.skin_t0_c == result.T_skin_intact[0]
        assert f.mean_hotspot_diff_c == pytest.approx(
            np.mean(result.T_skin_localized - result.T_skin_intact)
        )

    def test_default_reads_noisy_interface(self, run):
        result, spec = run
        ideal = FeatureExtractor(sensor_model=SensorModel.ideal()).extract(result, spec)
        assert ideal.skin_t0_c == result.T_interface_intact[0]
        noisy = FeatureExtractor().extract(result, spec)
        again = FeatureExtractor().extract(result, spec)
        assert noisy.skin_t0_c != ideal.skin_t0_c
        assert noisy.mean_hotspot_diff_c == again.mean_hotspot_diff_c  # reproducible
        # a healthy subject's channel difference is no longer exactly its physics value
        assert abs(noisy.mean_hotspot_diff_c - ideal.mean_hotspot_diff_c) > 1e-3


def _subject_identity_dataset(n_subjects=40, regimes=(10.0, 20.0, 30.0), seed=0):
    """Labels are random per subject; only a subject fingerprint carries them."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_subjects):
        label = rng.choice(["a", "b"])
        fingerprint = rng.normal(size=3)
        for t in regimes:
            rows.append(
                {
                    "subject_id": f"S{s}",
                    "condition": label,
                    "t_ambient_c": t,
                    "liner_type": "x",
                    **{f"f{i}": fingerprint[i] + 0.01 * rng.normal() for i in range(3)},
                }
            )
    return pd.DataFrame(rows)


class TestLeakageFreeHoldout:
    def test_subject_and_climate_holdout_removes_identity_leak(self):
        df = _subject_identity_dataset()
        cols = ["f0", "f1", "f2"]
        cfg = ModelConfig(n_estimators=100, n_splits=5)
        leaky = domain_shift_test(df, cols, model_config=cfg, exclude_test_subjects=False)
        strict = domain_shift_test(df, cols, model_config=cfg)
        # climate-only holdout memorises the subjects; the strict one cannot
        assert leaky["test_accuracy"].mean() > 0.95
        assert strict["test_accuracy"].mean() < 0.75
        assert strict["test_subjects_excluded"].all()

    def test_calibration_folds_are_grouped(self):
        df = _subject_identity_dataset(n_subjects=24)
        clf = ThermalClassifier(ModelConfig(n_estimators=50))
        clf.calibrate(df, ["f0", "f1", "f2"], method="sigmoid", cv=3)
        groups = df["subject_id"].to_numpy()
        for tr, te in clf.calibrated_model.cv:
            assert not set(groups[tr]) & set(groups[te])

    def test_scaling_is_part_of_every_fitted_model(self):
        from sklearn.pipeline import Pipeline

        cfg = ModelConfig(n_estimators=20, scale_features=True)
        assert isinstance(make_pipeline(cfg), Pipeline)
        clf = ThermalClassifier(cfg)
        clf.train_full(_subject_identity_dataset(n_subjects=8), ["f0", "f1", "f2"])
        assert isinstance(clf.model, Pipeline)

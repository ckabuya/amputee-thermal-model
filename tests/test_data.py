"""Tests for dataset generation and feature extraction."""

import pandas as pd
import pytest

from amputee_thermal_model import (
    ALL_FEATURES,
    BASIC_SENSOR_FEATURES,
    EXTENDED_SENSOR_FEATURES,
    HIDDEN_PARAMS,
    LINER_LIBRARY,
    LINER_ONLY_FEATURES,
    SENSOR_ONLY_FEATURES,
    DatasetConfig,
    DatasetGenerator,
    FeatureExtractor,
    Geometry,
    SubjectSpec,
    ThermalParameters,
    ThermalSimulator,
    get_feature_set,
)


class TestDatasetConfig:
    """Tests for DatasetConfig."""

    def test_default_config(self):
        config = DatasetConfig()
        assert config.n_per_condition == 12
        assert config.conditions == [
            "healthy",
            "diabetic_vascular",
            "pre_ulcer_hotspot",
            "ulcer_wound",
        ]
        assert config.ambient_temps == [10, 20, 25, 30]
        assert config.humidities == [0.35, 0.60, 0.85]
        assert config.t_eval_points == 200
        assert config.activity_profile == "rest_walk_rest"

    def test_custom_config(self):
        config = DatasetConfig(
            n_per_condition=5,
            conditions=["healthy", "diabetic_vascular"],
            ambient_temps=[20, 25],
            humidities=[0.5],
            t_eval_points=50,
        )
        assert config.n_per_condition == 5
        assert len(config.conditions) == 2
        assert len(config.ambient_temps) == 2
        assert len(config.humidities) == 1


class TestDatasetGenerator:
    """Tests for DatasetGenerator."""

    def test_generate_small_dataset(self):
        config = DatasetConfig(
            n_per_condition=1,
            conditions=["healthy", "diabetic_vascular"],
            ambient_temps=[25],
            humidities=[0.5],
            t_eval_points=10,
        )
        gen = DatasetGenerator(config=config, seed=42)
        ts_df, feat_df = gen.generate(output_dir=None)

        # Check time-series dataframe
        assert isinstance(ts_df, pd.DataFrame)
        assert len(ts_df) > 0
        assert "subject_id" in ts_df.columns
        assert "condition" in ts_df.columns
        assert "time_sec" in ts_df.columns
        assert "time_min" in ts_df.columns
        assert "T_muscle_c" in ts_df.columns
        assert "T_skin_intact_c" in ts_df.columns
        assert "T_liner_intact_c" in ts_df.columns
        assert "T_socket_c" in ts_df.columns
        assert "hotspot_diff_c" in ts_df.columns
        assert "skin_liner_grad_c" in ts_df.columns
        assert "activity" in ts_df.columns

        # Check features dataframe
        assert isinstance(feat_df, pd.DataFrame)
        assert len(feat_df) == 2  # 1 per condition × 2 conditions × 1 temp × 1 RH
        assert "subject_id" in feat_df.columns
        assert "condition" in feat_df.columns

    def test_generate_default_counts(self):
        config = DatasetConfig(
            n_per_condition=2,
            conditions=["healthy", "diabetic_vascular"],
            ambient_temps=[20, 25],
            humidities=[0.5, 0.8],
        )
        gen = DatasetGenerator(config=config, seed=42)
        ts_df, feat_df = gen.generate(output_dir=None)

        # 2 subjects × 2 conditions × 2 temps × 2 RH = 16 runs
        assert len(feat_df) == 16
        # 16 runs × 200 timepoints = 3200 rows (default t_eval_points=200)
        # But we override t_eval_points... let's check
        expected_ts_rows = len(feat_df) * config.t_eval_points
        assert len(ts_df) == expected_ts_rows

    def test_no_nan_in_timeseries(self):
        config = DatasetConfig(n_per_condition=1, ambient_temps=[25], humidities=[0.5])
        gen = DatasetGenerator(config=config, seed=42)
        ts_df, _ = gen.generate(output_dir=None)

        assert not ts_df.isna().any().any()

    def test_no_nan_in_features(self):
        config = DatasetConfig(n_per_condition=1, ambient_temps=[25], humidities=[0.5])
        gen = DatasetGenerator(config=config, seed=42)
        _, feat_df = gen.generate(output_dir=None)

        assert not feat_df.isna().any().any()


class TestFeatureExtractor:
    """Tests for FeatureExtractor."""

    def setup_method(self):
        self.sim = ThermalSimulator()
        self.feat_extractor = FeatureExtractor()

    def test_extract_features(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(t_ambient=25.0, rh=0.5)

        spec = SubjectSpec(
            subject_id="FEAT_001",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=params,
        )

        result = self.sim.simulate(spec)
        features = self.feat_extractor.extract(result, spec)

        # Check all feature fields exist
        assert features.subject_id == "FEAT_001"
        assert features.condition == "healthy"
        assert features.t_ambient_c == 25.0
        assert features.rh == 0.5
        assert features.liner_type == "silicone_standard"

        # Check skin features
        assert features.skin_t0_c > 0
        assert features.skin_max_c >= features.skin_t0_c
        assert features.delta_total_c == features.skin_end_c - features.skin_t0_c

        # Check liner features
        assert features.liner_t0_c > 0
        assert features.liner_max_c >= features.liner_t0_c

    # v0.2.0: was a strict xfail after P0.2; passes since P0.5 (exercise hyperemia).
    def test_skin_warms_during_walk(self):
        """Physiological expectation: skin warms during a 10-min walk (Peery 2005: ≈ +0.9 °C)."""
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        spec = SubjectSpec(
            subject_id="FEAT_WALK",
            condition="healthy",
            geometry=geom,
            liner=liner,
            params=ThermalParameters(t_ambient=25.0, rh=0.5),
        )
        features = self.feat_extractor.extract(self.sim.simulate(spec), spec)
        assert features.walk_ramp_c_per_min > 0

    def test_extract_features_hotspot(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters(t_ambient=25.0, rh=0.5, hotspot_heat_w=2.0)

        spec = SubjectSpec(
            subject_id="FEAT_002",
            condition="pre_ulcer_hotspot",
            geometry=geom,
            liner=liner,
            params=params,
        )

        result = self.sim.simulate(spec)
        features = self.feat_extractor.extract(result, spec)

        assert features.max_hotspot_diff_c > 0
        assert features.mean_hotspot_diff_c > 0
        # v0.2.0 P1.3: the run starts in steady state, so a constant hotspot
        # source is already fully expressed at walk onset. v0.1 asserted that the
        # difference grew during the walk; that growth was the uniform-start
        # transient, not a response to walking.
        assert features.hotspot_diff_10m_c > 0
        assert abs(features.hotspot_diff_walk_change) < 0.5 * features.hotspot_diff_10m_c

    def test_extract_batch(self):
        geom = Geometry()
        liner = LINER_LIBRARY["silicone_standard"]
        params = ThermalParameters()

        specs = [
            SubjectSpec(
                subject_id=f"BATCH_{i:03d}",
                condition="healthy",
                geometry=geom,
                liner=liner,
                params=params,
            )
            for i in range(3)
        ]

        results = [self.sim.simulate(s) for s in specs]
        df = self.feat_extractor.extract_batch(results, specs)

        assert len(df) == 3
        assert all(
            col in df.columns
            for col in [
                "subject_id",
                "condition",
                "t_ambient_c",
                "rh",
                "liner_type",
                "skin_t0_c",
                "skin_max_c",
                "delta_total_c",
            ]
        )


class TestFeatureSets:
    """Tests for predefined feature sets."""

    def test_sensor_only_features(self):
        features = get_feature_set("sensor_only")
        assert features == SENSOR_ONLY_FEATURES
        assert len(features) == 9

    def test_liner_only_features(self):
        features = get_feature_set("liner_only")
        assert features == LINER_ONLY_FEATURES
        assert len(features) == 11

    def test_basic_sensor_features(self):
        features = get_feature_set("basic_sensor")
        assert features == BASIC_SENSOR_FEATURES
        assert len(features) == 10

    def test_extended_sensor_features(self):
        features = get_feature_set("extended_sensor")
        assert features == EXTENDED_SENSOR_FEATURES
        assert len(features) == 23

    def test_all_features(self):
        features = get_feature_set("all")
        assert features == ALL_FEATURES
        assert len(features) == 31  # v0.2.0 P1.2 adds loc_perfusion_scale

    def test_hidden_params(self):
        assert HIDDEN_PARAMS == [
            "perfusion_scale",
            "hotspot_heat_w",
            "loc_gap_resistance",
            "loc_moisture_boost",
            "loc_perfusion_scale",
        ]
        assert len(HIDDEN_PARAMS) == 5

    def test_invalid_feature_set(self):
        with pytest.raises(ValueError):
            get_feature_set("invalid_set")

    def test_feature_sets_have_expected_features(self):
        # Test each feature set has its expected number of features
        assert len(get_feature_set("sensor_only")) == 9
        assert len(get_feature_set("liner_only")) == 11
        assert len(get_feature_set("basic_sensor")) == 10
        assert len(get_feature_set("extended_sensor")) == 23
        assert len(get_feature_set("all")) == 31  # + loc_perfusion_scale (P1.2)

    def test_generate_all_feature_sets(self):
        config = DatasetConfig(n_per_condition=1, ambient_temps=[25], humidities=[0.5])
        gen = DatasetGenerator(config=config, seed=42)
        _, feat_df = gen.generate(output_dir=None)

        feature_sets = gen.generate_all_feature_sets(feat_df)

        assert "sensor_only" in feature_sets
        assert "liner_only" in feature_sets
        assert "basic_sensor" in feature_sets
        assert "extended_sensor" in feature_sets
        assert "all" in feature_sets

        assert len(feature_sets["sensor_only"].columns) == 12  # 9 + 3 metadata
        assert len(feature_sets["liner_only"].columns) == 14  # 11 + 3 metadata
        assert len(feature_sets["all"].columns) == 34  # 31 + 3 metadata
        for df in feature_sets.values():
            assert not df.columns.duplicated().any()
            assert df.columns[:3].tolist() == ["subject_id", "condition", "liner_type"]

    def test_generate_compact_sensor_features(self):
        config = DatasetConfig(n_per_condition=1, ambient_temps=[25], humidities=[0.5])
        gen = DatasetGenerator(config=config, seed=42)
        ts_df, feat_df = gen.generate(output_dir=None)

        compact = gen.generate_compact_sensor_features(ts_df, feat_df)

        assert len(compact) == len(feat_df)
        assert not compact.columns.duplicated().any()
        assert len(compact.columns) == 12
        for col in SENSOR_ONLY_FEATURES + ["subject_id", "condition", "liner_type"]:
            assert col in compact.columns


class TestDatasetReproducibility:
    """Tests for dataset generation reproducibility."""

    def test_same_seed_produces_same_results(self):
        config = DatasetConfig(n_per_condition=2, ambient_temps=[25], humidities=[0.5])
        gen1 = DatasetGenerator(config=config, seed=42)
        gen2 = DatasetGenerator(config=config, seed=42)

        ts_df1, feat_df1 = gen1.generate(output_dir=None)
        ts_df2, feat_df2 = gen2.generate(output_dir=None)

        pd.testing.assert_frame_equal(ts_df1, ts_df2)
        pd.testing.assert_frame_equal(feat_df1, feat_df2)

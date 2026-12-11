import numpy as np
"""Tests for virtual subject generation."""

import pytest

from amputee_thermal_model import (
    CONDITION_PARAMS,
    LINER_LIBRARY,
    SubjectGenerationConfig,
    SubjectSpec,
    VirtualSubjectGenerator,
)


class TestSubjectGenerationConfig:
    """Tests for SubjectGenerationConfig."""

    def test_default_config(self):
        config = SubjectGenerationConfig()
        assert config.length_mean == 0.14
        assert config.length_std == 0.015
        assert config.r_muscle_out_mean == 0.040
        assert config.skin_thickness_mean == 0.005
        assert config.socket_thickness_mean == 0.004
        assert sum(config.liner_weights.values()) == pytest.approx(1.0)

    def test_custom_config(self):
        config = SubjectGenerationConfig(
            length_mean=0.15,
            length_std=0.02,
            liner_weights={"silicone_standard": 0.5, "tpe_cushion": 0.5},
        )
        assert config.length_mean == 0.15
        assert config.liner_weights["silicone_standard"] == 0.5


class TestConditionParams:
    """Tests for CONDITION_PARAMS."""

    def test_condition_params_exist(self):
        expected = {
            "healthy",
            "diabetic_vascular",
            "pre_ulcer_hotspot",
            "ulcer_wound",
            "diabetic_pre_ulcer",
            "diabetic_ulcer",
        }
        assert set(CONDITION_PARAMS.keys()) == expected

    # v0.2.0 P1.2: inflammation is local hyperemia (loc_perfusion_scale), not a
    # fixed heat source; ulcer dressings are 0.005-0.06 m²K/W, not 1.5.
    def test_healthy_params(self):
        params = CONDITION_PARAMS["healthy"]
        assert params["perfusion_scale"] == (1.0, 0.3)  # mean, std: CV 30 % (v0.1.x: std 1.0)
        assert params["hotspot_heat_w"] == (0.0, 0.0)
        assert params["loc_gap_resistance"] == (0.0, 0.0)
        assert params["loc_perfusion_scale"] == (1.0, 0.0)

    def test_diabetic_vascular_params(self):
        params = CONDITION_PARAMS["diabetic_vascular"]
        assert params["perfusion_scale"][0] < 0.7  # mean perfusion reduced
        assert params["loc_perfusion_scale"] == (1.0, 0.0)

    def test_pre_ulcer_hotspot_params(self):
        params = CONDITION_PARAMS["pre_ulcer_hotspot"]
        assert params["hotspot_heat_w"] == (0.0, 0.0)
        assert params["loc_perfusion_scale"][0] > 1.5  # inflammatory hyperemia
        assert params["perfusion_scale"][0] >= 0.8

    def test_ulcer_wound_params(self):
        params = CONDITION_PARAMS["ulcer_wound"]
        assert 0.005 <= params["loc_gap_resistance"][0] <= 0.06  # dressing, not 39 mm of air
        assert params["loc_moisture_boost"][0] > 1.0
        assert params["loc_perfusion_scale"][0] > 1.0

    def test_diabetic_pre_ulcer_params(self):
        params = CONDITION_PARAMS["diabetic_pre_ulcer"]
        assert params["perfusion_scale"][0] < 0.7
        assert params["loc_perfusion_scale"][0] > 1.5

    def test_sampled_values_respect_bounds(self):
        from amputee_thermal_model.subjects.generator import (
            BENIGN_LOC_PERFUSION_BOUNDS,
            PARAM_BOUNDS,
        )

        gen = VirtualSubjectGenerator(seed=3)
        for condition in CONDITION_PARAMS:
            lesion_free = CONDITION_PARAMS[condition]["loc_perfusion_scale"] == (1.0, 0.0)
            for i in range(20):
                p = gen.generate_subject(f"B{i}", condition).params
                for name, (lo, hi) in PARAM_BOUNDS.items():
                    if name == "loc_perfusion_scale" and lesion_free:
                        lo, hi = BENIGN_LOC_PERFUSION_BOUNDS  # P2.4 benign variation
                    assert lo <= getattr(p, name) <= hi, (condition, name)

    def test_benign_local_perfusion_overlaps_pre_ulcer(self):
        """P2.4: lesion-free subjects vary locally; sd=0 restores P1.2 exactly."""
        gen = VirtualSubjectGenerator(seed=5)
        vals = [gen.generate_subject(f"H{i}", "healthy").params.loc_perfusion_scale for i in range(200)]
        assert 0.9 < np.mean(vals) < 1.1
        assert np.std(vals) > 0.15
        assert max(vals) > 1.3  # overlaps the lower tail of pre-ulcer (3 ± 1, >= 1)

        off = VirtualSubjectGenerator(
            config=SubjectGenerationConfig(benign_loc_perfusion_sd=0.0), seed=5
        )
        assert all(
            off.generate_subject(f"H{i}", "healthy").params.loc_perfusion_scale == 1.0
            for i in range(20)
        )
        # pre-ulcer sampling is untouched by the benign setting
        a = VirtualSubjectGenerator(seed=9).generate_subject("P", "pre_ulcer_hotspot").params
        b = VirtualSubjectGenerator(
            config=SubjectGenerationConfig(benign_loc_perfusion_sd=0.0), seed=9
        ).generate_subject("P", "pre_ulcer_hotspot").params
        assert a.loc_perfusion_scale == b.loc_perfusion_scale

    def test_legacy_priors_available(self):
        from amputee_thermal_model.subjects.generator import CONDITION_PARAMS_LEGACY

        gen = VirtualSubjectGenerator(
            config=SubjectGenerationConfig(pathology_priors="legacy"), seed=1
        )
        p = gen.generate_subject("L1", "ulcer_wound").params
        assert p.lateral_model == "legacy"
        assert CONDITION_PARAMS_LEGACY["ulcer_wound"]["loc_gap_resistance"] == (1.5, 0.5)

    def test_diabetic_ulcer_params(self):
        params = CONDITION_PARAMS["diabetic_ulcer"]
        assert params["perfusion_scale"][0] < 0.6
        assert params["loc_gap_resistance"][0] > 0
        assert params["loc_moisture_boost"][0] > 1.0

    """Tests for VirtualSubjectGenerator."""

    def test_generate_single_subject(self):
        gen = VirtualSubjectGenerator(seed=42)
        subject = gen.generate_subject("TEST_001", "healthy", t_ambient=25.0, rh=0.5)

        assert isinstance(subject, SubjectSpec)
        assert subject.subject_id == "TEST_001"
        assert subject.condition == "healthy"
        assert subject.params.t_ambient == 25.0
        assert subject.params.rh == 0.5
        assert subject.geometry.length > 0
        assert subject.geometry.r_muscle_out > 0
        assert subject.liner.name in LINER_LIBRARY

    def test_generate_subject_with_condition_params(self):
        gen = VirtualSubjectGenerator(seed=42)
        subject = gen.generate_subject("TEST_002", "diabetic_vascular")

        # Diabetic should have reduced perfusion
        assert subject.params.perfusion_scale < 1.0
        assert subject.params.hotspot_heat_w == 0.0

    def test_generate_subject_hotspot(self):
        gen = VirtualSubjectGenerator(seed=42)
        subject = gen.generate_subject("TEST_003", "pre_ulcer_hotspot")

        # v0.2.0 P1.2: inflammation is local hyperemia, not a heat source
        assert subject.params.hotspot_heat_w == 0.0
        assert subject.params.loc_perfusion_scale > 1.0
        assert subject.params.localized_fraction > 0

    def test_generate_subject_ulcer(self):
        gen = VirtualSubjectGenerator(seed=42)
        subject = gen.generate_subject("TEST_004", "ulcer_wound")

        assert subject.params.loc_gap_resistance > 0
        assert subject.params.loc_moisture_boost > 1.0

    def test_generate_cohort(self):
        gen = VirtualSubjectGenerator(seed=42)
        cohort = gen.generate_cohort(n_per_condition=5, conditions=["healthy", "diabetic_vascular"])

        assert len(cohort) == 10
        conditions = [s.condition for s in cohort]
        assert conditions.count("healthy") == 5
        assert conditions.count("diabetic_vascular") == 5

    def test_generate_cohort_all_conditions(self):
        gen = VirtualSubjectGenerator(seed=42)
        cohort = gen.generate_cohort(n_per_condition=3)

        assert len(cohort) == 12
        conditions = [s.condition for s in cohort]
        for cond in ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]:
            assert conditions.count(cond) == 3

    def test_generate_cohort_with_climate(self):
        gen = VirtualSubjectGenerator(seed=42)
        cohort = gen.generate_cohort(
            n_per_condition=2,
            t_ambient=20.0,
            rh=0.7,
        )

        for subject in cohort:
            assert subject.params.t_ambient == 20.0
            assert subject.params.rh == 0.7

    def test_reproducibility_with_seed(self):
        gen1 = VirtualSubjectGenerator(seed=123)
        gen2 = VirtualSubjectGenerator(seed=123)

        subj1 = gen1.generate_subject("TEST_A", "healthy")
        subj2 = gen2.generate_subject("TEST_A", "healthy")

        assert subj1.geometry.length == subj2.geometry.length
        assert subj1.geometry.r_muscle_out == subj2.geometry.r_muscle_out
        assert subj1.liner.name == subj2.liner.name
        assert subj1.params.perfusion_scale == subj2.params.perfusion_scale

    def test_cohort_dataframe(self):
        gen = VirtualSubjectGenerator(seed=42)
        cohort = gen.generate_cohort(n_per_condition=2)
        df = gen.generate_cohort_dataframe(cohort)

        assert len(df) == 8
        assert "subject_id" in df.columns
        assert "condition" in df.columns
        assert "liner_type" in df.columns
        assert "length_m" in df.columns
        assert "r_muscle_out_m" in df.columns
        assert "perfusion_scale" in df.columns

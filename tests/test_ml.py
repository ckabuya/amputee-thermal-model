"""Tests for ML classifiers and evaluation."""

import numpy as np
import pandas as pd
import pytest

from amputee_thermal_model import (
    CVResults,
    HierarchicalClassifier,
    ModelConfig,
    ThermalClassifier,
    compare_models,
    create_model,
    evaluate_predictions,
    group_cross_validate,
    permutation_baseline,
    prepare_data,
)


class TestModelConfig:
    """Tests for ModelConfig."""

    def test_default_config(self):
        config = ModelConfig()
        assert config.model_type == "rf"
        assert config.n_estimators == 300
        assert config.max_depth is None
        assert config.min_samples_split == 5
        assert config.min_samples_leaf == 2
        assert config.max_features == "sqrt"
        assert config.random_state == 42
        assert config.n_splits == 6
        assert config.scale_features is False

    def test_custom_config(self):
        config = ModelConfig(
            model_type="gb",
            n_estimators=100,
            max_depth=5,
            n_splits=5,
            scale_features=True,
        )
        assert config.model_type == "gb"
        assert config.n_estimators == 100
        assert config.max_depth == 5
        assert config.n_splits == 5
        assert config.scale_features is True


class TestCreateModel:
    """Tests for create_model function."""

    def test_create_rf(self):
        config = ModelConfig(model_type="rf", n_estimators=10)
        model = create_model(config)
        from sklearn.ensemble import RandomForestClassifier

        assert isinstance(model, RandomForestClassifier)
        assert model.n_estimators == 10

    def test_create_gb(self):
        config = ModelConfig(model_type="gb", n_estimators=10)
        model = create_model(config)
        from sklearn.ensemble import GradientBoostingClassifier

        assert isinstance(model, GradientBoostingClassifier)
        assert model.n_estimators == 10

    def test_create_histgb(self):
        config = ModelConfig(model_type="histgb", n_estimators=10)
        model = create_model(config)
        from sklearn.ensemble import HistGradientBoostingClassifier

        assert isinstance(model, HistGradientBoostingClassifier)
        assert model.max_iter == 10

    def test_invalid_model_type(self):
        config = ModelConfig(model_type="invalid")
        with pytest.raises(ValueError):
            create_model(config)


class TestPrepareData:
    """Tests for prepare_data function."""

    def test_prepare_data_basic(self):
        df = pd.DataFrame(
            {
                "feature1": [1.0, 2.0, 3.0, 4.0],
                "feature2": [0.1, 0.2, 0.3, 0.4],
                "condition": ["healthy", "healthy", "diabetic", "diabetic"],
                "subject_id": ["S1", "S1", "S2", "S2"],
            }
        )

        X, y, groups = prepare_data(df, ["feature1", "feature2"])

        assert X.shape == (4, 2)
        assert list(y) == ["healthy", "healthy", "diabetic", "diabetic"]
        assert list(groups) == ["S1", "S1", "S2", "S2"]

    def test_prepare_data_drops_nan(self):
        df = pd.DataFrame(
            {
                "feature1": [1.0, np.nan, 3.0],
                "feature2": [0.1, 0.2, 0.3],
                "condition": ["healthy", "healthy", "diabetic"],
                "subject_id": ["S1", "S1", "S2"],
            }
        )

        X, y, groups = prepare_data(df, ["feature1", "feature2"])

        assert X.shape == (2, 2)
        assert len(y) == 2


class TestGroupCrossValidate:
    """Tests for group_cross_validate function."""

    def test_group_cv_basic(self):
        np.random.seed(42)
        n_samples = 60
        n_features = 5

        X = np.random.randn(n_samples, n_features)
        y = np.random.choice(["A", "B", "C", "D"], size=n_samples)
        groups = np.repeat(np.arange(12), 5)  # 12 subjects, 5 samples each

        config = ModelConfig(model_type="rf", n_estimators=10, n_splits=3)
        results = group_cross_validate(
            X, y, groups, config, feature_names=[f"f{i}" for i in range(n_features)]
        )

        assert isinstance(results, CVResults)
        assert 0 <= results.accuracy <= 1
        assert results.accuracy_std >= 0
        assert len(results.fold_accuracies) == 3
        assert results.feature_importances is not None
        assert len(results.feature_importances) == n_features

    def test_group_cv_with_scaling(self):
        np.random.seed(42)
        n_samples = 60
        n_features = 5

        X = np.random.randn(n_samples, n_features) * 100  # Large scale
        y = np.random.choice(["A", "B"], size=n_samples)
        groups = np.repeat(np.arange(12), 5)

        config = ModelConfig(model_type="rf", n_estimators=10, n_splits=3, scale_features=True)
        results = group_cross_validate(X, y, groups, config)

        assert 0 <= results.accuracy <= 1


class TestPermutationBaseline:
    """Tests for permutation_baseline function."""

    def test_permutation_baseline_chance_level(self):
        np.random.seed(42)
        n_samples = 48
        n_features = 5

        X = np.random.randn(n_samples, n_features)
        groups = np.repeat(np.arange(12), 4)
        # Each subject has one condition label (required for subject-aware permutation)
        subject_conditions = np.array(["A", "B", "C", "D"] * 3)
        y = subject_conditions[groups]

        config = ModelConfig(model_type="rf", n_estimators=10, n_splits=3)
        mean_acc, std_acc = permutation_baseline(X, y, groups, config, n_permutations=5)

        # Should be near chance (0.25 for 4 classes)
        assert 0.1 <= mean_acc <= 0.5
        assert std_acc >= 0


class TestThermalClassifier:
    """Tests for ThermalClassifier."""

    def setup_method(self):
        np.random.seed(42)
        # Create synthetic feature data
        n_subjects = 12
        n_per_subject = 4
        self.n_samples = n_subjects * n_per_subject
        self.n_features = 9

        self.X = np.random.randn(self.n_samples, self.n_features)
        self.y = np.random.choice(
            ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"],
            size=self.n_samples,
        )
        self.groups = np.repeat(np.arange(n_subjects), n_per_subject)

        self.feature_cols = [f"feat_{i}" for i in range(self.n_features)]
        self.feat_df = pd.DataFrame(self.X, columns=self.feature_cols)
        self.feat_df["condition"] = self.y
        self.feat_df["subject_id"] = self.groups

    def test_cross_validate(self):
        config = ModelConfig(model_type="rf", n_estimators=10, n_splits=3)
        clf = ThermalClassifier(config)
        results = clf.cross_validate(self.feat_df, self.feature_cols, compute_permutation=False)

        assert isinstance(results, CVResults)
        assert 0 <= results.accuracy <= 1
        assert results.y_true is not None
        assert results.y_pred is not None
        assert len(results.y_true) == self.n_samples

    def test_train_full(self):
        config = ModelConfig(model_type="rf", n_estimators=10)
        clf = ThermalClassifier(config)
        clf.cross_validate(self.feat_df, self.feature_cols, compute_permutation=False)
        clf.train_full(self.feat_df, self.feature_cols)

        assert clf.model is not None

    def test_predict(self):
        config = ModelConfig(model_type="rf", n_estimators=10)
        clf = ThermalClassifier(config)
        clf.cross_validate(self.feat_df, self.feature_cols, compute_permutation=False)
        clf.train_full(self.feat_df, self.feature_cols)

        preds = clf.predict(self.feat_df.head(5), self.feature_cols)
        assert len(preds) == 5

    def test_predict_proba(self):
        config = ModelConfig(model_type="rf", n_estimators=10)
        clf = ThermalClassifier(config)
        clf.cross_validate(self.feat_df, self.feature_cols, compute_permutation=False)
        clf.train_full(self.feat_df, self.feature_cols)
        clf.calibrate(self.feat_df, self.feature_cols, method="isotonic", cv=2)

        proba = clf.predict_proba(self.feat_df.head(5), self.feature_cols)
        assert proba.shape == (5, len(clf.model.classes_))
        assert np.allclose(proba.sum(axis=1), 1.0)

    def test_save_load(self, tmp_path):
        config = ModelConfig(model_type="rf", n_estimators=10)
        clf = ThermalClassifier(config)
        clf.cross_validate(self.feat_df, self.feature_cols, compute_permutation=False)
        clf.train_full(self.feat_df, self.feature_cols)

        save_path = tmp_path / "model"
        clf.save(str(save_path))

        loaded = ThermalClassifier.load(str(save_path))
        assert loaded.model is not None
        assert loaded.config.model_type == "rf"
        assert loaded.feature_cols == self.feature_cols


class TestHierarchicalClassifier:
    """Tests for HierarchicalClassifier."""

    def setup_method(self):
        np.random.seed(42)
        n_subjects = 12
        n_per_subject = 4
        n_samples = n_subjects * n_per_subject
        n_features = 9

        X = np.random.randn(n_samples, n_features)
        # Ensure we have all 4 classes
        y = np.array(
            ["healthy"] * (n_samples // 4)
            + ["diabetic_vascular"] * (n_samples // 4)
            + ["pre_ulcer_hotspot"] * (n_samples // 4)
            + ["ulcer_wound"] * (n_samples // 4)
        )
        np.random.shuffle(y)
        groups = np.repeat(np.arange(n_subjects), n_per_subject)

        self.X = X
        self.y = y
        self.groups = groups
        self.feature_cols = [f"feat_{i}" for i in range(n_features)]

    def test_hierarchical_fit_predict(self):
        config = ModelConfig(model_type="rf", n_estimators=10, n_splits=3)
        hclf = HierarchicalClassifier(config, config, config, self.feature_cols)

        hclf.fit(self.X, self.y, self.groups)
        preds = hclf.predict(self.X)

        assert len(preds) == len(self.y)
        assert set(preds).issubset(set(self.y))

    def test_hierarchical_cross_validate(self):
        config = ModelConfig(model_type="rf", n_estimators=10, n_splits=3)
        hclf = HierarchicalClassifier(config, config, config, self.feature_cols)

        results = hclf.cross_validate(self.X, self.y, self.groups)

        assert isinstance(results, CVResults)
        assert 0 <= results.accuracy <= 1


class TestCompareModels:
    """Tests for compare_models function."""

    def test_compare_models(self):
        np.random.seed(42)
        n_subjects = 12
        n_per_subject = 4
        n_samples = n_subjects * n_per_subject
        n_features = 5

        X = np.random.randn(n_samples, n_features)
        y = np.random.choice(["A", "B", "C", "D"], size=n_samples)
        groups = np.repeat(np.arange(n_subjects), n_per_subject)

        feat_df = pd.DataFrame(X, columns=[f"f{i}" for i in range(n_features)])
        feat_df["condition"] = y
        feat_df["subject_id"] = groups
        feature_cols = [f"f{i}" for i in range(n_features)]

        results = compare_models(
            feat_df,
            feature_cols,
            model_types=["rf", "gb"],
        )

        assert isinstance(results, pd.DataFrame)
        assert len(results) == 2
        assert "Model" in results.columns
        assert "CV Acc Mean" in results.columns


class TestEvaluatePredictions:
    """Tests for evaluate_predictions function."""

    def test_evaluate_predictions(self):
        y_true = np.array(["A", "A", "B", "B", "C", "C"])
        y_pred = np.array(["A", "B", "B", "C", "C", "A"])

        results = evaluate_predictions(y_true, y_pred, class_names=["A", "B", "C"])

        assert "confusion_matrix" in results
        assert "classification_report" in results
        assert "per_class_accuracy" in results
        assert "overall_accuracy" in results
        assert results["confusion_matrix"].shape == (3, 3)
        assert 0 <= results["overall_accuracy"] <= 1

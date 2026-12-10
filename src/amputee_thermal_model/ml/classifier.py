"""
ML classifiers for pathology detection from thermal features.

Implements Random Forest, Gradient Boosting, and HistGradientBoosting
with GroupKFold cross-validation for subject-independent evaluation.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any, Union
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    classification_report,
    confusion_matrix,
    brier_score_loss,
)
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.calibration import CalibratedClassifierCV
import joblib
from pathlib import Path


@dataclass
class CVResults:
    """Cross-validation results."""
    accuracy: float
    accuracy_std: float
    macro_f1: float
    weighted_f1: float
    per_class_precision: Dict[str, float]
    per_class_recall: Dict[str, float]
    per_class_f1: Dict[str, float]
    per_class_support: Dict[str, int]
    fold_accuracies: List[float]
    y_true: np.ndarray
    y_pred: np.ndarray
    groups: np.ndarray
    feature_importances: Optional[np.ndarray] = None
    feature_names: Optional[List[str]] = None


@dataclass
class ModelConfig:
    """Configuration for ML models."""
    model_type: str = "rf"  # "rf", "gb", "histgb"
    n_estimators: int = 300
    max_depth: Optional[int] = None
    min_samples_split: int = 5
    min_samples_leaf: int = 2
    max_features: str = "sqrt"
    random_state: int = 42
    n_splits: int = 6  # GroupKFold splits
    scale_features: bool = False


def create_model(config: ModelConfig):
    """Create classifier from config."""
    if config.model_type == "rf":
        return RandomForestClassifier(
            n_estimators=config.n_estimators,
            max_depth=config.max_depth,
            min_samples_split=config.min_samples_split,
            min_samples_leaf=config.min_samples_leaf,
            max_features=config.max_features,
            random_state=config.random_state,
            n_jobs=-1,
            class_weight="balanced",
        )
    elif config.model_type == "gb":
        return GradientBoostingClassifier(
            n_estimators=config.n_estimators,
            max_depth=config.max_depth or 5,
            min_samples_split=config.min_samples_split,
            min_samples_leaf=config.min_samples_leaf,
            max_features=config.max_features,
            random_state=config.random_state,
        )
    elif config.model_type == "histgb":
        # HistGradientBoostingClassifier only accepts float in (0, 1] or None for max_features
        max_features = config.max_features
        if max_features == "sqrt" or max_features == "log2":
            max_features = 0.5  # Default to 0.5 for sqrt/log2
        return HistGradientBoostingClassifier(
            max_iter=config.n_estimators,
            max_depth=config.max_depth,
            min_samples_leaf=config.min_samples_leaf,
            max_features=max_features,
            random_state=config.random_state,
            class_weight="balanced",
        )
    else:
        raise ValueError(f"Unknown model type: {config.model_type}")


def prepare_data(
    features_df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = "condition",
    group_col: str = "subject_id",
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Prepare X, y, groups from features DataFrame."""
    # Remove rows with NaN in feature columns
    df_clean = features_df.dropna(subset=feature_cols + [target_col, group_col])

    X = df_clean[feature_cols].values
    y = df_clean[target_col].values
    groups = df_clean[group_col].values

    return X, y, groups


def group_cross_validate(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    model_config: ModelConfig,
    feature_names: Optional[List[str]] = None,
) -> CVResults:
    """Perform GroupKFold cross-validation."""
    cv = GroupKFold(n_splits=model_config.n_splits)

    # Create pipeline with optional scaling
    if model_config.scale_features:
        pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("model", create_model(model_config)),
        ])
    else:
        pipeline = create_model(model_config)

    # Get predictions for each fold
    y_pred = cross_val_predict(pipeline, X, y, groups=groups, cv=cv, n_jobs=-1)

    # Per-fold accuracies
    fold_accuracies = []
    for train_idx, test_idx in cv.split(X, y, groups):
        pipeline.fit(X[train_idx], y[train_idx])
        fold_acc = accuracy_score(y[test_idx], pipeline.predict(X[test_idx]))
        fold_accuracies.append(fold_acc)

    # Overall metrics
    acc = accuracy_score(y, y_pred)
    macro_f1 = f1_score(y, y_pred, average="macro")
    weighted_f1 = f1_score(y, y_pred, average="weighted")

    # Per-class metrics
    classes = np.unique(y)
    precision = precision_score(y, y_pred, average=None, zero_division=0)
    recall = recall_score(y, y_pred, average=None, zero_division=0)
    f1 = f1_score(y, y_pred, average=None, zero_division=0)
    support = np.bincount([np.where(classes == c)[0][0] for c in y])

    per_class_precision = dict(zip(classes, precision))
    per_class_recall = dict(zip(classes, recall))
    per_class_f1 = dict(zip(classes, f1))
    per_class_support = dict(zip(classes, support))

    # Feature importances (fit on full data)
    pipeline.fit(X, y)
    model = pipeline.named_steps["model"] if model_config.scale_features else pipeline

    feature_importances = None
    if hasattr(model, "feature_importances_"):
        feature_importances = model.feature_importances_
    elif hasattr(model, "feature_importances_"):
        feature_importances = model.feature_importances_

    return CVResults(
        accuracy=acc,
        accuracy_std=np.std(fold_accuracies),
        macro_f1=macro_f1,
        weighted_f1=weighted_f1,
        per_class_precision=per_class_precision,
        per_class_recall=per_class_recall,
        per_class_f1=per_class_f1,
        per_class_support=per_class_support,
        fold_accuracies=fold_accuracies,
        y_true=y,
        y_pred=y_pred,
        groups=groups,
        feature_importances=feature_importances,
        feature_names=feature_names,
    )


def permutation_baseline(
    X: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    model_config: ModelConfig,
    n_permutations: int = 100,
) -> Tuple[float, float]:
    """Compute permutation baseline accuracy."""
    cv = GroupKFold(n_splits=model_config.n_splits)
    model = create_model(model_config)

    perm_accuracies = []
    for _ in range(n_permutations):
        y_perm = np.random.permutation(y)
        y_pred = cross_val_predict(model, X, y_perm, groups=groups, cv=cv, n_jobs=-1)
        perm_accuracies.append(accuracy_score(y_perm, y_pred))

    return np.mean(perm_accuracies), np.std(perm_accuracies)


@dataclass
class HierarchicalClassifier:
    """
    Two-stage hierarchical classifier.

    Stage 1: Diffuse (healthy, diabetic_vascular) vs Localized (pre_ulcer_hotspot, ulcer_wound)
    Stage 2a: Healthy vs Diabetic_vascular (within diffuse)
    Stage 2b: Pre_ulcer_hotspot vs Ulcer_wound (within localized)
    """
    stage1_config: ModelConfig
    stage2a_config: ModelConfig
    stage2b_config: ModelConfig
    feature_cols: List[str]

    def __post_init__(self):
        self.stage1_model = None
        self.stage2a_model = None
        self.stage2b_model = None
        self.scaler = StandardScaler()

    def _prepare_stage_data(
        self,
        X: np.ndarray,
        y: np.ndarray,
        groups: np.ndarray,
    ):
        """Split data for hierarchical stages."""
        # Stage 1 labels
        y_stage1 = np.array([
            "diffuse" if c in ["healthy", "diabetic_vascular"] else "localized"
            for c in y
        ])

        # Stage 2a: diffuse only
        diffuse_mask = np.isin(y, ["healthy", "diabetic_vascular"])
        X_2a = X[diffuse_mask]
        y_2a = y[diffuse_mask]
        groups_2a = groups[diffuse_mask]

        # Stage 2b: localized only
        localized_mask = np.isin(y, ["pre_ulcer_hotspot", "ulcer_wound"])
        X_2b = X[localized_mask]
        y_2b = y[localized_mask]
        groups_2b = groups[localized_mask]

        return (X, y_stage1, groups), (X_2a, y_2a, groups_2a), (X_2b, y_2b, groups_2b)

    def fit(self, X: np.ndarray, y: np.ndarray, groups: np.ndarray):
        """Fit all stages on full data."""
        (X1, y1, g1), (X2a, y2a, g2a), (X2b, y2b, g2b) = self._prepare_stage_data(X, y, groups)

        self.stage1_model = create_model(self.stage1_config)
        self.stage1_model.fit(X1, y1)

        if len(np.unique(y2a)) > 1:
            self.stage2a_model = create_model(self.stage2a_config)
            self.stage2a_model.fit(X2a, y2a)

        if len(np.unique(y2b)) > 1:
            self.stage2b_model = create_model(self.stage2b_config)
            self.stage2b_model.fit(X2b, y2b)

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predict using hierarchical model."""
        # Stage 1
        stage1_pred = self.stage1_model.predict(X)

        # Stage 2
        final_pred = np.empty(len(X), dtype=object)
        final_pred[:] = stage1_pred

        # Stage 2a: diffuse
        diffuse_idx = np.where(stage1_pred == "diffuse")[0]
        if len(diffuse_idx) > 0 and self.stage2a_model is not None:
            final_pred[diffuse_idx] = self.stage2a_model.predict(X[diffuse_idx])

        # Stage 2b: localized
        localized_idx = np.where(stage1_pred == "localized")[0]
        if len(localized_idx) > 0 and self.stage2b_model is not None:
            final_pred[localized_idx] = self.stage2b_model.predict(X[localized_idx])

        return final_pred

    def cross_validate(
        self,
        X: np.ndarray,
        y: np.ndarray,
        groups: np.ndarray,
    ) -> CVResults:
        """Cross-validate hierarchical model."""
        cv = GroupKFold(n_splits=self.stage1_config.n_splits)

        y_pred_all = np.empty(len(y), dtype=object)
        fold_accuracies = []

        for train_idx, test_idx in cv.split(X, y, groups):
            X_train, X_test = X[train_idx], X[test_idx]
            y_train, y_test = y[train_idx], y[test_idx]
            g_train = groups[train_idx]

            # Fit on fold
            self.fit(X_train, y_train, g_train)

            # Predict
            y_pred_fold = self.predict(X_test)
            y_pred_all[test_idx] = y_pred_fold

            fold_acc = accuracy_score(y_test, y_pred_fold)
            fold_accuracies.append(fold_acc)

        # Overall metrics
        acc = accuracy_score(y, y_pred_all)
        macro_f1 = f1_score(y, y_pred_all, average="macro")
        weighted_f1 = f1_score(y, y_pred_all, average="weighted")

        classes = np.unique(y)
        precision = precision_score(y, y_pred_all, average=None, zero_division=0)
        recall = recall_score(y, y_pred_all, average=None, zero_division=0)
        f1 = f1_score(y, y_pred_all, average=None, zero_division=0)
        support = np.bincount([np.where(classes == c)[0][0] for c in y])

        return CVResults(
            accuracy=acc,
            accuracy_std=np.std(fold_accuracies),
            macro_f1=macro_f1,
            weighted_f1=weighted_f1,
            per_class_precision=dict(zip(classes, precision)),
            per_class_recall=dict(zip(classes, recall)),
            per_class_f1=dict(zip(classes, f1)),
            per_class_support=dict(zip(classes, support)),
            fold_accuracies=fold_accuracies,
            y_true=y,
            y_pred=y_pred_all,
            groups=groups,
        )

    def save(self, path: str):
        """Save model to disk."""
        Path(path).mkdir(parents=True, exist_ok=True)
        joblib.dump(self.stage1_model, Path(path) / "stage1_model.pkl")
        if self.stage2a_model:
            joblib.dump(self.stage2a_model, Path(path) / "stage2a_model.pkl")
        if self.stage2b_model:
            joblib.dump(self.stage2b_model, Path(path) / "stage2b_model.pkl")

    @classmethod
    def load(cls, path: str, stage1_config: ModelConfig, stage2a_config: ModelConfig, stage2b_config: ModelConfig, feature_cols: List[str]):
        """Load model from disk."""
        stage1_model = joblib.load(Path(path) / "stage1_model.pkl")
        stage2a_model = joblib.load(Path(path) / "stage2a_model.pkl") if (Path(path) / "stage2a_model.pkl").exists() else None
        stage2b_model = joblib.load(Path(path) / "stage2b_model.pkl") if (Path(path) / "stage2b_model.pkl").exists() else None

        clf = cls(stage1_config, stage2a_config, stage2b_config, feature_cols)
        clf.stage1_model = stage1_model
        clf.stage2a_model = stage2a_model
        clf.stage2b_model = stage2b_model
        return clf


class ThermalClassifier:
    """High-level interface for training and evaluating thermal classifiers."""

    def __init__(self, model_config: Optional[ModelConfig] = None):
        self.config = model_config or ModelConfig()
        self.model = None
        self.calibrated_model = None
        self.conformal_scores = None
        self.conformal_threshold = None
        self.results: Optional[CVResults] = None
        self.feature_cols: Optional[List[str]] = None
        self.target_col: str = "condition"
        self.group_col: str = "subject_id"

    def cross_validate(
        self,
        features_df: pd.DataFrame,
        feature_cols: Optional[List[str]] = None,
        target_col: str = "condition",
        group_col: str = "subject_id",
        compute_permutation: bool = True,
    ) -> CVResults:
        """Run cross-validation on features."""
        if feature_cols is None:
            feature_cols = [c for c in features_df.columns if c not in [target_col, group_col, "liner_type"]]

        self.feature_cols = feature_cols
        self.target_col = target_col
        self.group_col = group_col
        X, y, groups = prepare_data(features_df, feature_cols, target_col, group_col)

        self.results = group_cross_validate(X, y, groups, self.config, feature_cols)

        if compute_permutation:
            perm_mean, perm_std = permutation_baseline(X, y, groups, self.config)
            print(f"Permutation baseline: {perm_mean:.4f} ± {perm_std:.4f}")

        return self.results

    def train_full(
        self,
        features_df: pd.DataFrame,
        feature_cols: Optional[List[str]] = None,
        target_col: Optional[str] = None,
        group_col: Optional[str] = None,
    ):
        """Train on full dataset.

        target_col / group_col default to the values used in the last
        cross_validate() call (or "condition" / "subject_id").
        """
        target_col = target_col or self.target_col
        group_col = group_col or self.group_col
        if feature_cols is None:
            feature_cols = self.feature_cols
        if feature_cols is None:
            feature_cols = [c for c in features_df.columns if c not in [target_col, group_col, "liner_type"]]
        self.feature_cols = feature_cols

        X, y, _ = prepare_data(features_df, feature_cols, target_col, group_col)
        self.model = create_model(self.config)
        self.model.fit(X, y)

    def calibrate(self, features_df: pd.DataFrame, feature_cols: Optional[List[str]] = None, method: str = "isotonic", cv: int = 3):
        """Calibrate classifier probabilities using CalibratedClassifierCV.
        
        Args:
            features_df: DataFrame with features
            feature_cols: Feature column names
            method: "isotonic" or "sigmoid" (Platt scaling)
            cv: Cross-validation folds for calibration
        """
        if self.model is None:
            self.train_full(features_df, feature_cols)
        
        if feature_cols is None:
            feature_cols = self.feature_cols
        
        X, y, _ = prepare_data(features_df, feature_cols)
        
        self.calibrated_model = CalibratedClassifierCV(
            self.model, method=method, cv=cv, ensemble=True
        )
        self.calibrated_model.fit(X, y)
        
        print(f"Calibration complete using {method} method with {cv}-fold CV")
        return self

    def compute_conformal_scores(self, features_df: pd.DataFrame, feature_cols: Optional[List[str]] = None, 
                                 calibration_fraction: float = 0.2, random_state: int = 42):
        """Compute conformal prediction scores for rejection thresholds.
        
        Uses split conformal prediction: trains on (1-alpha) fraction, 
        computes non-conformity scores on calibration set.
        
        Args:
            features_df: DataFrame with features
            feature_cols: Feature column names
            calibration_fraction: Fraction of data to use for calibration
            random_state: Random seed
        """
        if feature_cols is None:
            feature_cols = self.feature_cols
        
        X, y, groups = prepare_data(features_df, feature_cols)
        
        # Split by subject groups to avoid leakage
        unique_groups = np.unique(groups)
        np.random.seed(random_state)
        n_cal = int(len(unique_groups) * calibration_fraction)
        cal_groups = np.random.choice(unique_groups, size=n_cal, replace=False)
        cal_mask = np.isin(groups, cal_groups)
        train_mask = ~cal_mask
        
        # Train on train split
        X_train, y_train = X[train_mask], y[train_mask]
        X_cal, y_cal = X[cal_mask], y[cal_mask]
        
        # Train model
        model = create_model(self.config)
        model.fit(X_train, y_train)
        
        # Get predicted probabilities on calibration set
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(X_cal)
        else:
            # For models without predict_proba, use decision function
            from sklearn.preprocessing import label_binarize
            decision = model.decision_function(X_cal)
            # Convert to pseudo-probabilities
            from scipy.special import softmax
            proba = softmax(decision, axis=1)
        
        # Non-conformity score: 1 - probability of true class
        class_to_idx = {c: i for i, c in enumerate(model.classes_)}
        true_class_proba = np.array([proba[i, class_to_idx[y_cal[i]]] for i in range(len(y_cal))])
        self.conformal_scores = 1.0 - true_class_proba
        
        print(f"Conformal scores computed on {len(y_cal)} calibration samples")
        return self.conformal_scores

    def get_conformal_threshold(self, alpha: float = 0.1) -> float:
        """Get conformal prediction threshold for desired miscoverage rate.
        
        Args:
            alpha: Desired miscoverage rate (e.g., 0.1 for 90% coverage)
            
        Returns:
            Threshold on non-conformity score (1 - p_true)
        """
        if self.conformal_scores is None:
            raise ValueError("Call compute_conformal_scores() first")
        
        # (1 - alpha) * (1 + 1/n) quantile for finite sample correction
        n = len(self.conformal_scores)
        quantile_level = (1 - alpha) * (1 + 1 / n)
        self.conformal_threshold = np.quantile(self.conformal_scores, quantile_level)
        return self.conformal_threshold

    def predict(self, features_df: pd.DataFrame, feature_cols: Optional[List[str]] = None, 
                return_proba: bool = False, conformal_alpha: Optional[float] = None) -> Union[np.ndarray, Tuple]:
        """Make predictions on new data.
        
        Args:
            features_df: DataFrame with features
            feature_cols: Feature column names
            return_proba: If True, return probabilities (requires calibrated model)
            conformal_alpha: If set, return conformal prediction sets with this miscoverage rate
            
        Returns:
            Predictions (and optionally probabilities, conformal sets)
        """
        if self.model is None:
            raise ValueError("Model not trained. Call train_full() first.")

        if feature_cols is None:
            feature_cols = self.feature_cols

        X = features_df[feature_cols].values
        predictions = self.model.predict(X)
        
        result = [predictions]
        
        if return_proba:
            if self.calibrated_model is not None:
                proba = self.calibrated_model.predict_proba(X)
            elif hasattr(self.model, "predict_proba"):
                proba = self.model.predict_proba(X)
            else:
                raise ValueError("Model does not support probability predictions. Call calibrate() first.")
            result.append(proba)
        
        if conformal_alpha is not None:
            if self.conformal_threshold is None:
                self.get_conformal_threshold(conformal_alpha)
            
            # Get probabilities for conformal prediction
            if self.calibrated_model is not None:
                proba = self.calibrated_model.predict_proba(X)
            elif hasattr(self.model, "predict_proba"):
                proba = self.model.predict_proba(X)
            else:
                raise ValueError("Model does not support probability predictions for conformal prediction")
            
            # Conformal prediction set: all classes with 1 - p <= threshold
            class_to_idx = {c: i for i, c in enumerate(self.model.classes_)}
            conformal_sets = []
            for i in range(len(X)):
                included = [c for c, idx in class_to_idx.items() if (1.0 - proba[i, idx]) <= self.conformal_threshold]
                if not included:  # Always include at least the top prediction
                    included = [predictions[i]]
                conformal_sets.append(included)
            result.append(conformal_sets)
        
        return tuple(result) if len(result) > 1 else result[0]

    def predict_proba(self, features_df: pd.DataFrame, feature_cols: Optional[List[str]] = None) -> np.ndarray:
        """Get calibrated class probabilities."""
        return self.predict(features_df, feature_cols, return_proba=True)[1]

    def save(self, path: str):
        """Save trained model."""
        if self.model is None:
            raise ValueError("No model to save")
        Path(path).mkdir(parents=True, exist_ok=True)
        joblib.dump(self.model, Path(path) / "model.pkl")
        joblib.dump(self.config, Path(path) / "config.pkl")
        joblib.dump(self.feature_cols, Path(path) / "feature_cols.pkl")
        if self.calibrated_model is not None:
            joblib.dump(self.calibrated_model, Path(path) / "calibrated_model.pkl")
        if self.conformal_scores is not None:
            joblib.dump(self.conformal_scores, Path(path) / "conformal_scores.pkl")
            joblib.dump(self.conformal_threshold, Path(path) / "conformal_threshold.pkl")

    @classmethod
    def load(cls, path: str) -> "ThermalClassifier":
        """Load trained model."""
        config = joblib.load(Path(path) / "config.pkl")
        feature_cols = joblib.load(Path(path) / "feature_cols.pkl")
        model = joblib.load(Path(path) / "model.pkl")

        clf = cls(config)
        clf.model = model
        clf.feature_cols = feature_cols
        
        cal_path = Path(path) / "calibrated_model.pkl"
        if cal_path.exists():
            clf.calibrated_model = joblib.load(cal_path)
        
        scores_path = Path(path) / "conformal_scores.pkl"
        if scores_path.exists():
            clf.conformal_scores = joblib.load(scores_path)
            thresh_path = Path(path) / "conformal_threshold.pkl"
            if thresh_path.exists():
                clf.conformal_threshold = joblib.load(thresh_path)
        
        return clf

    def print_results(self):
        """Print formatted CV results."""
        if self.results is None:
            print("No results to print. Run cross_validate() first.")
            return

        r = self.results
        print(f"\n=== Cross-Validation Results ({self.config.model_type.upper()}) ===")
        print(f"Accuracy: {r.accuracy:.4f} ± {r.accuracy_std:.4f}")
        print(f"Macro F1: {r.macro_f1:.4f}")
        print(f"Weighted F1: {r.weighted_f1:.4f}")
        print(f"Fold accuracies: {[f'{a:.4f}' for a in r.fold_accuracies]}")
        print(f"\nPer-class metrics:")
        for cls in sorted(r.per_class_precision.keys()):
            print(f"  {cls:20s}  P={r.per_class_precision[cls]:.4f}  R={r.per_class_recall[cls]:.4f}  F1={r.per_class_f1[cls]:.4f}  (n={r.per_class_support[cls]})")

        if r.feature_importances is not None and r.feature_names is not None:
            print("\nTop 10 feature importances:")
            idx = np.argsort(r.feature_importances)[::-1][:10]
            for i in idx:
                print(f"  {r.feature_names[i]:30s}  {r.feature_importances[i]:.4f}")


def compare_models(
    features_df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = "condition",
    group_col: str = "subject_id",
    model_types: List[str] = None,
) -> pd.DataFrame:
    """Compare multiple model types."""
    if model_types is None:
        model_types = ["rf", "gb", "histgb"]

    results = []
    for mt in model_types:
        config = ModelConfig(model_type=mt)
        clf = ThermalClassifier(config)
        cv_results = clf.cross_validate(features_df, feature_cols, target_col, group_col, compute_permutation=False)

        results.append({
            "Model": mt.upper(),
            "CV Acc Mean": cv_results.accuracy,
            "CV Acc Std": cv_results.accuracy_std,
            "Macro F1": cv_results.macro_f1,
            "Weighted F1": cv_results.weighted_f1,
        })

    return pd.DataFrame(results)
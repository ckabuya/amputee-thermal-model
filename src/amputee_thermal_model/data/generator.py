"""
Dataset generation pipeline.

Orchestrates simulation of cohorts across environmental conditions
and extracts features for ML.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from tqdm import tqdm

from ..core.model import SubjectSpec, create_default_simulator
from ..subjects.generator import VirtualSubjectGenerator
from .features import (
    SENSOR_ONLY_FEATURES,
    FeatureExtractor,
    get_feature_set,
)
from .sensors import SensorModel


@dataclass
class DatasetConfig:
    """Configuration for dataset generation."""

    # Cohort
    n_per_condition: int = 12
    conditions: list[str] = None

    # Environment sweep
    ambient_temps: list[float] = None
    humidities: list[float] = None

    # Simulation
    t_eval_points: int = 200
    activity_profile: str = "rest_walk_rest"  # or "continuous_walk", "intermittent"

    # Sensors (v0.2.0 P2.4): features from the skin-liner interface seen through
    # a realistic sensor model. feature_signal="skin" with
    # sensor_model=SensorModel.ideal() restores the features used before P2.4.
    feature_signal: str = "interface"
    sensor_model: SensorModel | None = None

    # Output
    output_dir: str = "./data"
    save_timeseries: bool = True
    save_features: bool = True

    def __post_init__(self):
        if self.conditions is None:
            self.conditions = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]
        if self.ambient_temps is None:
            self.ambient_temps = [10.0, 20.0, 25.0, 30.0]
        if self.humidities is None:
            self.humidities = [0.35, 0.60, 0.85]


class DatasetGenerator:
    """Generates synthetic datasets by simulating cohorts across conditions."""

    def __init__(
        self,
        config: DatasetConfig | None = None,
        seed: int | None = None,
    ):
        self.config = config or DatasetConfig()
        self.subject_gen = VirtualSubjectGenerator(seed=seed)
        self.simulator = create_default_simulator(t_eval_points=self.config.t_eval_points)
        self.feature_extractor = FeatureExtractor(
            signal=self.config.feature_signal,
            sensor_model=self.config.sensor_model,
            seed=0 if seed is None else seed,
        )

    def _create_activity(self) -> Any:
        """Create activity profile from config."""
        from ..core.parameters import ActivityProfile

        if self.config.activity_profile == "rest_walk_rest":
            return ActivityProfile.rest_walk_rest()
        elif self.config.activity_profile == "continuous_walk":
            return ActivityProfile.continuous_walk()
        elif self.config.activity_profile == "intermittent":
            return ActivityProfile.intermittent()
        else:
            return ActivityProfile.rest_walk_rest()

    def generate(
        self,
        n_per_condition: int | None = None,
        ambient_temps: list[float] | None = None,
        humidities: list[float] | None = None,
        conditions: list[str] | None = None,
        output_dir: str | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """
        Generate full dataset.

        Returns:
            timeseries_df: Long-format time-series data
            features_df: Run-level features
        """
        n_per_condition = n_per_condition or self.config.n_per_condition
        ambient_temps = ambient_temps or self.config.ambient_temps
        humidities = humidities or self.config.humidities
        conditions = conditions or self.config.conditions
        output_dir = output_dir or self.config.output_dir

        Path(output_dir).mkdir(parents=True, exist_ok=True)

        # Generate base cohort (one per condition per subject)
        base_subjects = self.subject_gen.generate_cohort(
            n_per_condition=n_per_condition,
            conditions=conditions,
        )

        # Create activity profile
        activity = self._create_activity()
        self.simulator.activity = activity

        # Storage
        all_results = []
        all_specs = []

        # Sweep ambient conditions
        total_runs = len(base_subjects) * len(ambient_temps) * len(humidities)
        pbar = tqdm(total=total_runs, desc="Generating dataset")

        for subject in base_subjects:
            for t_amb in ambient_temps:
                for rh in humidities:
                    # Create subject spec with specific ambient conditions
                    # Create a copy of params to avoid shared reference
                    import dataclasses

                    params_copy = dataclasses.replace(subject.params)
                    spec = SubjectSpec(
                        subject_id=subject.subject_id,
                        condition=subject.condition,
                        geometry=subject.geometry,
                        liner=subject.liner,
                        params=params_copy,
                    )
                    spec.params.t_ambient = t_amb
                    spec.params.rh = rh
                    spec.params.liner_seal_factor = subject.liner.moisture_escape_factor

                    # Simulate
                    try:
                        result = self.simulator.simulate(spec)
                        all_results.append(result)
                        all_specs.append(spec)
                    except Exception as e:
                        print(f"Warning: Failed for {spec.subject_id} at {t_amb}°C, RH={rh}: {e}")

                    pbar.update(1)

        pbar.close()

        # Extract features
        print("Extracting features...")
        features_df = self.feature_extractor.extract_batch(all_results, all_specs)

        # Create time-series dataframe
        print("Creating time-series dataframe...")
        timeseries_df = self.simulator.results_to_dataframe(all_results, all_specs)

        # Save
        if self.config.save_timeseries:
            ts_path = Path(output_dir) / "timeseries.csv"
            timeseries_df.to_csv(ts_path, index=False)
            print(f"Saved time-series to {ts_path}")

        if self.config.save_features:
            feat_path = Path(output_dir) / "features.csv"
            features_df.to_csv(feat_path, index=False)
            print(f"Saved features to {feat_path}")

        return timeseries_df, features_df

    def generate_compact_sensor_features(
        self,
        timeseries_df: pd.DataFrame,
        features_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """Create compact sensor-only feature set."""
        # Ambient temperature and RH already belong to SENSOR_ONLY_FEATURES;
        # preserve one occurrence of each column in the exported schema.
        sensor_cols = [c for c in SENSOR_ONLY_FEATURES if c in features_df.columns]
        id_cols = ["subject_id", "condition", "liner_type"]
        return features_df[id_cols + sensor_cols].copy()

    def generate_all_feature_sets(
        self,
        features_df: pd.DataFrame,
    ) -> dict[str, pd.DataFrame]:
        """Generate all predefined feature sets."""
        sets = {}
        for name in ["sensor_only", "liner_only", "basic_sensor", "extended_sensor", "all"]:
            cols = get_feature_set(name)
            available = [c for c in cols if c in features_df.columns]
            id_cols = ["subject_id", "condition", "liner_type"]
            sets[name] = features_df[id_cols + available].copy()
        return sets


def generate_standard_dataset(
    n_per_condition: int = 12,
    output_dir: str = "./data",
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Convenience function to generate standard 48-subject dataset."""
    config = DatasetConfig(
        n_per_condition=n_per_condition,
        output_dir=output_dir,
    )
    gen = DatasetGenerator(config=config, seed=seed)
    return gen.generate()

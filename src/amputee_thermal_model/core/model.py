"""
Main thermal model interface.

Provides high-level ThermalSimulator class for running simulations
on virtual subjects and cohorts.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from tqdm import tqdm

from .parameters import DEFAULT_ACTIVITY, ActivityProfile, Geometry, LinerSpec, ThermalParameters
from .solver import SimulationResult, simulate_subject


@dataclass
class SubjectSpec:
    """Complete specification for a virtual subject."""

    subject_id: str
    condition: str  # "healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"
    geometry: Geometry
    liner: LinerSpec
    params: ThermalParameters


class ThermalSimulator:
    """High-level interface for running thermal simulations."""

    def __init__(
        self,
        activity: ActivityProfile = DEFAULT_ACTIVITY,
        t_span: tuple[float, float] = (0, 35 * 60),
        t_eval: np.ndarray | None = None,
        initial_temp: float = 32.5,
        has_localized: bool = True,
        show_progress: bool = True,
        rtol: float = 1e-6,
        atol: float = 1e-8,
        max_step: float = 30.0,
    ):
        self.activity = activity
        self.t_span = t_span
        self.t_eval = t_eval
        self.initial_temp = initial_temp
        self.has_localized = has_localized
        self.show_progress = show_progress
        self.rtol = rtol
        self.atol = atol
        self.max_step = max_step

    def simulate(self, spec: SubjectSpec) -> SimulationResult:
        """Simulate a single subject."""
        return simulate_subject(
            subject_id=spec.subject_id,
            condition=spec.condition,
            geometry=spec.geometry,
            liner=spec.liner,
            params=spec.params,
            activity=self.activity,
            t_span=self.t_span,
            t_eval=self.t_eval,
            initial_temp=self.initial_temp,
            has_localized=self.has_localized,
        )

    def simulate_cohort(self, specs: list[SubjectSpec]) -> list[SimulationResult]:
        """Simulate a cohort of subjects."""
        results = []
        iterator = tqdm(specs, desc="Simulating subjects") if self.show_progress else specs
        for spec in iterator:
            try:
                result = self.simulate(spec)
                results.append(result)
            except Exception:
                pass
        return results

    def results_to_dataframe(
        self, results: list[SimulationResult], specs: list[SubjectSpec]
    ) -> pd.DataFrame:
        """Convert simulation results to a long-format DataFrame."""
        rows = []
        for result, spec in zip(results, specs, strict=False):
            n_points = len(result.time_sec)
            alpha = spec.params.localized_fraction if self.has_localized else 0.0

            for i in range(n_points):
                row = {
                    "subject_id": spec.subject_id,
                    "condition": spec.condition,
                    "time_sec": result.time_sec[i],
                    "time_min": result.time_min[i],
                    "activity": result.activity[i],
                    "T_muscle_c": result.T_muscle[i],
                    "T_skin_intact_c": result.T_skin_intact[i],
                    "T_liner_intact_c": result.T_liner_intact[i],
                    "T_socket_c": result.T_socket[i],
                    "M_film_intact_kg_m2": result.M_film_intact[i],
                    "M_film_loc_kg_m2": result.M_film_loc[i],
                    "T_skin_mean_c": (1 - alpha) * result.T_skin_intact[i]
                    + alpha * result.T_skin_localized[i],
                    "T_liner_mean_c": (1 - alpha) * result.T_liner_intact[i]
                    + alpha * result.T_liner_localized[i],
                    "hotspot_diff_c": (
                        result.T_skin_localized[i] - result.T_skin_intact[i]
                        if self.has_localized
                        else 0.0
                    ),
                    "skin_liner_grad_c": (
                        (1 - alpha) * result.T_skin_intact[i] + alpha * result.T_skin_localized[i]
                    )
                    - (
                        (1 - alpha) * result.T_liner_intact[i] + alpha * result.T_liner_localized[i]
                    ),
                    # Geometry
                    "length_m": spec.geometry.length,
                    "r_muscle_out_m": spec.geometry.r_muscle_out,
                    "skin_thickness_m": spec.geometry.skin_thickness,
                    "socket_thickness_m": spec.geometry.socket_thickness,
                    "liner_type": spec.liner.name,
                    "liner_thickness_m": spec.liner.thickness_m,
                    # Environment
                    "t_ambient_c": spec.params.t_ambient,
                    "rh": spec.params.rh,
                    # Pathology params
                    "perfusion_scale": spec.params.perfusion_scale,
                    "hotspot_heat_w": spec.params.hotspot_heat_w,
                    "loc_gap_resistance": spec.params.loc_gap_resistance,
                    "loc_moisture_boost": spec.params.loc_moisture_boost,
                    "localized_fraction": spec.params.localized_fraction,
                }
                rows.append(row)
        return pd.DataFrame(rows)


def create_default_simulator(t_eval_points: int = 200, **kwargs) -> ThermalSimulator:
    """Create a simulator with default settings."""
    t_eval = np.linspace(0, 35 * 60, t_eval_points)
    return ThermalSimulator(t_eval=t_eval, **kwargs)

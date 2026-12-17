"""
Main thermal model interface.

Provides high-level ThermalSimulator class for running simulations
on virtual subjects and cohorts.
"""

import warnings
from dataclasses import dataclass, replace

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
        initial_temp: float | None = None,
        has_localized: bool = True,
        show_progress: bool = True,
        initial_state: str | None = None,
        rtol: float | None = None,
        atol: float | None = None,
        max_step: float | None = None,
    ):
        """
        Args:
            initial_temp, initial_state: see ``simulate_subject``. Default since
                v0.2.0 (P1.3): resting steady state with the prosthesis on
                (v0.1.x: every node at 32.5 °C).
            rtol, atol, max_step: Solver settings. When given, they override the
                values in each subject's ``ThermalParameters`` (on a copy). When
                None (default), the parameter values are used. v0.1.x accepted
                these arguments but never passed them to the solver.
        """
        self.activity = activity
        self.t_span = t_span
        self.t_eval = t_eval
        self.initial_temp = initial_temp
        self.initial_state = initial_state
        self.has_localized = has_localized
        self.show_progress = show_progress
        self.rtol = rtol
        self.atol = atol
        self.max_step = max_step
        # (subject_id, error message) for each spec that failed in the last
        # simulate_cohort call.
        self.failures: list[tuple[str, str]] = []

    def _solver_params(self, params: ThermalParameters) -> ThermalParameters:
        overrides = {
            k: v
            for k, v in (("rtol", self.rtol), ("atol", self.atol), ("max_step", self.max_step))
            if v is not None
        }
        return replace(params, **overrides) if overrides else params

    def simulate(self, spec: SubjectSpec) -> SimulationResult:
        """Simulate a single subject."""
        return simulate_subject(
            subject_id=spec.subject_id,
            condition=spec.condition,
            geometry=spec.geometry,
            liner=spec.liner,
            params=self._solver_params(spec.params),
            activity=self.activity,
            t_span=self.t_span,
            t_eval=self.t_eval,
            initial_temp=self.initial_temp,
            has_localized=self.has_localized,
            initial_state=self.initial_state,
        )

    def simulate_cohort(
        self, specs: list[SubjectSpec], on_error: str = "warn"
    ) -> list[SimulationResult]:
        """Simulate a cohort of subjects.

        Args:
            specs: Subjects to simulate.
            on_error: ``"warn"`` (default) skips a failing subject, records it in
                ``self.failures`` and issues a warning; ``"raise"`` re-raises.

        Each returned result carries its ``subject_id``. Pair results with
        their specs via ``successful_specs(specs)``, not by position: v0.1.x
        dropped failures silently and ``results_to_dataframe(results, specs)``
        then mislabelled every later row.
        """
        if on_error not in ("warn", "raise"):
            raise ValueError("on_error must be 'warn' or 'raise'")
        self.failures = []
        self._failed_ids: set[int] = set()
        results = []
        iterator = tqdm(specs, desc="Simulating subjects") if self.show_progress else specs
        for spec in iterator:
            try:
                results.append(self.simulate(spec))
            except Exception as exc:
                if on_error == "raise":
                    raise
                self.failures.append((spec.subject_id, f"{type(exc).__name__}: {exc}"))
                self._failed_ids.add(id(spec))
        if self.failures:
            warnings.warn(
                f"{len(self.failures)} of {len(specs)} subjects failed to simulate and were "
                f"skipped: {[sid for sid, _ in self.failures]}. See ThermalSimulator.failures.",
                RuntimeWarning,
                stacklevel=2,
            )
        return results

    def successful_specs(self, specs: list[SubjectSpec]) -> list[SubjectSpec]:
        """The specs from the last ``simulate_cohort`` call that produced a result."""
        failed = getattr(self, "_failed_ids", set())
        return [s for s in specs if id(s) not in failed]

    def results_to_dataframe(
        self, results: list[SimulationResult], specs: list[SubjectSpec]
    ) -> pd.DataFrame:
        """Convert simulation results to a long-format DataFrame.

        ``results`` and ``specs`` must be aligned one-to-one. A length or
        subject-id mismatch raises ``ValueError`` instead of silently
        mislabelling rows (v0.1.x used ``zip(strict=False)``).
        """
        if len(results) != len(specs):
            raise ValueError(
                f"results ({len(results)}) and specs ({len(specs)}) differ in length; "
                "after simulate_cohort use ThermalSimulator.successful_specs(specs)"
            )
        for result, spec in zip(results, specs, strict=True):
            if result.subject_id and result.subject_id != spec.subject_id:
                raise ValueError(
                    f"result for {result.subject_id!r} paired with spec {spec.subject_id!r}"
                )
        rows = []
        for result, spec in zip(results, specs, strict=True):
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
                    "loc_perfusion_scale": spec.params.loc_perfusion_scale,
                    "localized_fraction": spec.params.localized_fraction,
                }
                # Skin-liner interface (the sensor signal since v0.2.0 P2.4).
                if result.T_interface_intact is not None:
                    row["T_interface_intact_c"] = result.T_interface_intact[i]
                if result.T_interface_loc is not None:
                    row["T_interface_loc_c"] = result.T_interface_loc[i]
                rows.append(row)
        return pd.DataFrame(rows)


def create_default_simulator(t_eval_points: int = 200, **kwargs) -> ThermalSimulator:
    """Create a simulator with default settings."""
    t_eval = np.linspace(0, 35 * 60, t_eval_points)
    return ThermalSimulator(t_eval=t_eval, **kwargs)

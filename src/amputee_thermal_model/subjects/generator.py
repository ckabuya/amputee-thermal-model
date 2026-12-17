"""
Virtual subject generator for creating synthetic amputee cohorts.

Generates subjects with realistic variability in geometry, liner materials,
perfusion, and pathology conditions.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from numpy.random import default_rng

from ..core.model import SubjectSpec
from ..core.parameters import LINER_LIBRARY, Geometry, LinerSpec, ThermalParameters
from ..core.presets import SOURCED_PARAMETERS, sourced_geometry

BASES = ("default", "sourced")


@dataclass
class SubjectGenerationConfig:
    """Configuration for subject generation."""

    # Geometry distributions
    length_mean: float = 0.14
    length_std: float = 0.015
    length_min: float = 0.10
    length_max: float = 0.20

    r_muscle_out_mean: float = 0.040
    r_muscle_out_std: float = 0.003
    r_muscle_out_min: float = 0.030
    r_muscle_out_max: float = 0.055

    skin_thickness_mean: float = 0.005
    skin_thickness_std: float = 0.001
    skin_thickness_min: float = 0.003
    skin_thickness_max: float = 0.008

    socket_thickness_mean: float = 0.004
    socket_thickness_std: float = 0.001
    socket_thickness_min: float = 0.002
    socket_thickness_max: float = 0.007

    # Liner distribution
    liner_weights: dict[str, float] = field(
        default_factory=lambda: {
            "silicone_standard": 0.4,
            "polyurethane_gel": 0.25,
            "tpe_cushion": 0.2,
            "pelite_foam_fabric": 0.15,
        }
    )

    # Base thermal parameters
    q_basal_muscle_vol_mean: float = 700.0
    q_basal_muscle_vol_std: float = 100.0
    q_walk_muscle_vol_mean: float = 2800.0
    q_walk_muscle_vol_std: float = 400.0
    q_basal_skin_vol_mean: float = 360.0
    q_basal_skin_vol_std: float = 50.0

    # Perfusion
    perfusion_muscle_mean: float = 0.0005
    perfusion_muscle_std: float = 0.0001
    perfusion_skin_mean: float = 0.0004
    perfusion_skin_std: float = 0.0001

    # Ambient conditions (will be swept during simulation)
    t_ambient_options: list[float] = field(default_factory=lambda: [10.0, 20.0, 25.0, 30.0])
    rh_options: list[float] = field(default_factory=lambda: [0.35, 0.60, 0.85])

    # Pathology parameters
    localized_fraction_mean: float = 0.15
    localized_fraction_std: float = 0.03
    localized_fraction_min: float = 0.08
    localized_fraction_max: float = 0.25

    # "v0.2" (default, physiological priors, P1.2) or "legacy" (v0.1.x priors)
    pathology_priors: str = "v0.2"

    # v0.2.0 P2.4: benign regional variation of skin perfusion at the
    # "localized" site of lesion-free subjects (healthy, diabetic_vascular).
    # Sampled as N(1, sd) truncated to BENIGN_LOC_PERFUSION_BOUNDS, so healthy
    # and early pre-ulcer priors overlap. 0 restores the P1.2 priors exactly.
    benign_loc_perfusion_sd: float = 0.25

    # Physics basis of each subject (roadmap 3.6). "default": the calibrated
    # v0.3.0 code defaults, sampled as above. "sourced": the sourced preset
    # (core.presets): Sherk composition at a 45 mm outer radius and 2.5 mm skin
    # replace the sampled muscle radius and skin thickness (length and socket
    # are still sampled); dermis heat generation, the arterial cold response
    # and the hyperaemia factor take the preset values; the condition's
    # sampled perfusion_scale is multiplied by the preset's resting 0.7, so
    # the condition priors stay relative to a healthy limb.
    basis: str = "default"

    def __post_init__(self):
        if self.basis not in BASES:
            raise ValueError(f"basis must be one of {BASES}, got {self.basis!r}")


# Condition-specific parameter priors (v0.2.0 P1.2): (mean, std), sampled from
# a normal truncated to PARAM_BOUNDS. Sources and reasoning:
# docs/changes/v0.2.0_physics_revision.md#p12
# - Inflammation is local skin hyperemia (loc_perfusion_scale), not a fixed heat
#   source: warming is then bounded by arterial temperature. Priors give hotspot
#   differences of ~0.2-1.5 °C at 10 °C, the clinical range (periwound +0.5 °C,
#   doi:10.1002/ajh.23571; 2.2 °C alarm threshold, doi:10.1177/19322968241249970).
# - Ulcer dressing/exudate layer 0.005-0.06 m²K/W (2-3 mm foam at k 0.05-0.1).
# - Lateral conduction is geometric (layer cross-section); no condition scaling.
CONDITION_PARAMS = {
    "healthy": {
        # Inter-individual CV 30 % for all conditions (assumption; skin blood
        # flow varies widely between people). v0.1.x had (1.0, 1.0) for healthy
        # only (SD 100 %) and 0.1 elsewhere.
        "perfusion_scale": (1.0, 0.3),
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "loc_perfusion_scale": (1.0, 0.0),
        "k_skin_loc": (0.42, 0.02),
        "lateral_coupling_scale": (1.0, 0.0),
    },
    "diabetic_vascular": {
        "perfusion_scale": (0.5, 0.15),  # reduced resting flow (doi:10.1089/dia.2008.0009)
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "loc_perfusion_scale": (1.0, 0.0),
        "k_skin_loc": (0.42, 0.02),
        "lateral_coupling_scale": (1.0, 0.0),
    },
    "pre_ulcer_hotspot": {
        "perfusion_scale": (1.0, 0.3),
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "loc_perfusion_scale": (3.0, 1.0),  # inflammatory hyperemia
        "k_skin_loc": (0.42, 0.02),
        "lateral_coupling_scale": (1.0, 0.0),
    },
    "ulcer_wound": {
        "perfusion_scale": (0.8, 0.24),
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.03, 0.015),  # dressing / exudate layer
        "loc_moisture_boost": (2.0, 0.5),  # exudate
        "loc_perfusion_scale": (2.0, 0.5),  # wound-bed hyperemia
        "k_skin_loc": (0.30, 0.03),
        "lateral_coupling_scale": (1.0, 0.0),
    },
    "diabetic_pre_ulcer": {
        "perfusion_scale": (0.5, 0.15),
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "loc_perfusion_scale": (3.0, 1.0),
        "k_skin_loc": (0.42, 0.02),
        "lateral_coupling_scale": (1.0, 0.0),
    },
    "diabetic_ulcer": {
        "perfusion_scale": (0.45, 0.135),
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.03, 0.015),
        "loc_moisture_boost": (2.0, 0.5),
        "loc_perfusion_scale": (2.0, 0.5),
        "k_skin_loc": (0.30, 0.03),
        "lateral_coupling_scale": (1.0, 0.0),
    },
}

# v0.2.0 P2.4: bounds for the benign local perfusion of lesion-free subjects.
BENIGN_LOC_PERFUSION_BOUNDS = (0.5, 2.0)

# Truncation bounds for v0.2 priors (min, max).
PARAM_BOUNDS = {
    "perfusion_scale": (0.1, 2.0),
    "hotspot_heat_w": (0.0, 0.0),
    "loc_gap_resistance": (0.0, 0.06),
    "loc_moisture_boost": (0.5, 4.0),
    "loc_perfusion_scale": (1.0, 6.0),
    "k_skin_loc": (0.2, 0.6),
    "lateral_coupling_scale": (0.0, 2.0),
}

# v0.1.x condition priors, kept for comparison (SubjectGenerationConfig
# pathology_priors="legacy"). Known problems (v0.2.0 P1.2): a 1 W hotspot
# (~170 W/m² over the lesion), a 1.5 m²K/W ulcer gap (~39 mm of still air) and
# lateral_conductance_s used as a multiplier of a thickness-free formula.
CONDITION_PARAMS_LEGACY = {
    "healthy": {
        "perfusion_scale": (1.0, 1.0),  # (mean, std)
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "k_skin_loc": (0.42, 0.02),
        "lateral_conductance_s": (0.04, 0.01),
    },
    "diabetic_vascular": {
        "perfusion_scale": (0.5, 0.1),  # Reduced perfusion
        "hotspot_heat_w": (0.0, 0.0),
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "k_skin_loc": (0.42, 0.02),
        "lateral_conductance_s": (0.04, 0.01),
    },
    "pre_ulcer_hotspot": {
        "perfusion_scale": (1.0, 0.1),
        "hotspot_heat_w": (1.0, 0.5),  # Extra inflammatory heat
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "k_skin_loc": (0.36, 0.02),  # Slightly altered conductivity
        "lateral_conductance_s": (0.04, 0.01),
    },
    "ulcer_wound": {
        "perfusion_scale": (0.8, 0.1),  # Mildly reduced
        "hotspot_heat_w": (0.5, 0.3),  # Some metabolic heat
        "loc_gap_resistance": (1.5, 0.5),  # Air gap / dressing resistance
        "loc_moisture_boost": (2.0, 0.5),  # Exudate moisture
        "k_skin_loc": (0.30, 0.03),  # Altered tissue
        "lateral_conductance_s": (0.02, 0.005),  # Reduced lateral conduction
    },
    # Comorbid conditions
    "diabetic_pre_ulcer": {
        "perfusion_scale": (0.5, 0.1),  # Diabetic: reduced perfusion
        "hotspot_heat_w": (1.0, 0.5),  # Hotspot: inflammatory heat
        "loc_gap_resistance": (0.0, 0.0),
        "loc_moisture_boost": (1.0, 0.0),
        "k_skin_loc": (0.36, 0.02),
        "lateral_conductance_s": (0.04, 0.01),
    },
    "diabetic_ulcer": {
        "perfusion_scale": (0.45, 0.1),  # Combined: severely impaired
        "hotspot_heat_w": (0.5, 0.3),  # Ulcer metabolic heat
        "loc_gap_resistance": (1.5, 0.5),  # Air gap / dressing
        "loc_moisture_boost": (2.0, 0.5),  # Exudate
        "k_skin_loc": (0.30, 0.03),
        "lateral_conductance_s": (0.02, 0.005),
    },
}


class VirtualSubjectGenerator:
    """Generates virtual amputee subjects with realistic variability."""

    def __init__(
        self,
        config: SubjectGenerationConfig | None = None,
        seed: int | None = None,
    ):
        self.config = config or SubjectGenerationConfig()
        self.rng = default_rng(seed)

    def _sample_truncated_normal(
        self,
        mean: float,
        std: float,
        min_val: float,
        max_val: float,
    ) -> float:
        """Sample from truncated normal distribution."""
        # Simple rejection sampling (efficient for small truncation)
        for _ in range(100):
            val = self.rng.normal(mean, std)
            if min_val <= val <= max_val:
                return val
        # Fallback: clamp
        return np.clip(self.rng.normal(mean, std), min_val, max_val)

    def _sample_liner(self) -> LinerSpec:
        """Sample a liner type based on weights."""
        liners = list(self.config.liner_weights.keys())
        weights = list(self.config.liner_weights.values())
        idx = self.rng.choice(len(liners), p=weights)
        return LINER_LIBRARY[liners[idx]]

    def generate_geometry(self) -> Geometry:
        """Generate random limb geometry."""
        return Geometry(
            length=self._sample_truncated_normal(
                self.config.length_mean,
                self.config.length_std,
                self.config.length_min,
                self.config.length_max,
            ),
            r_muscle_out=self._sample_truncated_normal(
                self.config.r_muscle_out_mean,
                self.config.r_muscle_out_std,
                self.config.r_muscle_out_min,
                self.config.r_muscle_out_max,
            ),
            skin_thickness=self._sample_truncated_normal(
                self.config.skin_thickness_mean,
                self.config.skin_thickness_std,
                self.config.skin_thickness_min,
                self.config.skin_thickness_max,
            ),
            socket_thickness=self._sample_truncated_normal(
                self.config.socket_thickness_mean,
                self.config.socket_thickness_std,
                self.config.socket_thickness_min,
                self.config.socket_thickness_max,
            ),
        )

    def generate_base_params(self) -> ThermalParameters:
        """Generate base thermal parameters with variability."""
        return ThermalParameters(
            q_basal_muscle_vol=max(
                0,
                self.rng.normal(
                    self.config.q_basal_muscle_vol_mean, self.config.q_basal_muscle_vol_std
                ),
            ),
            q_walk_muscle_vol=max(
                0,
                self.rng.normal(
                    self.config.q_walk_muscle_vol_mean, self.config.q_walk_muscle_vol_std
                ),
            ),
            q_basal_skin_vol=max(
                0,
                self.rng.normal(
                    self.config.q_basal_skin_vol_mean, self.config.q_basal_skin_vol_std
                ),
            ),
            perfusion_muscle=max(
                0,
                self.rng.normal(
                    self.config.perfusion_muscle_mean, self.config.perfusion_muscle_std
                ),
            ),
            perfusion_skin=max(
                0, self.rng.normal(self.config.perfusion_skin_mean, self.config.perfusion_skin_std)
            ),
            # These will be overridden by condition
            perfusion_scale=1.0,
            hotspot_heat_w=0.0,
            loc_gap_resistance=0.0,
            loc_moisture_boost=1.0,
            localized_fraction=self._sample_truncated_normal(
                self.config.localized_fraction_mean,
                self.config.localized_fraction_std,
                self.config.localized_fraction_min,
                self.config.localized_fraction_max,
            ),
        )

    def apply_condition_params(
        self,
        params: ThermalParameters,
        condition: str,
    ) -> ThermalParameters:
        """Apply condition-specific parameter modifications."""
        if self.config.pathology_priors == "legacy":
            if condition not in CONDITION_PARAMS_LEGACY:
                raise ValueError(f"Unknown condition: {condition}")
            cond = CONDITION_PARAMS_LEGACY[condition]
            params.perfusion_scale = max(0.1, self.rng.normal(*cond["perfusion_scale"]))
            params.hotspot_heat_w = max(0, self.rng.normal(*cond["hotspot_heat_w"]))
            params.loc_gap_resistance = max(0, self.rng.normal(*cond["loc_gap_resistance"]))
            params.loc_moisture_boost = max(0.5, self.rng.normal(*cond["loc_moisture_boost"]))
            params.k_skin_loc = max(0.1, self.rng.normal(*cond["k_skin_loc"]))
            params.lateral_conductance_s = max(0, self.rng.normal(*cond["lateral_conductance_s"]))
            params.lateral_model = "legacy"
            params.loc_perfusion_scale = 1.0
            return params

        if condition not in CONDITION_PARAMS:
            raise ValueError(f"Unknown condition: {condition}")
        cond = CONDITION_PARAMS[condition]
        for name, (mean, std) in cond.items():
            lo, hi = PARAM_BOUNDS[name]
            if std == 0.0:
                value = min(max(mean, lo), hi)
            else:
                value = self._sample_truncated_normal(mean, std, lo, hi)
            setattr(params, name, value)
        sd = self.config.benign_loc_perfusion_sd
        if sd > 0 and cond["loc_perfusion_scale"] == (1.0, 0.0):
            params.loc_perfusion_scale = self._sample_truncated_normal(
                1.0, sd, *BENIGN_LOC_PERFUSION_BOUNDS
            )
        params.lateral_model = "layer_cross_section"

        return params

    @staticmethod
    def apply_sourced_basis(params: ThermalParameters) -> ThermalParameters:
        """Put the sourced preset on a sampled subject (see ``basis``)."""
        for name, value in SOURCED_PARAMETERS.items():
            if name == "perfusion_scale":
                params.perfusion_scale *= value
            else:
                setattr(params, name, value)
        return params

    def generate_subject(
        self,
        subject_id: str,
        condition: str,
        t_ambient: float | None = None,
        rh: float | None = None,
    ) -> SubjectSpec:
        """Generate a single virtual subject."""
        geometry = self.generate_geometry()
        if self.config.basis == "sourced":
            geometry = sourced_geometry(
                length=geometry.length, socket_thickness=geometry.socket_thickness
            )
        liner = self._sample_liner()
        # Set liner thickness in geometry
        geometry.r_liner_out = geometry.r_skin_out + liner.thickness_m
        params = self.generate_base_params()
        params = self.apply_condition_params(params, condition)
        if self.config.basis == "sourced":
            params = self.apply_sourced_basis(params)

        # Set ambient conditions (will be overridden during simulation sweep)
        if t_ambient is not None:
            params.t_ambient = t_ambient
        if rh is not None:
            params.rh = rh

        # Set liner-specific moisture escape factor
        params.liner_seal_factor = liner.moisture_escape_factor

        return SubjectSpec(
            subject_id=subject_id,
            condition=condition,
            geometry=geometry,
            liner=liner,
            params=params,
        )

    def generate_cohort(
        self,
        n_per_condition: int = 12,
        conditions: list[str] | None = None,
        t_ambient: float | None = None,
        rh: float | None = None,
    ) -> list[SubjectSpec]:
        """Generate a cohort of virtual subjects."""
        if conditions is None:
            conditions = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]

        subjects = []
        for condition in conditions:
            for i in range(n_per_condition):
                subject_id = f"{condition[:3].upper()}_{i:03d}"
                subject = self.generate_subject(subject_id, condition, t_ambient, rh)
                subjects.append(subject)
        return subjects

    def generate_cohort_dataframe(self, subjects: list[SubjectSpec]) -> pd.DataFrame:
        """Convert cohort to DataFrame for inspection."""
        rows = []
        for s in subjects:
            row = {
                "subject_id": s.subject_id,
                "condition": s.condition,
                "length_m": s.geometry.length,
                "r_muscle_out_m": s.geometry.r_muscle_out,
                "skin_thickness_m": s.geometry.skin_thickness,
                "socket_thickness_m": s.geometry.socket_thickness,
                "liner_type": s.liner.name,
                "liner_k": s.liner.k,
                "liner_thickness_m": s.liner.thickness_m,
                "moisture_escape_factor": s.liner.moisture_escape_factor,
                "perfusion_scale": s.params.perfusion_scale,
                "hotspot_heat_w": s.params.hotspot_heat_w,
                "loc_perfusion_scale": s.params.loc_perfusion_scale,
                "loc_gap_resistance": s.params.loc_gap_resistance,
                "loc_moisture_boost": s.params.loc_moisture_boost,
                "localized_fraction": s.params.localized_fraction,
                "q_basal_muscle_vol": s.params.q_basal_muscle_vol,
                "q_walk_muscle_vol": s.params.q_walk_muscle_vol,
                "perfusion_muscle": s.params.perfusion_muscle,
                "perfusion_skin": s.params.perfusion_skin,
            }
            rows.append(row)
        return pd.DataFrame(rows)

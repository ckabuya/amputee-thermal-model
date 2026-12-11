"""
Predefined subject profiles for common scenarios.

Provides ready-to-use subject configurations for benchmarking
and validation against literature data.
"""

from dataclasses import dataclass, field

import numpy as np

from ..core.model import SubjectSpec
from ..core.parameters import LINER_LIBRARY, ActivityProfile, Geometry, ThermalParameters

# Time (min) at which each named target is read, for the default
# 10 / 10 / 15 min rest-walk-rest protocol.
DEFAULT_TARGET_TIMES_MIN = {
    "skin_rest_start": 0.0,
    "skin_pre_walk": 10.0,
    "skin_walk_end": 20.0,
    "skin_rest_end": 35.0,
}


@dataclass
class BenchmarkProfile:
    """A predefined profile matching a literature benchmark."""

    name: str
    description: str
    reference: str
    subject: SubjectSpec
    target_temperatures: dict[str, float]  # Expected temperatures at key time points
    # Uniform nodal temperature used to initialize the benchmark simulation (°C).
    # Set from the measured rest-start skin temperature when available.
    initial_temp_c: float = 32.5
    # How the simulation starts (v0.2.0 P1.3): "uniform" uses initial_temp_c for
    # every node; "donning" starts from the bare-limb steady state with liner and
    # socket at ambient (the experiment began by donning the prosthesis);
    # "steady_state" starts in equilibrium with the prosthesis on.
    initial_state: str = "uniform"
    # Protocol actually used in the experiment (v0.2.0). v0.1.x simulated every
    # benchmark with the 10 / 10 / 15 min default protocol.
    activity: ActivityProfile = field(default_factory=ActivityProfile.rest_walk_rest)
    # Time (min) at which each target in target_temperatures is read.
    target_times_min: dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_TARGET_TIMES_MIN)
    )
    # Ambient conditions and where the target values come from.
    provenance: str = ""

    @property
    def duration_min(self) -> float:
        return float(self.activity.times_min[-1])


# Mathur et al. (2016) - Strathclyde dataset profiles
MATHUR_10C_SUBJECT1 = BenchmarkProfile(
    name="mathur_10c_subject1",
    description="Mathur et al. 2016: Subject 1 at 10°C ambient",
    reference="DOI: 10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8",
    subject=SubjectSpec(
        subject_id="MATHUR_S1_10C",
        condition="healthy",
        geometry=Geometry(
            length=0.14,
            r_muscle_out=0.040,
            skin_thickness=0.005,
            socket_thickness=0.004,
        ),
        liner=LINER_LIBRARY["silicone_standard"],
        params=ThermalParameters(
            t_ambient=10.0,
            rh=0.50,
            q_walk_muscle_vol=2500.0,
            perfusion_scale=1.0,
            h_base=8.0,
        ),
    ),
    target_temperatures={
        "skin_rest_start": 28.0,
        "skin_walk_end": 31.0,
        "skin_rest_end": 29.0,
    },
    initial_temp_c=28.0,
    # v0.2.0 P1.3: the pre-protocol history is undocumented, so start in
    # equilibrium with the prosthesis on. The measured t0 is then a prediction,
    # not an input (model: 28.18 °C). initial_temp_c is kept for the
    # explicit uniform-start override (v0.1 behaviour).
    initial_state="steady_state",
    provenance=(
        "APPROXIMATE - provenance to be confirmed. Values are rounded and their "
        "source (digitized figure, table or estimate) and the protocol timing are "
        "not documented in this repository."
    ),
)

MATHUR_25C_SUBJECT1 = BenchmarkProfile(
    name="mathur_25c_subject1",
    description="Mathur et al. 2016: Subject 1 at 25°C ambient",
    reference="DOI: 10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8",
    subject=SubjectSpec(
        subject_id="MATHUR_S1_25C",
        condition="healthy",
        geometry=Geometry(
            length=0.14,
            r_muscle_out=0.040,
            skin_thickness=0.005,
            socket_thickness=0.004,
        ),
        liner=LINER_LIBRARY["silicone_standard"],
        params=ThermalParameters(
            t_ambient=25.0,
            rh=0.50,
            q_walk_muscle_vol=2800.0,
            perfusion_scale=1.0,
            h_base=6.0,
        ),
    ),
    target_temperatures={
        "skin_rest_start": 32.5,
        "skin_walk_end": 35.5,
        "skin_rest_end": 33.5,
    },
    initial_temp_c=32.5,
    # v0.2.0 P1.3: the pre-protocol history is undocumented, so start in
    # equilibrium with the prosthesis on. The measured t0 is then a prediction,
    # not an input (model: 32.53 °C). initial_temp_c is kept for the
    # explicit uniform-start override (v0.1 behaviour).
    initial_state="steady_state",
    provenance=(
        "APPROXIMATE - provenance to be confirmed. Values are rounded and their "
        "source (digitized figure, table or estimate) and the protocol timing are "
        "not documented in this repository."
    ),
)

# Klute et al. (2014) profiles
# Klute GK, Huff EA, Ledoux WR. Does activity affect residual limb skin
# temperatures? Clin Orthop Relat Res. 2014;472:3062-3067.
# doi:10.1007/s11999-014-3741-4 (open access, PMC4160497).
# n = 9 unilateral transtibial amputees; laboratory 23 ± 3 °C, 50 ± 8 % RH.
# Protocol: 60-min seated rest, 30-min treadmill walk at self-selected speed
# (0.7 ± 0.3 m/s), 60-min seated rest. Mean skin temperature over 16 sites:
# 31.0 ± 1.5 °C at the end of the initial rest, 34.1 ± 1.3 °C at the end of the
# walk (+3.1 °C, 95 % CI 2.4-3.8), 33.2 ± 1.2 °C at the end of the final rest.
#
# v0.1.x encoded this study as a 10-min walk with 15 min of rest and targets
# 31.5 / 34.6 / 33.0 °C, i.e. the 30-min result attached to a 10-min protocol.
KLUTE_2014_BASELINE = BenchmarkProfile(
    name="klute_2014_baseline",
    description="Klute et al. 2014: 60-min rest, 30-min walk, 60-min rest at 23 °C",
    reference="doi:10.1007/s11999-014-3741-4",
    subject=SubjectSpec(
        subject_id="KLUTE_BASELINE",
        condition="healthy",
        geometry=Geometry(
            length=0.12,
            r_muscle_out=0.038,
            skin_thickness=0.005,
            socket_thickness=0.004,
        ),
        liner=LINER_LIBRARY["polyurethane_gel"],
        params=ThermalParameters(
            t_ambient=23.0,
            rh=0.50,
            q_walk_muscle_vol=3000.0,
            perfusion_scale=1.0,
            h_base=7.0,
        ),
    ),
    target_temperatures={
        "skin_initial_rest_end": 31.0,
        "skin_walk_end": 34.1,
        "skin_final_rest_end": 33.2,
    },
    # Subjects donned the prosthesis at the start of the 60-min seated rest, so
    # the simulation starts from the donning state (v0.2.0 P1.3). initial_temp_c
    # is kept only for the explicit uniform-start override (v0.1 behaviour).
    initial_temp_c=31.0,
    initial_state="donning",
    activity=ActivityProfile(
        times_min=np.array([0.0, 60.0, 90.0, 150.0]),
        activities=np.array([0.0, 1.0, 0.0, 0.0]),
    ),
    target_times_min={
        "skin_initial_rest_end": 60.0,
        "skin_walk_end": 90.0,
        "skin_final_rest_end": 150.0,
    },
    provenance=(
        "Klute et al. 2014, abstract and results (mean of 16 sites, n = 9); "
        "laboratory 23 ± 3 °C, 50 ± 8 % RH. Verified 2026-12-11."
    ),
)

ALL_BENCHMARKS = [
    MATHUR_10C_SUBJECT1,
    MATHUR_25C_SUBJECT1,
    KLUTE_2014_BASELINE,
]

BENCHMARK_BY_NAME = {b.name: b for b in ALL_BENCHMARKS}


def get_benchmark(name: str) -> BenchmarkProfile:
    """Get a benchmark profile by name."""
    if name not in BENCHMARK_BY_NAME:
        raise ValueError(f"Unknown benchmark: {name}. Available: {list(BENCHMARK_BY_NAME.keys())}")
    return BENCHMARK_BY_NAME[name]


def list_benchmarks() -> list[str]:
    """List all available benchmark profiles."""
    return list(BENCHMARK_BY_NAME.keys())

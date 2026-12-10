"""
Predefined subject profiles for common scenarios.

Provides ready-to-use subject configurations for benchmarking
and validation against literature data.
"""

from dataclasses import dataclass

from ..core.model import SubjectSpec
from ..core.parameters import LINER_LIBRARY, Geometry, ThermalParameters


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
)

# Klute et al. (2014) profiles
KLUTE_2014_BASELINE = BenchmarkProfile(
    name="klute_2014_baseline",
    description="Klute et al. 2014: Rest-walk-rest at ~23°C, ~3.1°C rise",
    reference="Klute et al., J Rehabil Res Dev, 2014",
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
        "skin_rest_start": 31.5,
        "skin_walk_end": 34.6,
        "skin_rest_end": 33.0,
    },
    initial_temp_c=31.5,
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

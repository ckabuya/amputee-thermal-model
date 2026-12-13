"""
Predefined subject profiles for common scenarios.

Provides ready-to-use subject configurations for benchmarking
and validation against literature data.
"""

from dataclasses import dataclass, field, replace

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


# Mathur et al. (2016) - Strathclyde dataset profiles (v0.2.0 P2.1a)
#
# Protocol: Mathur N, Glesk I, Buis A. Skin temperature prediction in lower
# limb prostheses. IEEE J Biomed Health Inform 2016;20(1):158-165,
# doi:10.1109/jbhi.2014.2368774, Section II: thermocouples taped to the lateral
# and medial residual-limb skin; prosthesis (6-mm Otto Bock Technogel liner,
# resin laminate socket) donned; 10 min seated rest, 10 min treadmill walk at
# 0.62 m/s, 15 min seated rest; climate chamber, zero wind, 40 % RH; shorts,
# no clothing over the prosthesis; 0.5 Hz sampling.
#
# Targets: derived from the raw files of the Strathclyde dataset
# (doi:10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8, CC BY 4.0) by
# scripts/derive_mathur_targets.py: mean of the lateral and medial skin
# thermocouples over the first 30 s and over the last minute of each period
# (the paper's own definition), time base = sample index x 2 s.
#
# v0.1.x carried rounded targets of unknown origin (10 °C: 28 / 31 / 29;
# 25 °C: 32.5 / 35.5 / 33.5) and per-profile tuned h_base, q_walk and
# perfusion. The raw data do not support them (e.g. at 10 °C subject 1 the
# skin falls from 31.3 to 29.3 °C with no rise during walking), so they were
# replaced; the profiles now use the shared default physiology.
#
# Two participants (dataset record; Mathur PhD thesis, University of
# Strathclyde 2016, Table 3.1; the 2016 paper describes subject 1 only), same
# protocol. Their prostheses differ (thesis Table 3.1):
#   subject 1: Otto Bock Technogel polyurethane liner 6 mm, thermoset socket 4 mm;
#   subject 2: Pe-lite closed-cell foam liner 5 mm, thermoplastic socket 4.7 mm.
# Before this correction both subjects were simulated with the 6 mm gel liner.
_MATHUR_LINER = replace(LINER_LIBRARY["polyurethane_gel"], name="technogel_6mm", thickness_m=0.006)
MATHUR_PROSTHESIS = {
    1: (_MATHUR_LINER, 0.004),
    2: (
        replace(LINER_LIBRARY["pelite_foam_fabric"], name="pelite_5mm", thickness_m=0.005),
        0.0047,
    ),
}  # subject: (liner, socket thickness in m)

# (subject, ambient °C): (targets, file, note)
_MATHUR_TARGETS = {
    (1, 10): ((31.31, 31.12, 30.83, 29.29), "10deg_subject_1.xlsx", ""),
    (1, 25): ((29.05, 29.26, 30.47, 31.48), "25deg_subject1.xlsx",
              " Recording continues to 47.7 min; only the first 35 min are used."),
    (2, 10): ((34.44, 34.59, 35.37, 33.53), "10deg_subject2.xlsx",
              " Recording ends at 34.9 min; the last window is 34.0-34.9 min."),
    (2, 25): ((33.42, 34.10, 35.75, 35.70), "25deg_subject2.xlsx",
              " DEFECT: lateral and medial skin channels are identical on 86 % of "
              "samples (from ~3 min), so the two-site mean is effectively one site."),
}  # fmt: skip


def _mathur_profile(subject: int, ambient: int) -> BenchmarkProfile:
    targets, fname, note = _MATHUR_TARGETS[(subject, ambient)]
    liner, socket_m = MATHUR_PROSTHESIS[subject]
    keys = ("skin_rest_start", "skin_pre_walk", "skin_walk_end", "skin_rest_end")
    return BenchmarkProfile(
        name=f"mathur_{ambient}c_subject{subject}",
        description=f"Mathur et al. 2016: subject {subject} at {ambient} °C ambient (measured)",
        reference="doi:10.1109/jbhi.2014.2368774; data doi:10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8",
        subject=SubjectSpec(
            subject_id=f"MATHUR_S{subject}_{ambient}C",
            condition="healthy",
            geometry=Geometry(
                length=0.14,
                r_muscle_out=0.040,
                skin_thickness=0.005,
                socket_thickness=socket_m,
            ),
            liner=liner,
            params=ThermalParameters(t_ambient=float(ambient), rh=0.40),
        ),
        target_temperatures=dict(zip(keys, targets, strict=True)),
        initial_temp_c=targets[0],
        # The pre-protocol history is not documented and the liner was already
        # at 28-30 °C at t0, far above the chamber air, so the start is not a
        # donning at chamber ambient. Equilibrium with the prosthesis on is kept
        # (decision of v0.2.0 P1.3); initial_temp_c gives the uniform override.
        initial_state="steady_state",
        provenance=(
            f"MEASURED - raw file {fname} of the Strathclyde dataset, derived by "
            "scripts/derive_mathur_targets.py (mean of lateral and medial skin, last "
            "minute of each period). Chamber 40 % RH, zero wind (Mathur et al. 2016)." + note
        ),
    )


MATHUR_10C_SUBJECT1 = _mathur_profile(1, 10)
MATHUR_25C_SUBJECT1 = _mathur_profile(1, 25)
MATHUR_10C_SUBJECT2 = _mathur_profile(2, 10)
MATHUR_25C_SUBJECT2 = _mathur_profile(2, 25)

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
    MATHUR_10C_SUBJECT2,
    MATHUR_25C_SUBJECT2,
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

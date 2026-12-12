"""Acceptance criteria of the validation protocol (``docs/validation_protocol.md``).

The values here are frozen with the protocol version. They are changed only by a
new protocol version with a date and a reason, and never after the data they
judge have been seen. ``tests/test_validation_protocol.py`` checks that this
module and the document agree.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

PROTOCOL_VERSION = "1.0"
PROTOCOL_DATE = "2026-12-12"

#: Coverage factor for expanded uncertainty (about 95 % for a normal error).
COVERAGE_K = 2.0
#: Largest model/measured ratio of a time scale that still passes (O6).
TIME_RATIO_LIMIT = 1.5
#: A baseline is usable when its slope over the last 5 min is at most this.
BASELINE_MAX_SLOPE_C_PER_MIN = 0.02


@dataclass(frozen=True)
class Criterion:
    """One observable with its tolerance T (None: derived, see the protocol)."""

    cid: str
    name: str
    tolerance: float | None
    unit: str


CRITERIA: dict[str, Criterion] = {
    "O1": Criterion("O1", "level", 1.0, "°C"),
    "O2": Criterion("O2", "change", 0.5, "°C"),
    "O3": Criterion("O3", "slope", None, "°C/min"),
    "O4": Criterion("O4", "shape_rmse", 0.5, "°C"),
    "O5": Criterion("O5", "donning_step", 0.5, "°C"),
    "O6": Criterion("O6", "time_scale_ratio", TIME_RATIO_LIMIT, "-"),
}


def slope_tolerance(duration_min: float) -> float:
    """O3 tolerance: the O2 change tolerance spread over the phase duration."""
    if duration_min <= 0:
        raise ValueError("duration_min must be positive")
    return CRITERIA["O2"].tolerance / duration_min


def expanded_uncertainty(*standard_uncertainties: float) -> float:
    """U = k * sqrt(sum of squared standard uncertainties)."""
    return COVERAGE_K * math.sqrt(sum(u * u for u in standard_uncertainties))


def verdict(error: float, tolerance: float, u_expanded: float) -> str:
    """Pass, fail or inconclusive for one comparison error.

    - fail: the error exceeds the tolerance even after allowing for U;
    - pass: the error is within the tolerance and the data resolve it (U <= T);
    - inconclusive: otherwise, including every case where U > T and the error
      is not large enough to fail.
    """
    e = abs(error)
    if e > tolerance + u_expanded:
        return "fail"
    if e <= tolerance and u_expanded <= tolerance:
        return "pass"
    return "inconclusive"


def time_scale_verdict(model: float, measured: float, identifiable: bool) -> str:
    """O6: ratio test, judged only when the measured time scale is identifiable."""
    if not identifiable:
        return "not judged"
    ratio = model / measured
    return "pass" if 1.0 / TIME_RATIO_LIMIT <= ratio <= TIME_RATIO_LIMIT else "fail"


def outside_reach(measured: float, low: float, high: float, u_meas: float) -> bool:
    """True when a measured value lies outside the model envelope [low, high]
    by more than the expanded measurement uncertainty (criterion M1)."""
    u = COVERAGE_K * u_meas
    return measured < low - u or measured > high + u


def baseline_stable(slope_c_per_min: float) -> bool:
    """True when a baseline is steady enough to start a comparison."""
    return abs(slope_c_per_min) <= BASELINE_MAX_SLOPE_C_PER_MIN

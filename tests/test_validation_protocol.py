"""Validation protocol (roadmap 1.6): frozen criteria agree with the document,
and the verdict rules behave as specified."""

import math
import re
from pathlib import Path

import pytest

from amputee_thermal_model.validation import acceptance as acc

DOC = Path(__file__).resolve().parents[1] / "docs" / "validation_protocol.md"


@pytest.fixture(scope="module")
def doc_text():
    return DOC.read_text(encoding="utf-8")


def test_version_and_date_match_document(doc_text):
    assert f"**Version {acc.PROTOCOL_VERSION}, {acc.PROTOCOL_DATE}.**" in doc_text


@pytest.mark.parametrize("cid", ["O1", "O2", "O4", "O5"])
def test_tolerances_match_document(doc_text, cid):
    row = next(line for line in doc_text.splitlines() if line.startswith(f"| {cid} |"))
    assert row.rstrip(" |").endswith(f"{acc.CRITERIA[cid].tolerance} °C")


def test_derived_tolerances_match_document(doc_text):
    o3 = next(line for line in doc_text.splitlines() if line.startswith("| O3 |"))
    assert f"{acc.slope_tolerance(10):.2f} °C/min for 10 min" in o3
    o6 = next(line for line in doc_text.splitlines() if line.startswith("| O6 |"))
    assert f"1/{acc.TIME_RATIO_LIMIT} to {acc.TIME_RATIO_LIMIT}" in o6
    assert f"k = {acc.COVERAGE_K:g}" in doc_text
    assert f"at most {acc.BASELINE_MAX_SLOPE_C_PER_MIN} °C/min" in doc_text


def test_verdict_rules():
    t = 0.5
    assert acc.verdict(0.4, t, 0.3) == "pass"
    assert acc.verdict(-0.5, t, 0.5) == "pass"  # boundaries are inclusive
    assert acc.verdict(0.6, t, 0.3) == "inconclusive"  # over T, within T + U
    assert acc.verdict(0.81, t, 0.3) == "fail"
    # U > T: never a pass, however small the error
    assert acc.verdict(0.0, t, 0.6) == "inconclusive"
    assert acc.verdict(1.2, t, 0.6) == "fail"


def test_expanded_uncertainty_and_slope_tolerance():
    assert acc.expanded_uncertainty(0.3, 0.4) == pytest.approx(1.0)
    assert acc.slope_tolerance(10) == pytest.approx(0.05)
    with pytest.raises(ValueError):
        acc.slope_tolerance(0)


def test_time_scale_and_baseline():
    assert acc.time_scale_verdict(12.0, 10.0, identifiable=True) == "pass"
    assert acc.time_scale_verdict(16.0, 10.0, identifiable=True) == "fail"
    assert acc.time_scale_verdict(6.0, 10.0, identifiable=True) == "fail"
    assert acc.time_scale_verdict(99.0, 10.0, identifiable=False) == "not judged"
    assert acc.baseline_stable(-0.02) and not acc.baseline_stable(0.03)


def test_retrospective_mathur_level_cannot_pass():
    """Protocol section 6: between-session spread alone puts U above T for O1."""
    for start_a, start_b in [(31.31, 34.44), (29.05, 33.42)]:
        u_rep = abs(start_b - start_a) / math.sqrt(2)
        u = acc.expanded_uncertainty(u_rep)
        assert u > 4.0 > acc.CRITERIA["O1"].tolerance
        assert acc.verdict(0.0, acc.CRITERIA["O1"].tolerance, u) == "inconclusive"


def test_retrospective_mathur_recovery_reach():
    """Protocol section 6: S2 at 10 C is outside the model reach, S1 is not."""
    reach_low, model_default = -1.24, -0.05
    assert acc.outside_reach(-1.84, reach_low, model_default, u_meas=0.26)
    assert not acc.outside_reach(-1.54, reach_low, model_default, u_meas=1.10)


def test_document_numbers_in_section_6(doc_text):
    sec = doc_text.split("## 6.")[1]
    assert re.search(r"−1\.24 − 2·0\.26 = −1\.76", sec)
    assert f"{3.13 / math.sqrt(2):.1f} °C" in sec

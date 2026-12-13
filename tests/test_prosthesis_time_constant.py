"""Bench time-constant recreation used by the P1 check (scripts/prosthesis_time_constant.py)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import prosthesis_time_constant as ptc  # noqa: E402

SLAB = [{"k": 0.14, "rho_cp": 1.5e6, "L": 0.006}]


def test_single_node_lumped_matches_exact_time_constant():
    h = 10.0
    r0 = SLAB[0]["L"] / (2 * SLAB[0]["k"])
    r1 = r0 + 1 / h
    exact = SLAB[0]["rho_cp"] * SLAB[0]["L"] * r0 * r1 / (r0 + r1)
    assert ptc.tau_lumped(SLAB, h, dt=0.05) == pytest.approx(exact, rel=2e-3)


def test_resolved_solution_converges_with_grid():
    coarse = ptc.tau_resolved(SLAB, 10.0, cells=20, dt=0.25)
    fine = ptc.tau_resolved(SLAB, 10.0, cells=80, dt=0.1)
    assert coarse == pytest.approx(fine, rel=0.01)


def test_inferred_h_reproduces_the_measured_steady_state():
    st = ptc.STACKS["Technogel 6 mm"]
    R = ptc.resistance(st["layers"])
    for h, t1, top in zip(ptc.inferred_h(st), ptc.SOURCES, st["top"], strict=True):
        assert ptc.T_AIR + (t1 - ptc.T_AIR) / (1 + h * R) == pytest.approx(top, abs=1e-9)

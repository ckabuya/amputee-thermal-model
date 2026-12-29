"""Resolved (r, θ) ring with a lesion strip, LC1 (validation.lesion_ring).

Generic lesions only, not the pre-registered cases.
"""

from dataclasses import replace

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import (
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    ThermalParameters,
)
from amputee_thermal_model.core.presets import sourced
from amputee_thermal_model.validation.lesion_ring import (
    OUTERS,
    POSITIONS,
    RING_GRID,
    TISSUES,
    LesionRing,
    build_ring,
    exact_harmonic,
    ring_contrast,
)
from amputee_thermal_model.validation.reference_fd import simulate_fd

LINER = LINER_LIBRARY["silicone_standard"]
LESION = {
    "k_skin_loc": 0.36,
    "loc_perfusion_scale": 2.0,
    "loc_gap_resistance": 0.01,
    "localized_fraction": 0.2,
}
VARIANTS = [(t, o) for t in TISSUES for o in OUTERS]


def _ring(basis="default", activity=0.0, liner=LINER, **kw):
    kw = {"t_ambient": 15.0, **LESION, **kw}
    g, p = (Geometry(), ThermalParameters(**kw)) if basis == "default" else sourced(**kw)
    return build_ring(g, liner, p, activity)


@pytest.mark.parametrize("basis, activity", [("default", 0), ("default", 1), ("sourced", 0)])
def test_matches_the_exact_layered_cylinder(basis, activity):
    """Without a lesion, and with one around the whole limb."""
    ring = _ring(basis, activity)
    model = LesionRing(ring)
    for everywhere in (False, True):
        s = model.solve(everywhere, everywhere)
        exact = exact_harmonic(ring, lesion=everywhere).positions()
        for zone in ("lesion", "intact"):
            for k, v in exact.items():
                assert s[zone][k] == pytest.approx(v, abs=1e-3)
        assert s["balance_error"] < 1e-9


@pytest.mark.parametrize("tissue, outer", VARIANTS)
def test_simplifications_do_not_change_a_limb_without_a_lesion(tissue, outer):
    ring = _ring()
    s = LesionRing(ring, tissue, outer).solve(False)
    for k, v in exact_harmonic(ring).positions().items():
        assert s["lesion"][k] == pytest.approx(v, abs=1e-3)
        assert s["intact"][k] == pytest.approx(s["lesion"][k], abs=1e-9)


@pytest.mark.parametrize("basis", ["default", "sourced"])
def test_angular_source_matches_the_bessel_solution(basis):
    ring = _ring(basis)
    model = LesionRing(ring)
    for n in range(1, 6):
        exact, got = exact_harmonic(ring, n, source=1e3).positions(), model.response(n, 1e3)
        for k, v in exact.items():
            assert got[k] == pytest.approx(v, rel=5e-3)


@pytest.mark.parametrize("n, perfusion", [(0, True), (3, True), (3, False)])
def test_exact_solution_satisfies_its_equation(n, perfusion):
    """Finite differences of the exact profile inside the skin."""
    ring = _ring()
    if not perfusion:
        ring = replace(ring, layers=tuple(replace(x, beta=x.beta * 0) for x in ring.layers))
    s = exact_harmonic(ring, n, source=1000.0 if n else 0.0)
    x, h = ring.layer("skin"), 1e-4
    r = 0.5 * (x.r_in + x.r_out)
    a, b, c = (s.temperature(v) for v in (r - h, r, r + h))
    laplace = (a - 2 * b + c) / h**2 + (c - a) / (2 * h * r) - n**2 / r**2 * b
    made = 1000.0 if n else x.q + x.beta * ring.T_arterial
    # The second difference loses digits: compare with the size of its terms.
    assert x.k * laplace == pytest.approx(x.beta * b - made, abs=1.0)


def test_undisturbed_limb_matches_the_1d_reference():
    """The model's own radial reference, held at rest."""
    p = ThermalParameters(t_ambient=15.0, liner_seal_factor=0.0)
    ring = build_ring(Geometry(), LINER, p)
    rest = ActivityProfile(np.array([0.0, 1.0]), np.array([0.0, 0.0]))
    r = simulate_fd(Geometry(), LINER, p, rest, (0.0, 60.0), np.array([0.0, 60.0]))
    exact = exact_harmonic(ring).positions()
    assert exact["liner_socket"] == pytest.approx(r.T_liner_socket[0], abs=0.03)


@pytest.mark.parametrize("tissue, outer", VARIANTS)
def test_contrast_does_not_depend_on_the_grid(tissue, outer):
    """Uniform sectors would diverge at the lesion's edge if they imposed a
    temperature on resolved tissue; they exchange a uniform flux instead."""
    ring = _ring()
    a = ring_contrast(ring, tissue, outer)
    b = ring_contrast(ring, tissue, outer, replace(RING_GRID, refine=2))
    for k, v in a["minus_intact"].items():
        assert b["minus_intact"][k] == pytest.approx(v, rel=0.01, abs=5e-4)
    assert max(a["balance_error"], b["balance_error"]) < 1e-9


def test_a_lesion_like_healthy_skin_gives_no_contrast():
    ring = _ring(
        k_skin_loc=MATERIAL_PROPERTIES["skin"].k, loc_perfusion_scale=1.0, loc_gap_resistance=0.0
    )
    r = ring_contrast(ring)
    assert max(abs(v) for v in r["minus_intact"].values()) < 1e-9


def test_dressed_lesion_is_warm_below_and_cool_above():
    r = ring_contrast(_ring(loc_gap_resistance=0.03))
    for d in (r["minus_intact"], r["minus_no_lesion"]):
        assert d["interface"] > 0 > d["liner"] and d["liner_socket"] < 0


def test_resolved_contrast_grows_with_the_width():
    d = [
        ring_contrast(_ring(loc_gap_resistance=0.0, localized_fraction=a))["minus_intact"]
        for a in (0.08, 0.25)
    ]
    assert all(d[1][k] > d[0][k] > 0 for k in POSITIONS)


def test_sectors_use_the_lumped_sideways_conductance():
    ring = _ring()
    strong = replace(ring, lateral={k: 1e6 * v for k, v in ring.lateral.items()})
    r = ring_contrast(strong, "shared", "sectors")["minus_intact"]
    assert abs(r["liner"]) < 1e-3
    # Resolved layers do not use it.
    a, b = (ring_contrast(x)["minus_intact"]["liner"] for x in (ring, strong))
    assert a == b


@pytest.mark.parametrize(
    "kw",
    [
        {"hotspot_heat_w": 1.0},
        {"interface_gap_resistance": 0.01},
        {"skin_vasomotor": "local"},
        {"localized_fraction": 1.0},
    ],
)
def test_what_the_ring_lacks_is_refused(kw):
    with pytest.raises(ValueError, match="does not include"):
        _ring(**kw)


def test_invalid_variants_raise():
    with pytest.raises(ValueError, match="without fat"):
        LesionRing(_ring("sourced"), tissue="shared")
    with pytest.raises(ValueError, match="tissue"):
        LesionRing(_ring(), tissue="lumped")
    with pytest.raises(ValueError, match="without a lesion"):
        exact_harmonic(_ring(), 2, lesion=True)

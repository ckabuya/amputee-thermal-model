"""Patch with a lesion and a film between liner and socket (LS1, #98).

Generic lesions and films: the pre-registered cases belong to the study script.
See docs/hypotheses/LS1_liner_socket_film.md.
"""

import dataclasses
import math

import numpy as np
import pytest

from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.core.presets import sourced
from amputee_thermal_model.validation.liner_socket_patch import (
    FILM_GRID,
    Lesion,
    LinerSocketPatch,
    detection_probability,
    exact_liner_socket,
    film_contrast,
    film_resistance,
    lesion_signal,
    make_film,
    mean_over_film,
)
from amputee_thermal_model.validation.sensor_patch import (
    K_AIR,
    SHAPES,
    Sensor,
    SensorLayer,
    build_patch,
)

LINER = LINER_LIBRARY["silicone_standard"]
SHEET = SensorLayer(0.1e-3, 0.15, 1.6e6)
DRESSED = {"k_skin": 0.33, "perfusion_scale": 1.7, "dressing": 0.02}


def _patch(t_ambient=20.0, **kw):
    return build_patch(LINER, params=ThermalParameters(t_ambient=t_ambient), **kw)


def _liner_body(patch, t=1e-3, width=6e-3, depth=None):
    layer = SensorLayer(t, patch.liner.k, patch.liner.rho_c)
    return Sensor((layer,), math.pi * width**2 / 4, width, depth)


# --- lesion ------------------------------------------------------------------


@pytest.mark.parametrize("basis", ["default", "sourced"])
@pytest.mark.parametrize("shape", SHAPES)
def test_lesion_over_the_whole_patch_matches_the_layered_solution(basis, shape):
    g, p = (Geometry(), ThermalParameters()) if basis == "default" else sourced()
    patch = build_patch(LINER, g, dataclasses.replace(p, t_ambient=10.0))
    lesion = Lesion(math.inf, **DRESSED)
    r = lesion_signal(patch, lesion, shape)
    exact = exact_liner_socket(patch, lesion=lesion)[0] - exact_liner_socket(patch)[0]
    assert r["guard_undisturbed_c"] < 1e-3 and r["balance_error"] < 1e-3
    np.testing.assert_allclose(r["profile"], exact, atol=1e-3)
    assert exact < 0  # the dressing cools the liner


@pytest.mark.parametrize("shape", SHAPES)
def test_a_lesion_like_the_skin_around_it_has_no_contrast(shape):
    patch = _patch()
    skin_k = next(x.k for x in patch.tissue if x.name == "skin")
    r = lesion_signal(patch, Lesion(15e-3, skin_k), shape)
    assert np.max(np.abs(r["profile"])) < 1e-9


def test_contrast_falls_outward_and_with_size():
    patch = _patch()
    warm = {"k_skin": 0.42, "perfusion_scale": 2.0}
    small, large = (lesion_signal(patch, Lesion(d, **warm)) for d in (8e-3, 60e-3))
    for r in (small, large):
        c = r["centre"]
        assert c["interface"] > c["liner_mid"] > c["liner_socket"] > 0
        assert r["mean"]["interface"] < c["interface"]
    assert small["centre"]["liner_socket"] < large["centre"]["liner_socket"]
    # The field dies out well inside the patch, and is symmetric in a strip.
    assert abs(large["profile"][-1]) < 0.01 * large["centre"]["liner_socket"]
    s = lesion_signal(patch, Lesion(8e-3, **warm), "strip")
    np.testing.assert_allclose(s["profile"], s["profile"][::-1], atol=1e-6)


def test_the_interface_is_the_skin_under_the_dressing():
    """The skin is warmer under a dressing, and the liner outside it cooler."""
    m = LinerSocketPatch(_patch(), Lesion(40e-3, 0.42, 1.0, 0.03))
    a, b = m.solve(False, False), m.solve(False, True)
    assert m.centre @ (b.face(0.0)[0] - a.face(0.0)[0]) > 0
    i = int(np.argmin(np.abs(m.xc)))
    j = m._face(0.0)
    assert b.T[i, j - 1] - b.T[i, j] > 0.03 * b.face(0.0)[1][i]
    assert b.T[i, j] < a.T[i, j]


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("change", ["grid", "depth", "width"])
def test_contrast_does_not_depend_on_the_numerics(shape, change):
    """With 40 mm of muscle. At 20 mm, the depth of ST1, the contrast is not yet
    independent of the depth: the lesion's field reaches the fixed temperature."""
    base_patch = _patch(muscle_depth=40e-3)
    lesion, film = Lesion(15e-3, **DRESSED), make_film(12e-3, SHEET, (5e-6, 100.0))
    base = film_contrast(base_patch, film, lesion, shape)["contrast"]
    kw = {"grid": dataclasses.replace(FILM_GRID, refine=2)} if change == "grid" else {}
    kw |= {"widen": 1.5} if change == "width" else {}
    patch = _patch(muscle_depth=50e-3) if change == "depth" else base_patch
    other = film_contrast(patch, film, lesion, shape, **kw)["contrast"]
    assert abs(other - base) < max(0.02 * abs(base), 1e-3)


# --- film --------------------------------------------------------------------


def test_make_film():
    f = make_film(10e-3, SHEET, (4e-6, 50.0))
    assert [x.k for x in f.layers] == [50.0, 0.15] and f.depth == pytest.approx(2e-6)
    assert f.half_width("disc") == pytest.approx(5e-3) == f.half_width("strip")
    back = make_film(10e-3, SHEET, (4e-6, 50.0), "socket")
    assert [x.k for x in back.layers] == [0.15, 50.0]
    assert back.depth == pytest.approx(SHEET.thickness + 2e-6)
    assert make_film(1e-2, SHEET).depth == 0.0
    assert make_film(1e-2, SHEET, silver_faces="socket").depth == SHEET.thickness


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("depth", [0.0, 0.5e-3, 1e-3])
def test_film_made_of_liner_reads_at_its_depth(shape, depth):
    patch = _patch()
    r = film_resistance(patch, _liner_body(patch, depth=depth), shape)
    # Its middle lies inside the liner, on the warm side of the interface.
    assert r["R_eff"] == pytest.approx(-(1e-3 - depth) / patch.liner.k, abs=1e-5)
    assert r["guard_undisturbed_c"] < 1e-3 and r["balance_error"] < 1e-3
    assert r["error_c"] == pytest.approx(-r["R_eff"] * r["q_undisturbed"])


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("side", ["liner", "socket"])
def test_wide_film_beside_a_gap_matches_the_layered_solution(shape, side):
    patch, gap = _patch(10.0), 0.3e-3
    film = _liner_body(patch, width=0.4, depth=0.5e-3)
    r = film_resistance(patch, film, shape, gap, side, widen=1.0)
    T, _ = exact_liner_socket(patch, gap)
    q = exact_liner_socket(patch, gap)[1]
    # Liner side: half a film inside the liner's face. Socket side: beyond the gap.
    k = patch.liner.k
    T_film = T + q * 0.5e-3 / k if side == "liner" else T + q * (0.5e-3 / k - gap / K_AIR)
    exact = T_film - exact_liner_socket(patch)[0]
    if side == "socket":  # the liner is thinner under the film, by the film
        exact = T + q * 1e-3 / k - q * gap / K_AIR - q * 0.5e-3 / k - exact_liner_socket(patch)[0]
    assert r["error_c"] == pytest.approx(exact, abs=0.02)
    assert (r["error_c"] < 0) == (side == "socket")


def test_silver_spreads_heat_and_lowers_a_small_lesions_reading():
    patch, lesion = _patch(), Lesion(10e-3, 0.42, 2.0)
    c = {
        kt: film_contrast(patch, make_film(25e-3, SHEET, (10e-6, k)), lesion)["contrast"]
        for kt, k in (("none", 0.15), ("some", 100.0), ("huge", 1e5))
    }
    assert 0 < c["huge"] < c["some"] < c["none"]
    # A film without silver barely disturbs the skin.
    assert abs(film_contrast(patch, make_film(25e-3, SHEET), lesion)["skin_change_c"]) < 0.05


# --- displaced films ---------------------------------------------------------


@pytest.mark.parametrize("shape", SHAPES)
def test_mean_over_film_of_known_profiles(shape):
    x = np.linspace(0.25e-3, 80e-3, 320)
    x = x if shape == "disc" else np.r_[-x[::-1], x]
    a, d = 6e-3, 9e-3
    assert mean_over_film(x, np.full_like(x, 0.3), a, d, shape) == pytest.approx(0.3)
    # Mean of r² over a disc is d² + a²/2; of x² over a strip d² + a²/3.
    exact = d**2 + a**2 / (2 if shape == "disc" else 3)
    assert mean_over_film(x, x**2, a, d, shape) == pytest.approx(exact, rel=1e-6)
    with pytest.raises(ValueError):
        mean_over_film(x, x, 50e-3, 40e-3, shape)


@pytest.mark.parametrize("offset", [0.0, 7e-3])
def test_field_average_agrees_with_a_displaced_film_in_the_strip(offset):
    """A film made of liner, read on its outer face, does not disturb the field."""
    patch, lesion = _patch(), Lesion(12e-3, **DRESSED)
    film = _liner_body(patch, t=0.2e-3, width=10e-3, depth=0.2e-3)
    solved = film_contrast(patch, film, lesion, "strip", offset=offset)["contrast"]
    s = lesion_signal(patch, lesion, "strip")
    mean = mean_over_film(s["x"], s["profile"], 5e-3, offset, "strip")
    assert solved == pytest.approx(mean, abs=1e-3)
    mirrored = film_contrast(patch, film, lesion, "strip", offset=-offset)["contrast"]
    assert mirrored == pytest.approx(solved, abs=1e-6)


def test_detection_probability():
    d = np.linspace(0.0, 20e-3, 81)
    c = 0.2 * (1 - d / 20e-3)  # falls to 0.1 at 10 mm
    assert detection_probability(d, c, 0.0, 0.1) == 1.0
    assert detection_probability(d, c, 10e-3, 0.0999) == 1.0
    assert detection_probability(d, c, 20e-3, 0.1) == pytest.approx(0.25, abs=1e-3)
    assert detection_probability(d, -c, 20e-3, 0.1) == pytest.approx(0.25, abs=1e-3)
    assert detection_probability(d, c, 0.0, 0.3) == 0.0
    with pytest.raises(ValueError):
        detection_probability(d, c, 30e-3, 0.1)


@pytest.mark.parametrize(
    "call",
    [
        lambda p: Lesion(0.0, 0.4),
        lambda p: Lesion(1e-2, 0.4, dressing=-1.0),
        lambda p: LinerSocketPatch(p, shape="square"),
        lambda p: LinerSocketPatch(p, gap=-1e-3),
        lambda p: LinerSocketPatch(p, side="skin"),
        lambda p: LinerSocketPatch(p, film=make_film(1e-2, SHEET), offset=1e-3),
        lambda p: LinerSocketPatch(p, film=_liner_body(p, t=6e-3)),
        lambda p: LinerSocketPatch(p).solve(True, False),
        lambda p: LinerSocketPatch(p).solve(False, True),
        lambda p: make_film(1e-2, SHEET, silver_faces="skin"),
    ],
)
def test_invalid_input_is_refused(call):
    with pytest.raises(ValueError):
        call(_patch())

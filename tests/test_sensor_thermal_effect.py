"""The sensor's own thermal effect (roadmap 4.2, ST1, #91).

Patch model (``validation.sensor_patch``) and the opt-in flux error of
``SensorModel``. Generic sensor bodies only: the pre-registered types S1-S5
belong to the study script. See docs/hypotheses/ST1_sensor_thermal_effect.md.
"""

import dataclasses
import math

import numpy as np
import pytest

from amputee_thermal_model.core.model import SubjectSpec, create_default_simulator
from amputee_thermal_model.core.parameters import LINER_LIBRARY, Geometry, ThermalParameters
from amputee_thermal_model.core.presets import sourced
from amputee_thermal_model.data.features import FeatureExtractor
from amputee_thermal_model.data.sensors import (
    CHANNELS,
    SensorModel,
    interface_heat_flux,
    observe,
    session_rng,
)
from amputee_thermal_model.validation.sensor_patch import (
    CONTACTS,
    SHAPES,
    Layer,
    Patch,
    PatchGrid,
    Sensor,
    SensorLayer,
    build_patch,
    effective_resistance,
    lead_decay_length,
    one_dimensional,
    solve_patch,
    step_response,
    undisturbed_interface,
)

LINER = LINER_LIBRARY["silicone_standard"]


def _sensor(t=1e-3, k=0.4, rho_c=2e6, width=4e-3, depth=None, **kw):
    return Sensor((SensorLayer(t, k, rho_c, **kw),), width**2, width, depth)


def _patch(t_ambient=20.0, **kw):
    return build_patch(LINER, params=ThermalParameters(t_ambient=t_ambient), **kw)


# --- patch model -----------------------------------------------------------


@pytest.mark.parametrize("basis", ["default", "sourced"])
def test_undisturbed_patch_matches_the_exact_solution(basis):
    geometry, params = (Geometry(), ThermalParameters()) if basis == "default" else sourced()
    patch = build_patch(LINER, geometry, dataclasses.replace(params, t_ambient=10.0))
    assert [x.name for x in patch.tissue] == (
        ["muscle", "skin"] if basis == "default" else ["muscle", "fat", "skin"]
    )
    T, q = undisturbed_interface(patch)
    r = solve_patch(patch, _sensor())
    assert r.T_undisturbed == pytest.approx(T, abs=1e-3)
    assert r.q_undisturbed == pytest.approx(q, rel=1e-3)
    assert r.balance_error < 1e-3
    # Outer surface: the flux leaves through h.
    s = one_dimensional(patch)
    assert s["q"][-1] == pytest.approx(patch.h * (s["T"][-1] - patch.T_ambient))


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("liner", sorted(LINER_LIBRARY))
def test_sensor_made_of_liner_reads_at_its_depth(shape, liner):
    spec = LINER_LIBRARY[liner]
    s = _sensor(k=spec.k, rho_c=spec.rho * spec.cp)
    r = solve_patch(build_patch(spec), s, shape)
    assert r.R_eff == pytest.approx(s.thickness / (2 * spec.k), rel=5e-3)


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("contact", CONTACTS)
def test_grid_and_muscle_depth_do_not_change_r_eff(shape, contact):
    s = _sensor()
    base = solve_patch(_patch(), s, shape, contact)
    fine = solve_patch(_patch(), s, shape, contact, PatchGrid(refine=2))
    deep = solve_patch(_patch(muscle_depth=30e-3), s, shape, contact)
    assert fine.R_eff == pytest.approx(base.R_eff, rel=0.02)
    assert deep.R_eff == pytest.approx(base.R_eff, rel=0.02)
    assert fine.S == pytest.approx(base.S, rel=0.02)


def test_r_eff_does_not_depend_on_the_climate():
    # Same surface coefficient, different room: the problem is linear.
    a = _patch(10.0)
    b = dataclasses.replace(a, T_ambient=30.0)
    ra, rb = (solve_patch(p, _sensor(), contact="K1") for p in (a, b))
    assert ra.q_undisturbed > 3 * rb.q_undisturbed
    assert ra.R_eff == pytest.approx(rb.R_eff, rel=1e-6)


def test_very_wide_strip_reaches_the_layered_solution():
    patch, s = _patch(), _sensor(k=1.0, width=0.6)
    r = solve_patch(patch, s, "strip", lateral=0.31)
    # Exact 1-D solution with the sensor layer in place of 1 mm of liner.
    thin = dataclasses.replace(patch.liner, thickness=patch.liner.thickness - 0.5e-3 - 0.5e-3)
    half = Layer("sensor", 0.5e-3, 1.0, 2e6)
    T = one_dimensional(patch, (*patch.tissue, half, half, thin, patch.socket))["T"]
    T_if, q = undisturbed_interface(patch)
    assert r.R_eff == pytest.approx(-(T[len(patch.tissue) + 1] - T_if) / q, rel=0.05)


def test_self_heating_matches_a_thin_disc_in_a_uniform_medium():
    # Uniform-flux disc in an infinite medium: mean rise 4 P / (3 π² k a), minus
    # about P / (4 π k D) for the cold planes at distance D = 25 mm.
    k, a = 0.5, 0.5e-3
    lay = Layer("x", 25e-3, k, 1e6)
    patch = Patch((lay,), dataclasses.replace(lay, thickness=24e-3),
                  dataclasses.replace(lay, thickness=1e-3), 30.0, 35.0, 20.0, 1e6)  # fmt: skip
    s = Sensor((SensorLayer(0.02e-3, k, 1e6),), math.pi * a**2, 2 * a)
    r = solve_patch(patch, s, "disc", lateral=60e-3)
    assert r.S == pytest.approx(4 / (3 * math.pi**2 * k * a), rel=0.05)


def test_contact_cases_and_signs():
    patch, s = _patch(), _sensor()
    r = {c: solve_patch(patch, s, contact=c).R_eff for c in CONTACTS}
    # Air under the sensor moves the reading away from the skin.
    assert r["K2"] > r["K0"] > 0
    assert r["K1"] != pytest.approx(r["K0"], rel=1e-3)
    # An insulating sensor read at the skin face warms the skin: negative R_eff.
    assert solve_patch(patch, _sensor(k=0.05, depth=0.0)).R_eff < 0


def test_layers_run_from_the_skin_outward():
    film, body = SensorLayer(0.2e-3, 0.1, 1.6e6, heated=False), SensorLayer(0.8e-3, 2.0, 1.6e6)
    patch = _patch()
    under = solve_patch(patch, Sensor((film, body), 4e-6, 2e-3, 0.3e-3))
    over = solve_patch(patch, Sensor((body, film), 4e-6, 2e-3, 0.1e-3))
    assert under.R_eff > over.R_eff  # an insulating film under the element adds error


def test_effective_resistance_takes_the_worse_shape():
    patch, s = _patch(), Sensor((SensorLayer(1e-3, 0.4, 2e6),), 1e-5, 1e-3)
    both = [solve_patch(patch, s, shape) for shape in SHAPES]
    assert effective_resistance(patch, s) == max(both, key=lambda r: abs(r.R_eff))


def test_step_response():
    patch, s = _patch(), _sensor()
    a = step_response(patch, s, duration_s=600.0, dt_s=10.0, power_w=1e-4)
    # It starts at the steady error, power included, and the flux then rises.
    assert abs(a["lag"][0]) < 1e-9
    assert a["error"][0] == pytest.approx(
        -a["steady"].R_eff * a["q_undisturbed"][0] + 1e-4 * a["steady"].S
    )
    assert a["q_undisturbed"][-1] > a["q_undisturbed"][0]
    assert a["lag_error"] == np.max(np.abs(a["lag"])) > 0
    b = step_response(patch, s, duration_s=600.0, dt_s=5.0, power_w=1e-4)
    assert b["lag_error"] == pytest.approx(a["lag_error"], rel=0.05)
    # No step, no lag.
    c = step_response(patch, s, extra_muscle_w_m3=0.0, duration_s=100.0, dt_s=10.0)
    assert c["lag_error"] < 1e-9


def test_lead_decay_length():
    patch = _patch()
    base = lead_decay_length(400.0, 0.3e-3, patch)
    G = math.pi * 0.42 / math.log(8 * 25e-3 / (math.pi * 0.3e-3))
    assert base == pytest.approx(math.sqrt(400 * 2 * math.pi * 0.15e-3**2 / G))
    assert lead_decay_length(90.0, 0.3e-3, patch) < base
    assert lead_decay_length(400.0, 0.3e-3, patch, coating=1.0) > base
    with pytest.raises(ValueError):
        lead_decay_length(0.0, 0.3e-3, patch)


@pytest.mark.parametrize(
    "call",
    [
        lambda p: solve_patch(p, _sensor(t=6e-3)),  # as thick as the liner
        lambda p: solve_patch(p, _sensor(), "square"),
        lambda p: solve_patch(p, _sensor(), contact="K3"),
        lambda p: solve_patch(p, _sensor(), lateral=1e-3),
        lambda p: _sensor(depth=2e-3),
        lambda p: _sensor(k=0.0),
        lambda p: _sensor(width=0.0),
    ],
)
def test_invalid_patches_are_refused(call):
    with pytest.raises(ValueError):
        call(_patch())


# --- flux error of the sensor model ----------------------------------------


@pytest.fixture(scope="module")
def session():
    """An ulcer session with a dressing, so the two sites differ in resistance."""
    params = ThermalParameters(
        t_ambient=10.0, loc_gap_resistance=0.02, loc_perfusion_scale=2.0, localized_fraction=0.2
    )
    spec = SubjectSpec("s1", "ulcer_wound", Geometry(), LINER, params)
    return create_default_simulator(t_eval_points=60).simulate(spec), spec


def _flux(session):
    result, sp = session
    return interface_heat_flux(result, sp.geometry, sp.liner, sp.params)


NOISELESS = SensorModel(0.0, 0.0, 0.0, 0.0, 1.0, 1.0)


def test_interface_flux_uses_liner_and_dressing_resistance(session):
    result, sp = session
    q = _flux(session)
    r_s, r_l = 0.045, 0.045 + LINER.thickness_m
    half_liner = r_s * math.log(r_l / r_s) / (2 * LINER.k)  # per m² of skin
    np.testing.assert_allclose(
        q["interface_intact"], (result.T_interface_intact - result.T_liner_intact) / half_liner
    )
    np.testing.assert_allclose(
        q["interface_loc"],
        (result.T_interface_loc - result.T_liner_localized) / (half_liner + 0.02),
    )
    assert np.all(q["interface_intact"] > q["interface_loc"])  # the dressing insulates
    assert np.all(q["interface_loc"] > 0)


def test_flux_error_is_minus_r_times_the_seen_flux(session):
    result, _ = session
    q = _flux(session)
    r, o = 0.003, 0.6
    m = dataclasses.replace(NOISELESS, overlap_min=o, overlap_max=o)
    off = observe(result, m, session_rng(1, "a"))
    on = observe(
        result,
        dataclasses.replace(m, flux_resistance_min=r, flux_resistance_max=r),
        session_rng(1, "a"),
        flux=q,
    )
    q_i, q_l = q["interface_intact"], q["interface_loc"]
    np.testing.assert_allclose(on["interface_intact"], off["interface_intact"] - r * q_i)
    np.testing.assert_allclose(
        on["interface_loc"], off["interface_loc"] - r * (o * q_l + (1 - o) * q_i)
    )
    for name in ("liner_intact", "liner_loc"):
        np.testing.assert_array_equal(on[name], off[name])


@pytest.mark.parametrize("zeroing", [0.0, 2.0])
def test_flux_draws_come_after_every_other_draw(session, zeroing):
    """With the error on, everything else in the session keeps its draws."""
    result, _ = session
    base = SensorModel(zeroing_window_min=zeroing, resolution=0.0)
    on = dataclasses.replace(base, flux_resistance_min=-0.001, flux_resistance_max=0.004)
    q = _flux(session)
    a = observe(result, base, session_rng(42, "s", 10.0), t_room=10.0)
    b = observe(result, on, session_rng(42, "s", 10.0), t_room=10.0, flux=q)
    assert a["_overlap"] == b["_overlap"]
    np.testing.assert_array_equal(a["liner_intact"], b["liner_intact"])
    np.testing.assert_array_equal(a["liner_loc"], b["liner_loc"])
    # Zeroing leaves the flux error exactly as it was.
    R = b["_flux_resistance"]
    np.testing.assert_allclose(
        a["interface_intact"] - b["interface_intact"], R[0] * q["interface_intact"], atol=1e-10
    )
    if zeroing:
        np.testing.assert_array_equal(a["_zeroing_estimate"], b["_zeroing_estimate"])


def test_flux_resistance_is_drawn_per_sensor_within_the_range(session):
    result, _ = session
    m = SensorModel(flux_resistance_min=-0.001, flux_resistance_max=0.004)
    R = np.array(
        [
            observe(result, m, session_rng(3, k), flux=_flux(session))["_flux_resistance"]
            for k in range(200)
        ]
    )
    assert R.min() >= -0.001 and R.max() <= 0.004
    assert np.ptp(R, axis=0).min() > 0.004  # both sensors span the range
    assert abs(np.corrcoef(R.T)[0, 1]) < 0.2  # and are independent


def test_flux_error_is_added_before_quantisation(session):
    result, _ = session
    m = SensorModel(flux_resistance_min=0.001, flux_resistance_max=0.004)
    out = observe(result, m, session_rng(5, "q"), flux=_flux(session))
    steps = out["interface_intact"] / m.resolution
    np.testing.assert_array_equal(steps, np.round(steps))


def test_flux_error_is_off_by_default(session):
    result, sp = session
    assert not SensorModel().has_flux_error and not SensorModel.ideal().has_flux_error
    a = observe(result, SensorModel(), session_rng(7, "d"))
    b = observe(result, SensorModel(), session_rng(7, "d"), flux=_flux(session))
    for name in CHANNELS:
        np.testing.assert_array_equal(a[name], b[name])
    assert "_flux_resistance" not in a


def test_feature_extractor_passes_the_flux(session):
    result, sp = session
    r = 0.004
    on = dataclasses.replace(NOISELESS, flux_resistance_min=r, flux_resistance_max=r)
    a = FeatureExtractor(sensor_model=NOISELESS).extract(result, sp)
    b = FeatureExtractor(sensor_model=on).extract(result, sp)
    q = _flux(session)
    change = -r * np.mean(q["interface_loc"] - q["interface_intact"])
    assert b.mean_hotspot_diff_c - a.mean_hotspot_diff_c == pytest.approx(change)


def test_flux_error_refuses_missing_or_unsuitable_input(session):
    result, sp = session
    m = SensorModel(flux_resistance_max=0.002)
    with pytest.raises(ValueError, match="flux"):
        observe(result, m, session_rng(0, "r"))
    with pytest.raises(ValueError, match="interface"):
        observe(result, m, session_rng(0, "r"), signal="skin", flux=_flux(session))
    doffed = dataclasses.replace(result, doffed=np.ones_like(result.time_min, dtype=bool))
    with pytest.raises(ValueError, match="doffed"):
        interface_heat_flux(doffed, sp.geometry, sp.liner, sp.params)
    for lo, hi in ((0.002, 0.001), (float("nan"), 0.0), (0.0, float("inf"))):
        with pytest.raises(ValueError):
            SensorModel(flux_resistance_min=lo, flux_resistance_max=hi)

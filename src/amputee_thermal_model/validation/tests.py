"""
Validation checks for the thermal model.

Includes numerical verification, physical boundary checks,
and ML pipeline sanity checks.

v0.2.0 P1.5: the functions are named ``check_*``. As ``test_*`` they were
collected by pytest when imported into a test module (and returned values,
PytestReturnNotNoneWarning). The old names still work through a deprecation
alias (module ``__getattr__``).
"""

import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np

from ..core.model import SubjectSpec, ThermalSimulator
from ..core.parameters import (
    DEFAULT_ACTIVITY,
    LINER_LIBRARY,
    MATERIAL_PROPERTIES,
    ActivityProfile,
    Geometry,
    LinerSpec,
    ThermalParameters,
)
from ..core.solver import compute_conductances, create_ode_system, simulate_subject
from ..data.features import get_feature_set
from ..data.generator import DatasetConfig, DatasetGenerator
from ..ml.classifier import (
    ModelConfig,
    group_cross_validate,
    permutation_baseline,
    prepare_data,
)
from ..ml.evaluation import domain_shift_test
from .analysis import analytic_linear_response, linear_network


@dataclass
class ValidationResult:
    """Result of a validation test."""

    name: str
    passed: bool
    details: dict[str, Any]
    message: str = ""


# --- v0.2.0 P1.5: numerical verification checks -----------------------------

_ISOLATED = {
    "q_basal_muscle_vol": 0.0,
    "q_walk_muscle_vol": 0.0,
    "q_basal_skin_vol": 0.0,
    "perfusion_muscle": 0.0,
    "perfusion_skin": 0.0,
    "h_base": 0.0,
    "h_socket_base": None,  # socket follows h_base
    "emissivity": 0.0,
    "max_sweat_flux_w_m2": 0.0,
    "liner_seal_factor": 0.0,
    "t_ambient": 20.0,
}
# Linear network: as isolated, but with convective exchange to ambient.
_LINEAR = {**_ISOLATED, "h_base": 8.0}


def _node_matrix(result, has_localized: bool = True) -> np.ndarray:
    if has_localized:
        return np.vstack(
            [
                result.T_muscle,
                result.T_skin_intact,
                result.T_skin_localized,
                result.T_liner_intact,
                result.T_liner_localized,
                result.T_socket,
            ]
        )
    return np.vstack(
        [result.T_muscle, result.T_skin_intact, result.T_liner_intact, result.T_socket]
    )


def check_solver_convergence() -> ValidationResult:
    """Explicit vs stiff solvers and tolerance refinement (v0.2.0 P1.5).

    v0.1.x compared RK45 with RK45 at tighter tolerance only. Now the default
    RK45 run is compared with tight-tolerance RK45, Radau (implicit Runge-Kutta)
    and LSODA (adaptive Adams/BDF), on the standard protocol and on a
    walk-doff-walk protocol (topology change, P1.4). All nodes are compared.
    """
    liner = LINER_LIBRARY["silicone_standard"]
    doff_act = ActivityProfile.socket_doffing(walk_min=10, doff_min=5, post_doff_min=10)
    cases = {
        "standard": (DEFAULT_ACTIVITY, {}, (0.0, 35 * 60.0)),
        "doffing": (
            doff_act,
            {"doffing_active": True, "doffing_start_min": 10, "doffing_duration_min": 5},
            (0.0, 25 * 60.0),
        ),
    }
    variants = {
        "rk45_tight": {"rtol": 1e-10, "atol": 1e-12, "max_step": 10.0},
        "radau": {"solver_method": "Radau", "rtol": 1e-9, "atol": 1e-11},
        "lsoda": {"solver_method": "LSODA", "rtol": 1e-9, "atol": 1e-11},
    }
    diffs: dict[str, float] = {}

    def run(act, extra, span, t_eval, **kw):
        p = ThermalParameters(t_ambient=23.0, **extra, **kw)
        r = simulate_subject(
            "CONV", "healthy", Geometry(), liner, p, activity=act, t_span=span, t_eval=t_eval
        )
        return _node_matrix(r)

    for case, (act, extra, span) in cases.items():
        t_eval = np.linspace(span[0], span[1], 101)
        ref = run(act, extra, span, t_eval)
        for name, kw in variants.items():
            diffs[f"{case}_{name}"] = float(
                np.max(np.abs(run(act, extra, span, t_eval, **kw) - ref))
            )
    max_diff = max(diffs.values())
    passed = max_diff < 0.01
    return ValidationResult(
        name="solver_convergence",
        passed=passed,
        details={"max_temp_diff_c": max_diff, "threshold_c": 0.01, **diffs},
        message=f"Max difference vs default RK45: {max_diff:.2e} °C ({'PASS' if passed else 'FAIL'})",
    )


def check_isolated_energy_conservation() -> ValidationResult:
    """Isolated network from NON-uniform temperatures (v0.2.0 P1.5).

    With every source and sink off, conduction must (1) conserve
    ``E = Σ C_i T_i`` and (2) relax every node to the capacity-weighted mean
    ``T̄ = Σ C_i T_i0 / Σ C_i``, and (3) follow the exact matrix-exponential
    solution throughout. v0.1.x started all nodes at 32.5 °C, so nothing moved
    and the check was trivially true.
    """
    from scipy.integrate import solve_ivp

    liner = LINER_LIBRARY["silicone_standard"]
    params = ThermalParameters(**_ISOLATED)
    g = Geometry().with_liner(liner)
    c = compute_conductances(g, liner, params)
    ode = create_ode_system(c, liner, params, lambda _t: 0.0, True, geometry=g)
    T0 = np.array([37.0, 34.0, 36.0, 28.0, 30.0, 22.0])
    y0 = np.concatenate([T0, [0.0, 0.0, 0.0]])
    t_end = 48 * 3600.0
    times = np.linspace(0.0, t_end, 97)
    sol = solve_ivp(ode, (0.0, t_end), y0, t_eval=times, method="RK45", rtol=1e-10, atol=1e-12)
    C = ode.capacitances
    E = C @ sol.y[:6]
    scale = float(C @ np.abs(T0 - C @ T0 / C.sum()))  # energy that conduction redistributes
    drift = float(np.max(np.abs(E - E[0])) / scale)
    T_bar = float(C @ T0 / C.sum())
    final_dev = float(np.max(np.abs(sol.y[:6, -1] - T_bar)))
    C_lin, K, b = linear_network(c, liner, params, True)
    exact = analytic_linear_response(C_lin, K, b, T0, times)
    analytic_err = float(np.max(np.abs(sol.y[:6] - exact)))
    passed = bool(sol.success and drift < 1e-6 and final_dev < 1e-3 and analytic_err < 1e-4)
    return ValidationResult(
        name="energy_conservation",
        passed=passed,
        details={
            "relative_energy_change": drift,
            "initial_spread_c": float(T0.max() - T0.min()),
            "equilibrium_c": T_bar,
            "final_deviation_c": final_dev,
            "max_error_vs_analytic_c": analytic_err,
            "energy_conserved": drift < 1e-6,
        },
        message=(
            f"Energy drift {drift:.1e} of redistributed energy; final deviation from "
            f"capacity-weighted mean {final_dev:.1e} °C; vs exact {analytic_err:.1e} °C "
            f"({'PASS' if passed else 'FAIL'})"
        ),
    )


def check_energy_budget() -> ValidationResult:
    """Integrated energy budget with every source and sink on (v0.2.0 P1.5).

    Walk, doff, walk at 30 °C with a vapour-permeable seal, so metabolism,
    hyperemic perfusion, sweating, net evaporation, ambient loss and the
    doffing topology change are all active. Requires
    ``ΔE = ∫ (Q_met + Q_perf − Q_evap − Q_amb) dt`` to within 0.2 % of the
    heat throughput ``∫ |net| dt``.
    """
    from scipy.integrate import trapezoid

    liner = LINER_LIBRARY["silicone_standard"]
    act = ActivityProfile.socket_doffing(walk_min=10, doff_min=5, post_doff_min=10)
    params = ThermalParameters(
        t_ambient=30.0,
        liner_seal_factor=0.05,
        doffing_active=True,
        doffing_start_min=10,
        doffing_duration_min=5,
    )
    t_eval = np.linspace(0.0, 1500.0, 3001)  # 0.5 s
    r = simulate_subject(
        "BUDGET",
        "healthy",
        Geometry(),
        liner,
        params,
        activity=act,
        t_span=(0, 1500),
        t_eval=t_eval,
    )
    g = Geometry().with_liner(liner)
    c = compute_conductances(g, liner, params)
    ode = create_ode_system(c, liner, params, act.activity_at, True, geometry=g)
    Y = np.vstack(
        [
            _node_matrix(r),
            r.M_film_intact,
            r.M_film_loc,
            r.perfusion_activity,
            r.core_temperature_offset,  # P1.6: the heat terms depend on it
        ]
    )
    E = ode.capacitances @ Y[:6]
    terms = [ode.heat_terms(t, Y[:, k]) for k, t in enumerate(r.time_sec)]
    net = np.array(
        [
            d["Q_metabolic"]
            + d["Q_perfusion"]
            + d.get("Q_friction", 0.0)
            - d["Q_evaporation"]
            - d["Q_ambient"]
            for d in terms
        ]
    )
    evap = np.array([d["Q_evaporation"] for d in terms])
    integral = float(trapezoid(net, r.time_sec))
    throughput = float(trapezoid(np.abs(net), r.time_sec))
    dE = float(E[-1] - E[0])
    rel = abs(dE - integral) / throughput
    passed = bool(rel < 2e-3 and np.max(evap) > 0)
    return ValidationResult(
        name="energy_budget",
        passed=passed,
        details={
            "delta_energy_j": dE,
            "integrated_net_heat_j": integral,
            "throughput_j": throughput,
            "relative_error": float(rel),
            "max_evaporation_w": float(np.max(evap)),
        },
        message=f"Energy change vs integrated net heat: {rel:.1e} of throughput ({'PASS' if passed else 'FAIL'})",
    )


def check_linear_network_analytic() -> ValidationResult:
    """Model vs exact RC-network solution (v0.2.0 P1.5).

    With metabolism, perfusion, evaporation and radiation off, the model is
    ``C dT/dt = -K T + b``. K is assembled independently from the conductances
    (validation.analysis.linear_network) and the exact solution is
    ``T_ss + expm(-C⁻¹K t)(T0 − T_ss)``. Runs the full ``simulate_subject``
    pipeline (piecewise integration) for the 6- and 4-node models, cooling
    from a uniform 34 °C at 20 °C ambient for 2 h, with a localized zone that
    differs (k_skin_loc, dressing layer).
    """
    liner = LINER_LIBRARY["silicone_standard"]
    act = ActivityProfile(times_min=np.array([0.0, 120.0]), activities=np.array([0.0, 0.0]))
    t_eval = np.linspace(0.0, 7200.0, 49)
    errors = {}
    for has_loc in (True, False):
        params = ThermalParameters(
            **_LINEAR,
            k_skin_loc=0.30 if has_loc else MATERIAL_PROPERTIES["skin"].k,
            loc_gap_resistance=0.02 if has_loc else 0.0,
        )
        r = simulate_subject(
            "RC", "healthy", Geometry(), liner, params, activity=act, t_span=(0, 7200),
            t_eval=t_eval, initial_temp=34.0, has_localized=has_loc,
        )  # fmt: skip
        g = Geometry().with_liner(liner)
        C, K, b = linear_network(compute_conductances(g, liner, params), liner, params, has_loc)
        exact = analytic_linear_response(C, K, b, np.full(len(C), 34.0), t_eval)
        errors["six_node" if has_loc else "four_node"] = float(
            np.max(np.abs(_node_matrix(r, has_loc) - exact))
        )
    max_err = max(errors.values())
    passed = max_err < 1e-4
    return ValidationResult(
        name="linear_network_analytic",
        passed=passed,
        details={"max_error_c": max_err, "threshold_c": 1e-4, **errors},
        message=f"Max error vs exact solution: {max_err:.1e} °C ({'PASS' if passed else 'FAIL'})",
    )


def check_ambient_monotonicity() -> ValidationResult:
    """Test that higher ambient temperature leads to higher equilibrium temperatures."""
    geometry = Geometry()
    liner = LINER_LIBRARY["silicone_standard"]
    geometry.r_liner_out = geometry.r_skin_out + liner.thickness_m
    # r_socket_out is computed property

    temps = [10.0, 20.0, 25.0, 30.0]
    skin_ends = []
    socket_ends = []

    for t_amb in temps:
        params = ThermalParameters(t_ambient=t_amb, rh=0.5)
        spec = SubjectSpec(
            subject_id=f"TEST_MONO_{int(t_amb)}",
            condition="healthy",
            geometry=geometry,
            liner=liner,
            params=params,
        )
        sim = ThermalSimulator()
        result = sim.simulate(spec)
        skin_ends.append(result.T_skin_intact[-1])
        socket_ends.append(result.T_socket[-1])

    # Check monotonicity
    skin_mono = all(skin_ends[i] <= skin_ends[i + 1] for i in range(len(skin_ends) - 1))
    socket_mono = all(socket_ends[i] <= socket_ends[i + 1] for i in range(len(socket_ends) - 1))

    passed = skin_mono and socket_mono

    return ValidationResult(
        name="ambient_monotonicity",
        passed=passed,
        details={
            "ambient_temps": temps,
            "skin_final_temps": skin_ends,
            "socket_final_temps": socket_ends,
            "skin_monotonic": skin_mono,
            "socket_monotonic": socket_mono,
        },
        message=f"Skin: {skin_ends}, Socket: {socket_ends} ({'PASS' if passed else 'FAIL'})",
    )


def check_rh_effect_on_evaporation() -> ValidationResult:
    """Higher ambient RH reduces evaporative cooling through a vapour-permeable liner.

    v0.2.0 P1.1: strict monotonicity with a minimum effect size. v0.1.x used
    non-strict monotonicity, which passed with identical outputs at every RH.
    A vapour-permeable liner (escape factor 0.05, foam-like) is used, because a
    sealed gel liner correctly isolates the skin from ambient humidity; that
    isolation is reported as ``sealed_liner_rh_effect_c`` (expected < 0.05 °C).
    """
    liner = LINER_LIBRARY["silicone_standard"]
    rhs = [0.0, 0.5, 0.9]

    def peak_skin(rh: float, seal: float) -> float:
        params = ThermalParameters(t_ambient=30.0, rh=rh, liner_seal_factor=seal)
        spec = SubjectSpec(
            subject_id=f"TEST_RH_{int(rh * 100)}_{seal}",
            condition="healthy",
            geometry=Geometry().with_liner(liner),
            liner=liner,
            params=params,
        )
        result = ThermalSimulator(show_progress=False).simulate(spec)
        return float(np.max(result.T_skin_intact))

    skin_maxes = [peak_skin(rh, 0.05) for rh in rhs]
    sealed = [peak_skin(rh, liner.moisture_escape_factor) for rh in (rhs[0], rhs[-1])]

    strictly_increasing = all(skin_maxes[i] < skin_maxes[i + 1] for i in range(len(rhs) - 1))
    effect = skin_maxes[-1] - skin_maxes[0]
    min_effect = 0.1  # °C between RH 0 and 0.9
    sealed_effect = sealed[1] - sealed[0]
    passed = strictly_increasing and effect >= min_effect and abs(sealed_effect) < 0.05

    return ValidationResult(
        name="rh_evaporation_effect",
        passed=passed,
        details={
            "rh_values": rhs,
            "skin_max_temps": skin_maxes,
            "strictly_increasing": strictly_increasing,
            "rh_effect_c": effect,
            "min_effect_c": min_effect,
            "sealed_liner_rh_effect_c": sealed_effect,
        },
        message=(
            f"Permeable liner: peak skin {np.round(skin_maxes, 3)} at RH {rhs} "
            f"(effect {effect:.3f} °C, need >= {min_effect}); sealed liner effect "
            f"{sealed_effect:.3f} °C ({'PASS' if passed else 'FAIL'})"
        ),
    )


def check_thermal_resistance_slows_transients() -> ValidationResult:
    """Test that higher thermal resistance slows temperature transients."""
    geometry = Geometry()
    liner = LINER_LIBRARY["silicone_standard"]
    geometry.r_liner_out = geometry.r_skin_out + liner.thickness_m
    # r_socket_out is computed property

    # Compare standard vs high resistance liner
    params = ThermalParameters(t_ambient=10.0, rh=0.5)

    # Standard
    spec1 = SubjectSpec(
        subject_id="TEST_RES_1",
        condition="healthy",
        geometry=geometry,
        liner=liner,
        params=params,
    )

    # High resistance (thicker liner)
    liner_thick = LinerSpec(
        name="thick_silicone",
        k=liner.k,
        rho=liner.rho,
        cp=liner.cp,
        thickness_m=liner.thickness_m * 2,  # Double thickness
        moisture_escape_factor=liner.moisture_escape_factor,
    )
    geometry2 = Geometry()
    geometry2.r_muscle_out = geometry.r_muscle_out
    geometry2.skin_thickness = geometry.skin_thickness
    geometry2.socket_thickness = geometry.socket_thickness
    geometry2.r_liner_out = geometry2.r_skin_out + liner_thick.thickness_m
    # r_socket_out is computed property

    spec2 = SubjectSpec(
        subject_id="TEST_RES_2",
        condition="healthy",
        geometry=geometry2,
        liner=liner_thick,
        params=params,
    )

    # Step-response check: an explicit uniform 32.5 °C start is a perturbation
    # from equilibrium (v0.2.0 P1.3 made steady state the default start, which
    # has no transient to compare).
    sim = ThermalSimulator(initial_temp=32.5)
    r1 = sim.simulate(spec1)
    r2 = sim.simulate(spec2)

    # Time to reach 90% of steady-state change (approximate)
    # During cooling at 10°C, skin temp drops
    delta1 = r1.T_skin_intact[0] - r1.T_skin_intact[-1]
    delta2 = r2.T_skin_intact[0] - r2.T_skin_intact[-1]

    # Thicker liner should cool slower (smaller delta)
    passed = delta2 < delta1

    return ValidationResult(
        name="thermal_resistance_transients",
        passed=passed,
        details={
            "standard_liner_delta_c": float(delta1),
            "thick_liner_delta_c": float(delta2),
            "thick_cools_slower": delta2 < delta1,
        },
        message=f"Temp drop: standard={delta1:.2f}°C, thick={delta2:.2f}°C ({'PASS' if passed else 'FAIL'})",
    )


def check_feature_table_integrity() -> ValidationResult:
    """Test that generated feature table has expected structure."""
    # Generate small dataset
    config = DatasetConfig(
        n_per_condition=2,
        ambient_temps=[10, 25],
        humidities=[0.5],
        conditions=["healthy", "pre_ulcer_hotspot"],
        t_eval_points=50,
        output_dir="./test_validation_data",
    )
    gen = DatasetGenerator(config=config, seed=999)
    ts_df, feat_df = gen.generate()

    # Check structure
    n_subjects = feat_df["subject_id"].nunique()
    n_runs = len(feat_df)
    has_nans = feat_df.isnull().any().any()

    # Expected: 2 conditions * 2 subjects * 2 temps * 1 humidity = 8 runs
    expected_runs = 8

    passed = (
        n_subjects == 4
        and n_runs == expected_runs
        and not has_nans
        and "condition" in feat_df.columns
        and "subject_id" in feat_df.columns
    )

    return ValidationResult(
        name="feature_table_integrity",
        passed=passed,
        details={
            "n_subjects": n_subjects,
            "n_runs": n_runs,
            "expected_runs": expected_runs,
            "has_nans": has_nans,
            "columns": list(feat_df.columns),
        },
        message=f"Subjects: {n_subjects}, Runs: {n_runs}, NaNs: {has_nans} ({'PASS' if passed else 'FAIL'})",
    )


def check_group_cv_beats_permutation() -> ValidationResult:
    """Test that GroupKFold CV significantly beats permutation baseline.

    v0.2.0 P2.4 redesign, fixed before the result was seen: features come from
    the default sensor model (interface thermistors with offset, drift, noise,
    quantisation and partial lesion overlap) and overlapping class priors.
    The cohort grows from 3 to 6 subjects per class (24 subjects): with 12
    subjects across 4 classes, a subject-level permutation test has almost no
    power. The decision rule (p < 0.05, 39 permutations) is unchanged.
    """
    # Generate dataset
    config = DatasetConfig(
        n_per_condition=6,
        ambient_temps=[10, 20, 25],
        humidities=[0.5],
        conditions=["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"],
        t_eval_points=50,
        output_dir="./test_validation_data",
    )
    gen = DatasetGenerator(config=config, seed=888)
    ts_df, feat_df = gen.generate()

    # Use sensor-only features
    feature_cols = get_feature_set("sensor_only")
    feature_cols = [c for c in feature_cols if c in feat_df.columns]

    X, y, groups = prepare_data(feat_df, feature_cols)

    config = ModelConfig(model_type="rf", n_splits=3)
    cv_results = group_cross_validate(X, y, groups, config)
    n_permutations = 39  # smallest attainable p-value = 1/40 = 0.025
    perm_mean, perm_std, perm_scores = permutation_baseline(
        X, y, groups, config, n_permutations=n_permutations, return_scores=True
    )

    margin = cv_results.accuracy - perm_mean
    # Empirical permutation p-value (Phipson & Smyth 2010 correction).
    # v0.1.x required a fixed margin > 0.4 over the permutation mean. That
    # threshold had no statistical basis; the question this check answers is
    # whether subject-wise CV accuracy is significantly above chance.
    p_value = (1 + int(np.sum(perm_scores >= cv_results.accuracy))) / (n_permutations + 1)

    passed = p_value < 0.05

    return ValidationResult(
        name="cv_beats_permutation",
        passed=passed,
        details={
            "cv_accuracy": cv_results.accuracy,
            "cv_std": cv_results.accuracy_std,
            "perm_mean": perm_mean,
            "perm_std": perm_std,
            "margin": margin,
            "p_value": p_value,
            "n_permutations": n_permutations,
        },
        message=(
            f"CV: {cv_results.accuracy:.3f}, Perm: {perm_mean:.3f}, Margin: {margin:.3f}, "
            f"p = {p_value:.3f} ({'PASS' if passed else 'FAIL'})"
        ),
    )


def check_unseen_climate_shift() -> ValidationResult:
    """Test generalization to unseen ambient temperature."""
    config = DatasetConfig(
        n_per_condition=4,
        ambient_temps=[10, 20, 25, 30],
        humidities=[0.5],
        conditions=["healthy", "pre_ulcer_hotspot"],
        t_eval_points=50,
        output_dir="./test_validation_data",
    )
    gen = DatasetGenerator(config=config, seed=777)
    ts_df, feat_df = gen.generate()

    feature_cols = get_feature_set("sensor_only")
    feature_cols = [c for c in feature_cols if c in feat_df.columns]

    config = ModelConfig(model_type="rf", n_splits=3)

    # v0.2.0 P2.4: subject + climate holdout. Train on 10, 20, 25 °C and test on
    # 30 °C, with the test subjects also absent from training (before P2.4 the
    # same subjects' other-climate sessions were in the training set).
    shift = domain_shift_test(feat_df, feature_cols, shift_values=[30], model_config=config)
    test_acc = float(shift["test_accuracy"].iloc[0])
    train_df = feat_df[feat_df["t_ambient_c"] != 30]
    test_df = feat_df[feat_df["t_ambient_c"] == 30]
    X_train, y_train, g_train = prepare_data(train_df, feature_cols)

    # Also CV on training
    cv_res = group_cross_validate(X_train, y_train, g_train, config)

    passed = test_acc > 0.5  # Better than random for 2 classes

    return ValidationResult(
        name="unseen_climate_shift",
        passed=passed,
        details={
            "train_cv_accuracy": cv_res.accuracy,
            "test_accuracy_30c": test_acc,
            "n_train": len(train_df),
            "n_test": len(test_df),
        },
        message=f"Train CV: {cv_res.accuracy:.3f}, Test (30°C): {test_acc:.3f} ({'PASS' if passed else 'FAIL'})",
    )


def check_no_nan_inf_in_timeseries() -> ValidationResult:
    """Test that time-series outputs contain no NaN or Inf."""
    config = DatasetConfig(
        n_per_condition=2,
        ambient_temps=[10, 25],
        humidities=[0.35, 0.85],
        conditions=["healthy", "ulcer_wound"],
        t_eval_points=50,
        output_dir="./test_validation_data",
    )
    gen = DatasetGenerator(config=config, seed=666)
    ts_df, _ = gen.generate()

    has_nan = ts_df.select_dtypes(include=[np.number]).isnull().any().any()
    has_inf = np.any(np.isinf(ts_df.select_dtypes(include=[np.number]).values))

    passed = not has_nan and not has_inf

    return ValidationResult(
        name="no_nan_inf_timeseries",
        passed=passed,
        details={
            "has_nan": has_nan,
            "has_inf": has_inf,
            "n_rows": len(ts_df),
        },
        message=f"NaN: {has_nan}, Inf: {has_inf} ({'PASS' if passed else 'FAIL'})",
    )


# Result names produced by run_all_validations, in order.
VALIDATION_CHECK_NAMES = (
    "solver_convergence",
    "energy_conservation",
    "energy_budget",
    "linear_network_analytic",
    "ambient_monotonicity",
    "rh_evaporation_effect",
    "thermal_resistance_transients",
    "feature_table_integrity",
    "cv_beats_permutation",
    "unseen_climate_shift",
    "no_nan_inf_timeseries",
)


def run_all_validations() -> dict[str, Any]:
    """Run all validation tests and return results."""
    tests = [
        check_solver_convergence,
        check_isolated_energy_conservation,
        check_energy_budget,
        check_linear_network_analytic,
        check_ambient_monotonicity,
        check_rh_effect_on_evaporation,
        check_thermal_resistance_slows_transients,
        check_feature_table_integrity,
        check_group_cv_beats_permutation,
        check_unseen_climate_shift,
        check_no_nan_inf_in_timeseries,
    ]

    results = {}
    for check_fn in tests:
        try:
            result = check_fn()
            results[result.name] = {
                "passed": result.passed,
                "details": result.details,
                "message": result.message,
            }
        except Exception as e:
            results[check_fn.__name__] = {
                "passed": False,
                "details": {},
                "message": f"Test failed with exception: {e}",
            }

    return results


if __name__ == "__main__":
    results = run_all_validations()
    passed = sum(1 for r in results.values() if r["passed"])
    total = len(results)


def __getattr__(name: str):
    """Deprecated ``test_*`` aliases for the ``check_*`` functions (v0.2.0 P1.5)."""
    if name.startswith("test_"):
        target = "check_" + name[len("test_") :]
        if target in globals():
            warnings.warn(f"{name} is deprecated; use {target}", DeprecationWarning, stacklevel=2)
            return globals()[target]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

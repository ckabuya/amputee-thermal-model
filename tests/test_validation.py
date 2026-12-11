"""Tests for validation framework."""

import pytest

from amputee_thermal_model.validation import (
    check_ambient_monotonicity,
    check_energy_budget,
    check_linear_network_analytic,
    check_feature_table_integrity,
    check_group_cv_beats_permutation,
    check_isolated_energy_conservation,
    check_no_nan_inf_in_timeseries,
    check_rh_effect_on_evaporation,
    check_solver_convergence,
    check_thermal_resistance_slows_transients,
    check_unseen_climate_shift,
    run_all_validations,
)
from amputee_thermal_model.validation.tests import ValidationResult


class TestValidationResults:
    """Tests for ValidationResult dataclass."""

    def test_validation_result_creation(self):
        result = ValidationResult(
            name="test_example",
            passed=True,
            message="All good",
            details={"key": "value"},
        )
        assert result.name == "test_example"
        assert result.passed
        assert result.message == "All good"
        assert result.details["key"] == "value"


class TestSolverConvergence:
    """Tests for solver convergence validation."""

    def test_solver_convergence_passes(self):
        result = check_solver_convergence()
        assert isinstance(result, ValidationResult)
        assert result.name == "solver_convergence"
        assert result.passed
        assert "max_temp_diff_c" in result.details
        assert result.details["max_temp_diff_c"] < 0.01
        # v0.2.0 P1.5: stiff solvers on the standard and the doffing protocol
        for key in ("standard_radau", "standard_lsoda", "doffing_radau", "doffing_lsoda"):
            assert result.details[key] < 1e-3, key


class TestEnergyConservation:
    """Tests for energy conservation validation."""

    def test_energy_conservation_passes(self):
        result = check_isolated_energy_conservation()
        assert isinstance(result, ValidationResult)
        assert result.name == "energy_conservation"
        assert result.passed
        assert "relative_energy_change" in result.details
        assert result.details["relative_energy_change"] < 1e-10
        # v0.2.0 P1.5: non-uniform start, so the check is no longer trivial.
        assert result.details["initial_spread_c"] >= 10.0
        assert result.details["final_deviation_c"] < 1e-3
        assert result.details["max_error_vs_analytic_c"] < 1e-4

    def test_energy_budget_with_all_sources_passes(self):
        result = check_energy_budget()
        assert result.name == "energy_budget"
        assert result.passed
        assert result.details["relative_error"] < 2e-3
        assert result.details["max_evaporation_w"] > 0  # latent sink active


class TestLinearNetworkAnalytic:
    """v0.2.0 P1.5: model vs exact RC-network solution."""

    def test_linear_network_matches_exact_solution(self):
        result = check_linear_network_analytic()
        assert result.name == "linear_network_analytic"
        assert result.passed
        assert result.details["six_node"] < 1e-4
        assert result.details["four_node"] < 1e-4


class TestCheckNaming:
    """v0.2.0 P1.5: validation functions are check_*, not collected by pytest."""

    def test_module_defines_no_test_functions(self):
        import amputee_thermal_model.validation.tests as checks

        assert not [n for n in vars(checks) if n.startswith("test_")]

    def test_deprecated_alias_warns_and_resolves(self):
        import amputee_thermal_model.validation as validation
        import amputee_thermal_model.validation.tests as checks

        with pytest.warns(DeprecationWarning, match="check_solver_convergence"):
            fn = checks.test_solver_convergence
        assert fn is checks.check_solver_convergence
        with pytest.warns(DeprecationWarning):
            assert validation.test_ambient_monotonicity is checks.check_ambient_monotonicity
        with pytest.raises(AttributeError):
            _ = checks.test_does_not_exist


class TestAmbientMonotonicity:
    """Tests for ambient monotonicity validation."""

    def test_ambient_monotonicity_passes(self):
        result = check_ambient_monotonicity()
        assert isinstance(result, ValidationResult)
        assert result.name == "ambient_monotonicity"
        assert result.passed
        assert "skin_monotonic" in result.details
        assert "socket_monotonic" in result.details
        assert result.details["skin_monotonic"]
        assert result.details["socket_monotonic"]


class TestRHEffectOnEvaporation:
    """Tests for RH effect on evaporation validation."""

    def test_rh_effect_passes(self):
        result = check_rh_effect_on_evaporation()
        assert isinstance(result, ValidationResult)
        assert result.name == "rh_evaporation_effect"
        assert result.passed
        # v0.2.0 P1.1: strict monotonicity with a minimum effect size, and the
        # sealed liner isolates skin from ambient RH.
        assert result.details["strictly_increasing"]
        assert result.details["rh_effect_c"] >= result.details["min_effect_c"]
        assert abs(result.details["sealed_liner_rh_effect_c"]) < 0.05


class TestThermalResistanceTransients:
    """Tests for thermal resistance transients validation."""

    def test_thermal_resistance_passes(self):
        result = check_thermal_resistance_slows_transients()
        assert isinstance(result, ValidationResult)
        assert result.name == "thermal_resistance_transients"
        assert result.passed
        assert "thick_cools_slower" in result.details
        assert result.details["thick_cools_slower"]


class TestFeatureTableIntegrity:
    """Tests for feature table integrity validation."""

    def test_feature_table_integrity_passes(self):
        result = check_feature_table_integrity()
        assert isinstance(result, ValidationResult)
        assert result.name == "feature_table_integrity"
        assert result.passed
        assert "n_subjects" in result.details
        assert "n_runs" in result.details
        assert "has_nans" in result.details
        assert not result.details["has_nans"]


# v0.2.0 P0.2: after the layer-conductance correction, the 12-subject check
# gives CV 0.583 vs permutation 0.22 (p = 0.050 with 39 permutations), at the
# significance boundary. The physics revision (P0.5 energy budget, P1
# pathology priors) changes the class signal substantially, and the ML checks
# are redesigned in P2.4. The check is not tuned until it passes; it is
# tracked as an expected failure. See docs/changes/v0.2.0_physics_revision.md.
# History: borderline after P0.2 (p = 0.050); passed from P1.2 (p = 0.025) only
# because healthy subjects had an exactly zero hotspot difference with
# noise-free sensors. P2.4 redesigned the check (interface thermistors with
# offset, drift, noise, quantisation and partial lesion overlap; overlapping
# priors; 24 subjects, fixed before the result was seen): p = 0.050, which
# fails. With realistic sensors, the hotspot signal (0.2-1.5 °C) is comparable
# to the sensor offset error of a channel difference (~0.2 °C). This is a
# finding, not a defect; strict, so a change in either direction is noticed.
CV_CHECK_XFAIL = pytest.mark.xfail(
    reason=(
        "v0.2.0 P2.4: with realistic sensors, 4-class subject-wise CV is not "
        "significantly above the permutation baseline (p = 0.050); see "
        "docs/changes/v0.2.0_physics_revision.md#p24"
    ),
    # Not strict: the result sits on the decision boundary of a 39-permutation
    # test. p = 2/40 = 0.050 (fails) on Python 3.11/3.12 and locally, but
    # 1/40 = 0.025 (passes) on the CI Python 3.10 build, where library versions
    # shift the CV accuracy slightly. A strict marker would make CI flaky.
    strict=False,
)

# v0.2.0 P2.4: the climate check now also holds out the test subjects (before,
# their other-climate sessions were in training). Healthy vs pre-ulcer at an
# unseen 30 °C then falls to chance with realistic sensors. Strict.
CLIMATE_CHECK_XFAIL = pytest.mark.xfail(
    reason=(
        "v0.2.0 P2.4: subject + climate holdout with realistic sensors is at "
        "chance (0.375 on 8 test sessions); see docs/changes/v0.2.0_physics_revision.md#p24"
    ),
    strict=True,
)


class TestGroupCVBeatsPermutation:
    """Tests for CV vs permutation validation."""

    def test_cv_check_reports_permutation_p_value(self):
        result = check_group_cv_beats_permutation()
        assert isinstance(result, ValidationResult)
        assert result.name == "cv_beats_permutation"
        assert {"margin", "p_value", "n_permutations"} <= set(result.details)
        assert 0 < result.details["p_value"] <= 1
        # Accuracy is above the permutation mean even if not yet significant
        assert result.details["margin"] > 0

    @CV_CHECK_XFAIL
    def test_cv_beats_permutation_passes(self):
        result = check_group_cv_beats_permutation()
        assert result.passed


class TestUnseenClimateShift:
    """Tests for unseen climate shift validation."""

    @CLIMATE_CHECK_XFAIL
    def test_unseen_climate_shift_passes(self):
        result = check_unseen_climate_shift()
        assert isinstance(result, ValidationResult)
        assert result.name == "unseen_climate_shift"
        assert result.passed
        assert "test_accuracy_30c" in result.details
        # Should have some accuracy even on unseen climate
        assert result.details["test_accuracy_30c"] > 0.5


class TestNoNaNInfInTimeseries:
    """Tests for NaN/Inf check validation."""

    def test_no_nan_inf_passes(self):
        result = check_no_nan_inf_in_timeseries()
        assert isinstance(result, ValidationResult)
        assert result.name == "no_nan_inf_timeseries"
        assert result.passed
        assert "has_nan" in result.details
        assert "has_inf" in result.details
        assert not result.details["has_nan"]
        assert not result.details["has_inf"]


# Checks tracked as expected failures during the v0.2.0 revision (see above).
KNOWN_PENDING_CHECKS = {"cv_beats_permutation", "unseen_climate_shift"}


class TestRunAllValidations:
    """Tests for run_all_validations function."""

    def test_run_all_validations(self):
        results = run_all_validations()

        assert isinstance(results, dict)
        assert len(results) == 11
        from amputee_thermal_model.validation.tests import VALIDATION_CHECK_NAMES

        assert tuple(results) == VALIDATION_CHECK_NAMES

        expected_tests = [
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
        ]

        for test_name in expected_tests:
            assert test_name in results
            if test_name in KNOWN_PENDING_CHECKS:
                continue
            assert results[test_name]["passed"], test_name


class TestValidateCommand:
    """v0.2.0 P0.4: the `validate` CLI exit status reflects check results."""

    @staticmethod
    def _fake_results(failing=()):
        from amputee_thermal_model.validation.tests import VALIDATION_CHECK_NAMES

        return {
            n: {"passed": n not in failing, "details": {}, "message": ""}
            for n in VALIDATION_CHECK_NAMES
        }

    def _invoke(self, monkeypatch, tmp_path, failing, *args):
        from click.testing import CliRunner

        import amputee_thermal_model.cli.main as cli_main

        monkeypatch.setattr(cli_main, "run_all_validations", lambda: self._fake_results(failing))
        return CliRunner().invoke(cli_main.cli, ["validate", "-o", str(tmp_path / "v.json"), *args])

    def test_all_pass_exits_zero(self, monkeypatch, tmp_path):
        assert self._invoke(monkeypatch, tmp_path, ()).exit_code == 0

    def test_failure_exits_one(self, monkeypatch, tmp_path):
        res = self._invoke(monkeypatch, tmp_path, ("energy_conservation",))
        assert res.exit_code == 1

    def test_allowed_failure_exits_zero_and_is_labelled(self, monkeypatch, tmp_path):
        res = self._invoke(
            monkeypatch, tmp_path, ("cv_beats_permutation",), "--allow-fail", "cv_beats_permutation"
        )
        assert res.exit_code == 0
        assert "FAIL (allowed: pending)" in res.output

    def test_allow_fail_does_not_mask_other_failures(self, monkeypatch, tmp_path):
        res = self._invoke(
            monkeypatch,
            tmp_path,
            ("cv_beats_permutation", "solver_convergence"),
            "--allow-fail",
            "cv_beats_permutation",
        )
        assert res.exit_code == 1

    def test_unknown_allow_fail_rejected_before_running(self, monkeypatch, tmp_path):
        from click.testing import CliRunner

        import amputee_thermal_model.cli.main as cli_main

        def boom():
            raise AssertionError("validations should not run")

        monkeypatch.setattr(cli_main, "run_all_validations", boom)
        res = CliRunner().invoke(cli_main.cli, ["validate", "--allow-fail", "bogus"])
        assert res.exit_code == 2
        assert "unknown check" in res.output

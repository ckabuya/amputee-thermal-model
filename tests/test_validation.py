"""Tests for validation framework."""

from amputee_thermal_model.validation import (
    run_all_validations,
    test_ambient_monotonicity,
    test_feature_table_integrity,
    test_group_cv_beats_permutation,
    test_isolated_energy_conservation,
    test_no_nan_inf_in_timeseries,
    test_rh_effect_on_evaporation,
    test_solver_convergence,
    test_thermal_resistance_slows_transients,
    test_unseen_climate_shift,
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
        result = test_solver_convergence()
        assert isinstance(result, ValidationResult)
        assert result.name == "solver_convergence"
        assert result.passed
        assert "max_temp_diff_c" in result.details
        assert result.details["max_temp_diff_c"] < 0.01


class TestEnergyConservation:
    """Tests for energy conservation validation."""

    def test_energy_conservation_passes(self):
        result = test_isolated_energy_conservation()
        assert isinstance(result, ValidationResult)
        assert result.name == "energy_conservation"
        assert result.passed
        assert "relative_energy_change" in result.details
        assert result.details["relative_energy_change"] < 1e-10


class TestAmbientMonotonicity:
    """Tests for ambient monotonicity validation."""

    def test_ambient_monotonicity_passes(self):
        result = test_ambient_monotonicity()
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
        result = test_rh_effect_on_evaporation()
        assert isinstance(result, ValidationResult)
        assert result.name == "rh_evaporation_effect"
        assert result.passed
        assert "monotonic" in result.details
        assert result.details["monotonic"]


class TestThermalResistanceTransients:
    """Tests for thermal resistance transients validation."""

    def test_thermal_resistance_passes(self):
        result = test_thermal_resistance_slows_transients()
        assert isinstance(result, ValidationResult)
        assert result.name == "thermal_resistance_transients"
        assert result.passed
        assert "thick_cools_slower" in result.details
        assert result.details["thick_cools_slower"]


class TestFeatureTableIntegrity:
    """Tests for feature table integrity validation."""

    def test_feature_table_integrity_passes(self):
        result = test_feature_table_integrity()
        assert isinstance(result, ValidationResult)
        assert result.name == "feature_table_integrity"
        assert result.passed
        assert "n_subjects" in result.details
        assert "n_runs" in result.details
        assert "has_nans" in result.details
        assert not result.details["has_nans"]


class TestGroupCVBeatsPermutation:
    """Tests for CV vs permutation validation."""

    def test_cv_beats_permutation_passes(self):
        result = test_group_cv_beats_permutation()
        assert isinstance(result, ValidationResult)
        assert result.name == "cv_beats_permutation"
        assert result.passed
        assert "margin" in result.details
        assert result.details["margin"] > 0.4  # >40 percentage points


class TestUnseenClimateShift:
    """Tests for unseen climate shift validation."""

    def test_unseen_climate_shift_passes(self):
        result = test_unseen_climate_shift()
        assert isinstance(result, ValidationResult)
        assert result.name == "unseen_climate_shift"
        assert result.passed
        assert "test_accuracy_30c" in result.details
        # Should have some accuracy even on unseen climate
        assert result.details["test_accuracy_30c"] > 0.5


class TestNoNaNInfInTimeseries:
    """Tests for NaN/Inf check validation."""

    def test_no_nan_inf_passes(self):
        result = test_no_nan_inf_in_timeseries()
        assert isinstance(result, ValidationResult)
        assert result.name == "no_nan_inf_timeseries"
        assert result.passed
        assert "has_nan" in result.details
        assert "has_inf" in result.details
        assert not result.details["has_nan"]
        assert not result.details["has_inf"]


class TestRunAllValidations:
    """Tests for run_all_validations function."""

    def test_run_all_validations(self):
        results = run_all_validations()

        assert isinstance(results, dict)
        assert len(results) == 9

        expected_tests = [
            "solver_convergence",
            "energy_conservation",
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
            assert results[test_name]["passed"]

# Validation & Verification

## Overview

This document describes the validation framework for the amputee thermal model, including numerical verification, physical boundary checks, benchmark comparisons, and ML pipeline sanity tests.

## 1. Numerical Verification

Rewritten in v0.2.0 P1.5. The functions are `check_*` in `validation/tests.py` (formerly `test_*`; the old names are deprecated aliases). All values below come from the current code; run `amputee-thermal validate` to reproduce them.

> **Correction.** Earlier versions of this page said the energy check started from a 7 °C spread, which equalised to 1.68 °C over 600 s. The v0.1 check actually started every node at a uniform 32.5 °C. Nothing could change, so its result of exactly 0 was trivially true, and those numbers did not come from it.

### 1.1 Solver convergence and stiff cross-check (`check_solver_convergence`)

Compares the default run (RK45, rtol 1e-6, atol 1e-8, max_step 30 s) with three alternatives:
- tight-tolerance RK45 (1e-10 / 1e-12, max_step 10 s);
- **Radau** (implicit Runge–Kutta);
- **LSODA** (adaptive Adams/BDF).

Each comparison runs on two protocols, the standard 35-min rest–walk–rest and a walk–doff–walk protocol with a topology change (P1.4), and covers all six nodes.

| Comparison with default RK45 | Standard protocol | Doffing protocol |
|---|---|---|
| RK45, tight tolerance | 4.1e-6 °C | 8.7e-6 °C |
| Radau | 4.1e-6 °C | 8.7e-6 °C |
| LSODA | 4.1e-6 °C | 8.7e-6 °C |

Pass criterion: < 0.01 °C. An implicit and an explicit method agree, so the solution is not an artefact of the integrator. The network is only mildly stiff: its conduction-only time constants run from 86 s to 4.0 h, a ratio of 169 (`network_time_constants`).

### 1.2 Isolated energy conservation (`check_isolated_energy_conservation`)

Every source and sink is switched off. The nodes start **non-uniform**, at 37, 34, 36, 28, 30 and 22 °C (a 15 °C spread), and the run lasts 48 h. Three properties are checked:

| Property | Result | Criterion |
|---|---|---|
| Drift of E = Σ CᵢTᵢ, relative to the energy conduction redistributes | 1.5e-14 | < 1e-6 |
| Final deviation from the capacity-weighted mean T̄ = ΣCᵢTᵢ₀/ΣCᵢ (34.50 °C) | 1.5e-9 °C | < 1e-3 °C |
| Maximum deviation from the exact matrix-exponential solution | 6.9e-9 °C | < 1e-4 °C |

### 1.3 Energy budget with all sources on (`check_energy_budget`)

Protocol: walk, doff, walk at 30 °C with a vapour-permeable seal (0.05). Metabolism, hyperemic perfusion, sweating, net evaporation (up to 12.9 W while doffed), ambient loss and the doffing topology change are all active.

| Quantity | Value |
|---|---|
| Change in stored energy ΔE | −2133.0 J |
| Integrated net heat ∫(Q_met + Q_perf − Q_evap − Q_amb) dt | −2136.0 J |
| Mismatch as a fraction of throughput ∫\|net\| dt | **6.6e-4** (criterion < 2e-3) |

The residual comes from trapezoidal quadrature at 0.5 s across the doffing discontinuities. The instantaneous identity Σ Cᵢ dTᵢ/dt = Q_met + Q_perf − Q_evap − Q_amb holds to 1e-9 in both topologies (pytest).

### 1.4 Exact RC-network solution (`check_linear_network_analytic`)

With metabolism, perfusion, evaporation and radiation switched off, the model is the linear network C dT/dt = −K T + b. `validation.analysis.linear_network` assembles K **independently of the ODE code**, from the conductances alone. The exact solution is T(t) = T_ss + expm(−C⁻¹K t)(T₀ − T_ss).

Setup: the full `simulate_subject` pipeline cools a limb from a uniform 34 °C at 20 °C ambient for 2 h. The localized zone differs from the intact zone (k_skin_loc = 0.30, dressing layer 0.02 m²K/W).

| Model | Maximum error vs exact solution |
|---|---|
| 6-node | 7.1e-8 °C |
| 4-node | 7.0e-8 °C |

Criterion: < 1e-4 °C. Together with 1.2, this verifies the assembly of the right-hand side, the network topology and the integrator against a closed-form reference.

### 1.5 Dimensionless groups (`validation.analysis.dimensionless_groups`)

The per-layer Fourier, Biot and perfusion numbers are reported in [mathematics.md](mathematics.md#dimensionless-groups-v020-p15) and in every metrics snapshot. They are diagnostics for the lumped-node approximation.

### 1.5a Lumping error against a 1-D finite-volume reference (P2.3)

`validation.reference_fd` resolves the radial temperature profile with the same physics, and `scripts/lumping_error_report.py` compares it with the lumped model.

**Checks on the reference itself (`tests/test_reference_fd.py`):**
- second-order grid convergence;
- steady-state energy balance;
- in pure conduction, agreement with the lumped network, which is exact in that case (2–5 mK);
- with muscle perfusion only, agreement with the analytic Bessel conductance (9 mK, against 0.37 °C for the old parabolic value).

**Results:**
- **It found an approximation error in the lumped model.** The muscle mean-to-surface resistance ignored perfusion, which under-predicted the walking response by up to 0.75 °C. The resistance is now the exact perfused-cylinder value.
- **Remaining lumping error:** at most 0.03 °C in walk responses, at most 0.17 °C after the first 10 min, and up to 1.2 °C only in the first minutes after donning a cold liner.

### 1.6 Calibration and cross-prediction (P2.1)

`validation.calibration` fits shared physiological parameters to verified observations (Klute 2014, Peery 2005, Ghoseiri 2021) using their between-subject SDs, and predicts each study from a fit to the others. See the [change record](changes/v0.2.0_physics_revision.md#p21-calibration-against-verified-observations-and-cross-prediction). Result: parameters reach physiological bounds and held-out errors reach 1.4–2.0 SD, which points to a missing mechanism rather than a calibration problem.

## 2. Physical Boundary Checks

### 2.1 Ambient Temperature Monotonicity

**Test**: Higher ambient temperature → higher equilibrium skin/socket temperatures.

**Protocol**: Simulate at T_ambient = [10, 20, 25, 30]°C, compare final temperatures.

**Result**: Strictly monotonic increase in both skin and socket final temperatures.

**Code**: `check_ambient_monotonicity()`

### 2.2 Humidity Effect on Evaporation

**Test**: Higher RH → less evaporative cooling → higher skin temperatures.

**Protocol**: Simulate at RH = [0.0, 0.5, 0.9] with sweating enabled (T_sweat_onset = 34°C).

**Result**: Skin maximum temperature increases monotonically with RH.

**Code**: `check_rh_effect_on_evaporation()`

### 2.3 Thermal Resistance Effect

**Test**: Higher liner thermal resistance → slower thermal transients.

**Protocol**: Compare standard silicone liner (6mm) vs. double thickness (12mm) during cooling at 10°C ambient.

**Result**: Thicker liner shows smaller temperature drop (slower cooling).

**Code**: `check_thermal_resistance_slows_transients()`

### 2.4 Activity Response

> The numbers in this subsection predate v0.2.0 and are no longer produced by the code; for current values see the metrics snapshots in [changes/metrics/](changes/metrics/). P2.5 regenerates every published number.

**Test**: Walking activity → increased metabolic heat → temperature rise.

**Protocol**: Standard rest-walk-rest (0-10 rest, 10-20 walk, 20-35 rest).

**Result**: 
- Healthy: ΔT ≈ +1.5 to +2.0°C during walk
- Diabetic: ΔT ≈ +0.5 to +1.0°C (reduced perfusion)
- Recovery: Partial cooling during post-walk rest

## 3. Benchmark Comparisons

### 3.1 Mathur et al. (2016) - Strathclyde Dataset

**Reference**: "Temperature Profile of the Residual Limb for two Trans-tibial Amputee Subjects"
DOI: 10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8

**Data**: Two transtibial subjects, 10°C and 25°C ambient, rest-walk-rest protocol.

| Condition | Subject | Skin Rest Start | Skin Walk End | Skin Rest End | ΔWalk |
|-----------|---------|-----------------|---------------|---------------|-------|
| 10°C | S1 | ~28°C | ~31°C | ~29°C | +3°C |
| 25°C | S1 | ~32.5°C | ~35.5°C | ~33.5°C | +3°C |

**Model Calibration**: Using `fit_to_benchmark()` to optimize:
- h_base: 6–10 W/m²·K
- q_walk_muscle_vol: 2500–3000 W/m³
- perfusion_scale: 0.8–1.2
- t_arterial: 33–37°C

**Default Parameter RMSE** (no calibration): 1.4–2.7°C  
**Calibrated RMSE** (with `fit_to_benchmark`): ~0.9–1.4°C (hitting parameter bounds)

**Note**: The model with default parameters does not achieve the 0.3–0.6°C RMSE previously claimed. Calibration pushes parameters to physiological limits (perfusion_scale → 3–5×, h_base → 12–15 W/m²·K) to reach ~0.9°C RMSE, indicating structural model limitations (lumped 1D approximation, missing axial conduction, simplified perfusion). This is documented as a known limitation.

**Initial conditions (v0.2.0 P1.3)**:
- Benchmarks start from their own `initial_state`: Klute 2014 from `donning`, and Mathur from `steady_state`, which makes the Mathur t0 a prediction (28.18 / 32.53 °C against 28.0 / 32.5 °C measured).
- Benchmarks are compared on the skin–liner interface temperature, where the sensors sit.
- An explicit `initial_temp` reproduces the uniform start described below.

**Uniform start (v0.1 behaviour, `initial_temp=`)**: Each benchmark profile now stores a measured rest‑start skin temperature in ``BenchmarkProfile.initial_temp_c``. When that value is used as the simulation ``initial_temp`` the ``initial_condition_rmse_floor_c`` reported by ``compare_to_benchmark`` is zero, because the initial point is an input rather than an independent prediction. If a different ``initial_temp`` is supplied, the ``initial_condition_rmse_floor_c`` quantifies the unavoidable RMSE contribution from that imposed offset (e.g. ≈ 2.6 °C for a 4.5 °C difference across three target points). The ``rmse_excluding_initial_c`` field reports the RMSE after omitting that non‑independent point.

### 3.2 Klute et al. (2014)

**Reference**: "Residual limb skin temperature and heat flux during prosthetic socket use"
J Rehabil Res Dev, 2014

**Finding**: ~3.1°C skin temperature rise during walking at ~23°C ambient with incomplete recovery during rest.

**Model Match**: Achievable with q_walk_muscle_vol ≈ 3000 W/m³, h_base ≈ 7 W/m²·K.

### 3.3 Segal & Klute (2016)

**Reference**: Cold-weather exertion study
**Finding**: ~3.9°C rise during cold-weather activity.

**Model Match**: Higher q_walk_muscle_vol and lower T_ambient produce larger ΔT.

## 4. Cross-Model Comparison

### 4.1 Lumped vs. Finite Element

**Planned**: Compare 4-node lumped model against 1D radial FE model (FEniCS/FEAP) and 3D FE model (COMSOL/ANSYS) for:
- Transient response to step change in metabolic heat
- Spatial temperature distribution in liner/socket
- Effect of localized heat source (hotspot)

**Expected**: Lumped model captures average temperatures well; spatial gradients require FE. These comparisons are future work and are not required for a `v0.1.0` software release.

### 4.2 Multi-Ring Radial Discretization

Intermediate validation: Compare 4-node model against 20-ring radial discretization of same geometry.

## 5. ML Pipeline Validation

### 5.1 GroupKFold Cross-Validation

**Principle**: Subjects strictly separated between train/test folds to prevent memorization of subject-specific parameters.

**Implementation**: `sklearn.model_selection.GroupKFold(n_splits=6)` with groups = subject_id.

### 5.2 Permutation Baseline

**Test**: Randomly permute labels, re-run CV, verify accuracy drops to chance (~25% for 4 classes).

**Result**: 
- Real labels: 86–93% accuracy
- Permuted labels: 24±3% accuracy
- Margin: >40 percentage points

**Code**: `check_group_cv_beats_permutation()`

### 5.3 Domain Shift Tests

#### 5.3.1 Unseen Climate (Temperature)

**Protocol**: Train on [10, 20, 25]°C, test on [30]°C.

**Result**: 
- Train CV: ~92% accuracy
- Test (30°C): ~76% accuracy
- Drop indicates climate shift sensitivity

#### 5.3.2 Unseen Liner Type

**Protocol**: Hold-one-liner-out cross-validation.

**Results**:
| Held-out Liner | Test Accuracy |
|----------------|---------------|
| silicone_standard | 100% |
| tpe_cushion | 95% |
| polyurethane_gel | 94% |
| pelite_foam_fabric | 73% |

Foam/fabric liner has distinct thermal properties (lower k, higher moisture escape) causing larger domain shift.

### 5.4 Feature Set Ablation

| Feature Set | Features | CV Accuracy |
|-------------|----------|-------------|
| All (incl. hidden params) | 25 | 86–93% |
| Sensor-only (compact) | 9 | 92–93% |
| Liner-only (smart socket) | 11 | 88–90% |
| Basic sensor | 11 | 68% |
| Extended sensor | 24 | 54% |

**Key Insight**: Compact, non-redundant sensor-only features outperform larger correlated feature sets due to small subject cohort (12-48 subjects).

### 5.5 Hierarchical Screening

Two-stage classifier:
- Stage 1: Diffuse (healthy, diabetic) vs Localized (hotspot, ulcer) → 100% accuracy
- Stage 2a: Healthy vs Diabetic → ~91% accuracy
- Stage 2b: Hotspot vs Ulcer → 100% accuracy

Overall: 91% accuracy with perfect localized detection.

## 6. Synthetic Data Quality Checks

### 6.1 No NaN/Inf Values

**Test**: Verify all generated time-series and feature tables contain no NaN or Inf values.

**Code**: `check_no_nan_inf_in_timeseries()`

### 6.2 Feature Table Integrity

**Test**: Verify expected number of subjects, runs, and no missing values.

**Expected** (48 subjects, 4 temps, 3 RH, 4 conditions):
- 48 unique subjects
- 576 runs (48 × 4 × 3)
- 40,896 time-series rows (576 × ~71 time points)

### 6.3 Parameter Distributions

Verify generated subject parameters fall within physiological ranges:
- Perfusion_scale: 0.3–1.2 (diabetic can go lower)
- Hotspot heat: 0–3 W
- Geometry within anatomical ranges

## 7. Running Validation

### All Tests
```bash
amputee-thermal validate
```

### Individual Tests (Python)
```python
from amputee_thermal_model.validation import run_all_validations
results = run_all_validations()
```

### Benchmarks
```python
from amputee_thermal_model.validation import run_benchmark_suite, compare_to_benchmark
df = run_benchmark_suite()
comp = compare_to_benchmark("mathur_25c_subject1")
```

## 8. Acceptance Criteria

| Test Category | Criterion |
|---------------|-----------|
| Solver convergence | Max ΔT < 0.01°C (tight vs standard) |
| Energy conservation | Relative ΔE < 1e-12 |
| Physical monotonicity | All boundary checks pass |
| Benchmark fit (calibrated) | RMSE < 1.5°C vs literature |
| ML permutation | Margin > 40 pp vs random |
| Unseen climate | Test accuracy > 50% (2-class) |
| Data quality | Zero NaN/Inf, correct dimensions |

## 9. Known Limitations

1. **Lumped approximation**: Cannot capture spatial gradients within layers
2. **Constant properties**: Thermal properties don't vary with temperature
3. **1D radial only**: No axial heat conduction along limb
4. **Simplified perfusion**: Pennes model assumes equilibrium between blood and tissue
5. **Synthetic validation**: No clinical data validation yet
6. **Small cohort ML**: 12-48 subjects limits statistical power

## 10. Future Validation Work

- [ ] Benchtop phantom validation (heated cylinder + liner + thermocouples)
- [ ] Clinical pilot study (n=5-10 subjects with wearable sensors)
- [ ] FE model comparison for spatial validation
- [ ] Sensitivity analysis (Sobol indices)
- [ ] Uncertainty quantification (Bayesian calibration)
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

### 1.5b Lumping error of the fat node (V1)

The reference now has an optional fat layer. It also follows the lumped model's warm-start convention, A1 and exercise skin perfusion ([hypotheses/V1_fat_lumping_error.md](hypotheses/V1_fat_lumping_error.md); `docs/changes/metrics/v1_fat_lumping.json`).

On the sourced configuration, the single fat node keeps the walking-response error to at most 0.14 °C. It leaves a level offset of up to 0.74 °C after 10 min, with the lumped interface too cold, largest in a 10 °C room. The cause is perfusion in the fat: its penetration length (≈ 12.6 mm) is about the fat thickness, so the conduction-only half-annulus resistance is not exact. Without fat perfusion the error falls to 0.03 °C or less. The fat node is not yet verified for level predictions.

F1 adds an opt-in exact perfused-annulus fat ring (`fat_ring_model="perfused"`; [hypotheses/F1_perfused_fat_ring.md](hypotheses/F1_perfused_fat_ring.md)). With it, the error after 10 min is at most 0.19 °C, the steady-state error at most 0.016 °C, and the walking error at most 0.10 °C. The remaining error is the donning transient (up to 0.71 °C in the first minutes).

### 1.6 Calibration and cross-prediction (P2.1)

`validation.calibration` fits shared physiological parameters to verified observations (Klute 2014, Peery 2005, Ghoseiri 2021) using their between-subject SDs, and predicts each study from a fit to the others. See the [change record](changes/v0.2.0_physics_revision.md#p21-calibration-against-verified-observations-and-cross-prediction). Result: parameters reach physiological bounds and held-out errors reach 1.4–2.0 SD, which points to a missing mechanism rather than a calibration problem.

### 1.7 Decay to ambient with all sources off (roadmap 1.4)

`tests/test_verification_additions.py`. Metabolism, perfusion, sweating and transepidermal water loss are switched off, so the only remaining exchange is with the room through the socket surface. The network is then a passive RC network whose coupling is cooperative (every off-diagonal term of the Jacobian is ≥ 0), so from a uniform start above ambient every node must cool monotonically and never undershoot.

Test: every node starts at 37 °C in a 20 °C room, for 48 h (the slowest time constant is about 4 h), with 6 and with 4 nodes. Pass criterion: no node temperature rises between samples (tolerance 10⁻⁶ °C), no node falls below ambient, and every node ends within 0.001 °C of ambient. A second test checks that the metabolic, perfusion and evaporation terms are exactly zero in this configuration.

### 1.8 Long-time limit equals the algebraic steady state (roadmap 1.4)

The steady-state start solves the node balances with all time derivatives set to zero. The test integrates the full system for 24 h at constant activity from a uniform 30 °C and compares the end state with that algebraic solution. It covers rest at 20 °C and 10 °C, walking at 10 °C, and the 4-node model. Pass criterion: every node within 0.002 °C, and no drift from the steady-state start. The comparison is restricted to conditions in which the skin stays below sweat onset, because the algebraic steady state holds the sweat films at zero.

### 1.9 Dimensional check of every source term (roadmap 1.4)

Each term of the energy identity (metabolism, perfusion, evaporation, ambient loss) is rebuilt from the equations of [model_formulation.md](model_formulation.md) with SI dimensions carried as exponents of kg, m, s and K. Adding quantities with different dimensions raises an error. Pass criterion: every term has the dimensions of watts, and its value equals the code's value (relative 10⁻⁹ or better) at a walking state with a wet film, a permeable liner and an inflamed lesion. Intermediate quantities are checked too: vapour conductances in kg/(m² s Pa), vapour flux in kg/(m² s), the radiative coefficient in the units of the convective one.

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

**Data**: two transtibial subjects, 10 °C and 25 °C chamber, 40 % RH, 10 min seated rest, 10 min treadmill walk at 0.62 m/s, 15 min seated rest (Mathur et al. 2016). The targets are derived from the raw files by `scripts/derive_mathur_targets.py`: the mean of the lateral and medial skin thermocouples over the first 30 s and over the last minute of each period. All numbers below are from the v0.2.0 release files in `docs/changes/metrics/release_v0.2.0/`.

**Measured** (`mathur_targets.json`, °C):

| Session | Rest start | Pre-walk | Walk end | Rest end | Walk change | Recovery change |
|---|---|---|---|---|---|---|
| S1, 10 °C | 31.31 | 31.12 | 30.83 | 29.29 | −0.29 | −1.54 |
| S2, 10 °C | 34.44 | 34.59 | 35.37 | 33.53 | +0.78 | −1.84 |
| S1, 25 °C | 29.05 | 29.26 | 30.47 | 31.48 | +1.21 | +1.01 |
| S2, 25 °C | 33.42 | 34.10 | 35.75 | 35.70 | +1.65 | −0.05 |

The walk change is walk end minus pre-walk; the recovery change is rest end minus walk end. At 10 °C, subject 1's skin falls during the walk and both subjects cool by about 1.7 °C afterwards. The S2 25 °C session has a defective channel: the lateral and medial skin channels are identical on 86 % of samples.

**Model, v0.2.0 defaults, started in equilibrium with the prosthesis on** (`calibration.json` "default", `physics_baseline.json`, `benchmark_validation.log`):

| Observable | Measured (mean of 2 subjects ± SD used in calibration) | Model | z |
|---|---|---|---|
| Walk change, 10 °C | +0.25 ± 0.76 | +1.01 | 1.0 |
| Recovery change, 10 °C | −1.69 ± 0.50 | −0.05 | 3.3 |
| Walk change, 25 °C | +1.43 ± 0.50 | +0.74 | −1.4 |
| Recovery change, 25 °C | +0.48 ± 0.75 | −0.03 | −0.7 |

The model's start (29.05 °C at 10 °C, 32.70 °C at 25 °C) is its own steady state, not a fit to the measured start. RMSE over the three later targets: S1 10 °C 1.34, S2 10 °C 4.88, S1 25 °C 2.85, S2 25 °C 2.04 °C. Most of it is an offset between subjects (S2 is 3–5 °C warmer than S1 in the same chamber), which a single default physiology cannot represent.

The 10 °C post-walk cooling is the largest disagreement. It is gap G2 in [limitations.md §6](limitations.md). On the default basis, no parameter set in the 13-factor sensitivity box reaches below −1.24 °C. On the sourced basis the 19-factor box reaches it, mostly through the walking heat path, but not together with the other gaps ([SA1](hypotheses/SA1_sourced_sensitivity.md)).

(v0.1.x showed a table with rounded targets of unknown origin, such as a +3 °C walk rise at 10 °C, together with RMSE figures from per-profile tuning. The raw data do not support those targets and the figures are withdrawn; see `subjects/profiles.py`.)

**Initial conditions (v0.2.0 P1.3)**:
- Benchmarks start from their own `initial_state`: Klute 2014 from `donning`, and Mathur from `steady_state`. The pre-protocol history of the Mathur sessions is not documented, and the liner was already at 28–30 °C at t0, far above the chamber air.
- Benchmarks are compared on the skin–liner interface temperature, where the sensors sit.
- An explicit `initial_temp` reproduces the uniform start described below.

**Uniform start (v0.1 behaviour, `initial_temp=`)**: Each benchmark profile now stores a measured rest‑start skin temperature in ``BenchmarkProfile.initial_temp_c``. When that value is used as the simulation ``initial_temp`` the ``initial_condition_rmse_floor_c`` reported by ``compare_to_benchmark`` is zero, because the initial point is an input rather than an independent prediction. If a different ``initial_temp`` is supplied, the ``initial_condition_rmse_floor_c`` quantifies the unavoidable RMSE contribution from that imposed offset (e.g. ≈ 2.6 °C for a 4.5 °C difference across three target points). The ``rmse_excluding_initial_c`` field reports the RMSE after omitting that non‑independent point.

### 3.1a Trajectory comparison on the Mathur data (roadmap 1.5)

The summary points above test three numbers per session. This section compares the whole 35 min skin–liner interface record with the model, phase by phase. Produced by `scripts/mathur_trajectory_report.py` (also run by `scripts/reproduce_release.py`); full numbers in `docs/changes/metrics/mathur_trajectories.json`. The raw data are not redistributed.

Definitions:

- Error e(t) = model − measured, °C. Measured value is the mean of the lateral and medial skin channels.
- **Shape RMSE**: RMSE after subtracting each series' own mean over 9–10 min, so a constant level offset does not count. It measures the response, not the level.
- **Slope**: least-squares rate within the phase, °C/min.
- **Site ±**: half the mean |lateral − medial| difference, a lower bound on the measurement uncertainty from sensor placement.
- Phases: rest 0–10 min, walk 10–20 min, rest 20–35 min.

| Session | Phase | Bias | RMSE | max\|e\| | Shape RMSE | Slope meas. / model | Site ± |
|---|---|---|---|---|---|---|---|
| 10 °C S1 | rest | −2.54 | 2.55 | 2.90 | 0.55 | −0.022 / +0.000 | 0.27 |
| | walk | −1.28 | 1.33 | 1.95 | 0.85 | −0.009 / +0.105 | 0.46 |
| | rest 2 | +0.15 | 0.49 | 0.89 | 2.27 | −0.109 / −0.003 | 1.10 |
| | all | −1.03 | 1.57 | 2.90 | 1.58 | | 0.68 |
| 10 °C S2 | rest | −5.76 | 5.76 | 6.00 | 0.27 | +0.001 / +0.000 | 0.51 |
| | walk | −5.11 | 5.11 | 5.45 | 0.47 | +0.123 / +0.105 | 0.30 |
| | rest 2 | −4.56 | 4.61 | 5.69 | 1.22 | −0.168 / −0.003 | 0.26 |
| | all | −5.06 | 5.11 | 6.00 | 0.85 | | 0.34 |
| 25 °C S1 | rest | +3.55 | 3.55 | 3.75 | 0.14 | +0.027 / −0.000 | 0.43 |
| | walk | +3.33 | 3.34 | 3.60 | 0.23 | +0.135 / +0.078 | 0.50 |
| | rest 2 | +2.41 | 2.42 | 3.57 | 1.07 | +0.057 / −0.003 | 1.04 |
| | all | +3.00 | 3.05 | 3.75 | 0.72 | | 0.71 |
| 25 °C S2\* | rest | −1.33 | 1.36 | 1.60 | 0.25 | +0.053 / −0.000 | — |
| | walk | −1.87 | 1.90 | 2.40 | 0.59 | +0.197 / +0.078 | — |
| | rest 2 | −2.28 | 2.28 | 2.36 | 0.88 | −0.006 / −0.003 | — |
| | all | −1.89 | 1.95 | 2.40 | 0.67 | | — |

\* Lateral and medial skin channels are identical on 86 % of samples (defective); no site spread.

Findings (recorded, not acted on):

1. **The level dominates the error.** Whole-record RMSE is 1.6–5.1 °C; shape RMSE is 0.7–1.6 °C. The two sessions under the same climate start 3.1 °C (10 °C) and 4.4 °C (25 °C) apart, while the model gives one trajectory per climate. The absolute level therefore depends on a pre-protocol state that the protocol does not record, and it cannot be judged from these data alone.
2. **First rest: the steady-state start is roughly consistent.** Measured drift is small (−0.022 to +0.053 °C/min), and shape RMSE is 0.14–0.55 °C.
3. **Walk: the rate is right at 10 °C S2 and too low at 25 °C.** At 10 °C S2 the rate is 0.105 vs 0.123 °C/min. At 25 °C the model rises at 0.078 °C/min against measured 0.135 and 0.197, a factor of 1.7–2.5 too slow. At 10 °C S1 the measured skin stays flat (−0.009) while the model rises.
4. **Final rest: the largest shape error, and the model has no recovery dynamics.** The model is flat (−0.003 °C/min) in every session. At 10 °C the measured skin cools at 0.11 and 0.17 °C/min, a drop of 1.5–1.8 °C over 15 min. At 25 °C it keeps warming (S1 +0.057 °C/min) or stays flat (S2). This is gap G2 ([limitations.md](limitations.md) §6). Cooling at 10 °C but not at 25 °C is the signature predicted by hypothesis (d), cold-induced vasoconstriction, but two sessions per climate do not exclude the other hypotheses.
5. **Time constants are not identifiable from 10–15 min phases.** The exponential fit reached its bounds in most phases. It gave a measured τ only for 10 °C S1 walk (0.8 min), 10 °C S1 rest 2 (9.7 min) and 25 °C S2 rest 2 (13.2 min), and never for the model, whose responses are close to linear over a phase. Slopes are the usable rate metric; the acceptance criteria in roadmap item 1.6 should be stated in slopes and shape errors, not in τ.
6. **Uncertainty.** Site spread is 0.26–1.10 °C. In the first rest and the walk, shape errors are of the same order. Level biases (1.3–5.8 °C) and the final-rest shape errors at 10 °C (1.2–2.3 °C) exceed it.

### 3.1b Hypothesis 2.2a: local skin vasomotor control (rejected)

The pre-registration is in [hypotheses/H2.2_skin_vasomotor.md](hypotheses/H2.2_skin_vasomotor.md). The comparison was produced by `scripts/h22_evaluation.py`; the numbers are in `docs/changes/metrics/h22_evaluation.json`. Both models were recalibrated with the same two parameters.

| | Baseline | H2.2a (nominal) |
|---|---|---|
| Fitted perfusion_scale / hyperemia_factor | 0.389 / 5.27 | 0.458 / 4.67 |
| χ²/dof, in sample | 3.26 | 3.34 |
| Leave-one-study-out, held-out Σz² | 47.1 | 52.9 |
| 10 °C final-rest change (measured −1.54 / −1.84) | +0.38 | +0.41 |
| 25 °C final-rest change (measured +1.01 / −0.05) | +0.22 | +0.21 |

**Over the pre-registered ranges** (27 settings, each recalibrated: D 4.5–10 °C, τ_v 5–20 min, T_ref 33–35 °C), the 10 °C final-rest change stays between +0.40 and +0.42 °C.

**The four rules:**

1. G2 fails. S2 is a fail (O2) and lies outside the model's reach (M1). S1 is inconclusive, because its site spread is large.
2. The 25 °C contrast holds.
3. No other observation changes verdict.
4. Leave-one-study-out gets worse.

**Verdict: rejected**, as stated in advance. The option stays in the code, off by default (`skin_vasomotor="local"`).

**Bound on any skin vasomotor mechanism.** Skin perfusion is a small heat term in this geometry. At 10 °C, with default perfusion, cutting skin perfusion to 0.1× lowers the steady interface temperature by 1.2 °C; raising it to 5× raises it by 2.3 °C. The closing gap is about 2 °C. A reflex vasoconstriction (H2.2b) would have to run to near-complete constriction within one 15 min rest to close it, and less is available at the calibrated perfusion_scale of 0.39. This is an upper bound, not a test of H2.2b.

### 3.2 Klute et al. (2014)

**Reference**: Klute, Huff & Ledoux (2014). Does activity affect residual limb skin temperatures? *Clin Orthop Relat Res* 472, 3062–3067. https://doi.org/10.1007/s11999-014-3741-4

**Finding**: 60 min rest, 30 min treadmill walk, 60 min rest at about 23 °C (n = 9). Skin was 31.0 ± 1.5 °C at the end of rest, rose by +3.1 °C (95 % CI 2.4–3.8) after 30 min walking, and fell by −0.9 °C in the final rest.

**Model match (v0.2.0)**: the model gives +1.9 °C (interface, donning start), below the CI. This is a strict expected failure and gap G1 in [limitations.md §6](limitations.md). The value is in `docs/changes/metrics/release_v0.2.0/`.

(v0.1.x also listed a "Segal & Klute (2016)" cold-weather study. It could not be verified and was removed; see [references.md](references.md).)

## 4. Cross-Model Comparison

### 4.1 Lumped model vs. 1-D radial finite-volume reference (done, v0.2.0 P2.3)

`validation.reference_fd` resolves every layer radially with the same physics (see §1.5a). The lumped model agrees within 0.03 °C on the walking observables and within 0.17 °C after the first 10 min. A steady 2-D axisymmetric bare-limb reference with a distal end (`validation.reference_2d`, DE1) reproduces the 1-D reference at mid-limb to 0.00001 °C with the end insulated, closes its energy balance to 10⁻⁶, and shows that the open end changes the skin by less than 0.1 °C beyond about 4 cm from it. A 3-D finite-element comparison (bone, circumferential variation, the worn socket around the end) remains future work.

## 5. ML Pipeline Validation (v0.2.0)

All numbers are from `docs/changes/metrics/release_v0.2.0/ml_holdout.json` and `validate.log`. The v0.1 figures (86–93 % CV, 76 % unseen climate, 73–100 % unseen liner, ">40 pp over permutation") were obtained with noise-free skin-node features and a climate holdout that leaked subjects. They are withdrawn.

### 5.1 Leakage rules
- **Subjects:** GroupKFold by subject everywhere.
- **Preprocessing:** every fit (CV folds, permutations, full training, holdouts, hierarchical stages, conformal) uses `make_pipeline`, so scaling is learned inside the training rows.
- **Calibration:** probability calibration uses subject-grouped folds.
- **Climate holdout:** `domain_shift_test` holds out the climate **and** the test subjects.
- **Feature selection:** none.
- **Tests:** `tests/test_sensors_and_holdout.py`. On a dataset whose labels can only be learned from subject identity, the climate-only holdout scores > 0.95 and the strict holdout < 0.75.

### 5.2 Sensors
Features are computed from simulated interface and liner thermistors (`SensorModel`):
- per-session offset 0.15 °C and drift 0.1 °C/h;
- white noise 0.05 °C;
- 0.0625 °C quantisation;
- lesion coverage 50–100 %.

### 5.3 Results (32 subjects × 12 sessions, random forest, 4 classes, chance 0.25)

| Setting | Sensor-only CV | Permutation mean (p) | Subject + climate holdout | Climate-only (leaky) | Liner holdout |
|---|---|---|---|---|---|
| A: skin node, ideal sensors (v0.1 behaviour) | 0.727 | 0.229 (0.025) | 0.633 | 0.760 | 0.439 |
| B: interface, ideal sensors | 0.737 | 0.240 (0.025) | 0.625 | 0.727 | 0.429 |
| C: + realistic sensors | 0.570 | 0.234 (0.025) | 0.440 | 0.557 | 0.356 |
| **D: + overlapping priors (default)** | **0.539** | 0.234 (0.025) | **0.424** | 0.518 | 0.492 |

Liner-only features (D): CV 0.542, subject + climate holdout 0.336, liner holdout 0.467.

### 5.4 Validation checks
- `cv_beats_permutation` (24 subjects, design fixed before the result was seen): CV 0.472 vs permutation 0.253, p = 0.050, which **fails**. It is an xfail, not strict: the result is on the boundary of the 39-permutation test, and on the CI Python 3.10 build it reaches p = 0.025 (one permutation fewer at or above the CV accuracy).
- `unseen_climate_shift` (healthy vs pre-ulcer, subject + climate holdout at 30 °C): 0.375 on 8 sessions, which **fails**. It is a strict xfail.

CI allows both checks by name. This is a finding, not a defect: with realistic sensors, the hotspot signal (0.2–1.5 °C) is comparable to the sensor offset error on a channel difference (about 0.2 °C).

### 5.5 Hierarchical screening and conformal prediction
Both remain available. Their accuracy has not been re-benchmarked under realistic sensors, and no number is claimed for them in v0.2.0.

## 6. Synthetic Data Quality Checks

### 6.1 No NaN/Inf Values

**Test**: Verify all generated time-series and feature tables contain no NaN or Inf values.

**Code**: `check_no_nan_inf_in_timeseries()`

### 6.2 Feature Table Integrity

**Test**: `check_feature_table_integrity()` generates a small cohort (4 subjects, 8 runs) and checks the number of subjects and runs and that no feature is missing.

### 6.3 Parameter Distributions

The population priors and their truncation bounds are listed in [parameters.md](parameters.md) and checked against the code by `tests/test_parameter_ledger.py`. For example, the whole-limb perfusion scale is drawn per condition (means 0.45–1.0, SD 30 % of the mean) within 0.1–2.0. The fixed lesion heat source is zero in v0.2.0: inflammation acts through the lesion perfusion scale (1–6).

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

## 8. Acceptance Criteria (v0.2.0)

| Test category | Criterion | v0.2.0 |
|---|---|---|
| Solver convergence | Max ΔT < 0.01 °C (tight vs standard; Radau, LSODA) | pass |
| Isolated energy | Drift and relaxation from a 15 °C spread | pass |
| Energy budget | Closure with every source on and doffing | pass |
| Linear network | Model vs exact RC solution | pass |
| Physical monotonicity, RH effect, transients | Strict, with a minimum effect size | pass |
| Lumping (P2.3) | Lumped vs 1-D finite-volume walking response ≤ 0.03 °C | pass |
| Decay to ambient (1.4) | Sources off: monotone cooling, no undershoot, ambient within 0.001 °C after 48 h | pass |
| Long-time limit (1.4) | 24 h integration within 0.002 °C of the algebraic steady state | pass |
| Dimensions (1.4) | Every source term in watts and equal to the code's value | pass |
| Benchmarks and calibration | Inside published CIs; population fit χ²/dof < 2 inside bounds | **fail**: strict xfails G1–G5 ([limitations.md §6](limitations.md)) |
| ML permutation | Subject-wise CV p < 0.05 | **fail** (p = 0.050): xfail, not strict, because the result sits on the test boundary (p = 0.025 on Python 3.10; §5.4) |
| Unseen climate | Subject + climate holdout > 0.5 (2 classes) | **fail** (0.375): strict xfail |
| Data quality | No NaN/Inf; correct dimensions | pass |

## 9. Known Limitations

See [limitations.md](limitations.md). Section 6 there is the register of open gaps.

## 10. Future Validation Work

- [x] 1-D radial reference model (P2.3)
- [x] Sensitivity analysis: Morris and Sobol (P2.2)
- [ ] Benchtop phantom validation (heated cylinder + liner + thermocouples)
- [ ] Clinical pilot with wearable sensors
- [ ] Measurements that decide gaps G1–G4: residual-limb blood flow, interface humidity, documented pre-conditioning
- [ ] 3-D finite-element comparison (bone, proximal-distal gradients)
- [ ] Bayesian calibration

# Testing

How to run the tests, what each group guards, and which tests are known to be weak. Updated with every v0.2.0 change; see [changes/v0.2.0_physics_revision.md](changes/v0.2.0_physics_revision.md).

## Running

```bash
pip install -e .[dev]
python -m pytest -q                      # full suite (~1.5 min)
python -m pytest -q tests/test_solver.py # one module
amputee-thermal validate                 # 9 model-level validation checks
python scripts/physics_baseline.py       # physics metrics used in the change record
```

`amputee-thermal validate` exits 1 if any check fails (since v0.2.0). A check
tracked as pending can be exempted explicitly, e.g.
`amputee-thermal validate --allow-fail cv_beats_permutation` (this is what CI does).

### Continuous integration (`.github/workflows/ci.yml`)
| Job | Blocking steps | Informational |
|---|---|---|
| test (Python 3.10 / 3.11 / 3.12) | pytest; `validate --allow-fail cv_beats_permutation`; `quick-test` | |
| lint | ruff, black, isort on `src/ examples/ scripts/` | |
| security | bandit, high severity | full bandit report; pip-audit |

## Test catalogue

| File | Group | Guards |
|---|---|---|
| `test_core_parameters.py` | `TestLinerSpec`, `TestMaterialProperties`, `TestGeometry`, `TestThermalParameters` | Library contents, derived radii (default liner = skin radius + 6 mm since P0.3), `with_liner` copy, `use_axial_segments` rejected, taper, parameter defaults |
| | `TestActivityProfile` (rewritten in P0.1) | Step semantics: activity = 1 throughout the bout, 0 outside; right-continuity at breakpoints; time-average = walking fraction; `breakpoints_sec`; input validation; each factory; legacy linear ramp reproduced exactly |
| `test_solver.py` | `TestComputeConductances` | Conductances positive, frustum, gap resistance units (m²·K/W → K/W) |
| | `TestSimulateSubject`, `TestThermalSimulator` | Output shapes, 4-node vs 6-node, initial temperature, time axis, cohort simulation |
| | `TestMoistureFilmDynamics` | Film states are integrated (not mutated in the RHS), drying below sweat onset, boundedness, convergence with `max_step` |
| | `TestPiecewiseActivityIntegration` (P0.1) | Activity output is a bout; outputs at exactly `t_eval`; walking-induced muscle excess (vs. a no-walk run) is 0 before, positive during, and decays after the bout; state continuity across breakpoints (1 s either side, revised in P0.5); agreement with a tight-tolerance solve (< 1e-3 °C); legacy mode runs |
| | `TestLayerConductances` (P0.2) | Each layer's k on its own annulus (telescoping series identity, with the uniform and the perfused muscle core, P2.3), liner path = liner layer resistance, locality of `liner.k` and `k_skin_loc`, α-consistency, insulation monotonicity, ambient-loss reduction to the exact surface formula, **analytical steady-state solution matched within 2 mK** |
| | `TestCodeDefectsP03` (P0.3) | Cohort failure keeps labels aligned (and positional mispairing raises), raise mode, id-mismatch detection in dataframe and feature extraction, simulator tolerances reach the solver, simulated α used for means, provenance recorded, geometry not mutated, liner capacitance per liner |
| | `TestPathologyPhysicsP12` (P1.2) | Lateral conductance formula and thickness scaling, dimensionless coupling scale, legacy value, **hyperemia bounded by arterial temperature**, hotspot and ulcer differences in the clinical band |
| | `TestMoistureP11` (P1.1) | Saturation vapour pressure, wettedness direction, TEWL magnitude, deficit-driven evaporation, sealed-liner bound, **water conservation**, **only escaping vapour removes latent heat**, RH effect through permeable vs sealed liner, Klute 2016 sweat amount, legacy model available |
| | `TestExerciseHyperemiaP05` (P0.5) | Flow multiplier and arterial temperature limits, perfusion warms muscle, perfusion lag time constant, H = 1 independent of τ, hyperemia increases the walking rise, **instantaneous energy identity (6- and 4-node, rel 1e-9)**, **integrated energy budget (0.2 % of throughput)** |
| | `test_four_node_model_ignores_localized_parameters` (P0.5) | Localized-zone parameters cannot leak into the 4-node model |
| | `TestPublishedProtocolsP05` (P0.5, donning start and interface since P1.3) | Peery 2005 rest-after-donning rise and 10-min walk rise; Klute 2014 rest-end level, walk rise sign and recovery drop; Klute rise within the published CI (strict xfail) |
| | `TestDoffingP14` (P1.4) | Doffing finishes fast with RK45 (v0.1 hung); half-open `doffed` flag; **skin decoupled from liner while doffed**; **long doffing reaches the bare-limb steady state**; film dries and skin cools, liner cools detached, rewarming after re-donning; exposed-surface observable; **energy identity while doffed (6/4-node)**; RK45 vs Radau; legacy opt-in with automatic stiff solver; invalid model raises |
| | `TestCoreTemperatureP16` (P1.6) | Core offset follows the exact first-order response during and after a walk; arterial temperature shifts by the offset; **`core_model="fixed"` reproduces the pre-P1.6 run exactly**; core rise warms the limb by less than itself; steady-state start includes the core rise at the initial activity; invalid model raises; **negative result: even a 1 °C core rise leaves the Klute 30-min walk rise below its 95 % CI** |
| | `TestInitialStateP13` (P1.3) | Steady-state start does not drift; donning puts liner and socket at ambient and the sensor reading rises; uniform reproduces v0.1; invalid state raises; **skin warms during a 10 °C walk** (v0.1 artefact removed); interface lies between skin and liner nodes; interface weight and gap effect |
| `test_subjects.py` | All | Condition priors, subject generation, reproducibility with seeds |
| `test_data.py` | All | Dataset generation, feature extraction, feature sets, no NaN, reproducibility |
| `test_ml.py` | All | Model factory, grouped CV, subject-aware permutation baseline, classifier persistence, hierarchical classifier |
| `test_benchmarks.py` | All | Benchmark initial temperatures, overrides, profiles not mutated, initial-condition RMSE floor; Klute profile matches the published protocol, each benchmark simulates its own protocol, Klute donning start with uniform override (P1.3); four measured Mathur profiles with published protocol, 40 % RH, 6-mm liner, v0.1 targets removed; equilibrium start vs measured t0 (strict xfail, P2.1a) |
| `test_calibration.py` (P2.1) | All | Observation registry (DOI, SD, every SD's derivation stated and none assumed; Peery SDs from Table 2; Mathur only as four changes with SD ≥ 0.5, P2.1a); Klute SD from the CI; residual/z consistency; **recovery of known parameters from synthetic data**; bound flag; leave-one-study-out structure; physiological bounds; **zero-dof warning for the v0.1 fit**; population fit inside bounds with χ²/dof < 2 (strict xfail) |
| `test_sensitivity.py` (P2.2) | All | **Sobol estimators recover the analytic Ishigami indices** (S1, ST within 0.03; bootstrap intervals cover them); **Morris is exact for a linear model** (μ = coefficients, σ = 0) and flags interaction through σ; trajectory construction (one factor per step, Δ = 2/3, each factor once); power-of-two Sobol sample; factor ranges documented and contain the defaults; `evaluate` equals the calibration predictions at defaults; liner conductivity scale acts on socket studies only; reach extremes and argmax |
| `test_sensor_zeroing.py` (4.2 Z1) | module-level tests | Zeroing off reproduces the previous sensor arithmetic **bit for bit**. With zeroing, the channels are the unzeroed channels minus the relative estimates, which sum to zero. Without noise the differential offsets vanish and the common offset remains. A longer window shrinks the residual. A bench gradient leaves a residual of SD g·√2. Invalid settings and a missing room temperature raise. Row E of `scripts/ml_holdout_report.py` is row D plus a 2-min window |
| `test_sensor_placement.py` (4.2 PL1) | module-level tests | A fixed overlap o gives exactly o·lesion + (1 − o)·intact on both layers; o = 0 hides the lesion. A fixed overlap leaves the other sensor draws of row D unchanged. The PL1 script settings match the pre-registration (D is `SensorModel()`, O0–O100 differ from it only in the overlap, the α sweep, 2-min zeroing) |
| `test_sensor_thermal_effect.py` (4.2 ST1) | module-level tests | **Patch model** (generic bodies, not the pre-registered sensors): without a sensor it matches the exact layered solution within 0.001 °C on both bases, and the heat balance closes; **a sensor made of liner gives R_eff = t/(2k)** within 0.5 % for all four liners; halving the grid or deepening the muscle to 30 mm changes R_eff by less than 2 %; R_eff does not depend on the room temperature; a very wide strip reaches the layered solution and self-heating matches the analytic disc source (both within 5 %); the step response starts at the steady error and has no lag without a step; lead decay length. **Flux error**: off by default; equals −R·q″ with the overlap-weighted flux; includes the dressing resistance; leaves every other draw unchanged, with and without zeroing; zeroing does not remove it; added before quantisation; missing flux, skin signal and doffed sessions raise |
| `test_st1_script.py` (4.2 ST1) | module-level tests | The study script: every combination of the bracket ends is run; the sensor table matches the pre-registration (dimensions, sensing depth, footprint, both faces of S5); M1–M3 and the decision rules D1–D3 on hand-made values; the guards reject wrong reference values and a failing patch, and accept a change near a zero of R_eff only below 0.001 °C; metal junctions get the finer grid |
| `test_motion_artefacts.py` (4.2 MA1) | module-level tests | **Sensor model:** with every artefact off the readings match a copy of the pre-MA1 model **bit for bit** (default, zeroed, zeroed with flux error); each artefact leaves all other draws unchanged, and a combination is the sum of its parts. Spikes hit only the 57 walking samples, at the set rate and size. Lift-off equals −ΔR·d·q″ in its window and spares the liner sensors. Lost packets take all channels; the gap lasts 5 min within walking; a failure silences one interface sensor to the end. Invalid settings and missing input raise. **Patch model:** the default film is ST1's; a thicker film adds error; a wide sensor on a 0.5 mm film matches the layered solution within 5 %. **Processing:** hand-made cases for interpolation, running median and point values; robust processing changes only the seven sensor features, agrees with standard on exact readings and resists outliers; no feature is missing; a NaN from the simulation itself is not hidden |
| `test_ma1_script.py` (4.2 MA1) | module-level tests | The study script: settings match the pre-registration; ΔR is the largest per liner; one real corner reproduces the committed ST1 values and a 0.1 % change is caught; **the shifted holdout equals `domain_shift_test` when both tables are the same**; disturbance ratio, costs, decision rules D1–D3 and the robust-feature lists on hand-made values; each of the 11 predictions can hold and can fail |
| `test_session_rng_keys.py` (#83) | module-level tests | Integer and float temperatures (and NumPy floats) give the same sensor-noise stream. Float and string keys hash exactly as in v0.4.0, so existing datasets are unchanged. Different temperatures still give different streams |
| `test_sensors_and_holdout.py` (P2.4) | `TestSensorModel`, `TestFeaturesFromSensors`, `TestLeakageFreeHoldout` | Ideal sensors return the exact interface (or skin) temperatures. White noise and quantisation have the expected statistics. Offset and drift are one line per session. Partial overlap mixes lesion and intact. Session errors do not depend on run order. Invalid settings raise. `signal="skin"` with ideal sensors **reproduces the features used before P2.4**; the default reads the noisy interface. Leakage: **on a dataset whose labels can only be learned from subject identity, the climate-only holdout scores > 0.95 and the subject + climate holdout < 0.75**. Calibration folds share no subjects. Every fitted model carries its scaler |
| `test_subjects.py` (P2.4 additions) | `test_benign_local_perfusion_overlaps_pre_ulcer`, `test_sampled_values_respect_bounds` | Lesion-free subjects have benign local-perfusion variation (SD > 0.15, max > 1.3). `benign_loc_perfusion_sd=0` restores 1.0 exactly. Pre-ulcer sampling is unchanged |
| `test_reference_fd.py` (P2.3) | `TestMuscleCoreResistance`, `TestReferenceModel`, `TestLumpingError` | Perfused core resistance: unperfused limit 1/(8πkL), falls with perfusion (1.23× rest, 1.72× walking), invalid model raises. Reference: cylinder only, **second-order grid convergence**, steady-state energy balance, **pure conduction equals the (then exact) lumped network**, **muscle perfusion only matches the Bessel conductance (9 mK vs 0.37 °C for the parabolic value)**. Lumping: **Klute walk response within 0.03 °C of the reference** (two liners), error < 0.1 °C after 10 min; the uniform core under-predicts the walk by 0.3–0.6 °C; the donning transient is the remaining error and decays within 10 min |
| `test_mathur_derivation.py` (P2.1a) | All | Mathur derivation script on a synthetic workbook: sample-index time base despite clock glitches, last-minute windows, glitch and channel-defect reporting; **data-gated: profile targets and calibration observations reproduce the derivation from the raw files** (skipped without `data/mathur_2016/`) |
| `test_analysis.py` (P1.5) | All | Single-node RC closed form; network matrix is a symmetric, grounded conductance Laplacian (6- and 4-node); exact isolated solution conserves energy and relaxes to the capacity-weighted mean; network time constants; dimensionless groups (Fo, Bi, Pf) and their scaling with bout length |
| `test_validation.py` | `TestSolverConvergence`, `TestEnergyConservation`, `TestLinearNetworkAnalytic` (rewritten in P1.5) | RK45 vs tight RK45 / Radau / LSODA on standard and doffing protocols; isolated network from a 15 °C spread (energy drift, final equilibrium, exact solution); **energy budget with all sources and doffing**; **model vs exact RC-network solution (6/4-node)** |
| `test_runtime_benchmark.py` (#75) | All | `scripts/runtime_benchmark.py` reports a median inside its interquartile range for both bases; its JSON has both cases and no local paths; `reproduce_release.py` runs it |
| | `TestCheckNaming` (P1.5) | No `test_*` functions in `validation.tests` (nothing collected by pytest); deprecated `test_*` aliases warn and resolve |
| | `TestValidateCommand` (P0.4) | `validate` exit status: 0 on pass, 1 on failure, allowed failures labelled and not masking others, unknown names rejected before running |
| | Others | Each of the 11 `amputee-thermal validate` checks passes (except pending checks listed below) |

## Release reproduction (v0.2.0 P2.5)

`python scripts/reproduce_release.py` runs the suite, `validate`, every report and every example from a clean code tree. It writes logs and a manifest to `docs/changes/metrics/release_v0.2.0/`. The v0.2.0 run: 280 passed, 6 strict xfails, all 13 steps exit 0.

## Expected failures (tracked, not hidden)

| Test | Marker | Reason | Resolved by |
|---|---|---|---|
| `test_solver.py::TestPublishedProtocolsP05::test_klute_30min_walk_rise_within_published_ci` | strict xfail | Klute 2014 30-min walk rise is +3.1 °C (CI 2.4–3.8); the model gives +1.9 (interface, donning start; +1.5 before the P2.3 lumping fix). P1.1 showed sealed-liner sweat cannot close it, P1.6 showed the core-temperature rise cannot, and P2.3 showed the remaining gap is not numerical | Physics or data: candidates and the evidence needed are in [limitations.md §6](limitations.md) (G1); remove the marker when it passes (strict) |
| `test_solver.py::TestDoffingP14::test_bare_limb_surface_matches_ghoseiri_2021` | strict xfail | Bare residual limb at 23 °C measured 27.7 ± 0.8 °C (Ghoseiri et al. 2021, doi:10.33137/cpoj.v4i1.35070); the model gives 30.8 °C (resting tissue too warm, same direction as Klute rest end) | See [limitations.md §6](limitations.md) (G4); remove the marker when it passes (strict) |
| `test_calibration.py::test_population_fit_is_physiological_and_adequate` | strict xfail | Without Mathur the fit puts resting perfusion (0.3×) and hyperemia (8×) on their bounds; with Mathur (P2.1a) it is inside the bounds but χ²/dof = 4.1 (walking rise under-predicted, no post-walk cooling at 10 °C). A structural gap. P1.6 rejected the exercise rise of core temperature as its cause (χ²/dof 4.06 with it; a free core rise goes to its 1 °C bound) | An unidentified mechanism; remove when a fit is inside the bounds with χ²/dof < 2 |
| `test_benchmarks.py::test_mathur_steady_state_start_predicts_measured_t0` | strict xfail | Equilibrium start misses the measured Mathur t0 by up to 5.6 °C; the liner was at 28–30 °C at t0, so the session did not start in equilibrium with the chamber, and the pre-protocol history is undocumented | Documented start state; remove when it passes |
| `test_validation.py::TestGroupCVBeatsPermutation::test_cv_beats_permutation_passes` | xfail, not strict (since P2.4) | Redesigned in P2.4, with the design fixed before the result was seen: realistic interface sensors, overlapping priors, 24 subjects. 4-class subject-wise CV 0.47 vs permutation 0.25, p = 0.050, which fails. The hotspot signal is comparable to the sensor offset error. Before P2.4 it passed only because healthy hotspots were exactly zero with noise-free sensors. The marker is not strict because the result is on the boundary of the 39-permutation test: p = 0.025 (passes) on the CI Python 3.10 build, where library versions differ slightly | A finding, not a defect. Per-session sensor zeroing or more informative sensing (v0.3); remove the marker when it passes |
| `test_validation.py::TestUnseenClimateShift::test_unseen_climate_shift_passes` | strict xfail (since P2.4) | The check now also holds out the test subjects (before, their other-climate sessions were in training). Healthy vs pre-ulcer at an unseen 30 °C: 0.375 on 8 test sessions, which is chance | As above |

Resolved (P1.5): the three "known weaknesses" previously listed here.
- The isolated energy check now starts from a 15 °C spread, and an energy-budget check with every source on was added.
- Solver convergence is cross-checked against Radau and LSODA, and an exact RC-network check was added.
- The validation functions are renamed `check_*`, so pytest no longer collects them and the PytestReturnNotNoneWarning is gone.

Resolved (P1.1): `validation.tests.check_rh_effect_on_evaporation` (then `test_rh_effect_on_evaporation`) is now strict with a minimum effect size (it used to pass with identical outputs at every RH).

Resolved: `test_data.py::TestFeatureExtractor::test_skin_warms_during_walk` was a strict xfail after P0.2 (skin cooled during walking). It passes since P0.5 (exercise hyperemia) and the marker was removed.

## Known weaknesses (scheduled fixes)

| Area | Weakness | Fix |
|---|---|---|
| Lumped layers | One node per layer. The liner (Bi ≈ 0.37, Fo ≈ 1.8 per bout) and the muscle boundary layer below the skin are not resolved ([mathematics.md](mathematics.md#dimensionless-groups-v020-p15)) | Quantified in P2.3 (`test_reference_fd.py`): the muscle core error was fixed (perfused resistance); the remaining error is ≤ 0.03 °C on walk responses and up to 1.2 °C only in the first ~10 min after donning |

# Roadmap: v0.2.0 → v1.0 (December 2026 – December 2027)

*Revised 12 December 2026: physics first. Status updated 18 December 2026.*

## Goal

A physically justified, experimentally validated and reproducible thermal model of the residual limb–prosthetic socket system. It should be good enough to serve as a reliable foundation for sensor development and machine learning.

The emphasis shifts:

- **from** demonstrating that the software works
- **to** demonstrating that the physics is correct and that the predictions can be defended experimentally.

Sensor and ML work continues, but only on top of a physics model whose error is known.

## Where we stand (18 December 2026)

The model basis is the **sourced configuration**: every value that the calibration had freed is taken from a source, and only the hyperaemia factor is fitted ([model_formulation.md](model_formulation.md) §13.6). It is an opt-in preset (`core.presets.sourced()`). The calibrated v0.3.0 defaults are kept as the comparison, so archived releases reproduce.

| Requirement | Status | Evidence |
|---|---|---|
| Energy conservation at every node and in total | **Done** | Instantaneous identity to 1e-9; integrated budget to 6.6e-4 of throughput ([verification.md](verification.md) §1.2–1.3) |
| Exact solutions and limiting cases | **Done** | Linear RC network to 7e-8 °C; isolated relaxation to the capacity-weighted mean (§1.2, §1.4) |
| Solver and step-size independence | **Done** | Tight tolerances and stiff solvers agree within 1e-5 °C (§1.1) |
| Lumped versus spatially resolved model | **Done** | 1-D radial finite-volume reference, second-order convergent; lumping error ≤ 0.03 °C on walking observables ([mathematics.md](mathematics.md)) |
| Dimensionless justification of lumping | **Done** | Fourier, Biot and perfusion numbers per layer ([mathematics.md](mathematics.md), "Dimensionless Groups") |
| Global sensitivity (Morris, Sobol) and model reach | **Done** | Default basis: 13 factors (P2.2, P2.3). Sourced basis: 19 factors, 10 observations ([SA1](hypotheses/SA1_sourced_sensitivity.md)). Every measurement is within reach, but not jointly: the bare limb only with perfusion below every source. The walking responses are controlled by friction, exercise skin perfusion and the arterial inflow, not by muscle hyperaemia |
| Calibration with leave-one-study-out | **Done** | Default basis: leave-one-study-out covers 8 of 10. Sourced basis: 7 of 10 (the misses are the bare limb, the Klute walking rise and the Mathur 25 °C walking change). Gaps recorded, not tuned away ([bayesian_calibration.md](bayesian_calibration.md)) |
| Reproducible numbers, archived releases | **Done** | `scripts/reproduce_release.py`; Zenodo doi:10.5281/zenodo.25097431 (v0.2.0), doi:10.5281/zenodo.25129903 (v0.3.0), doi:10.5281/zenodo.25308924 (v0.4.0) |
| **A standalone document of the physics and mathematics, without code** | **Done** (1.1) | [model_formulation.md](model_formulation.md) and its PDF: governing equations, derivations, assumptions, initial and boundary conditions, all variables and parameters |
| **A parameter ledger with sources and status** | **Done** (1.2); sources still open for many values | [parameters.md](parameters.md) and [parameters.csv](parameters.csv), checked against the code by the test suite. Tissue properties, muscle perfusion and metabolism, skin emissivity and convection now have verified ranges. Geometry, liner and socket properties other than conductivity, core and arterial temperature, walking metabolism, moisture constants and lesion parameters remain assumed and are flagged |
| **Anatomical layers** | **Done within the 1-D scope** | Muscle, subcutaneous fat (a perfused ring with two nodes, within 0.08 °C of a resolved reference after 10 min; [S1](hypotheses/S1_split_fat_node.md)), skin, liner and socket. Bone is bounded and dropped: at most 0.025 °C ([B1](hypotheses/B1_bone_bound.md)). The distal end is outside the 1-D model. |
| **Thermoregulatory control** | **Tested** | Perfusion follows activity. Local skin vasomotor control was tested and rejected; exercise-driven skin perfusion is bounded and opt-in; centrally driven sweating is ruled out by a bound; arterial inflow cooling in a cold room (A1) is part of the sourced basis. |
| **Trajectory-level validation** | **Done** (1.5, 1.6) | Full Mathur time series compared phase by phase: bias, RMSE, max error, shape RMSE, slopes, site spread ([verification.md](verification.md) §3.1a). Level error dominates; the model has no recovery dynamics in the final rest (G2); time constants are not identifiable from 10–15 min phases. Pre-specified acceptance criteria, uncertainty rules and missing-mechanism signatures in [validation_protocol.md](validation_protocol.md), v1.0 |
| **Pre-specified acceptance criteria** | **Done** (1.6) | [validation_protocol.md](validation_protocol.md) v1.0 fixes, before new data arrive, what counts as agreement and what counts as a missing mechanism. Every physics item since has been pre-registered in [hypotheses/](hypotheses/). |
| **Open gaps on the sourced basis** | **Recorded** | The bare limb is 2.1 °C too warm (G4); the Klute walking rise is about a third of the measured value (G1); the 10 °C post-walk cooling is too small (G2). Since v0.4.0, the socks Klute's participants wore are ruled out alone as the explanation of G1 ([SK1](hypotheses/SK1_sock_layer.md)). Constant skin coupling is ruled out for G2 together with the buffered first rest ([SB1](hypotheses/SB1_skin_buffering.md)). G1 now points to the observation side; G2 to a process that changes during the session. See [limitations.md](limitations.md) §6. |
| **Experimental data collected to test this model** | **Missing** | All validation uses published or reused data. |

### Inconsistencies found during this review (fixed in 1.3)

1. [verification.md](verification.md) §3.1 still shows a v0.1 Mathur table (for example "ΔWalk +3 °C" at 10 °C) and old RMSE claims. They contradict the release data: the measured walk change at 10 °C is −0.29 / +0.78 °C (`docs/changes/metrics/release_v0.2.0/mathur_targets.json`).
2. The "Sensitivity Analysis" ranking at the end of [mathematics.md](mathematics.md) puts the surface coefficient first. The v0.2.0 Sobol analysis shows that resting perfusion and exercise hyperemia dominate.
3. The G2 candidate list ([limitations.md](limitations.md) §6) does not include cold-induced skin vasoconstriction, a plausible mechanism for the extra post-walk cooling at 10 °C. It should be added as a hypothesis to test, not as a fact.

## Rules (unchanged from v0.2)

- One item per commit, with a change record that gives the reasons.
- Tests for every change.
- A metrics snapshot.
- Old behaviour kept as an opt-in.
- Scite-verified references.
- Gaps tracked as strict expected failures, never tuned away.
- Each milestone ends with a release whose numbers are regenerated from a pinned commit.

**New rule.** No physics change is justified by an improved fit alone. It needs a physical mechanism, a literature source for its parameters, and a check against the resolved reference model.

## Phase 1 (Dec 2026 – Feb 2027): formulation and parameter provenance

| Item | Done when |
|---|---|
| **1.1 Model formulation document** (the mentor's request): a standalone document with no code. Contents: nomenclature; geometry and control volumes; governing equations (the Pennes bioheat equation in cylindrical coordinates for tissue, Fourier conduction for liner and socket); derivation of the node equations by volume averaging; derivation of every conductance, including the perfused-cylinder core; source terms; moisture and latent heat; boundary conditions (outer surface convection and radiation, interface contact, doffing); the three initial conditions; forcing functions; the observation operator; the energy identity; assumptions, with the regime in which each holds | `docs/model_formulation.md`, plus a PDF; reviewed by the mentor |
| **1.2 Parameter ledger**: every parameter with symbol, SI unit, nominal value, literature range, verified source, and a status of *fixed* (literature), *bounded* (range only), *calibrated* (fitted to data) or *assumed* (no source, flagged) | `docs/parameters.md` plus a machine-readable `parameters.csv`; a test fails if the ledger and the code defaults disagree |
| **1.3 Fix the three inconsistencies** listed above | Docs agree with the release files; G2 lists vasoconstriction as a candidate |
| **1.4 Small verification additions**: decay to ambient with all sources off (monotone); long-time integration equal to the algebraic steady state; a dimensional check of every source term | Tests added to the suite |
| **1.5 Trajectory validation on the Mathur data**: compare the full time series, not only summary points. Report RMSE, MAE, maximum error, bias, rise and decay rates, and time constants, per subject and climate, with the measurement uncertainty | A table in `verification.md`, regenerated by the release script |
| **1.6 Validation protocol with pre-specified acceptance criteria**: fixed before any new data are seen. For each observable it gives the tolerance, linked to the measurement uncertainty, and the kind of disagreement that would point to a missing mechanism (for example, a systematic error during walking only) rather than to noise or parameter uncertainty | `docs/validation_protocol.md`, versioned and dated |

Maintenance carried over from the previous plan: fix the demo 03 panels; make `train_and_evaluate` and `generate_virtual_cohort` print their metrics. **Done (December 2026):** demo 03 has a real sensor-offset sweep and held-out feature importances, and all examples print their metrics again (output had been removed by a lint pass). Open: demo 04's streaming subject never crosses the 0.5 °C hotspot threshold, so its detection-latency panel has nothing to show.

## Phase 2 (Mar – Jun 2027): physics refinement as tested hypotheses, with uncertainty

**Status:** items 2.1–2.5 were completed in December 2026, ahead of plan. 2.6, the physics paper, is in draft on the sourced basis, with numbers from release v0.4.0. SK1 and SB1 (December 2026) followed up gaps G1 and G2 after the release; both ruled their candidates out.

Each item is a physical hypothesis. It is added as an option, verified against an extended resolved reference, and kept as the default only if it has a source-backed mechanism and improves agreement across studies without breaking another. The parameter ledger is updated for every new parameter.

| Item | Gap addressed | Done when |
|---|---|---|
| **2.1 Anatomical layers**: bone (tibia) core, separate subcutaneous fat, a distal end region | G1(d), G4(b) | **Fat: bounded** ([hypotheses/H2.1_fat_layer.md](hypotheses/H2.1_fat_layer.md)): fixes G4, breaks the walking rises alone; next, fat together with a walking heat path that bypasses it. **Fat node implemented** (opt-in `fat_thickness`; [G4b](hypotheses/G4b_fat_node.md)): on Sherk composition the donning misfit disappears, and the walking rises remain the gap. Verified against a resolved reference after [V1](hypotheses/V1_fat_lumping_error.md), [F1](hypotheses/F1_perfused_fat_ring.md) and [S1](hypotheses/S1_split_fat_node.md): perfused ring with two fat nodes (now the fat-node default), interface within 0.08 °C after 10 min. **Bone: bounded and dropped** ([B1](hypotheses/B1_bone_bound.md)): a central bone core changes no observable by more than 0.025 °C at 707 mm²; the measured residual tibia is 398 mm² (Sherk et al. 2008). Distal end: outside the 1-D model, deferred to Phase 4 data |
| **2.2 Temperature-dependent skin perfusion** (vasoconstriction and vasodilation) with literature thresholds | G2, G4(a) | **Done**: local form rejected (pre-registered; [verification.md](verification.md) §3.1b); reflex form bounded; exercise-driven form (2.2b) bounded with fat, not adopted ([hypotheses/H2.2b_exercise_skin_perfusion.md](hypotheses/H2.2b_exercise_skin_perfusion.md)); re-tested with the fat node in [W1](hypotheses/W1_walking_heat_path.md); on the verified fat node ([RS1](hypotheses/RS1_sourced_rerun.md)) ruled out as the explanation of the Klute walking rise within sourced ranges (W1 D2) |
| **2.3 Centrally driven sweating** (sweat drive from core temperature or activity) | G2(b) | **Done**: ruled out by a bound before implementation ([hypotheses/H2.3_sweat_evaporation.md](hypotheses/H2.3_sweat_evaporation.md)); recomputed after 2.1 on the fat-node configuration: still ruled out (at most 0.028 °C, 3 % of the gap; wrong climate contrast at any liner escape factor) |
| **2.4 Interface friction heat source**, sized from published shear or pistoning data; included only if such data exist | G1(b) | **Bounded, not adopted** ([hypotheses/H2.4_interface_friction.md](hypotheses/H2.4_interface_friction.md)): sized from published shear and slip data (0–55 W/m²) and tested with fat; restores part of the walking rise but closes neither G1 nor G2, and cools the 25 °C recovery. Opt-in `interface_friction_w_m2`, default 0. Re-tested with the fat node in [W1](hypotheses/W1_walking_heat_path.md); on the verified fat node ([RS1](hypotheses/RS1_sourced_rerun.md)), together with 2.2b it improves the fit and G2 but does not reach the Klute walking rise (W1 D2) |
| **2.5 Bayesian calibration and uncertainty propagation**: posterior over the *calibrated* parameters only, with *fixed* parameters held at their literature values; predictions reported with intervals | G5 | **Done** ([bayesian_calibration.md](bayesian_calibration.md)): exact grid posterior over the two calibrated parameters; posterior predictive intervals per observation. Leave-one-study-out covers 8 of 10 on the default basis (missing G2 and G4) and 7 of 10 on the sourced basis; refreshed after S1 ([RS1](hypotheses/RS1_sourced_rerun.md)) |
| **2.6 Physics paper**: the model formulation, verification and lumping analysis (drafts 2 and 3 merged and extended), on the sourced basis | — | Submitted. **Next item** |

## Phase 3 (Jun – Sep 2027): experimental validation

This is the core of "experimentally defensible". The phantom is under the project's control and needs no ethics approval.

| Item | Done when |
|---|---|
| **3.1 Benchtop phantom**: a cylinder with a controlled heat source (resistive core; optionally a water-perfused core as a perfusion analogue), real liners and a socket shell, calibrated thermistors at the interface, and a humidity sensor; run in a room with logged temperature and humidity | Phantom built; heater power, geometry and material properties measured or taken from datasheets |
| **3.2 Independent property measurements**: liner and socket conductivity (or verified literature values, e.g. Klute et al. 2007), sensor calibration against a reference thermometer, and the sensor's own thermal effect | Values entered in the parameter ledger as *measured* |
| **3.3 Blind prediction**: with all phantom parameters fixed beforehand, predict the donning step, heating step ("walk"), and cooling, then compare with measurements using the Phase 1.6 acceptance criteria. No fitting to the phantom data | Validation report: pass or fail per observable, published either way. *Pipeline done ([blind_prediction.md](blind_prediction.md): `amputee-thermal blind freeze` and `blind score`); the prediction itself waits for the phantom (3.1, 3.2).* |
| **3.4 Human data route**: an ethics application and protocol for a small pilot (documented pre-conditioning, interface temperature and humidity, a pre-donning baseline). The gap register is used as a precise measurement request to clinical collaborators | Application submitted; protocol shared |
| **3.5 JOSS submission** (eligible from June 2027) | Submitted |
| **3.6 Web interface for dataset generation** (before 3.5): a browser front end, for users who do not program, on the existing Flask API (`amputee-thermal-web`, which already generates datasets as background jobs, simulates one subject and serves downloads). Planned in three steps: tests for the API, then the pages, then the ready-made datasets. *Done: step 1 (API tests), step 2 (pages, shared dataset spec, zip with metadata), step 3 (ready-made datasets, cached per model version).* | **Forms** for the limb, prosthesis (liner and socket), room, activity timeline, cohort (size, conditions, seed) and sensor model. Input limits and the status tag (*sourced*, *calibrated*, *assumed*) come from the parameter ledger. **Choice of physics basis:** default or sourced. **Preview** before download: a time-series plot of interface, skin and liner temperature for selected subjects, and a feature summary. **Ready-made datasets**, for example condition comparison, liner comparison and cold-room session, cached and pinned to a model version. **Each download is a zip with a metadata file:** model version and commit, preset, seed, every parameter value, the sensor model, the DOI, and a statement that the data are synthetic, from a model with the gaps in [limitations.md](limitations.md) §6. **Guardrails:** caps on cohort size and simulation length, job progress, localhost by default. A dataset made in the browser is identical to one made from the CLI or Python. |

## Phase 4 (Sep – Dec 2027): sensors and ML on validated physics, then v1.0

ML starts from a frozen physics model with a stated, validated error. Literature-fixed parameters stay untouched in ML experiments, so what physics explains and what the data-driven layer adds can be reported separately.

| Item | Done when |
|---|---|
| **4.1 Freeze the physics baseline**: record its out-of-sample error on the phantom and published data | Stated in `verification.md`; physics release v0.4 |
| **4.2 Sensor studies on the validated model**: pre-donning zeroing, placement and observability, sensor thermal effect, motion artefacts and dropouts | Paper draft 4 run; ablation rows added |
| **4.3 ML re-benchmark** (hierarchical classifier, conformal prediction, residual or hybrid models that must beat the physics baseline on held-out conditions) | Reported with leakage-free holdouts |
| **4.4 v1.0.0 release**: stable API, the formulation document and parameter ledger current, full reproduction run | Tagged and archived |

## Publications, in order

| Paper | Based on | When |
|---|---|---|
| Physically justified lumped model of the residual limb–socket system: formulation, verification and lumping error | Phases 1–2 (drafts 2 and 3) | Submit Q2–Q3 2027 |
| Experimental validation on a benchtop phantom (blind prediction) | Phase 3 | Submit Q4 2027 – Q1 2028 |
| What residual-limb skin temperature can identify (Bayesian calibration, gap register) | Phase 2.5 | Q3–Q4 2027 |
| Software paper | JOSS, including the web interface (3.6) | Q3 2027 |
| Sensor realism and leakage in thermal ML; pre-donning zeroing | Drafts 1 and 4, rerun on the validated model | After Phase 3 |

## Risks

- **Phantom resources** (heater, data logger, thermistors, a stable room). Mitigation: a simple resistive phantom first; perfusion analogue only if time allows.
- **A physics addition improves one study and breaks another.** Mitigation: leave-one-study-out and the pre-specified acceptance criteria are part of "done".
- **Parameters with no source.** Mitigation: label them *assumed*, bound them, and show their Sobol importance, so the reader sees which unsourced values matter.
- **A public web interface is misused or costly to host.** Mitigation: localhost by default, with caps on cohort size and run length. Public hosting is a separate decision, with rate limits and a persistent job store.
- **No human data within the year.** Mitigation: the phantom validates the physics that does not depend on physiology. Physiological terms remain explicitly bounded hypotheses until human data exist.
- **Scope.** This is a one-person project. Phases 1 and 3 matter most for the goal. Phase 2 items can be cut to the two with the highest Sobol importance, and Phase 4 can move into 2028.

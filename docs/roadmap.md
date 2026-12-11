# Roadmap: v0.2.0 → v1.0 (December 2026 – December 2027)

This plan follows from what v0.2.0 found. The numerics are verified. The remaining disagreements with data are physics or data gaps, recorded in the [gap register](limitations.md#6-open-validation-gaps-and-candidate-explanations-v020). Under realistic sensors, the ML benchmark sits well above chance but is far from clinically useful: CV accuracy 0.54, accuracy on held-out subjects and climate 0.42, chance 0.25.

The rules from v0.2 still apply:

- one item per commit;
- a change record with reasons;
- tests for every change;
- a metrics snapshot;
- old behaviour kept as an opt-in;
- Scite-verified references;
- gaps tracked as strict expected failures, never tuned away.

Each milestone ends with a release whose numbers are regenerated from a pinned commit by `scripts/reproduce_release.py`.

## Q1 (Dec 2026 – Feb 2027): v0.2.x maintenance and archiving

| Item | Why | Done when |
|---|---|---|
| ~~Zenodo DOI for v0.2.0; DOI badge and `doi:` in `CITATION.cff`~~ Done: [10.5281/zenodo.25097431](https://doi.org/10.5281/zenodo.25097431) | Citable, archived release | DOI resolves; JOSS prerequisites met |
| Fix demo 03 panels (placeholder noise panel, mislabelled feature panel) | Flagged in the P2.5 release run | The figure shows the real sensor model and feature names |
| `train_and_evaluate` and `generate_virtual_cohort` print their metrics | The release run could not check them | Release logs contain the numbers |
| Per-session sensor zeroing (pre-donning baseline) and offset-cancelling features (left–right difference, rate of change) | Per-session offset is the largest sensor error source in the P2.4 ablation | Ablation row E added; strict xfail `cv_beats_permutation` revisited honestly |
| Prepare for JOSS: paper in JOSS format, `CONTRIBUTING.md`, regular small releases | JOSS screens for six months of public, iterative development and for evidence of research use | Paper complete; a steady commit and release history from December 2026 |

## Q2 (Mar – May 2027): v0.3, physics for the gaps

Each item is one hypothesis from the gap register. It is tested against the same data, and it is kept only if it closes a gap without opening another.

| Item | Gap | Done when |
|---|---|---|
| Central sweat drive (core-temperature-coupled sweating, not only local skin temperature) | G2: Mathur 10 °C recovery, −1.69 °C observed vs reach minimum −1.24 °C | G2 xfail passes, or the change record shows it cannot close it |
| Interface friction / shear heat source during gait (hypothesis) | G1: Klute walking rise, 1.9 °C vs 3.1 °C | Same as above; the source term must stay within published friction ranges |
| Bone node and proximal–distal regions (distal cooling) | G1 and G4: Ghoseiri bare limb, 30.8 °C vs 27.7 °C | Regional model verified against an extended FV reference |
| Non-equilibrium start states (documented pre-conditioning) | G2 and G3: Mathur t0 | Start-state choice justified per study |
| Bayesian calibration (posterior over perfusion, sweat and contact parameters) | G5: χ²/dof 3.3; identifiability from the Sobol/reach analysis | Posterior predictive intervals reported per study; leave-one-study-out repeated |

## Q3 (Jun – Aug 2027): data

The model cannot decide gaps G1–G4 with skin temperature alone (see the Sobol/reach analysis). Q3 is about getting the measurements that can.

| Item | Purpose |
|---|---|
| Benchtop phantom: heated perfused cylinder + liner + socket + thermocouples and humidity sensors | Validates conduction, contact and microclimate physics independently of physiology |
| Literature and data search for residual-limb blood flow and interface humidity during walking | Constrains the perfusion contrast (G1) and the sweat model (G2) |
| Ethics application and protocol for a small clinical pilot (wearable interface sensors, documented pre-conditioning, pre-donning baseline) | The first data collected to test this model rather than reused |
| 3-D FE comparison for one geometry | Bounds the error from the 1-D/lumped geometry |
| Submit the JOSS paper (eligible from June 2027, six months after the repository became public on 9 December 2026) | Peer-reviewed software paper; the sensor-ablation preprint serves as evidence of research use |

## Q4 (Sep – Dec 2027): ML under realistic conditions, then v1.0

| Item | Done when |
|---|---|
| Add motion artefacts, contact loss, dropouts and missing data to the sensor model | Ablation rows added; tests for each artefact |
| Re-benchmark the hierarchical classifier and conformal prediction under realistic sensors and leakage-free holdouts | Coverage and accuracy reported on held-out subjects and climates |
| Domain adaptation across climates (the `unseen_climate_shift` xfail) | Strict xfail passes, or the limit is documented |
| Phantom (and pilot, if approved) data used as an external test set | Results in `docs/verification.md` |
| v1.0.0 release: stable API, deprecations removed, full reproduction run | Tagged, archived and announced |

## Publications planned alongside

| Paper | Based on | Target |
|---|---|---|
| Software paper | v0.2.x/v0.3 | JOSS (Q3 2027, after six months of public history) |
| Sensor-realism and leakage ablation in wearable thermal ML | P2.4 ablation A→D | IEEE JBHI or MDPI Sensors (Q1–Q2) |
| Perfused-cylinder core resistance for lumped limb thermal models | P2.3 lumping error and FV reference | Medical Engineering & Physics or J Biomech Eng (Q2) |
| What residual-limb skin temperature can identify: sensitivity, reach and a model–data gap register | P2.2, P2.3 and §6 | Prosthetics and Orthotics International or Med Eng Phys (Q3) |
| Pre-donning zeroing as a low-cost fix for sensor offset | Q1 item | Short paper or conference (Q2–Q3) |

## Risks

- **No new data.** Q2 hypotheses would stay untestable. Mitigation: the phantom (Q3) needs no ethics approval.
- **A physics addition fits one study but breaks another.** Mitigation: leave-one-study-out is part of the definition of done.
- **Scope.** This is a one-person project. The Q1 and Q2 items come first; Q3 and Q4 can slip into 2028 without hurting what is already released.

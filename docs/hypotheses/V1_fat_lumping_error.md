# V1: lumping error of the fat node against a resolved reference (pre-registration)

**Pre-registered 2026-12-14, before any run.**

**Why.** The fat node of G4b was checked for conservation, for its thin-fat limit and for ordering (`tests/test_fat_node.py`). It was not checked against a resolved model, because the finite-volume reference (`validation/reference_fd.py`) had no fat layer. G4b, G4c, W1, the H2.3 recompute and the Bayesian refresh all rely on the fat node. A verified-model claim for the sourced configuration therefore needs the lumping error of the fat node to be measured, in the same way P2.3 measured it for the muscle core.

## Change to the reference (off by default)

- **A fat layer between muscle and skin.** It has as many cells as `FDGrid.fat` (default 12) when `fat_thickness` > 0, and none otherwise. It uses the same physics as the lumped fat node:
  - IT'IS fat properties;
  - basal heat `q_basal_fat_vol`;
  - resting perfusion `perfusion_fat × perfusion_scale` at the arterial temperature, with no hyperaemia.
- **Arterial temperature now receives the time,** so the A1 option (cold-room arterial inflow) acts in the reference as it does in the lumped model.
- **Exercise skin perfusion (H2.2b) acts on the skin cells,** as in the lumped model.
- **Defaults do not change.** With A1 off (k = 0) and E = 1, both additions do nothing.
- **Friction (H2.4) stays out of the reference** and raises NotImplementedError. The lumped model puts friction heat into the liner's inner node, but the physical slip is at the liner–socket boundary. Where to deposit it in a resolved model is a modelling question of its own.

**Checks on the extended reference** (tests, before the comparison):
- without fat, the results are identical to the previous reference;
- second-order grid convergence with fat;
- in pure conduction with fat, the steady state agrees with the lumped network to a few mK (the network is exact in that case);
- the steady-state energy balance holds with fat.

## Comparison

`scripts/lumping_error_report.py` gains a sourced set of 18 cases, alongside the existing uniform and perfused sets:
- **Protocol:** Klute (60 min rest, 30 min walk, 60 min rest), for 3 liners, 3 ambients (10, 23, 30 °C) and both start states.
- **Geometry:** G4c sourced (Sherk composition, muscle 29.0 mm, fat 13.5 mm, skin 2.5 mm, cylinder).
- **Parameters:** dermis heat 1827 W/m³, perfusion_scale 0.7, hyperemia_factor 8 (the G4c fit), A1 central with pre-session room 23 °C, E = 1.
- **Grid:** scale 2.

**Estimate.** Fat diffusivity is 0.211/(911 × 2348) ≈ 9.9e-8 m²/s. Over 13.5 mm the diffusion time t²/α is about 31 min, as long as the walk. A single fat node therefore cannot follow the walking transient as well as the perfused muscle core does (P2.3: ≤ 0.03 °C).

**Predictions**
- **P1.** The worst walking-response error in the 18 cases is between 0.03 and 0.15 °C.
- **P2.** The worst error after the first 10 min is at most 0.30 °C.
- **P3.** The donning-start error in the first minutes is larger than without fat (P2.3: 1.16 °C). Cold fat starting from the bare-limb state is a slow layer.

**Decision rules**
- **D1.** If the walking error is ≤ 0.10 °C and the error after 10 min is ≤ 0.20 °C, the single fat node is verified for these observables. The paper can claim a verified lumped model for the sourced configuration, with the measured bounds.
- **D2.** Otherwise the single fat node is not accurate enough. Two options follow, and the owner chooses between them:
  - split the fat into two nodes (a model change with its own pre-registration);
  - report the measured lumping error as an uncertainty on the sourced-configuration results, and check that it is small against the observation SDs (0.5–1.2 °C).

## Result (2026-12-14)

`scripts/lumping_error_report.py --json docs/changes/metrics/v1_fat_lumping.json`. Reference checks pass: `tests/test_reference_fd.py`, 21 tests. Without fat, the reference reproduces the previous results exactly (largest difference 0.0 °C on a 4-case baseline).

**First run: a start-state mismatch, found and fixed.** The first run gave errors up to 7.6 °C, which grew with the difference between the session and pre-session rooms. The reference had never implemented the G3 convention: when `pre_ambient_c` is set, the initial state is computed in the pre-session room. It started a 10 °C session from a 10 °C steady state, while the lumped model started from 23 °C. The reference now follows the lumped convention (`initial_state`, with the test `test_warm_start_uses_the_pre_session_room`). The numbers below are from the corrected run. The defect was in the reference setup, not in the lumping, and it did not affect earlier results, because the reference had not been run with a warm start before.

| Set (18 cases each) | Walking-response error (reference − lumped) | Max error after 10 min | Max error overall |
|---|---|---|---|
| Uniform core, no fat (re-run) | 0.18 to 0.68 °C | 0.91 °C | 0.96 °C |
| Perfused core, no fat (re-run; P2.3) | −0.03 to 0.00 °C | 0.16 °C | 1.16 °C |
| **Sourced, with fat node** | **0.01 to 0.14 °C** | **0.74 °C** | 0.74 °C |

- **The no-fat sets are unchanged.** The perfused-core lumping error is the same as in P2.3. Levels differ by up to 0.22 °C because later default changes (O3) apply to both models.
- **The sourced errors depend on the room.** After 10 min, the error is 0.62–0.74 °C at 10 °C, 0.32–0.44 °C at 23 °C and 0.22–0.36 °C at 30 °C. It is almost the same from both start states, so it is a level offset, not a slow transient. The lumped interface is colder than the reference.

**Predictions:** P1 confirmed; P2 and P3 not confirmed.
- **P1 confirmed.** The worst walking-response error is 0.14 °C.
- **P2 not confirmed.** The error after 10 min is 0.74 °C.
- **P3 not confirmed.** The largest error is 0.74 °C, below the 1.16 °C donning transient without fat.

**Decision: D2.** The single fat node is not accurate enough for a verified-model claim on the sourced configuration.

### Diagnostic (after the result, not pre-registered)

The size of the offset pointed to perfusion inside the fat. The Pennes penetration length in fat is √(k / ω_f ρ_b c_b) ≈ 12.6 mm, at perfusion 0.7 × 4.97e-4 s⁻¹. That is about the fat thickness of 13.5 mm, so the temperature profile in the fat is not the logarithmic profile that the half-annulus resistances assume. Steady-state error at the interface (lumped − reference, grid scale 4, A1 off):

| Room | As sourced | Fat unperfused | Fat unperfused, no heat |
|---|---|---|---|
| 23 °C | −0.33 °C | −0.015 °C | −0.006 °C |
| 10 °C | −0.69 °C | −0.028 °C | −0.019 °C |

Without fat perfusion, the error falls to the conduction-only level. **The cause is the conduction-only fat resistance.** This is the same mechanism P2.3 found for the muscle core, where a uniform-generation resistance was replaced by the exact perfused-cylinder (Bessel) value.

### Consequences

- **Earlier sourced-configuration results carry a lumping bias.** In the sourced configuration, the lumped interface runs 0.3–0.7 °C colder than the resolved model. G4b, G4c, W1, the H2.3 recompute and the Bayesian set-ups C and D used the single fat node. Their conclusions should be re-checked once the fat node is corrected. This test did not cover the bare-limb state, so the direction of the effect on G4 is not established here.
- **A third option, beyond the two pre-registered in D2.** The diagnostic suggests replacing the fat ring's half-annulus resistances with the exact perfused-annulus solution (modified Bessel functions I₀ and K₀), as P2.3 did for the core. This option emerged after the result. It would be a model change with its own pre-registration, which the owner decides on. The other two options remain: splitting the fat into two nodes, or reporting the error as an uncertainty. The offset (up to 0.74 °C) is comparable to the observation SDs (0.5–1.2 °C), so reporting it as an uncertainty is the weakest of the three.
- **No default changes.** The fat node is opt-in.

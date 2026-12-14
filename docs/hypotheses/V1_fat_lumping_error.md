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

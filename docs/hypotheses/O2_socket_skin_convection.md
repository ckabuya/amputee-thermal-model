# O2: separate convection coefficients for the socket and the exposed skin (pre-registration)

**Pre-registered 2026-12-13, before any run.** It follows [O1](O1_outer_convection.md).

## Why

In O1 the sourced still-air coefficient (`h_base` = 3.4 W/m²K) halved the Mathur 10 °C liner misfit (3.04 → 1.77 °C) but was not proposed as default. Under the warm start, the per-observation z-scores at `h_base` 6 and 3.4 (from `docs/changes/metrics/o1_outer_convection.json`) show the cause:

| Observation | z at 6.0 | z at 3.4 |
|---|---|---|
| Ghoseiri bare limb | +1.12 | **+2.03** |
| Klute end of initial rest | −1.07 | −0.76 |
| Peery initial-rest change | +0.24 | +0.03 |
| Mathur 10 °C walk change | −0.40 | −0.20 |
| other six | change ≤ 0.14 | |

Almost all of O1's loss in χ²/dof came from one observation: the Ghoseiri bare limb, where the coefficient acts on exposed skin and not on a socket. The model uses one coefficient (`h_base`) for two different surfaces:
- a hard socket in the Mathur chamber, which had zero wind velocity (Mathur et al. 2016);
- bare skin in a room where Ghoseiri et al. 2021 report no air speed.

## Change (opt-in, off by default)

New parameter `h_socket_base` (W/m²K, default `None`, meaning use `h_base`). It sets the convection coefficient at rest for the socket outer surface only. It is scaled by `h_walk_scale` while walking, as `h_base` is. Exposed skin, and the liner's inner face when doffed, keep `h_base`. Radiation is unchanged.

Places that use it: the socket-to-ambient loss in the ODE (`ambient_heat_loss`, including the doffed socket), the linearised network (`analysis._ambient_conductance`) and the socket surface in the layer time-constant analysis. Legacy doffed mode (`legacy_doffed`) is left unchanged. The vapour escape conductance stays on `h_base`.

## Scenario (values fixed before the run)

- `h_socket_base` = **3.4** (de Dear et al. 1997, standing manikin in still air; Churchill–Chu for a vertical 0.14 m surface gives 3.3–4.6, see O1).
- `h_base` (skin) stays at the default **6.0**. This value is **not sourced**. With the de Dear forced-convection relation already in the ledger (h_c = 10.3 v^0.6), 6 W/m²K corresponds to an air speed of about 0.4 m/s. That is a higher air speed than a still room, so the skin value remains an open question. It is not tuned here.
- Warm start (23 °C, G3) is the primary case, and the equilibrium start is reported too. perfusion_scale and hyperemia_factor are refitted, and LOSO is run for the warm start. The liner sensor is compared at the liner–socket interface.

## Predictions (warm start)

- **P1.** The 10 °C liner sensor RMSE is between 1.6 and 2.0 °C, close to O1's 1.77. The Mathur sessions never expose the skin, so the skin coefficient does not affect them.
- **P2.** The Ghoseiri bare limb returns to within 0.25 °C of the `h_base` = 6 value (28.63 °C), so |z| ≤ 1.4.
- **P3.** χ²/dof is below 1.39 and LOSO Σz² is below 15.8 (the `h_base` = 6 values). The socket-side gains seen in O1 (Klute rest, Peery rest) are kept, and the Ghoseiri loss is removed.

## Criteria for proposing `h_socket_base` = 3.4 as default (all required)

- **C1.** The 10 °C liner sensor RMSE (warm start) improves by at least 0.5 °C compared with 3.04.
- **C2.** χ²/dof and LOSO Σz² (warm start) are no more than 10 % worse than 1.39 and 15.8.
- **C3.** No observation's |z| increases by more than 0.5 (warm start, compared with `h_base` = 6).
- **C4.** With the equilibrium start (the current default), χ²/dof is no more than 10 % worse than 3.22.

If all four pass, the result is a proposal. Changing the default is the owner's decision, because it moves every reference output.

## Result (2026-12-13)

`scripts/o2_socket_skin_convection.py` writes `docs/changes/metrics/o2_socket_skin_convection.json`.

**Warm start (primary):**

| Case | χ²/dof | LOSO Σz² | Liner sensor 10 °C (0/10/20/35 min) | RMSE 10 / 25 °C | Bare limb (meas 27.70) | 10 °C final rest (meas −1.69) | Klute walk (meas 3.10) |
|---|---|---|---|---|---|---|---|
| **Measured** | | | **29.9 / 27.6 / 26.6 / 25.3** | | | | |
| One coefficient (6) | 1.39 | 15.8 | 28.1 / 24.5 / 22.3 / 23.0 | 3.04 / 0.78 | 28.63 | −0.43 | 3.03 |
| Split (socket 3.4, skin 6) | 1.50 | 17.4 | 28.7 / 25.7 / 23.9 / 24.4 | 1.79 / 0.50 | 28.63 | −0.39 | 3.10 |
| O1 for reference (both 3.4) | 1.75 | 20.0 | 28.7 / 25.7 / 23.9 / 24.4 | 1.77 / 0.49 | 29.39 | −0.39 | 3.01 |

In both warm-start fits, perfusion_scale is at its lower bound (0.3), as in O1.

**Changes in |z|, split compared with one coefficient (warm start):**

| Observation | Change in \|z\| |
|---|---|
| Klute recovery | +0.31 |
| Peery walk | +0.12 |
| Mathur 10 °C recovery | +0.09 |
| Mathur 25 °C walk | +0.12 |
| Klute end of rest | −0.14 |
| Klute walk | −0.07 |
| Mathur 10 °C walk | −0.15 |
| Ghoseiri | 0 |

**Equilibrium start:** χ²/dof is 3.22 with one coefficient and 3.19 with the split. The liner RMSE at 10 °C is 6.48 and 5.20.

**Predictions:**

- **P1 confirmed.** The liner RMSE at 10 °C is 1.79 °C, within 1.6–2.0.
- **P2 confirmed.** The bare limb is 28.63 °C with |z| 1.12, unchanged. The Ghoseiri observable is a bare-limb steady state and has no socket in it.
- **P3 not confirmed.** χ²/dof rose 8 % (1.39 → 1.50) and LOSO Σz² rose 10 % (15.8 → 17.4). The prediction expected both to fall. It came from O1's z-scores read one observation at a time. That reading missed the small losses spread over several walking and recovery observations, which add up to about 0.9 in Σz². The lower socket loss warms the prosthesis, and the refit lowers hyperemia slightly (7.56 → 7.44).

**Criteria:**

- **C1 passed.** The liner RMSE improves by 1.25 °C.
- **C2 passed, narrowly.** χ²/dof is +8.1 % and LOSO Σz² +9.8 %, against a limit of 10 %.
- **C3 passed.** The largest increase in |z| is +0.32 (Klute recovery).
- **C4 passed.** With the equilibrium start, χ²/dof is 3.19 against 3.22.

**Decision by rule: proposed for default, owner's decision.** `h_socket_base` = 3.4 meets all four pre-registered criteria. The default is **not changed in this PR**, because a change of default moves every reference output and is the owner's decision.

## What it means

- **The conflict from O1 is resolved structurally.** The socket gets its sourced still-air coefficient, and the liner misfit at 10 °C falls from 3.04 to 1.79 °C. The bare limb is untouched (G4 stays at |z| 1.12, against 2.03 in O1).
- **The overall fit is slightly worse,** not better as predicted. So the sourced socket coefficient costs a little elsewhere, and C2 passed only just. This is a weak pass: the evidence for the split is the liner sensor trajectory, not the summary statistics.
- **The skin coefficient remains unsourced.** At 6 W/m²K it corresponds to about 0.4 m/s of air movement, which is more than a still room. Sourcing it needs Ghoseiri's room air speed, which is not reported.
- **It applies to all studies.** The split applies 3.4 at the socket in the Klute and Peery rooms too. Neither study reports air speed, so those sockets may not have been in still air.
- **The liner remains too cold.** At 20 min it is 23.9 °C against 26.6 °C measured. The remaining candidates are unchanged: socket emissivity (assumed), a warmer pre-session state and the chamber wall temperature.

## Adoption (O3, 2026-12-13)

The owner adopted `h_socket_base` = 3.4 as the default after this result. `h_socket_base = None` restores the earlier behaviour, in which the socket follows `h_base`. Before and after snapshots, from the same scripts, are in `docs/changes/metrics/o3_socket_default/`.

**Calibration (equilibrium start, the default):**

| | Before | After |
|---|---|---|
| χ²/dof, two-parameter fit | 3.22 | 3.19 |
| LOSO Σz² | 46.8 | 44.9 |
| χ² at uncalibrated defaults | 33.5 | 34.1 |

**Reference outputs, uncalibrated defaults (`scripts/physics_baseline.py`):**

| | Before | After |
|---|---|---|
| Skin, rest at 10 °C | 29.76 °C | 30.40 °C |
| Skin, rest at 25 °C | 33.00 °C | 33.25 °C |
| Socket at 10 min, 10 °C | 22.26 °C | 23.77 °C |
| Mathur benchmark RMSE excluding the initial point, 10 °C S1 | 1.34 | 1.13 |
| Same, 10 °C S2 | 4.21 | 3.65 |
| Same, 25 °C S2 | 1.73 | 1.52 |
| Same, 25 °C S1 | 2.85 | **3.12** (worse) |
| Klute benchmark walk rise | 2.04 °C | 2.12 °C |
| Combined surface coefficient (convection + radiation) | 11.3 W/m²K | 8.7 W/m²K |
| Slowest network time constant | 4.0 h | 4.6 h |

**Tests:**

- Two published-protocol checks at the uncalibrated defaults now fail and are marked strict `xfail`, with their reasons:
  - The Klute end of rest is 32.08 °C against 31.0 ± 1.0 °C. It was 31.82 °C before. The Klute walk and recovery checks are kept as a separate passing test.
  - The Klute sweat mass is 1.99 g against 0.97 ± 0.75 g (Klute 2016).
- Four verification tests keep `h_socket_base = None`, with the reason stated in each. They check the solver, not convection:
  - The algebraic steady state holds sweat at zero, and with the new default the skin crosses sweat onset in two of their cases (walking at 10 °C, rest at 25 °C).
  - The lumped-versus-resolved steady-state tolerance was set for the earlier default. The error with 3.4 is 0.011 K against a 0.01 K limit.
- The dimensional check of the ambient term now uses the socket coefficient.

**Sensitivity:** `h_socket_base` is a new sensitivity factor (3.0–12.0 W/m²K, from still air to moving indoor air). `h_base` now covers exposed skin only. The published sensitivity indices (v0.3.0) were computed with one coefficient and will change at the next release.

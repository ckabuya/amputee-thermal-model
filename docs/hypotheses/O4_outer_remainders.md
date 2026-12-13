# O4: bounds on the remaining outer-surface candidates for the Mathur liner misfit (pre-registration)

**Pre-registered 2026-12-13, before any run.** It follows [O1](O1_outer_convection.md), [O2](O2_socket_skin_convection.md) and the O3 default (`h_socket_base` = 3.4).

## Starting point

With the warm start (23 °C) and the current defaults, the 10 °C liner sensor RMSE is 1.79 °C (O2). The phase-by-phase changes of the liner sensor (°C, mean of the two subjects):

| | 0 → 10 min rest | 10 → 20 min walk | 20 → 35 min rest |
|---|---|---|---|
| Measured | −2.3 | −1.0 | −1.3 |
| Model | −3.0 | −1.8 | +0.5 |

This is a bounds study. Nothing is adopted here. A candidate that can close the gap within its range gets its own pre-registered test.

## Candidates and ranges (fixed before the run)

1. **Socket emissivity** (`emissivity`, default 0.88, assumed). Sourced range **0.81–0.97**:
   - polypropylene, total hemispherical, 60–150 °C: about 0.83 (Davesne 2020, PhD thesis, Université de Lille, Figure 85);
   - polyamide 6 at room temperature: 0.95–0.96 (same thesis, Figure 68);
   - polypropylene film, 4–15 µm: 0.81 (Low et al. 2024, Molecules 29:4798, doi:10.3390/molecules29204798);
   - bulk plastics, including epoxy and acrylic: 0.96–0.97 (Fluke Process Instruments, Modline 4 manual, Rev. S 2019, Table 6.11, which is narrow band, 3.4 µm).

   Mathur's sockets are one thermoset (laminated resin) and one thermoplastic, so the range spans both.
2. **Wall (mean radiant) temperature.** The model takes it equal to the air temperature. A new opt-in parameter `radiant_offset_c` (mean radiant minus air temperature, K, default 0) is applied in the Mathur sessions only. Values **+2 and +5 K** are **assumed**: Mathur reports no wall temperature, and a chamber cooled to 10 °C may have walls slightly warmer than its air.
3. **A warmer pre-session state.** `pre_ambient_c` **25 and 28 °C**, against 23 °C. The model cannot start from a pre-session walk, so 28 °C is a **proxy** for a limb and prosthesis that arrive warmer than a 23 °C equilibrium.
4. **Walking convection at the socket** (`h_walk_scale`, default 2, assumed; the ledger says "not yet mapped to gait"). Values **1.5 and 1.0**. **Added at pre-registration** because of the walk and post-walk rows in the table above. On a treadmill, the shank moves through air only by swing, so there is no forward walking speed. `h_walk_scale` also scales the exposed-skin coefficient, but no study has exposed skin while walking.
5. **Joint bound:** all four at their most favourable ends together: ε 0.81, +5 K, `pre_ambient_c` 28, `h_walk_scale` 1.0.

In every case, perfusion_scale and hyperemia_factor are refitted with the warm start. The liner sensor is read at the liner–socket interface.

## Predictions

- **P1.** Emissivity across 0.81–0.97 changes the liner RMSE by no more than 0.3 °C.
- **P2.** A +5 K wall offset improves the liner RMSE, but it stays above 1.0 °C.
- **P3.** `pre_ambient_c` 28 raises the liner at t0 towards the measured 29.9 °C, but it makes the 0 → 10 min drop larger and improves the RMSE by less than 0.5 °C.
- **P4.** `h_walk_scale` 1.0 makes the walking-phase drop and the post-walk rise both smaller (closer to measured), and improves the RMSE more than any of candidates 1–3. The RMSE still stays above 1.0 °C.
- **P5.** The joint bound brings the RMSE to between 0.7 and 1.3 °C.

## Criteria

- **C1, per candidate.** A candidate is **worth a dedicated test** if, within its range, the 10 °C liner RMSE is at most 1.0 °C (the O-level tolerance) and χ²/dof is no more than 10 % worse than the baseline.
- **C2, joint.** If the joint bound does not reach 1.0 °C, the outer-surface candidates together cannot explain the misfit. The remaining cause is then inside: the limb, or the skin–liner and liner–socket contact.

## Result (2026-12-13)

`scripts/o4_outer_remainders.py` writes `docs/changes/metrics/o4_outer_remainders.json`. Each scenario is a two-parameter refit with the warm start.

| Scenario | χ²/dof | Liner RMSE 10 °C | Liner RMSE 25 °C | Liner 10 °C (0/10/20/35 min) | Phase changes (rest / walk / rest) |
|---|---|---|---|---|---|
| **Measured** | | | | **29.9 / 27.6 / 26.6 / 25.3** | **−2.27 / −1.03 / −1.23** |
| Baseline | 1.50 | 1.79 | 0.50 | 28.7 / 25.7 / 23.9 / 24.4 | −2.99 / −1.80 / +0.49 |
| Emissivity 0.81 | 1.54 | 1.61 | 0.51 | 28.8 / 25.9 / 24.1 / 24.6 | −2.89 / −1.82 / +0.53 |
| Emissivity 0.97 | 1.46 | 2.02 | 0.52 | 28.6 / 25.4 / 23.7 / 24.1 | −3.12 / −1.78 / +0.46 |
| Walls +2 K | 1.52 | 1.26 | 0.80 | 29.4 / 26.3 / 24.5 / 25.0 | −3.02 / −1.89 / +0.51 |
| Walls +5 K | 1.57 | **0.74** | 1.68 | 30.4 / 27.3 / 25.3 / 25.8 | −3.07 / −2.02 / +0.53 |
| Pre-session 25 °C | 1.48 | 1.33 | 0.96 | 29.8 / 26.3 / 24.3 / 24.7 | −3.47 / −2.03 / +0.37 |
| Pre-session 28 °C | 1.60 | 1.18 | 1.92 | 31.5 / 27.3 / 24.9 / 25.1 | −4.19 / −2.39 / +0.16 |
| h_walk_scale 1.5 | 1.43 | 1.62 | 0.47 | 28.7 / 25.7 / 24.4 / 24.5 | −2.99 / −1.33 / +0.11 |
| h_walk_scale 1.0 | **1.36** | 1.44 | 0.44 | 28.7 / 25.7 / 24.9 / 24.6 | −2.99 / **−0.81 / −0.32** |
| Joint | 1.56 | 2.10 | 3.49 | 33.2 / 29.1 / 27.7 / 27.0 | −4.15 / −1.35 / −0.79 |

In every refit, perfusion_scale is at its lower bound (0.3). The pre-session 28 °C fit also puts hyperemia_factor at its bound. The largest |z| is the Mathur 10 °C skin recovery (G2) in every scenario except the joint one: 1.9–2.6.

**Predictions:**

- **P1 confirmed.** Emissivity changes the RMSE by −0.18 at 0.81 and +0.23 at 0.97, each within 0.3.
- **P2 not confirmed.** A +5 K wall offset brings the RMSE to 0.74 °C, below 1.0. It does so by **raising the level**: the phase changes stay as they were (−3.07 / −2.02 / +0.53). The 25 °C liner RMSE rises from 0.50 to 1.68, because the offset was applied to both Mathur chambers, as pre-registered.
- **P3 partly confirmed.** At 28 °C the liner at t0 overshoots (31.5 against 29.9), and the 0 → 10 min drop grows (−4.19). The RMSE improves by 0.61 °C, more than the predicted 0.5.
- **P4 partly confirmed.** At `h_walk_scale` 1.0 the walking-phase change becomes −0.81 (measured −1.03), and the post-walk change goes from +0.49 to −0.32 (measured −1.23). The RMSE stays above 1.0 (1.44), and χ²/dof is the best of all scenarios (1.36). The prediction that it would improve the RMSE most was wrong: the wall offset and the warmer pre-session state improve it more, by raising the level.
- **P5 not confirmed.** The joint RMSE is 2.10, outside 0.7–1.3. The level-raising candidates add up and **overshoot** (33.2 °C at t0).

**Criteria:**

- **C1, per candidate:**
  - Emissivity fails (best 1.61).
  - Walls +5 K **passes**: RMSE 0.74, χ²/dof +4.7 %.
  - Pre-session fails (best 1.18).
  - h_walk_scale fails (best 1.44).
- **C2, joint:** the joint bound did not reach 1.0. **The pre-registered conclusion does not follow, and is not drawn.** C2 assumed that the most favourable end of each candidate, combined, gives the best case. They overshoot instead: a single candidate (walls +5 K) reached 0.74. The joint bound was mis-specified.

## What it means

- **The misfit has two parts, and no single outer candidate fixes both.**
  - **Level.** The model prosthesis sits 1–3 °C too cold. Warmer walls or a warmer arrival can lift it, but neither value is sourced: Mathur reports neither wall temperature nor pre-session conditions. The +5 K wall that passes C1 is an assumed value, and it worsens the 25 °C session.
  - **Shape.** In the walking and post-walk phases, the model socket cools too fast during walking and then warms afterwards, while the measured one keeps cooling. Only `h_walk_scale` changes the shape, and at 1.0 it gives the best overall fit. That is a physical hint: on a treadmill, the socket moves through still air only by leg swing.
- **Not fixed by any candidate:**
  - the 0 → 10 min resting drop (model −2.9 to −4.2, measured −2.3);
  - the post-walk change (best −0.32 against −1.23);
  - the Mathur 10 °C skin recovery (G2, |z| about 2.5).
- **Emissivity is ruled out** as a main cause. Its whole sourced range moves the RMSE by 0.4 °C.
- **Next, by rule.**
  - **Walls.** The wall offset passed C1, so it is worth a dedicated test. But that test needs a reported chamber wall temperature, and Mathur's thesis (section 3.2) gives only "a climate-controlled chamber with zero wind velocity and 40% humidity level". Without a source, the offset stays an assumed sensitivity, not a candidate for adoption.
  - **Walking convection.** `h_walk_scale` did not pass C1, but it is the only candidate that corrects the shape. It can be mapped to gait from data instead of being fitted. Mathur's thesis records the shank angle of subject 2 during the same treadmill walks with an IMU on the shank (section 3.3, Figures 3.6–3.10). The shank's swing speed through still air, together with a forced-convection correlation, gives a sourced walking coefficient for the socket.

## Source audit (2026-12-14)

The emissivity sources were re-read against the page images. Two entries above are wrong; the values listed are kept as pre-registered, and the corrections are recorded here.

- **Davesne 2020.** The ~0.83 for polypropylene is from Figure 85, measured at **60–150 °C**. At room temperature (Figure 84, integrating sphere), uncoated polypropylene is **0.957**. Polyamide 6 at 0.95–0.96 (Figure 68) is correct.
- **Fluke Modline 4 manual.** Table 6.11 (3.36–3.50 µm) gives **0.97** for every plastic listed, not 0.96–0.97. The manual also has an 8–14 µm table (Table 6.1), the band that matters for radiation near room temperature. It gives plastics **0.92–0.96**: epoxy 0.95, acrylic 0.95, polypropylene 0.96, nylon 0.96.
- **Low et al. 2024.** The 0.81 for blank polypropylene is correct (Figure 2). It is a **0.5 mm** hot-pressed film. The methods give the band as 4–15 µm and the figure caption as 5–14 µm.

**Consequence.** For thick socket plastics at room temperature the sources agree on **0.92–0.97 (central about 0.95)**. The model default of 0.88 lies below them, and the low end of the pre-registered range (0.81–0.83) comes from a thin film and from hot samples. The O4 result is unchanged: across 0.81–0.97 emissivity moves the liner RMSE by 0.4 °C, so it is still ruled out as a main cause. Within the narrower room-temperature range, going from 0.88 to 0.97 made the 10 °C liner RMSE worse (1.79 → 2.02, with χ²/dof 1.50 → 1.46). The ledger now records 0.95 (0.81–0.97). Whether to change the default is a separate, pre-registered question for the owner.

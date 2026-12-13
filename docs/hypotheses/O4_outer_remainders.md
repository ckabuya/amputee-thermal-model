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

## Result

To be added after the run.

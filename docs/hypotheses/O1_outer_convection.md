# O1: sourced still-air convection at the socket surface (pre-registration)

**Pre-registered 2026-12-13, before any run.** It follows the [G3 correction](G3_warm_start.md#correction-liner-sensor-location) and the [P1 time-constant check](P1_prosthesis_time_constant.md). P1 ruled out the liner and socket materials and the lumping, so the outer heat loss is what remains.

## Hypothesis

The model's convection coefficient at rest, `h_base` = 6 W/m²K, is too high for a still chamber. It roughly doubles while walking (`h_walk_scale` = 2). Radiation, with emissivity 0.88, is modelled separately and exactly. The socket therefore loses heat too easily, and the prosthesis cools too fast at 10 °C.

## Evidence

- **de Dear et al. 1997** (Int J Biometeorol, doi:10.1007/s004840050035, already in the ledger): whole-body natural convection on a thermal manikin in still air is **3.3 W/m²K seated and 3.4 standing**. The ledger notes that the default is about 1.8 times higher. `h_base` was set by a single early fit, not from a source.
- **Natural convection on a vertical cylinder** (Churchill–Chu correlation for a vertical surface, standard textbook form) is computed in the evaluation script for a 0.14 m socket (the model length), air at 10 and 25 °C and surface–air differences of 5–15 K. The values are reported in the result.
- Mathur's chamber had **zero wind velocity** (Mathur et al. 2016).

## Scenarios

- `h_base` = **6.0** (current), **4.0** (round value for vertical-cylinder natural convection) and **3.4** (de Dear, standing).
- Each value is combined with the equilibrium start and the G3 warm start from 23 °C.
- perfusion_scale and hyperemia_factor are refitted in every case. LOSO is run for the warm-start cases.
- `h_walk_scale` stays at 2. The liner sensor is compared at the liner–socket interface.

## Predictions

- **P1.** With the warm start, the 10 °C liner sensor RMSE decreases as `h_base` falls, but stays above 1.0 °C: between 1.5 and 2.7 °C at `h_base` = 3.4 (3.04 °C at 6). Total surface loss falls by only about 20–25 %, because radiation (about 5 W/m²K) is unchanged.
- **P2.** The Ghoseiri bare limb gets **warmer** after recalibration (worse for G4) by at least 0.3 °C at `h_base` = 3.4. The same coefficient cools the exposed limb.
- **P3.** The 10 °C final-rest change becomes less negative (worse for G2). Less outer loss means less cooling.

## Criteria for proposing the sourced value as default (all required, warm start, `h_base` = 3.4)

- **C1.** The 10 °C liner sensor RMSE improves by at least 0.5 °C compared with `h_base` = 6.
- **C2.** χ²/dof and LOSO Σz² are no more than 10 % worse than at `h_base` = 6 (1.39 and 15.8).
- **C3.** No observation's |z| increases by more than 0.5.

Whatever the outcome, the ledger should record that the default is not the sourced value. A change of default is the owner's decision.

## Result (2026-12-13)

`scripts/o1_outer_convection.py` writes `docs/changes/metrics/o1_outer_convection.json`.

**Churchill–Chu, vertical 0.14 m surface.** 3.39 / 4.08 / 4.55 W/m²K at 10 °C air and 3.33 / 4.00 / 4.46 at 25 °C air, for surface–air differences of 5 / 10 / 15 K. This agrees with de Dear (3.3–3.4). The default of 6 is above every value.

**Warm start (primary):**

| h_base | χ²/dof | LOSO Σz² | Liner sensor 10 °C (0/10/20/35 min) | RMSE 10 / 25 °C | Bare limb (meas 27.70) | 10 °C final rest (meas −1.69) | Klute walk (meas 3.10) |
|---|---|---|---|---|---|---|---|
| **Measured** | | | **29.9 / 27.6 / 26.6 / 25.3** | | | | |
| 6.0 | 1.39 | 15.8 | 28.1 / 24.5 / 22.3 / 23.0 | 3.04 / 0.78 | 28.63 | −0.43 | 3.03 |
| 4.0 | 1.63 | 18.6 | 28.5 / 25.4 / 23.5 / 24.1 | 2.10 / 0.52 | 29.19 | −0.40 | 3.01 |
| 3.4 | 1.75 | 20.0 | 28.7 / 25.7 / 23.9 / 24.4 | 1.77 / 0.49 | 29.39 | −0.39 | 3.01 |

**Equilibrium start:**

| h_base | χ²/dof | Liner RMSE 10 / 25 °C | Bare limb | 10 °C final rest |
|---|---|---|---|---|
| 6.0 | 3.22 | 6.48 / 0.89 | 29.18 | +0.37 |
| 4.0 | 3.46 | 5.91 / 0.97 | 29.41 | +0.41 |
| 3.4 | 3.56 | 5.72 / 1.01 | 29.47 | +0.42 |

**Predictions:**

- **P1 confirmed.** The liner RMSE at 10 °C is 1.77 °C at h_base = 3.4, within the predicted 1.5–2.7 and still above 1.0.
- **P2 confirmed.** The bare limb is 0.76 °C warmer after refit (28.63 → 29.39).
- **P3 confirmed in direction.** The 10 °C final rest moves −0.43 → −0.39 °C, a negligible change.

**Criteria at h_base = 3.4, warm start:**

- **C1 passed.** The liner RMSE improves by 1.27 °C.
- **C2 failed.** χ²/dof is +26 % and LOSO Σz² +27 %.
- **C3 failed.** The Ghoseiri |z| grows from 1.12 to 2.03.

**Decision: the sourced value is not proposed as default.** The ledger records that the default (6) is 1.5–1.8 times the sourced still-air values.

## What it means

- Sourced still-air convection **halves the liner misfit** at 10 °C (3.04 → 1.77 °C). So the socket-to-air coefficient is part of the fast prosthesis cooling.
- It is **not all of it**. At 3.4 the model's outer prosthesis still cools from 28.7 to 23.9 °C in 20 min, against 29.9 to 26.6 °C measured.
- It also exposes a **direct conflict**. The same coefficient cools the bare limb in Ghoseiri's 23 °C room, and the bare limb is already too warm (G4). The prosthesis needs **less** surface loss than the default, and the bare limb needs **more**. A single coefficient for both surfaces cannot serve both.
- Physically they differ. A bare seated limb in a room has an exposed skin surface, possibly with air movement, and Ghoseiri gives no wind speed. A socket in a chamber with zero wind velocity is a hard surface. This conflict is the clearest structural finding of the G3 line, and it belongs in the gap register.
- **Untested remainders for the liner:**
  - the socket emissivity (0.88, assumed, not sourced);
  - a warmer pre-session state than equilibrium at 23 °C (for example, walking to the laboratory);
  - the chamber wall temperature, which the model takes as equal to the air temperature.

## Source audit (2026-12-14)

**Re-read and correct:**
- de Dear et al. 1997 (doi:10.1007/s004840050035): whole-body natural convection 3.4 W/m²K standing and 3.3 seated; forced convection h_c = 10.3 v^0.6.
- Mathur's zero wind velocity (Mathur et al. 2016; thesis section 3.2).

**Checked against Incropera et al., *Fundamentals of Heat and Mass Transfer*, 7th ed. (2011)** (added 2026-12-14). The audit had first flagged this item as unverified.

- **Correlation.** The Churchill–Chu correlation in `scripts/o1_outer_convection.py` matches Equation 9.26 exactly.
- **Air properties.** Against Table A.4 (read from the page image), the script's air viscosity fit is 2 % low and its conductivity is within 0.3 %. With Table A.4 properties, h is 3.36 / 4.04 / 4.51 W/m²K at 10 °C air and 3.30 / 3.97 / 4.42 at 25 °C (script: 3.39 / 4.08 / 4.55 and 3.33 / 4.00 / 4.46). The difference is at most 0.04 W/m²K, and nothing in O1–O3 changes.
- **Caveat on geometry.** Incropera allows the vertical-plate result for a vertical cylinder when D/L ≥ 35/Gr_L^(1/4). For the socket (D/L 0.79) this holds at surface–air differences of about 10 K and more. At 5 K it does not (0.91–0.96 required), so curvature would raise h slightly above the plate value there.

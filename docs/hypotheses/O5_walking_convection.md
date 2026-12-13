# O5: walking convection at the socket from measured gait (pre-registration)

**Pre-registered 2026-12-13, before any run.** It follows [O4](O4_outer_remainders.md). There, less walking convection (`h_walk_scale` 1.0, against the default 2) was the only outer candidate that corrected the shape of the Mathur 10 °C liner sensor in the walking and post-walk phases. `h_walk_scale` is assumed, and the ledger says it is "not yet mapped to gait". O5 computes it from Mathur's own gait data instead of fitting it.

## Evidence

- **Belt speed 0.62 m/s, treadmill, chamber with zero wind velocity** (Mathur thesis 2016, section 3.2).
- **Stance is 60 % and swing 40 % of the gait cycle** (Mathur thesis, section 3.3.1).
- **Shank IMU on subject 2 during the same walks** (Mathur thesis, Figures 3.6–3.10):
  - stride period read from Figure 3.7 (10 °C) as about 1.6 s and from Figure 3.8 (15 °C) as about 1.7 s;
  - shank angle about −16° to +12°; the text says "always contained within ±10°";
  - the gyroscope trace (Figure 3.6b) clips at +250 °/s, so peak angular speeds are not used.
- **Forced convection:**
  - de Dear et al. 1997, whole body, h_c = 10.3 v^0.6 (already in the ledger);
  - Churchill–Bernstein for a cylinder in crossflow (standard textbook form), with D the model's socket outer diameter (0.11 m).
- **Natural convection:** 3.4 W/m²K (`h_socket_base`, O2/O3). It is combined with forced convection by the Churchill–Usagi rule, h = (h_F³ + h_N³)^(1/3).

## Method (fixed before the run)

1. On a treadmill the hip stays roughly fixed in the room. During stance, the foot moves backward with the belt at 0.62 m/s. Over one cycle its net displacement is zero, so during swing it moves forward at 0.62 × 0.60 / 0.40 = 0.93 m/s.
2. A point on the leg at a fraction f of the leg length below the hip moves at f × the foot speed (rigid-leg lever).
   - The socket's mid-height lies just below the knee, and the knee sits at about half the leg length. Central value f = 0.55, range **0.45–0.65** (assumed geometry, deliberately wide).
   - Socket speed: stance v_s = f × 0.62, swing v_w = f × 0.93.
3. The cycle-averaged walking coefficient is h̄ = 0.6·h(v_s) + 0.4·h(v_w), for each correlation. The sourced walking multiplier is **h_walk_scale = h̄ / 3.4**.
4. **Consistency check:** the stride length is 0.62 × T_stride. It should be about 1.0 m for T ≈ 1.6–1.7 s; a stride of 0.9–1.2 m is plausible for slow walking.
5. The model is then run (warm start, two-parameter refit, liner sensor at the liner–socket interface) at the central sourced value and at both ends of its range.

## Predictions

- **P1.** The sourced `h_walk_scale` lies between 1.6 and 2.4 across both correlations and f = 0.45–0.65. This range includes the default 2.
- **P2.** Consequently, at the sourced value, the walking-phase and post-walk shape stays close to the default's. The walking-phase change of the 10 °C liner sensor is between −1.9 and −1.4 °C (default −1.80, measured −1.03).

## Decision rules

- **R1.** If the sourced range includes 2.0, the default stays. Its ledger entry becomes sourced (with this derivation), and **walking convection is ruled out** as the cause of the shape misfit. The shape misfit is then attributed to the inside of the limb or the interfaces.
- **R2.** If the whole sourced range lies below 1.7 or above 2.3, the central sourced value becomes a default candidate. It is evaluated with the O2 criteria: liner RMSE at 10 °C, χ²/dof and LOSO no more than 10 % worse, and no |z| increase above 0.5. A change of default is the owner's decision.

## Result (2026-12-13)

`scripts/o5_walking_convection.py` writes `docs/changes/metrics/o5_walking_convection.json`.

**Consistency check.** The stride length is 0.62 × 1.6–1.7 s = 0.99–1.05 m, which is plausible.

**Derivation** (socket outer diameter 0.110 m; socket speed in stance / swing):

| Correlation | f = 0.45 (0.28 / 0.42 m/s) | f = 0.55 (0.34 / 0.51 m/s) | f = 0.65 (0.40 / 0.60 m/s) |
|---|---|---|---|
| de Dear 1997 | 5.76 W/m²K, ×1.69 | 6.35, ×1.87 | 6.92, ×2.04 |
| Churchill–Bernstein | 6.26, ×1.84 | 6.85, ×2.01 | 7.40, ×2.18 |

**Sourced `h_walk_scale`:** central 1.94, range 1.69–2.18.

**Model (warm start, two-parameter refit):**

| h_walk_scale | χ²/dof | Liner RMSE 10 °C | Liner 10 °C (0/10/20/35 min) | Phase changes (rest / walk / rest) |
|---|---|---|---|---|
| **Measured** | | | **29.9 / 27.6 / 26.6 / 25.3** | **−2.27 / −1.03 / −1.23** |
| 1.69 (low) | 1.46 | 1.68 | 28.7 / 25.7 / 24.2 / 24.5 | −2.99 / −1.52 / +0.26 |
| 1.94 (central) | 1.50 | 1.77 | 28.7 / 25.7 / 24.0 / 24.4 | −2.99 / −1.75 / +0.45 |
| 2.18 (high) | 1.53 | 1.85 | 28.7 / 25.7 / 23.8 / 24.4 | −2.99 / −1.96 / +0.62 |
| 2.00 (default) | 1.50 | 1.79 | 28.7 / 25.7 / 23.9 / 24.4 | −2.99 / −1.80 / +0.49 |

**Predictions:**

- **P1 confirmed.** The sourced range is 1.69–2.18, inside 1.6–2.4, and it includes 2.
- **P2 confirmed.** At the central value, the walking-phase change is −1.75 °C (predicted −1.9 to −1.4). Across the whole sourced range it is −1.52 to −1.96.

**Decision by rule R1:**

- The sourced range includes 2.0, so **the default stays**. Its ledger entry is now sourced, with this derivation.
- **Walking convection is ruled out** as the cause of the shape misfit. Physically plausible walking convection keeps the model socket cooling 1.5–2.0 °C during the walk (measured 1.0). After the walk the model rises by 0.3–0.6 °C, where the measurement falls by 1.2 °C.

## What it means

- **The outer surface is now accounted for.** Across O1–O5:
  - the still-air coefficient is sourced (adopted in O3);
  - emissivity is sourced and ruled out;
  - walking convection is sourced and ruled out;
  - the walls and the pre-session state could lift the level of the liner curve, but they are not reported and they cannot change its shape.
- **The shape misfit is on the inside.** Most telling is the post-walk phase. In the model, the liner–socket interface warms after the walk because heat from the walking-warmed skin (hyperaemia) keeps flowing outward. The measured interface keeps cooling. This points to the same place as G2, the Mathur 10 °C skin recovery (|z| about 2.5 in every O4 scenario): the size or duration of the post-walk tissue heating, or the heat path through the liner.
- **Caveat on the derivation.** It assumes a rigid-leg lever and the hip fixed in the room. Leg geometry is bracketed widely (f = 0.45–0.65), and both correlations agree within 0.2. The IMU figures were used only to check the stride, because the gyroscope clips.

## Source audit (2026-12-14)

The thesis text (sections 3.2, 3.3.1 and 3.3.4) and Figures 3.6–3.8 were re-read against the page images. The belt speed, zero wind velocity, stride periods (about 1.6 s at 10 °C, 1.7 s at 15 °C) and gyroscope clipping at +250 °/s are correct. Two corrections:

- **Stance 60 %.** This is the thesis's general description of the gait cycle (it cites a gait textbook). It was not measured on these subjects.
- **Shank angle.** Figure 3.7 reaches about **+14°** in one stride (others +10° to +11°), so the range is −16° to +14°, not −16° to +12°. The angle was not used in the derivation.

**Checked against Incropera et al., *Fundamentals of Heat and Mass Transfer*, 7th ed. (2011)** (added 2026-12-14). The audit had first flagged these items as unverified.

- **Churchill–Bernstein.** It matches Equation 7.54 exactly, with properties at the film temperature, as in the script.
- **Combining forced and natural convection.** The rule matches Equation 9.64. Incropera notes that n = 3 "often" gives the best fit and that n = 4 may suit transverse flow over cylinders better.
- **Air properties.** Against Table A.4, the viscosity fit is 2 % low.

Recomputed with Table A.4 properties, the sourced `h_walk_scale` is **1.69–2.16 (central 1.93)** with n = 3 and 1.63–2.11 (central 1.88) with n = 4. The original was 1.69–2.18 (central 1.94). Every variant includes 2, so decision R1 is unchanged.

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

## Result

To be added after the run.

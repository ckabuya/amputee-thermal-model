# G3b: warm start together with the fat layer (pre-registration)

**Pre-registered 2026-12-13, before any run of this combination.** Gaps G2, G3 and G4 in [limitations.md](../limitations.md). It follows [G3](G3_warm_start.md) and [H2.1](H2.1_fat_layer.md).

## Why

- G3 showed that a warm start fixes most of the misfit (χ²/dof 3.22 → 1.39, LOSO Σz² 46.8 → 15.8). It fell short on the 10 °C final rest: −0.43 °C against a criterion of ≤ −0.65 °C, with −1.69 °C measured.
- In the data, the skin stays level during the 10 °C initial rest (−0.02 °C) while the liner cools by 2.3 °C. The model skin cools by 0.93 °C, so the real skin is buffered.
- The fat layer of H2.1 slows the response of the skin surface and insulates it from the muscle. It fixed the bare limb (G4) but was rejected because it cut the walking rises. That was under the equilibrium start, which forced hyperemia down to fit Mathur 10 °C. Under the warm start that pressure is gone, so fat must be re-tested.

## Set-up

- Warm arrival from 23 °C (the G3 primary scenario), each Mathur subject with their own prosthesis.
- Fat layers from Sherk et al. 2010, applied as in `scripts/h21_bound.py`: none, 3.1, 10.6 and 16.7 mm under the same outer radius, with a 2 mm skin layer in series with fat.
- perfusion_scale and hyperemia_factor are refitted on all 10 observations for every case. LOSO is run for each case.
- Fat is still applied within the evaluation process only. It becomes model code only if adopted.

## Predictions

- **P1 (skin buffering).** Fat makes the 10 °C initial-rest skin change less negative than without fat (−0.93 °C). At 10.6 mm it is between −0.3 and −0.8 °C.
- **P2 (G4).** At 10.6 mm the bare limb is at or below 28.7 °C (measured 27.7). At 16.7 mm it is within 0.5 °C of the measurement.
- **P3 (walking rise).** Under the warm start, fat cuts the walking rises less than under the equilibrium start. At 10.6 mm the Klute rise is ≥ 2.0 °C (it was 1.29 °C in H2.1).
- **P4 (G2).** Direction uncertain. A slower skin response delays the arrival of the cold drift into the final rest, which could deepen or reduce the final-rest cooling. No numerical prediction.

## Adoption criteria (all required, for the 10.6 mm population mean)

- **C1.** Liner RMSE ≤ 1.0 °C at both 10 and 25 °C (as in G3).
- **C2 (G2).** 10 °C final-rest change ≤ −0.65 °C.
- **C3 (G4).** Bare limb within 1.0 °C of 27.7 °C (protocol O1 level tolerance).
- **C4, no harm against the warm start without fat:**
  - χ²/dof ≤ 1.39;
  - LOSO Σz² ≤ 15.8;
  - Klute walking rise inside its 95 % CI (2.4–3.8 °C).

If C1–C4 hold, the warm start with a fat layer is proposed as the default set-up, with fat implemented in the model as a subject parameter. That is the owner's decision. If they fail, the result is recorded and Bayesian calibration (roadmap 2.5) proceeds on the default set-up, with the warm start as a reported alternative.

## Result (2026-12-13)

`scripts/g3b_warm_start_fat.py` writes `docs/changes/metrics/g3b_warm_start_fat.json`. Warm arrival from 23 °C, each case recalibrated, LOSO for each.

| Fat | χ²/dof | LOSO Σz² | Liner RMSE 10 / 25 °C | 10 °C initial-rest skin | 10 °C final rest | Klute walk | Bare limb | At bound |
|---|---|---|---|---|---|---|---|---|
| **Measured** | | | | **−0.02** | **−1.69** | **+3.10** | **27.70** | |
| none | 1.39 | 15.8 | 0.59 / 0.72 | −0.93 | −0.43 | 3.03 | 28.63 | perfusion (low) |
| 3.1 mm | 1.25 | 15.4 | 0.56 / 0.75 | −1.03 | −0.55 | 2.98 | 28.64 | perfusion (low) |
| 10.6 mm | 4.63 | 47.4 | 1.09 / 0.63 | −1.40 | −0.25 | 1.30 | 28.43 | hyperemia (high) |
| 16.7 mm | 6.69 | 74.6 | 2.10 / 0.80 | −1.81 | −0.29 | 0.54 | 27.69 | hyperemia (high) |

**Predictions:**

- **P1 falsified.** Fat makes the early skin response *larger*, not smaller: −1.40 °C at 10.6 mm against −0.93 °C without fat, with −0.02 °C measured. Fat insulates the skin from the warm muscle, so the skin follows the cooling liner more closely.
- **P2 confirmed.** The bare limb is 28.43 °C at 10.6 mm and 27.69 °C at 16.7 mm.
- **P3 falsified.** The Klute rise is 1.30 °C at 10.6 mm, the same as under the equilibrium start (1.29 °C). The warm start does not relieve the conflict between fat and the walking rises.
- **P4.** Fat reduces the 10 °C final-rest cooling (−0.25 °C at 10.6 mm).

**Criteria at 10.6 mm:**

- C1 failed: liner RMSE 1.09 °C at 10 °C as first reported (liner mid-node). At the sensor location it is 3.65 °C, and 3.04 °C without fat; see the [G3 correction](G3_warm_start.md#correction-liner-sensor-location).
- C2 failed (final rest −0.25 °C).
- C3 passed (bare limb 28.43 °C).
- C4 failed (χ²/dof 4.63, LOSO Σz² 47.4, Klute 1.30 °C).

**Decision: not adopted.** Bayesian calibration proceeds on the default set-up, with the warm start as a reported alternative.

What the result shows:

- The measured skin is buffered against the cooling liner, and in the model more insulation between muscle and skin does the opposite. The buffering needs **stronger** coupling of the skin to the warm core, or **weaker** coupling to the liner.
- Yet the calibration puts resting perfusion at its **lower** bound in every warm-start case, for the other observations.
- So the same skin–core coupling cannot match both the Mathur early response and the rest of the data. Two candidates remain, neither tested yet:
  - the skin–liner contact, where a thermocouple taped on the skin sits between skin and liner;
  - a difference between the Mathur participants and the other cohorts.
- A thin fat layer (3.1 mm) slightly improves the fit (χ²/dof 1.25, LOSO 15.4) but does not change any gap. It is recorded and not adopted.

**Correction (2026-12-13).** The liner RMSE column above compares the Mathur liner sensors (between liner and socket) with the model's liner mid-node. At the sensor location, the 10 / 25 °C values are:

| Fat | Liner RMSE 10 / 25 °C |
|---|---|
| none | 3.04 / 0.78 |
| 3.1 mm | 3.06 / 0.76 |
| 10.6 mm | 3.65 / 1.08 |
| 16.7 mm | 4.44 / 1.56 |

`docs/changes/metrics/g3b_warm_start_fat.json` holds the re-run. C1 now fails in every case, including without fat; the decision (not adopted) is unchanged.

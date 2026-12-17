# VC1: cold-induced reflex vasoconstriction over the Mathur session (pre-registration)

**Pre-registered 2026-12-18, before any code or run.** This is roadmap item G2(d), "cold-induced skin vasoconstriction (hypothesis, to test)" ([limitations.md](../limitations.md) §6). It follows [SB1](SB1_skin_buffering.md), which ruled out a skin coupling that stays constant and named its first candidate: "skin or limb perfusion that falls after exercise in the cold".

In [H2.2](H2.2_skin_vasomotor.md) the reflex form was only bounded, at default perfusion: no literature values were found for the gain, for the mean skin temperature, or for its time course. VC1 supplies all three from sources and tests the reflex on the sourced basis.

## The observations

Mathur 2016 data, `docs/changes/metrics/mathur_2016_targets.json`. The targets and the SD rule are as in SB1: SD of the two subjects, floored at 0.5 °C.

| Quantity | Measured | SD | Baseline model (SB1 baseline) |
|---|---|---|---|
| First-rest skin change, 10 °C (0–10 min) | −0.02 °C | 0.5 | −0.91 °C |
| G2: final-rest skin change, 10 °C (20–35 min) | −1.69 °C | 0.5 | −0.89 °C |
| Shape contrast, 10 °C (final rest minus first rest) | −1.67 °C | report only | +0.02 °C |
| First-rest skin change, 25 °C | +0.45 °C | 0.5 | +0.14 °C |

- **Protocol.** Subjects wore shorts and a T-shirt. They sat for 10 min, walked for 10 min at 0.62 m/s, then sat for 15 min, in a chamber at 10–25 °C with no air movement (Mathur 2016 thesis, §3.2).
- **The model is flat.** It cools at nearly the same rate in every phase. The measured skin holds level in the first rest and falls after the walk.

## Mechanism

When the whole body cools, the sympathetic reflex constricts skin vessels everywhere, including skin whose own temperature is held constant. Alvarez et al. (2006) showed that local and reflex components both act. The local form was already tested in H2.2a and rejected.

In the reflex form tested here, the skin perfusion of both residual-limb skin zones is multiplied by

r(t) = max(r_min, 1 − g · ΔT̄sk(t)),

ΔT̄sk(t) = [max(0, T_pre − T_room) / 16 °C] · D(t),

where:

- **g** is the reflex gain: the fall in skin vascular conductance, as a fraction of baseline, per °C fall in whole-body mean skin temperature.
- **D(t)** is the measured fall in mean skin temperature after a step from 28 °C to 12 °C (Inoue et al. 1992). The 16 °C in the formula is the size of that step.
- **T_pre** is the pre-session room temperature. It is 23 °C, the warm start (G3), as in A1.

The multiplier r multiplies any H2.2a or H2.2b factor. It is 1 at t = 0, in every steady-state solve, and whenever the room is not colder than the pre-session room. At 25 °C it is therefore off. Of the calibration studies, only Mathur has a pre-session room, so only the Mathur sessions see the reflex directly. The recalibration passes it on to the other studies.

### Sources (read in the originals or verified in Scite, 2026-12-18)

- **Gain g. Yamazaki 2015** (J Physiol Sci 65:397–405, doi:10.1007/s12576-015-0378-3), protocol 1, read in the original:
  - Subjects: young women, supine. The room was lowered from 29.5 to 23.5 °C at 0.1 °C/min, then held for 20 min.
  - Local skin at the laser Doppler sites was clamped at 35 °C, so the response is reflex only.
  - CVC was expressed as % change from baseline and fell linearly with whole-body mean skin temperature.
  - Slopes (mean ± SE):
    - calf: 18.1 ± 2.4 %/°C (normal group, n = 9) and 19.5 ± 2.2 %/°C (cold-sensitive group, n = 10);
    - dorsal foot: 12.5 ± 1.9 and 20.5 ± 1.9 %/°C.
- **Time course D(t). Inoue, Nakao, Araki & Ueda 1992** (Eur J Appl Physiol 65:492–498, doi:10.1007/BF00602354).
  - Nine young men in swimming trunks sat for 60 min at 12 °C after an equilibrium period at 28 °C (abstract, verified in Scite).
  - The full text is not available to us. The mean skin temperatures were digitised from the reproduction of these data in **Gulati et al. 2022** (J Appl Physiol 133:288–310, doi:10.1152/japplphysiol.00089.2022), Fig. 5C (12 °C, 0.1 m/s, N = 9; Gulati Table 1, study 3, source ref. 30 = Inoue 1992).
  - **Digitising method:** the page was rendered at 400 dpi. Dots were found by morphological erosion, which removes the thinner model lines, and their centroids were mapped linearly using the axis frame.
- **Check of the ambient scaling.** Fig. 5E of the same study (17 °C, same subjects and protocol) was digitised the same way. The measured drop at 17 °C is 0.70–0.72 of the 12 °C drop at every time point from 5 to 60 min. Linear scaling with the step size predicts (28 − 17)/(28 − 12) = 0.69. Linear scaling therefore holds to within 5 % between these two rooms.

Digitised mean skin temperature, °C (D(t) is the 12 °C drop):

| t, min | 0 | 5 | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12 °C | 33.89 | 31.37 | 30.49 | 29.96 | 29.52 | 29.10 | 28.78 | 28.43 | 28.16 | 27.90 | 27.66 | 27.44 | 27.22 |
| D(t), 12 °C | 0 | 2.53 | 3.40 | 3.93 | 4.38 | 4.80 | 5.11 | 5.46 | 5.73 | 5.99 | 6.23 | 6.45 | 6.68 |
| 17 °C | 33.93 | 32.13 | 31.52 | 31.14 | 30.85 | 30.54 | 30.28 | 30.06 | 29.84 | 29.67 | 29.46 | 29.27 | 29.09 |

D(t) is interpolated linearly between the tabulated times and held at its 60-min value beyond 60 min. The Mathur session lasts 35 min.

**What it implies for Mathur at 10 °C (arithmetic, not a model run).** The scale factor is (23 − 10)/16 = 0.8125, so the mean skin temperature falls by 2.76 °C by 10 min, 3.56 °C by 20 min and 4.44 °C by 35 min. At the central gain 0.181 this gives r = 0.50, 0.36 and 0.20. Skin perfusion falls fastest in the first rest.

### Assumptions (recorded, not tested here)

1. **The gain is transferred** from the calf skin of young women lying supine to the residual-limb skin of male amputees sitting in a socket.
2. **The gain is extrapolated linearly.** Yamazaki's cooling was mild (room 23.5 °C). The 10 °C Mathur drop is likely larger than the range over which the slope was measured.
3. **The time course** comes from men in trunks at 12 °C after 28 °C. Mathur's subjects wore shorts and a T-shirt at 10 °C after an unknown history.
   - The T-shirt covers the trunk, so the true drop is probably *smaller*. The central setting is generous in this respect.
   - Scaling by T_pre − T_room with T_pre = 23 °C follows A1's convention. Scaling by 28 °C − T_room (Inoue's equilibrium room) would raise the drop at 10 °C by 18/13. That case is covered by cell RG below.
4. **Walking does not change ΔT̄sk.** The time course is from seated subjects, and the walk is slow.
5. **The floor r_min = 0.1**, as the H2.2a vasomotor floor (assumed).
6. **The reflex acts on skin perfusion only**, not on fat or muscle. CVC is a skin measurement.

### Post-exercise skin blood flow (for cell RJ)

**McGinn, Fujii, Swift, Lamarche & Kenny 2014** (J Physiol 592:2667–2678, doi:10.1113/jphysiol.2014.274068; verified in Scite): after 15 min of intense cycling at 25 °C, forearm CVC fell from 59 ± 4 % of maximum at the end of exercise back to baseline (22 ± 3 % against 19 ± 2 %) by 20 min of recovery. Skin perfusion raised by exercise therefore returns to baseline, not below it, within the final-rest window. This is the form the model's exercise skin factor E already has: it decays with the activity lag back to 1. Cell RJ combines the reflex with W1's sourced E 1.4.

## Grid

Every cell is on the SB1 baseline configuration:
- sourced basis, skin 2.5 mm, dermis heat;
- warm start at 23 °C;
- A1 central.

`hyperemia_factor` is refitted in every cell (1–8), as on the sourced basis.

| Cell | g (1/°C) | Other | Source of g |
|---|---|---|---|
| R0 | 0 (off) | — | baseline |
| RL | 0.125 | — | Yamazaki, dorsal foot, normal group (lowest lower-limb slope) |
| **RC** | **0.181** | — | Yamazaki, calf, normal group (central) |
| RH | 0.205 | — | Yamazaki, dorsal foot, cold-sensitive group (highest) |
| RG | 0.25 | — | Equivalent at 10 °C to RC with a 28 °C reference: 0.181 × 18/13. Generous |
| RJ | 0.181 | E 1.4 (W1 sourced walking skin perfusion) | RC plus exercise flow that falls back after the walk |

LOSO is run for RC and RJ.

**Reported for every cell:**
- the four target quantities;
- χ²;
- the bare limb (G4);
- the Klute walking rise (G1);
- the 25 °C final-rest change;
- r(t) at 10, 20 and 35 min.

## Predictions

- **P1.** RC moves G2 towards the measurement by at least 0.2 °C relative to R0.
- **P2.** RC makes the 10 °C first-rest change *more negative* than R0, so further from the measured −0.02 °C. Perfusion falls fastest in the first 10 min.
- **P3.** RC changes the 25 °C first-rest and final-rest changes by less than 0.1 °C relative to R0. The reflex is off at 25 °C and acts there only through the refit.
- **P4.** No cell reaches a 10 °C shape contrast of −0.5 °C or below. The reflex cools the first rest at least as much as the final rest.

## Decision rules

- **D1.** Some reflex cell (RL, RC, RH, RG, RJ) has |z| ≤ 1 for both the 10 °C first-rest change and G2.
  - A sourced reflex then explains the buffered first rest and the post-walk cooling together.
  - The owner decides whether the sourced preset takes the option. No model default changes.
- **D2.** No reflex cell has both.
  - The reflex with a sourced gain and time course is then ruled out as the joint explanation.
  - The best G2 reached by any cell, and whether any cell has |z(G2)| ≤ 1 on its own, are recorded as the mechanism's reach for G2 alone.
  - No change.

**Conditional on the warm start.** As in SB1, every statement is conditional on the 23 °C pre-session room (G3), which Mathur did not report.

## Implementation (after this pre-registration is committed)

- New opt-in parameters `skin_reflex_gain_per_c` (g; default 0 = off) and `skin_reflex_min` (0.1).
- The D(t) table goes in the solver with its source.
- The multiplier acts where the H2.2a and H2.2b skin factors act, so the energy identity is unchanged.
- Diagnostics report `skin_reflex_multiplier`.
- Tests:
  - off by default;
  - r(t) against hand values from the table;
  - r = 1 at 25 °C and in steady state;
  - the floor;
  - the energy identity with 6 and 4 nodes;
  - lower perfusion cools skin that is warmer than arterial blood.
- Script `scripts/vc1_cold_vasoconstriction.py` writes `docs/changes/metrics/vc1_cold_vasoconstriction.json`.

## References

- Alvarez, G. E., Zhao, K., Kosiba, W. A., et al. (2006). Relative roles of local and reflex components in cutaneous vasoconstriction during skin cooling in humans. *Journal of Applied Physiology*, 100(6), 2083–2088. https://doi.org/10.1152/japplphysiol.01265.2005
- Gulati, T., Hatwar, R., Unnikrishnan, G. U., Rubio, J. E., & Reifman, J. (2022). A 3-D virtual human model for simulating heat and cold stress. *Journal of Applied Physiology*, 133(2), 288–310. https://doi.org/10.1152/japplphysiol.00089.2022
- Inoue, Y., Nakao, M., Araki, T., & Ueda, H. (1992). Thermoregulatory responses of young and older men to cold exposure. *European Journal of Applied Physiology and Occupational Physiology*, 65(6), 492–498. https://doi.org/10.1007/BF00602354
- McGinn, R., Fujii, N., Swift, B., Lamarche, D. T., & Kenny, G. P. (2014). Adenosine receptor inhibition attenuates the suppression of postexercise cutaneous blood flow. *The Journal of Physiology*, 592(12), 2667–2678. https://doi.org/10.1113/jphysiol.2014.274068
- Yamazaki, F. (2015). The cutaneous vasoconstrictor response in lower extremities during whole-body and local skin cooling in young women with a cold constitution. *The Journal of Physiological Sciences*, 65(5), 397–405. https://doi.org/10.1007/s12576-015-0378-3

# R1: sourced resting perfusion instead of the calibration bound (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [A1](A1_arterial_inflow_cold.md), which found that the fitted resting perfusion (`perfusion_scale` at its lower bound, 0.3) leaves the limb only weakly coupled to its blood. The 0.3 bound has never been sourced.

## Evidence

- **Gulati et al. 2022**, J Appl Physiol 133:288–310, doi:10.1152/japplphysiol.00089.2022. These are input values of their virtual human model for healthy adults, taken from the literature (Table A1 cites Refs. 38–41). They were not measured in residual limbs. Checked against the page images:
  - muscle basal perfusion 0.34 l·s⁻¹·m⁻³ = 3.4 × 10⁻⁴ s⁻¹ (Table A1);
  - lower-leg basal skin perfusion 2.9 × 10⁻⁴ s⁻¹ (Table 3).

  Against the model defaults (muscle 5.0 × 10⁻⁴, skin 4.0 × 10⁻⁴ s⁻¹), these are `perfusion_scale` **0.68 (muscle) and 0.73 (skin)**.
- **IT'IS database** (already in the ledger): muscle 6.68 × 10⁻⁴ s⁻¹ (3.37 × 10⁻⁴ to 1.71 × 10⁻³), which is `perfusion_scale` 1.34 (0.67–3.4).
- **Rink et al. 2017**, Adv Wound Care 6(7):225, doi:10.1089/wound.2017.0737. The study compared 5 transtibial and 5 transfemoral residual limbs with 4 able limbs. Skin perfusion did not differ significantly within or across groups, by laser Doppler with the liner off or on, or by laser speckle flowmetry (liner off only). With the liner on, TcPO2 was about 50 % lower in the amputee groups than in the able-limb controls. The sample is small, and the measurement covers skin microcirculation only.
- **Berli et al. 2020**, PLoS ONE 15(9):e0239930, doi:10.1371/journal.pone.0239930. In 20 persons with transtibial amputation, resting TcPO2 was significantly lower with the liner on than without it. Berli et al. also restate Rink's transtibial values, 41.0 ± 10.4 mmHg with the liner and 57.8 ± 9.2 mmHg without, about 30 % lower. This is oxygen tension, not flow, so it is not converted to perfusion. Berli et al. suggest liner compression may reduce blood flow, but Rink's laser Doppler with the liner on showed no significant change in perfusion.

**Sourced resting `perfusion_scale`: central values 0.68–1.34 (Gulati to IT'IS). The IT'IS spread extends this to 0.67–3.4.** None of these is a residual-limb measurement. Rink supports carrying healthy-tissue values over to the residual limb, but for skin only and with small samples. The fitted 0.3 lies below every source.

## Scenarios (warm start, 23 °C)

`perfusion_scale` is **fixed**, not fitted. Only `hyperemia_factor` is refitted. The liner sensor is read at the liner–socket interface.

1. Reference: the current fit (perfusion_scale fitted, ends at 0.3), without and with A1 at its central setting (k 0.15, τ 30 min).
2. **perfusion_scale 0.7** (Gulati), without and with A1 central.
3. **perfusion_scale 1.0** (default; inside the IT'IS range), without and with A1 central.

LOSO is run for the 0.7 cases.

## Predictions

- **P1.** At 0.7, the Ghoseiri bare limb warms by 0.6–1.5 °C compared with the reference (28.63 °C), and its |z| rises above 1.8.
- **P2.** At 0.7 without A1, the Mathur 10 °C recovery (G2) moves 0.05–0.3 °C towards the measurement compared with the reference (−0.39). With A1 central it moves 0.2–0.5 °C.
- **P3.** At 0.7, χ²/dof rises above the reference (1.50), and most of the rise comes from Ghoseiri.

## Decision rules

- **D1.** If χ²/dof at perfusion_scale 0.7 with A1 central is no more than 10 % above the reference (1.50), propose **fixing `perfusion_scale` at the sourced value** and adopting A1. Both changes would be the owner's decision.
- **D2.** Otherwise, record which observations carry the increase. If Ghoseiri carries most of it, the conclusion is that **G4 is forcing the calibrated perfusion below every source**. G4 then needs its own explanation, for example regional or distal cooling, or the unsourced exposed-skin convection coefficient. No change of default.

## Source audit (2026-12-14)

After the result, every value in the Evidence section was re-checked against the PDFs. Gulati Table A1 was re-read from the page image, because text extraction misaligns its columns. Scite found no retraction or editorial notice for any of the four sources. The audit changed only wording, not values:

- Gulati's values are model inputs, not measurements.
- Rink's laser speckle data were taken with the liner off only.
- Berli's 30 % is Rink's number as restated by Berli.
- A sentence that inferred lower in-liner perfusion from TcPO2 was replaced, because Rink's laser Doppler with the liner on contradicts it.
- The "sourced range" was misstated as 0.67–1.34; it is central values 0.68–1.34, with a spread of 0.67–3.4.

The scenarios, the result and the decision are unaffected.

## Result (2026-12-14)

`scripts/r1_sourced_perfusion.py` writes `docs/changes/metrics/r1_sourced_perfusion.json`. Warm start. Fixing `perfusion_scale` leaves one fitted parameter, so the 0.7 and 1.0 cases have 9 degrees of freedom against 8; the total χ² is given as well.

| Case | Fitted hyperemia | χ² | χ²/dof | LOSO Σz² | χ² without Ghoseiri | Ghoseiri bare limb (meas 27.70) | G2: Mathur 10 °C recovery (meas −1.69) | Liner RMSE 10 °C / 25 °C |
|---|---|---|---|---|---|---|---|---|
| Reference (scale fitted → 0.30) | 7.44 | 12.03 | 1.50 | 17.4 | 10.78 | 28.63 (z 1.12) | −0.39 (z 2.61) | 1.79 / 0.50 |
| Reference + A1 | 7.40 | 11.03 | 1.38 | 17.4 | 9.72 | 28.65 (z 1.15) | −0.49 (z 2.40) | 1.79 / 0.50 |
| Scale 0.7 | 4.64 | 20.18 | 2.24 | 24.1 | 10.65 | 30.26 (z 3.09) | −0.53 (z 2.32) | 1.03 / 0.97 |
| **Scale 0.7 + A1** | 4.61 | 18.41 | **2.05** | 22.1 | **8.88** | 30.26 (z 3.09) | −0.73 (z 1.92) | 1.05 / 0.97 |
| Scale 1.0 | 3.92 | 26.84 | 2.98 | | 12.46 | 30.85 (z 3.79) | −0.58 (z 2.22) | 0.83 / 1.20 |
| Scale 1.0 + A1 | 3.87 | 24.68 | 2.74 | | 10.30 | 30.85 (z 3.79) | −0.85 (z 1.69) | 0.85 / 1.21 |

**Predictions:**

- **P1 partly confirmed.** At 0.7 the bare limb warms by 1.63 °C, just above the predicted 0.6–1.5 °C. Its |z| rises to 3.09 (predicted above 1.8).
- **P2 confirmed.** Without A1, G2 moves 0.14 °C towards the measurement (predicted 0.05–0.3). With A1 it moves 0.34 °C (predicted 0.2–0.5).
- **P3 confirmed.** χ²/dof rises from 1.50 to 2.24. Ghoseiri's z² rises by 8.3 while χ² rises by 8.2 in total; the other nine observations together are slightly better.

**Decision:** D1 fails (χ²/dof 2.05 at 0.7 with A1, against at most 1.65). **D2 applies.** Ghoseiri carries the whole increase. Without it, the sourced perfusion with A1 fits the other nine observations better than the reference does (χ² 8.88 against 10.78), and the Klute end-of-rest temperature improves (z −0.93 → +0.30).

**Conclusion.** The bare-limb observation (G4) alone holds the calibrated resting perfusion at 0.3, below every source (Gulati 2022: 0.7; IT'IS: 0.67–3.4; Rink 2017: residual-limb skin perfusion not different from able limbs). The 0.3 bound is therefore not a physiological finding. It is the calibration absorbing an unexplained bare-limb loss. G4 needs its own explanation, for example regional or distal cooling of the bare limb or the unsourced exposed-skin convection, and A1 should be re-assessed once it has one. No default changes here.

Two further points:

- At sourced perfusion the 10 °C liner sensor fits much better (RMSE 1.79 → 1.03 °C), but the 25 °C liner fits worse (0.50 → 0.97 °C).
- The fitted hyperaemia factor falls from 7.4 to 4.6 at 0.7. That is close to the ledger default of 4, which is half the roughly 8-fold rise measured in light knee extension (doi:10.1113/jphysiol.2006.127423), halved for slow walking as an assumption. Part of the high fitted value at the 0.3 bound was therefore compensating for the low resting perfusion.

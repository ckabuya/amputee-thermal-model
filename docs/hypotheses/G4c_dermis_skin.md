# G4c: dermis properties for the skin node over resolved fat (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [G4b](G4b_fat_node.md). With the fat resolved, the model's skin node holds only the outer 2 mm, which is dermis and epidermis. Its defaults (perfusion 4e-4 s⁻¹, 360 W/m³) were chosen for a combined skin and subcutaneous layer. The ledger notes that these values look like fat. G4c asks which dermis values have a source for the lower leg, and what changes when they are used.

## Evidence (checked 2026-12-14 against the sources)

**IT'IS Tissue Properties Database V5.0** (doi:10.13099/VIP21000-05-0)
- Source: the thermal ASCII table in the downloaded database. "Skin" gives ρ 1109 kg/m³, c 3390.5 J/kg·K and k 0.372 (0.322–0.498) W/m·K.
- Heat transfer rate 106.4 (49–174.6) ml/min/kg, which is 1.97e-3 (9.06e-4 to 3.23e-3) s⁻¹.
- Heat generation 1.648 (0.759–2.704) W/kg, which is 1827 (842–2999) W/m³.
- These are whole-body tissue averages.
- The fat, muscle and skin entries in the parameter ledger were re-checked against the same table, and all agree.

**Gulati et al. 2022** (J Appl Physiol 133:288–310, doi:10.1152/japplphysiol.00089.2022), read from the page images
- **Table A1** (from their Refs. 38–41) gives skin-dermis ρ 1109, k 0.52, c 3390, perfusion 1.44e-3 s⁻¹ and 1827 W/m³.
- Table A1 gives skin-epidermis k 0.26, with no perfusion or heat.
- Table A1 gives subcutaneous fat ρ 850, k 0.16, c 2300, perfusion 0.33e-3 s⁻¹ and 282 W/m³.
- **Table 3** gives segment-specific skin values. For the **lower leg**, skin thickness is **2.5 mm** (their Ref. 51) and skin perfusion is **2.9e-4 s⁻¹** (their Ref. 44).

**What follows from the evidence**
- **Perfusion is region-specific.** For the lower leg, Gulati uses 2.9e-4 s⁻¹ for the skin layer, not the whole-body dermis value (1.44e-3 in their Table A1; 1.97e-3 in IT'IS). At `perfusion_scale` 0.7 the model's skin already gets 0.7 × 4e-4 = 2.8e-4 s⁻¹, which agrees with Gulati. The G4b note that dermis perfusion is "much higher" applied the whole-body average and is corrected here. Raising skin perfusion has no lower-leg source and is tested only as an upper bound.
- **Metabolic heat is not region-specific in either source.** Both give dermis 1827 W/m³, against the model's 360.
- **Conductivity has no single value to adopt.** The model's 0.42 lies between IT'IS dermis (0.37) and Gulati dermis (0.52), and epidermis is 0.26. The skin node lumps both layers, so k stays at 0.42.
- **Density and heat capacity stay unchanged.** The model's 1100 and 3500 differ from IT'IS by less than 3 %.

## Scenarios

The setup is G4b central otherwise:
- Sherk 2010 composition inside the skin at a 45 mm outer radius;
- perfusion 0.7 and A1 central;
- the Mathur warm start;
- only hyperaemia refitted.

| Case | Skin | `q_basal_skin_vol` | Skin perfusion (effective) | Role |
|---|---|---|---|---|
| **Central (sourced dermis)** | 2.5 mm (Gulati) | 1827 | 2.8e-4 (unchanged) | decision |
| Heat only | 2.0 mm | 1827 | 2.8e-4 | isolates the heat |
| Upper bound | 2.5 mm | 1827 | 1.97e-3 (IT'IS whole-body) | not sourced for the lower leg; bound only |

- LOSO is run for the central case.
- **Reference:** G4b central (χ² 22.17, bare limb 29.25 °C, Klute walk 0.96 °C).

## Predictions (central case against G4b)

These rest on a rough estimate. The extra dermis heat is about 1467 W/m³ × 2.5 mm, or about 3.7 W/m² at the surface. That is small against surface losses of about 12 W/m²K on the bare limb.

- **P1.** The bare limb warms by 0.05–0.40 °C. Ghoseiri gets worse, because it is already too warm.
- **P2.** The Klute walking rise changes by less than 0.2 °C. The walking gap is unaffected.
- **P3.** χ² changes by less than 3 in either direction.
- **P4.** In the upper bound, the bare limb is at least 0.3 °C warmer than in the central case.

## Decision rules

The sourced values are used whatever the fit. Rejecting a sourced value because it fits worse would be tuning.

- **D1.** If |Δχ²| < 1 and every |Δz| < 0.3 against G4b, the dermis correction is **immaterial**. It is recorded as such, and the sourced dermis values join the fat-node configuration used for the next test (the walking heat path).
- **D2.** Otherwise, the observations that change are named, and the sourced dermis values still join that configuration.
- **Either way, no default changes.** The default model has no fat node, and its combined skin layer is fat-dominated, which its present values match.

## Result (2026-12-14)

`scripts/g4c_dermis_skin.py` writes `docs/changes/metrics/g4c_dermis_skin.json`. In every case hyperaemia is at its bound (8).

| Case | χ² | χ²/dof | LOSO Σz² | Bare limb (meas 27.70) | Peery donning (0.80) | Klute walk (3.10) | G2 (−1.69) | Liner RMSE 10 / 25 °C |
|---|---|---|---|---|---|---|---|---|
| G4b central (reference) | 22.17 | 2.46 | 22.2 | 29.25 (z 1.86) | 0.29 | 0.96 | −0.83 (z 1.71) | 1.96 / 0.65 |
| **Central (sourced dermis)** | **22.74** | 2.53 | 22.7 | 29.43 (z 2.08) | 0.41 | 0.94 | −0.86 (z 1.66) | 1.79 / 0.70 |
| Heat only (2 mm) | 22.80 | 2.53 | | 29.36 (z 2.00) | 0.29 | 0.95 | −0.84 (z 1.71) | 1.87 / 0.68 |
| Upper bound (IT'IS perfusion) | 29.98 | 3.33 | | 31.36 (z 4.41) | 0.84 | 1.15 | −1.20 (z 0.99) | 0.78 / 1.42 |

**Predictions:** all four confirmed.

- **P1.** The bare limb warms by 0.18 °C (predicted 0.05–0.40).
- **P2.** The Klute walking rise changes by −0.02 °C (predicted under 0.2).
- **P3.** χ² changes by +0.57 (predicted under 3).
- **P4.** The upper bound is 1.93 °C warmer than the central case (predicted at least 0.3).

**Decision: D1, immaterial.** |Δχ²| is 0.57 and every |Δz| is below 0.3. The largest changes are the Peery donning rise (+0.24) and the bare limb (+0.22). The sourced dermis heat (1827 W/m³) and the lower-leg skin thickness (2.5 mm) join the fat-node configuration for the next test. No default changes.

## What it means

- **The skin node's sourced properties do not affect the open gaps.** The walking rises, G2 and the bare limb are all unchanged within 0.25 in z. Of the skin node's properties, only resting skin perfusion matters to them.
- **Skin perfusion is the sensitive quantity (exploratory, not a sourced case).** At the IT'IS whole-body value:
  - the cold-room behaviour improves: G2 z 1.66 → 0.99, the 10 °C liner RMSE 1.79 → 0.78 °C, the Klute recovery z 1.59 → 0.11;
  - the bare limb moves far away (z 4.41).

  Higher skin blood flow ties the skin to arterial temperature. That helps the cold-room dynamics and hurts the bare-limb steady state. The lower-leg source (Gulati 2022, 2.9e-4 s⁻¹) is the value used. This is recorded as a sensitivity, not as support for raising perfusion, which would be tuning.
- **Next:** the walking heat path on this configuration, re-testing H2.2b (walking skin perfusion) and H2.4 (friction). Per this result, H2.2b acts on the most sensitive quantity.

## Re-run after S1 (2026-12-14)

Re-run with the verified fat node (perfused ring, two nodes), as pre-registered in [RS1](RS1_sourced_rerun.md). Metrics: `docs/changes/metrics/rerun_s1/g4c_dermis_skin.json`.

- **Central χ²:** 22.74 → 22.97.
- **Against the re-run G4b:** Δχ² is 0.77 and the largest |Δz| is 0.276 (Peery donning rise). **Decision: D1 (immaterial), unchanged, but narrowly** (thresholds 1 and 0.3).
- **Bare limb:** 29.43 → 29.81 °C (z 2.08 → 2.54).
- **Upper bound (IT'IS perfusion):** χ² 29.98 → 31.62.

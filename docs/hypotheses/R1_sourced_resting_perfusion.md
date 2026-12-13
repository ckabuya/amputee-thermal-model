# R1: sourced resting perfusion instead of the calibration bound (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [A1](A1_arterial_inflow_cold.md), which found that the fitted resting perfusion (`perfusion_scale` at its lower bound, 0.3) leaves the limb only weakly coupled to its blood. The 0.3 bound has never been sourced.

## Evidence

- **Gulati et al. 2022**, J Appl Physiol 133:288–310, doi:10.1152/japplphysiol.00089.2022. Healthy tissue, checked against the page images:
  - muscle basal perfusion 0.34 l·s⁻¹·m⁻³ = 3.4 × 10⁻⁴ s⁻¹ (Table A1);
  - lower-leg basal skin perfusion 2.9 × 10⁻⁴ s⁻¹ (Table 3).

  Against the model defaults (muscle 5.0 × 10⁻⁴, skin 4.0 × 10⁻⁴ s⁻¹), these are `perfusion_scale` **0.68 (muscle) and 0.73 (skin)**.
- **IT'IS database** (already in the ledger): muscle 6.68 × 10⁻⁴ s⁻¹ (3.37 × 10⁻⁴ to 1.71 × 10⁻³), which is `perfusion_scale` 1.34 (0.67–3.4).
- **Rink et al. 2017**, Adv Wound Care, "Standardized approach to quantitatively measure residual limb skin health…". In 5 transtibial residual limbs against 4 able limbs, skin perfusion was not significantly different by laser Doppler (liner on or off) or by laser speckle imaging. TcPO2 was lower. The sample is small, and the measurement covers skin microcirculation only.
- **Berli et al. 2020**, PLoS ONE 15:e0239930. Wearing a liner lowers residual-limb TcPO2; Rink's values were about 30 % lower. This is oxygen tension, not flow, so it is not converted to perfusion. It suggests the in-liner skin perfusion may be somewhat below the doffed value.

**Sourced range for residual-limb resting `perfusion_scale`: 0.67–1.34, with Gulati's 0.7 as the lowest sourced value.** The fitted 0.3 lies below every source.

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

## Result

To be added after the run.

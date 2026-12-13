# G4: residual-limb composition at sourced perfusion (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [R1](R1_sourced_resting_perfusion.md). R1 showed that the Ghoseiri bare limb (G4) alone holds the calibrated resting perfusion at 0.3, below every source. At the sourced 0.7 the model bare limb is 30.26 °C against 27.70 measured.

## Why composition

A one-at-a-time breakdown of the model bare limb at perfusion 0.7 (diagnostic, model code unchanged) gives these shifts:

| Change | Shift |
|---|---|
| Muscle perfusion × 0.3 | −1.4 °C |
| Arterial inflow 33 °C (instead of 35) | −1.2 °C |
| Exposed-skin convection 10 W/m²K (instead of 6) | −0.85 °C |
| Skin perfusion × 0.3 | −0.5 °C |
| Walls 2 K below air | −0.4 °C |
| Local skin vasoconstriction (H2.2a) | −0.3 °C |

The muscle core is the main heat source of the bare limb. The model's limb geometry is unsourced in the ledger.

## Evidence (read against the page images)

- **Bramley et al. 2021** (Ann Biomed Eng 49:3176, doi:10.1007/s10439-021-02858-0, Table 1), 10 transtibial residual limbs:
  - maximum calf circumference, median **290 mm** (250–450), which is a radius of 46.2 mm (39.8–71.6);
  - residual limb length 150 mm (100–300).

  The model's outer tissue radius (45 mm, circumference 283 mm) and length (0.14 m) are consistent with these. **The outer size is kept.**
- **Sherk, Bemben & Bemben 2010** (Arch Phys Med Rehabil 91:1077, Table 2), pQCT at 5 % of residual length above the distal end, 7 transtibial limbs:
  - muscle 1621.3 ± 710.6 mm² and fat 1862.9 ± 1397.4 mm²;
  - muscle is therefore **46.5 %** of the soft tissue;
  - DXA calf lean mass is 0.82 ± 0.34 kg in the residual limb against 2.35 ± 0.33 kg intact, so the muscle loss is not confined to the scan site.

  The model's muscle core fills **79 %** of the cross-section (5027 mm²), with no fat.
- **Fat conductivity 0.211 W/m·K** (IT'IS V5.0, as in H2.1).
- **What H2.1 did not test.** H2.1 added Sherk's fat *thickness* (10.6 mm) but kept a 34.4 mm muscle core, which is 2.3 times Sherk's muscle area. Sherk's composition, in which muscle is 46.5 % of the soft tissue, has not been tested.

## Change (in the evaluation process only; model code unchanged)

The geometry is patched as in `scripts/h21_bound.py` and `scripts/g3b_warm_start_fat.py`:
- the outer tissue radius stays at 45 mm;
- 2 mm of skin;
- inside it, a muscle core holding Sherk's muscle share of the area;
- the rest is fat, lumped with the skin into one layer of series conductivity.

| Case | Muscle share | Muscle radius | Fat | Layer (skin + fat) |
|---|---|---|---|---|
| **Central** | 0.465 | 29.3 mm | 13.7 mm | 15.7 mm |
| Fat −1 SD | 0.777 | 37.9 mm | 5.1 mm | 7.1 mm |
| Fat +1 SD | 0.332 | 24.8 mm | 18.2 mm | 20.2 mm |

**All cases share these settings:**
- `perfusion_scale` **fixed at 0.7** (R1, Gulati 2022), with only `hyperemia_factor` refitted;
- A1 on at its central setting (k 0.15, τ 30 min);
- the Mathur warm start (23 °C);
- the liner sensor read at the liner–socket interface.

**Approximation:** the lumped layer keeps the skin's perfusion and metabolism per volume. Fat perfusion (IT'IS 4.97e-4 s⁻¹) is close to the skin default (4e-4).

**References:**
- R1 "scale 0.7 + A1" (χ² 18.41; bare limb 30.26 °C);
- the current calibration with perfusion fitted at 0.3 (χ² 12.03; bare limb 28.63 °C).

LOSO is run for the central case.

## Predictions

- **P1.** The central composition lowers the bare limb by 1.0–2.5 °C from 30.26 °C, to 27.8–29.3 °C.
- **P2.** The fat insulates the walking heat from the socket. The Klute walking rise falls from 2.30 °C (R1) to 1.3–2.0 °C (measured 3.1).
- **P3.** G2 (Mathur 10 °C recovery, −0.73 in R1, measured −1.69) moves by no more than 0.3 °C.
- **P4.** χ² falls below 18.41 (R1 at 0.7) but stays above 12.03 (the fitted 0.3 bound).

## Decision rules (central case)

- **D1.** If χ² ≤ 12.03 and G4 |z| ≤ 1.5: propose sourced composition with sourced perfusion as the model's basis. That means a fat layer with Sherk's muscle share, implemented as proper model code in a separate item. The owner decides.
- **D2.** If G4 |z| ≤ 1.5 but χ² > 12.03: G4 is explained by anatomy. The observations that carry the remaining χ² (expected: the walking rises, G1) are named as the next gap. No default change.
- **D3.** If G4 |z| > 1.5: composition does not explain G4 at sourced perfusion. The next candidates are the arterial inflow to a bare limb at 23 °C and the exposed-skin convection.

## Result

To be added after the run.

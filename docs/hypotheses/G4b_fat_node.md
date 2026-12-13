# G4b: limb composition with a resolved fat node (pre-registration)

**Pre-registered 2026-12-14, before any run with the fat node.** It follows [G4](G4_limb_composition.md). G4 explained the Ghoseiri bare limb (z 1.33) with Sherk's composition. All other observations got worse: χ² rose from 18.41 to 50.38, the Peery donning rise was z 4.62 and the Klute walking rise fell to 0.77 °C. But G4 lumped 15.7 mm of skin and fat into one node, which is crude for transients. G4b repeats the comparison with the new opt-in fat node (roadmap 2.1, `Geometry.fat_thickness`). The fat now has its own temperature and heat capacity, between the muscle and a 2 mm skin layer.

## The fat node (implemented in the same change, off by default)

- **Geometry.** The layer order is muscle → fat → skin → liner → socket. `r_skin_out` = muscle radius + fat thickness + skin thickness.
- **Material.** Fat properties are IT'IS V5.0 means: k 0.211 W/m·K, ρ 911 kg/m³, c 2348 J/kg·K, perfusion 4.97e-4 s⁻¹ (scaled by `perfusion_scale`, with no exercise hyperaemia) and heat generation 461 W/m³.
- **Coupling.** The muscle couples to one fat ring: core resistance plus half the fat ring. The ring couples to each skin zone: half the fat ring plus half the skin layer, as a sector.
- **Default.** `fat_thickness` = 0 leaves the model unchanged. The full suite runs at the defaults.

## Scenarios (as G4, model code instead of a process patch)

| Case | Muscle radius | Fat | Skin |
|---|---|---|---|
| **Central** | 29.3 mm | 13.7 mm | 2 mm |
| Fat −1 SD | 37.9 mm | 5.1 mm | 2 mm |
| Fat +1 SD | 24.8 mm | 18.2 mm | 2 mm |

**All cases share these settings:**
- outer tissue radius 45 mm;
- `perfusion_scale` fixed at 0.7, with only `hyperemia_factor` refitted;
- A1 central;
- the Mathur warm start (23 °C);
- the liner sensor read at the liner–socket interface.

The skin node keeps its default properties: k 0.42, perfusion 4e-4 s⁻¹, 360 W/m³. The ledger notes that these resemble fat more than dermis. Switching the skin to dermis values is a separate question and is not part of this test.

LOSO is run for the central case. **References:** R1 at 0.7 with A1 (χ² 18.41, no fat) and the G4 lumped central case (χ² 50.38).

## Predictions

- **P1.** The bare limb is within ±0.3 °C of the lumped G4 value (28.80 °C), because the steady state is set by conduction, which the lumping already had right.
- **P2.** The Peery donning rise stays above 2.0 °C (z > 2.4). A cooler bare limb means a larger rise after donning. That is physics, not lumping.
- **P3.** The Klute walking rise stays below 1.5 °C (measured 3.1).
- **P4.** χ² stays above 30.

## Decision rules (central case)

- **D1.** If χ² ≤ 18.41: the lumping caused G4's transient misfit. Propose the sourced composition, with the fat node and perfusion 0.7, as the model's basis. The owner decides.
- **D2.** If χ² > 30 and the Peery, Klute and Mathur walking misfits persist: lumping is ruled out. The next gaps are named as the walking heat path through or around the fat, and the start state assumed for Peery's donning. H2.2b (walking skin perfusion) and H2.4 (friction) are to be re-tested on the sourced anatomy.
- **D3.** Otherwise (18.41 < χ² ≤ 30): report which observations change. No default change.

## Result

To be added after the run.

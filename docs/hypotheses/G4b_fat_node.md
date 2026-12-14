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

## Result (2026-12-14)

`scripts/g4b_fat_node.py` writes `docs/changes/metrics/g4b_fat_node.json`.

| Case | Hyperaemia (fitted) | χ² | χ²/dof | LOSO Σz² | Bare limb, G4 (meas 27.70) | Peery donning (meas 0.80) | Klute walk (meas 3.10) | G2 (meas −1.69) | Liner RMSE 10 / 25 °C |
|---|---|---|---|---|---|---|---|---|---|
| R1 reference (no fat) | 4.61 | 18.41 | 2.05 | 22.1 | 30.26 (z 3.09) | 1.29 | 2.30 | −0.73 | 1.05 / 0.97 |
| G4 lumped, central | 8.00 | 50.38 | 5.60 | 50.4 | 28.80 (z 1.33) | 3.11 | 0.77 | −0.45 | 2.42 / 0.68 |
| **G4b fat node, central** | **8.00 (bound)** | **22.17** | 2.46 | 22.2 | 29.25 (z 1.86) | 0.29 (z −1.03) | 0.96 (z −2.35) | −0.83 (z 1.71) | 1.96 / 0.65 |
| G4b fat −1 SD | 8.00 (bound) | 16.37 | 1.82 | | 29.91 (z 2.67) | 0.39 | 2.03 | −0.76 | 1.31 / 0.82 |
| G4b fat +1 SD | 8.00 (bound) | 24.30 | 2.70 | | 28.86 (z 1.40) | 0.22 | 0.72 | −0.96 | 2.30 / 0.67 |

**Predictions:**

- **P1 not confirmed.** The bare limb is 29.25 °C, 0.45 °C warmer than the lumped value (predicted within ±0.3). A likely reason, not tested here, is that the resolved 2 mm skin node keeps skin perfusion and conductivity at the surface, where the lumped layer had diluted them with fat.
- **P2 not confirmed.** The Peery donning rise is 0.29 °C, not above 2.0. The lumped rise of 3.11 °C (z 4.62) was an artefact of the lumping. A thin skin node over a fat node is the likely reason: it can follow the liner quickly while the fat changes slowly.
- **P3 confirmed.** The Klute walking rise stays below 1.5 °C (0.96).
- **P4 not confirmed.** χ² is 22.17, below 30.

**Decision: D3** (18.41 < 22.17 ≤ 30). No default change. What changes:

- **Lumping explained most of G4's failure.** χ² falls from 50.38 to 22.17. LOSO falls from 50.4 to 22.2, which is the same as R1 without fat (22.1). Between G4 and G4b, the observations change as follows:
  - The Peery donning rise recovers (z 4.62 → −1.03).
  - The Klute recovery improves (z 2.33 → 1.51).
  - G2 improves (z 2.48 → 1.71).
  - The walking rises barely change: Klute z −2.56 → −2.35, and Mathur 25 °C z −2.31 → −2.02.

  The lumped evaluation could not separate these effects.
- **The sourced anatomy still costs the walking rises.** At the central composition the remaining misfit is in:
  - the Klute walking rise (z −2.35);
  - the Mathur 25 °C and 10 °C walking changes (z −2.02 and −1.64);
  - G2 (z 1.71);
  - the bare limb (z 1.86).

  The hyperaemia factor is at its bound (8) in every case. One reading, not yet tested, is that hyperaemic muscle heat cannot reach the socket fast enough through 13.7 mm of fat.
- **Thinner fat fits better overall.** With fat at −1 SD (5.1 mm, muscle radius 37.9 mm) χ² is 16.37, below R1 without fat, but the bare limb is again too warm (z 2.67). Across −1 SD to +1 SD, the trade-off between the bare limb and the walking rises remains. It is much smaller than in G4.

## What it means

- **The fat node is needed.** Lumping skin and fat into one node changed the transient conclusions qualitatively. G4's reading of the Peery donning misfit as a consequence of the anatomy is withdrawn.
- **The remaining gap is the walking heat path.** On sourced anatomy (Sherk) and sourced perfusion (Gulati), the model cannot get enough of the walking heat to the socket: hyperaemia is at its bound and the Klute rise is about a third of the measured value. Two mechanisms are already implemented, opt-in, and should be re-tested on this anatomy and pre-registered:
  - H2.2b, walking skin perfusion: the skin warms directly, bypassing the fat;
  - H2.4, liner–socket friction heat: heat generated at the interface.
- **The skin node's properties.** With fat resolved, the 2 mm skin node is dermis. The defaults (perfusion 4e-4 s⁻¹, 360 W/m³) are fat-like; IT'IS dermis values are much higher (1.97e-3 s⁻¹, 1827 W/m³). This bears on both the bare limb and the walking rises, and is a candidate for its own pre-registered item.

## Re-run after S1 (2026-12-14)

Re-run with the verified fat node (perfused ring, two nodes), as pre-registered in [RS1](RS1_sourced_rerun.md). Metrics: `docs/changes/metrics/rerun_s1/g4b_fat_node.json`.

- **Central χ²:** 22.17 → 22.20. **Decision: D3, unchanged.**
- **Bare limb:** 29.25 → 29.67 °C (z 1.86 → 2.38).
- **Klute rest level:** 30.73 → 31.11 °C.
- **Walking and recovery changes:** each moves by at most 0.18 °C.
- The numbers above in this document are those of the single half-annulus node.

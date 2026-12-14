# W1: the walking heat path on sourced anatomy (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [G4b](G4b_fat_node.md) and [G4c](G4c_dermis_skin.md).

**The gap.** On sourced anatomy and perfusion, the walking rises are the remaining gap:
- the Klute walking rise is 0.94 °C against 3.1 °C measured (z −2.37);
- the Mathur 25 °C walking change is z −2.05.

Hyperaemia is at its bound (8) in every case.

**The candidates.** Two mechanisms already in the code (opt-in) bring walking heat to the interface without crossing the fat:
- **H2.2b, `skin_exercise_factor` E:** skin perfusion rises with walking;
- **H2.4, `interface_friction_w_m2` q:** friction heat at the liner–socket interface.

**Why re-test.** Both were bounded earlier, on the old process-patched fat layer, with perfusion refitted, no A1 and the old skin. They were not tested on the resolved fat node with sourced perfusion. W1 re-tests them within their sourced ranges on the G4c configuration.

## Configuration (G4c central, unchanged)

| Setting | Value |
|---|---|
| Composition | Sherk 2010, inside 2.5 mm of skin at a 45 mm outer radius (muscle 29.0 mm, fat 13.5 mm) |
| Dermis heat | 1827 W/m³ |
| `perfusion_scale` | 0.7, fixed |
| A1 | central |
| Mathur start | warm |
| Liner sensor | at the liner–socket interface |
| Refitted | only `hyperemia_factor` (1–8; Mortensen 2007 about 8-fold) |

## Sourced ranges (from the H2.2b and H2.4 evidence sections; not re-derived)

**E (walking skin perfusion relative to rest)**
- 1: off.
- 1.4: Tew et al. 2010, thigh skin during knee-extension exercise. This is the only during-exercise measurement found.
- 3.9: Hoffmann et al. 1995, calf reactive hyperaemia. This is a near-maximal response and a generous ceiling for walking.

**q (friction heat at full activity)**
- 0, 20 and 55 W/m², from published shear and slip.
- 55 W/m² requires peak shear held over the whole stride, and slip taken from bone–socket displacement, which overstates interface sliding. It is a generous ceiling.

**Grid.** E ∈ {1, 1.4, 3.9} × q ∈ {0, 20, 55}, nine cells. The (1, 0) cell reproduces G4c central. LOSO is run for the generous corner (E 3.9, q 55), the cell the decision rests on.

## Predictions

- **P1.** E 1.4 alone (q 0) changes the Klute walking rise by less than 0.3 °C.
- **P2.** At the generous corner (E 3.9, q 55), the Klute walking rise stays below 2.2 °C, so |z| > 1 remains.
- **P3.** At the corner, the Mathur 10 °C post-walk change (G2, measured −1.69, G4c −0.86) moves towards the measurement by at least 0.3 °C. The walking heat stops when walking stops, so the interface cools more afterwards.
- **P4.** No cell has χ² below 18.41, the R1 reference without fat.

## Decision rules

- **D1.** The corner reaches Klute |z| ≤ 1 and χ² ≤ 18.41. The walking heat path is then plausible within sources. Because the corner overstates both mechanisms by construction, nothing is adopted. Measuring calf skin blood flow during walking, or liner–socket slip, is named as the deciding experiment.
- **D2.** The corner leaves Klute |z| > 1. The walking heat path is then ruled out within sourced ranges on sourced anatomy. The Klute walking rise (G1) is recorded in the gap register as unexplained by tissue or interface physics in the model. The open explanations become the observation itself (Klute's measurement conditions; see G3) and the liner and socket side. No default change.
- **D3.** Otherwise (Klute |z| ≤ 1 but χ² > 18.41): report the trade-off and the observations that carry it. No default change.

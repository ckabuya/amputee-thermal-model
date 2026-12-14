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
- 3.9: Hoffmann et al. 1995 (doi:10.1159/000178950), calf skin reactive hyperaemia after a 3-min arterial occlusion. This is a near-maximal response and a generous ceiling for walking.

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

## Result (2026-12-14)

`scripts/w1_walking_heat_path.py` writes `docs/changes/metrics/w1_walking_heat_path.json`. The (1, 0) cell reproduces G4c central exactly. The bare limb is 29.43 °C (z 2.08) in every cell, because neither mechanism acts with the liner off.

| E | q (W/m²) | χ² | χ²/dof | Hyperaemia (fitted) | Klute walk (3.10) | Klute recovery (−0.90) | Peery walk (0.90) | G2: Mathur 10 °C recovery (−1.69) | Mathur 25 °C walk (1.43) | Mathur 25 °C recovery (0.48) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 22.74 | 2.53 | 8.00 (bound) | 0.94 (z −2.37) | −0.18 | 1.00 | −0.86 (z 1.66) | 0.40 (z −2.05) | 0.32 |
| 1 | 20 | 13.91 | 1.55 | 8.00 (bound) | 1.52 (z −1.73) | −0.70 | 1.30 | −1.05 (z 1.27) | 0.74 | 0.13 |
| 1 | 55 | **11.22** | 1.25 | 1.94 | 2.03 (z −1.17) | −1.27 | 1.63 | −1.47 (z 0.44) | 1.14 | −0.30 |
| 1.4 | 0 | 19.06 | 2.12 | 8.00 (bound) | 1.12 (z −2.18) | −0.34 | 1.14 | −0.96 (z 1.45) | 0.51 | 0.25 |
| 1.4 | 20 | 12.37 | 1.37 | 8.00 (bound) | 1.68 (z −1.56) | −0.85 | 1.43 | −1.15 (z 1.07) | 0.84 | 0.05 |
| 1.4 | 55 | 11.62 | 1.29 | 1.34 | 1.95 (z −1.26) | −1.24 | 1.67 | −1.54 (z 0.31) | 1.14 | −0.35 |
| 3.9 | 0 | 12.20 | 1.36 | 5.96 | 1.91 (z −1.31) | −1.08 | 1.87 | −1.55 (z 0.28) | 1.05 | −0.18 |
| 3.9 | 20 | 12.89 | 1.43 | 1.67 | 1.81 (z −1.42) | −1.10 | 1.87 | −1.67 (z 0.05) | 1.08 | −0.34 |
| **3.9** | **55** | 16.09 | 1.79 | **1.00 (lower bound)** | **2.25 (z −0.93)** | −1.55 (z −1.42) | 2.14 (z 2.49) | −1.83 (z −0.28) | 1.39 (z −0.07) | −0.56 (z −1.38) |

LOSO Σz² at the corner is 16.1.

**Predictions:** P1 and P3 confirmed; P2 and P4 not confirmed.

- **P1 confirmed.** E 1.4 alone raises the Klute walking rise by 0.18 °C (predicted under 0.3).
- **P2 not confirmed.** At the corner the Klute rise reaches 2.25 °C (z −0.93), just inside |z| ≤ 1.
- **P3 confirmed.** At the corner, G2 moves from −0.86 to −1.83 °C, 0.97 °C towards the measurement, and overshoots it by 0.14.
- **P4 not confirmed.** Seven of the nine cells have χ² below 18.41. The lowest is 11.22 (χ²/dof 1.25).

**Decision: D1.** At the corner, Klute |z| is 0.93 and χ² is 16.09, both within the rule. The corner overstates both mechanisms by construction, so nothing is adopted. The deciding measurements are calf skin blood flow during walking and liner–socket slip and shear during walking.

## What it means

- **The walking observations need a heat source at the interface or the skin.** On the fat-node configuration, friction or walking skin perfusion within its sourced range brings χ² to 11.2–13.9.
  - That is comparable to the earlier configurations (χ² 10.0–12.0, for example the reference with A1 at 11.03).
  - Those earlier fits needed resting perfusion at 0.3, below every source. Here perfusion, composition and dermis are all sourced.
  - In the earlier bounds (H2.2b, H2.4, on the old patched layers), these mechanisms did not close the gaps. The fat node changed that verdict.
  - G2 is within |z| < 1 in five cells, which no earlier candidate achieved. All five have reduced muscle hyperaemia (1.0–5.96, below the sourced value of about 8).
- **The corner is not physiologically consistent, so D1 is qualified.**
  - The fit reaches it by setting muscle hyperaemia to 1 (none). That contradicts the about 8-fold rise measured during exercise (Mortensen 2007).
  - At the corner the Peery walking rise overshoots (z 2.49) and the Klute recovery is too negative (z −1.42).
  - The cells that have a walking heat source and keep hyperaemia at its sourced level (8, at the bound) are E 1.4 with q 20 and E 1 with q 20. There, Klute is z −1.56 and −1.73, G2 is z 1.07 and 1.27, and χ² is 12.4 and 13.9.
  - Within fully sourced physiology, the walking rise is therefore improved but not closed.
- **The 25 °C contrast remains.** Every cell that closes G2 cools the Mathur 25 °C final rest below zero, against +0.48 °C measured. The model's 10 °C and 25 °C recoveries still move together, as in H2.4.
- **G4 is unaffected.** The bare limb stays at z 2.08 in every cell.
- **No default change.** W1 sets the measurement request for the gap register: calf skin blood flow during walking, liner–socket slip and shear during gait, and muscle hyperaemia in the residual limb.

## Re-run after S1 (2026-12-14): decision changes to D2

Re-run with the verified fat node (perfused ring, two nodes), as pre-registered in [RS1](RS1_sourced_rerun.md). Metrics: `docs/changes/metrics/rerun_s1/w1_walking_heat_path.json`.

| Cell | χ² (old → new) | Klute walking rise, z (old → new) | G2 z (old → new) |
|---|---|---|---|
| E 1, q 0 | 22.74 → 22.97 | 0.94 → 1.01 °C, −2.37 → −2.30 | 1.66 → 1.61 |
| E 1.4, q 20 (sourced hyperaemia) | 12.37 → 14.34 | 1.68 → 1.67 °C, −1.56 → −1.57 | 1.07 → 1.13 |
| E 3.9, q 55 (corner) | 16.09 → 15.43 | 2.25 → 2.04 °C, −0.93 → −1.16 | −0.28 → 0.13 |

- **Decision: D2 by the rule above.** The corner leaves Klute |z| > 1 (1.16), and no cell reaches |z| ≤ 1: the closest is −1.16 to −1.17.
  - The walking heat path is **ruled out** as the explanation of the Klute walking rise within sourced ranges on sourced anatomy.
  - G1 is recorded in the gap register as unexplained by the tissue and interface physics in the model.
  - The open explanations become the observation itself (socks over the liner in 8 of 9 participants, sensor contact, start state; see G3) and the liner and socket side.
  - No default change, as before.
- **What still stands from the result above:**
  - These sources improve the overall fit (χ² 13.0–15.6 in every cell with friction or E 3.9, against 23.0 without).
  - G2 reaches |z| < 1 in five cells, all with reduced muscle hyperaemia.
  - The 25 °C contrast is still missed.
- **The P2 note above is superseded.** P2 predicted the corner would stay below 2.2 °C with |z| > 1. On the verified fat node that now holds: 2.04 °C, |z| 1.16.

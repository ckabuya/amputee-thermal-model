# RS1: re-running the sourced-configuration results with the verified fat node (pre-registration)

**Pre-registered 2026-12-14, before any run.** [S1](S1_split_fat_node.md) decided D1: the fat node's defaults became the perfused ring with two nodes, verified against the resolved reference. The same rule requires the sourced-configuration results to be re-run.

Those results were produced with the single half-annulus fat node. [V1](V1_fat_lumping_error.md) showed that this node leaves the lumped interface too cold in steady state: by 0.33 °C at 23 °C and by 0.69 °C at 10 °C (rest, A1 off).

The sourced configuration is now the headline model basis (owner decision, 2026-12-14). These re-runs give its figures.

## What is re-run (scripts unchanged)

| Item | Script | Original decision |
|---|---|---|
| [G4b](G4b_fat_node.md) | `scripts/g4b_fat_node.py` | D3 (χ² 22.17) |
| [G4c](G4c_dermis_skin.md) | `scripts/g4c_dermis_skin.py` | D1, immaterial |
| [W1](W1_walking_heat_path.md) | `scripts/w1_walking_heat_path.py` | D1, plausible within sources, nothing adopted |
| [H2.3 recompute](H2.3_sweat_evaporation.md) | `scripts/h23b_bound.py` | D1, ruled out and closed |
| [Bayes refresh](../bayesian_calibration.md) | `scripts/bayes_calibration.py` | report only; C 7/10, D 9/10 |

The scripts pick up the new fat-node defaults and nothing else. Every configuration, grid, observation and threshold stays as originally registered.

The new outputs go to `docs/changes/metrics/rerun_s1/`. The original JSONs stay in place as the record of each item.

## Predictions

The V1 offset is warm-ward and largest where the heat flux through the fat is largest. Removing it should therefore warm every interface and skin value, and change the walking changes much less than the levels.

- **Q1. Bare limb.** It warms by 0.2–0.8 °C, so the Ghoseiri z rises from 2.08 to 2.3–3.0 (G4c central). The bare limb is the remaining misfit, and it gets worse.
- **Q2. Klute rest level.** It warms by 0.2–0.6 °C (G4c central, 30.91 °C before).
- **Q3. Walking and recovery changes.** Every walking and post-walk change, for Klute, Peery and Mathur in G4c central, moves by less than 0.2 °C. V1's walking-response error was at most 0.14 °C.
- **Q4. G4b.** Still D3: 18.41 < χ² ≤ 30.
- **Q5. G4c.** Still D1 (immaterial) against the re-run G4b.
- **Q6. W1.** The corner still reaches Klute |z| ≤ 1. Whether χ² at the corner stays at or below 18.41 is not predicted. It was 16.09, and the bare-limb term alone may add 1–5. If it rises above 18.41, the rule gives D3 instead of D1. Neither adopts anything.
- **Q7. H2.3.** The response per W/m² changes by less than 25 %, and the largest sweat cooling at the subject's escape factor stays below 0.05 °C. Still D1, ruled out.
- **Q8. Bayes.**
  - Set-ups A and B (no fat) reproduce their refresh results exactly.
  - C's LOSO coverage changes by at most one observation.
  - D keeps coverage of at least 8/10, with the bare limb still missed.

## Decision rules

- **RD1.** Each item's own pre-registered decision rule is re-applied to the re-run numbers, with its thresholds unchanged. Each item's document gets a dated section, "Re-run after S1", with old and new numbers and the resulting decision.
- **RD2.** Where a decision changes, the change and the consequence that the item's rule attaches to it are stated. Nothing is adopted beyond what that rule says. W1's E 1.4 / friction 20 W/m² stays labelled as chosen after seeing the data.
- **RD3.** The re-run numbers replace the old ones as the sourced-basis figures used from here on: the physics paper, the mentor summary and the gap register.
- **RD4.** If Bayes set-ups A or B do not reproduce, the re-run is stopped and the cause is found before anything is reported. Those set-ups have no fat, so a difference would mean an unintended change.

## Result (2026-12-14)

All five scripts were run unchanged with the S1 defaults, writing to `docs/changes/metrics/rerun_s1/`.

### Headline numbers

| Item | Before (single half-annulus node) | After (perfused ring, 2 nodes) | Decision |
|---|---|---|---|
| G4b central | χ² 22.17 | χ² 22.20 | D3, unchanged |
| G4c central | χ² 22.74 | χ² 22.97; against re-run G4b, Δχ² 0.77 and largest \|Δz\| 0.28 (Peery rest) | D1 (immaterial), unchanged |
| W1 corner (E 3.9, q 55) | Klute rise 2.25 °C (z −0.93), χ² 16.09 | Klute rise 2.04 °C (z −1.16), χ² 15.43 | **D1 → D2** |
| H2.3 recompute | 0.043 °C per W/m²; cooling at 10 °C ≤ 0.028 °C | 0.039 °C per W/m²; cooling at 10 °C ≤ 0.026 °C (0.028 at 25 °C) | D1 (ruled out), unchanged |
| Bayes A / B | 8/10 / 8/10 | identical, to the last digit | — |
| Bayes C | perfusion 1.14 [0.47, 1.92]; 7/10 | perfusion 0.87 [0.39, 1.66]; 7/10 | report only |
| Bayes D | perfusion 0.68 [0.34, 1.36]; 9/10, bare limb missed by 0.40 °C | perfusion 0.56 [0.30, 1.02]; 9/10, bare limb missed by 0.72 °C | report only |

### G4c central, observation by observation (old → new model value)

- **Levels.** The Klute rest level rises from 30.91 to 31.25 °C (z −0.06 → +0.17). The bare limb rises from 29.43 to 29.81 °C (z 2.08 → 2.54).
- **Changes.** Each moves by at most 0.16 °C:
  - Klute walk +0.06, Klute recovery −0.09;
  - Peery rest +0.04, Peery walk 0.00;
  - Mathur 10 °C walk +0.16, 10 °C recovery −0.02;
  - Mathur 25 °C walk +0.02, 25 °C recovery −0.04.

### Predictions

Q1–Q5, Q7 and Q8 confirmed; Q6 not confirmed.

- **Q1 confirmed.** The bare limb warms by 0.39 °C (predicted 0.2–0.8), and the Ghoseiri z is 2.54 (predicted 2.3–3.0).
- **Q2 confirmed.** The Klute rest level warms by 0.34 °C (predicted 0.2–0.6).
- **Q3 confirmed.** Every walking and recovery change in G4c central moves by at most 0.16 °C (predicted under 0.2).
- **Q4 confirmed.** G4b χ² is 22.20, so D3.
- **Q5 confirmed, narrowly.** Against the re-run G4b, |Δχ²| is 0.77 (rule: under 1) and the largest |Δz| is 0.276 (rule: under 0.3), so D1.
- **Q6 not confirmed.** The corner no longer reaches Klute |z| ≤ 1: the rise is 2.04 °C, z −1.16. No cell of the grid does: the closest is −1.16, and in the cells with sourced hyperaemia (8) it is at best −1.57.
  - The reason was not isolated. The corner's fitted hyperaemia is 1.0 in both runs. V1 compared the old node without a walking heat path, where its walking rise was slightly too small, so V1 does not show how the old node behaved with friction and E 3.9 on.
- **Q7 confirmed.** The response is 0.039 °C per W/m² (−9 %). The largest cooling at the subject's escape factor is 0.026 °C at 10 °C and 0.028 °C at 25 °C.
- **Q8 confirmed.**
  - A and B reproduce exactly (RD4 satisfied).
  - C stays at 7/10, with the same three misses: bare limb, Klute walk, Mathur 25 °C walk.
  - D stays at 9/10, with the bare limb still missed.

### Decisions (RD1, RD2)

- **G4b D3, G4c D1, H2.3 D1:** unchanged.
- **W1: D2 by its own rule** (corner Klute |z| > 1).
  - The walking heat path, exercise skin perfusion and interface friction over their full sourced ranges is **ruled out** as the explanation of the Klute walking rise on sourced anatomy.
  - G1 is recorded in the gap register as unexplained by the tissue and interface physics in the model.
  - Following W1's D2, the open explanations are the observation itself and the liner and socket side. On the observation side: 8 of 9 Klute participants wore socks over the liner, there is sensor contact, and there is the start state (G3).
  - Nothing was adopted under D1, so no default changes.
- **Bayes C and D (report only).** The perfusion posteriors move down but stay inside the sourced range (Gulati 0.7; IT'IS 0.67–3.4). Their 95 % intervals contain 0.7. In D the lower end now reaches the 0.3 bound (4 % of the mass there), because the warmer bare limb pulls perfusion down.

## What it means

- **The sourced-basis figures now rest on a verified fat node (RD3).**
  - The levels moved by about 0.35–0.4 °C, consistent with V1's steady offset of 0.33 °C at 23 °C.
  - The changes the model is judged on moved by less than 0.2 °C in the central configuration.
- **The bare limb (G4) is the largest remaining misfit on the sourced basis.** The model is 2.1 °C too warm (29.81 against 27.7 ± 0.83 °C, z 2.54), and it is missed out of sample in every set-up.
  - The 12-site measurement spans 3.5 °C, distal to middle (Ghoseiri 2021). The model is one circumferential, axially uniform mean, and bone is not included.
  - The bone bound and the distal-end scope note (owner decision 2026-12-14) therefore bear directly on G4.
- **The walking rise (G1) is a cleaner open question than before.**
  - With the fat lumping error removed, no combination of sourced walking heat sources reaches the Klute rise. That holds even with muscle hyperaemia set to none.
  - What W1 showed still stands: these sources improve the overall fit: χ² 13.0–15.6 in every cell with friction or E 3.9, against 23.0 without them and bring G2 within |z| < 1 in five cells. But they do not explain G1.
  - The question moves to the measurement and the prosthesis side. This is a sharper measurement request: liner-surface temperature during walking, with and without socks, at a documented start state.
- **The figures in the private drafts that quote the old numbers must be updated.** These are the Bayes C and D numbers and W1's D1.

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

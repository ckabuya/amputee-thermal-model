# SB1: skin buffering in the Mathur 10 °C session (pre-registration)

**Pre-registered 2026-12-18, before any run of the levers below.** It follows [G3b](G3b_warm_start_with_fat.md). There, the fat layer made the early skin response larger, not smaller. G3b concluded that "the buffering needs stronger coupling of the skin to the warm core, or weaker coupling to the liner", which the gap register lists as not yet tested.

## The observations

Mathur 2016 data, `docs/changes/metrics/mathur_2016_targets.json`. The 10 °C sessions are shown per subject. The skin is under the liner; the liner sensor is between liner and socket.

| 10 °C | First rest (0–10 min) | Walk (10–20 min) | Final rest (20–35 min) |
|---|---|---|---|
| Subject 1, skin / liner | −0.19 / −1.73 °C | −0.29 / −0.94 °C | −1.54 / −1.14 °C |
| Subject 2, skin / liner | +0.15 / −2.81 °C | +0.78 / −1.12 °C | −1.84 / −1.32 °C |
| Sourced model, skin / liner | −0.91 / −3.03 °C | −0.82 / −2.18 °C | −0.89 / −0.03 °C |

The model row is the W1 re-run configuration with hyperaemia 8, warm start 23 °C, mean of the two subjects' prostheses. It is quoted here as the baseline; no lever has been run.

- **First rest.** The measured skin holds level while the liner cools by 1.7–2.8 °C.
- **Final rest.** The measured skin cools by more than the liner beside it, in both subjects.
- **The model** cools at nearly the same rate in all three phases. It is a single relaxation from the warm start towards the chamber.

**Why a coupling that never changes is in doubt.** In a passive skin node, the skin temperature is roughly a weighted mean of three things:
- the deeper tissue;
- the liner;
- the arterial blood that perfuses it.

The weights are set by the couplings. Constant weights that hold the skin level while the liner cools should also hold it in the final rest. For the skin to fall further than the liner, the tissue or the blood must cool, or the weights must shift towards the liner. SB1 tests whether the couplings named by G3b, at the most buffering ends of their sourced ranges, can produce both phases anyway. Time-varying inputs already in the model can act through those weights: the A1 arterial cooling, and hyperaemia fading after the walk.

## Targets

These use the calibration rule for Mathur changes: SD of the two subjects, floored at 0.5 °C.

| Quantity | Measured | SD | Baseline model |
|---|---|---|---|
| First-rest skin change, 10 °C | −0.02 °C (−0.19 / +0.15) | 0.5 | −0.91 °C |
| G2: final-rest skin change, 10 °C | −1.69 °C (−1.54 / −1.84) | 0.5 | −0.89 °C |
| Shape contrast, 10 °C (final rest minus first rest) | −1.67 °C (−1.35 / −1.99) | report only | +0.02 °C |
| First-rest skin change, 25 °C | +0.45 °C (+0.21 / +0.68) | 0.5 | +0.14 °C |

## Levers (sourced ranges, at the buffering end)

| Factor | Level 0 (current) | Level 1 (buffering end) | Source |
|---|---|---|---|
| **F1. Tissue perfusion** (stronger skin–core): skin perfusion | 4.0e-4 1/s (assumed; below the IT'IS skin range) | 3.23e-3 1/s | IT'IS V5.0 skin, upper end (doi:10.13099/VIP21000-05-0) |
| F1. Fat perfusion | 4.97e-4 1/s | 9.60e-4 1/s | IT'IS V5.0 fat, upper end |
| **F2. Tissue conduction** (stronger skin–core): skin k | 0.42 W/mK | 0.498 W/mK | IT'IS V5.0 skin, upper end |
| F2. Fat k | 0.211 W/mK | 0.24 W/mK | IT'IS V5.0 fat, upper end |
| **F3. Liner conduction** (weaker skin–liner): subject 1's Technogel liner k | 0.14 W/mK | 0.085 W/mK | Klute et al. 2007, lowest measured liner (doi:10.1080/03093640601042554) |

- **Perfusion scale.** `perfusion_scale` 0.7 multiplies every tissue perfusion, as on the sourced basis.
- **IT'IS is a whole-body average.** Its upper ends are generous for a resting lower leg in a cold room.
- **Subject 2's Pe-lite liner** is already at 0.085 W/mK, so F3 changes subject 1 only, and the Mathur study only.
- **Where F1 and F2 apply.** Both are tissue properties, so they apply to every study.
- **Grid.**
  - The full factorial 2³ = 8 cells, each with `hyperemia_factor` refitted (1–8) as on the sourced basis.
  - **Joint cell J:** F1 + F2 + F3 together with W1's sourced walking heat path (E 1.4, q 20 W/m²). That heat switches off when the walk ends.
  - LOSO for the all-buffering corner (F1 + F2 + F3) and for J.
- **No model code changes.** These are existing parameters within the verified fat ring (S1), so no new lumping check is needed.

## Predictions

- **P1.** F1 alone moves the 10 °C first-rest skin change towards the measurement by at least 0.3 °C.
- **P2.** No coupling-only cell has a 10 °C shape contrast below −0.5 °C.
- **P3.** F1 alone warms the Ghoseiri bare limb (G4 z rises from 2.54).
- **P4.** J's 10 °C shape contrast is at least 0.3 °C more negative than the all-buffering corner's.

## Decision rules

- **D1.** Some coupling-only cell has |z| ≤ 1 for both the 10 °C first-rest change and G2. Constant skin coupling within sources then explains the buffered first rest and the post-walk cooling together.
  - The owner decides whether the sourced preset takes the sourced skin perfusion. Skin perfusion is *assumed* in the ledger.
  - No model default changes.
- **D2.** No coupling-only cell has both. Constant skin coupling is then ruled out as the explanation of the two together.
  - The gap register records that G2 and the buffered first rest need a process that changes during the session, after the walk.
  - The candidates already named: perfusion falling after exercise in the cold; the walking heat path switching off; sensor contact changing after walking.
  - No change.
- **J, reported alongside.** If J has both |z| ≤ 1, the two phases are within reach only when the walking heat path switches off after the walk. That ties G2 to the same deciding measurements as G1: skin blood flow during walking, and liner–socket slip.

**Reported for every cell:** χ², the other observations, and the 25 °C first rest.

**Conditional on the warm start.** Every statement here is conditional on the warm start (pre-ambient 23 °C, G3). The first rest may partly reflect a pre-session history that Mathur did not report.

Nothing is adopted by this pre-registration.

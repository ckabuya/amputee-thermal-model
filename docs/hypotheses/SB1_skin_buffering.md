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

## Result (2026-12-18)

Run with `scripts/sb1_skin_buffering.py`. Metrics: `docs/changes/metrics/sb1_skin_buffering.json`. The baseline reproduces the W1 re-run (χ² 22.97) and the quoted first rest (−0.91 °C). In every cell, the trajectory's final rest equals the calibration's G2 value.

| Cell | χ² | 10 °C first rest (z) | G2 (z) | Shape 10 °C | Bare limb (z) |
|---|---|---|---|---|---|
| Baseline | 22.97 | −0.91 (−1.77) | −0.89 (+1.61) | +0.02 | 29.81 (+2.54) |
| F3 (liner k 0.085) | 22.13 | −0.79 (−1.54) | −0.92 (+1.53) | −0.13 | 29.81 (+2.54) |
| F2 (conduction) | 23.26 | −0.87 (−1.70) | −0.85 (+1.67) | +0.02 | 29.96 (+2.73) |
| F2+F3 | 22.46 | −0.76 (−1.47) | −0.89 (+1.60) | −0.13 | 29.96 (+2.73) |
| F1 (perfusion) | 36.99 | −0.90 (−1.75) | −1.38 (+0.62) | −0.49 | 31.97 (+5.15) |
| F1+F3 | 36.72 | −0.80 (−1.56) | −1.48 (+0.42) | −0.68 | 31.97 (+5.15) |
| F1+F2 | 38.14 | −0.86 (−1.69) | −1.37 (+0.63) | −0.51 | 32.07 (+5.27) |
| F1+F2+F3 (all-buffering corner) | 37.90 | −0.77 (−1.50) | −1.47 (+0.44) | −0.70 | 32.07 (+5.27) |
| J: corner + E 1.4, q 20 | 38.73 | −0.77 (−1.50) | −1.53 (+0.32) | −0.76 | 32.07 (+5.27) |

Measured: first rest −0.02 °C; G2 −1.69 °C; shape −1.67 °C.

- **Hyperaemia.** The refitted muscle hyperaemia is 8 (upper bound) in every coupling cell, and 2.04 in J.
- **LOSO.** Corner 38.2; J 40.0.
- **The 25 °C first rest** stays at +0.12 to +0.14 °C (measured +0.45 °C).

**Predictions.**
- **P1 falsified.** Perfusion at the IT'IS upper end leaves the first rest where it was: −0.90 against −0.91 °C.
- **P2 falsified.** Perfusion cells reach a shape contrast of −0.49 to −0.70 °C.
- **P3 confirmed.** Perfusion warms the bare limb to 31.97 °C (z 5.15).
- **P4 falsified.** J's shape is only 0.06 °C more negative than the corner's.

**Decision: D2.** No coupling cell brings the first rest within |z| ≤ 1; the closest is −0.76 °C (z −1.47). Constant skin coupling is ruled out as the explanation of the buffered first rest together with the post-walk cooling. J does not have both either. No change.

## Post hoc diagnostic (not part of the decision)

Why does perfusion deepen the post-walk cooling without buffering the first rest? The same baseline and F1 cells were run with the A1 arterial cooling switched off (`arterial_cold_coeff` 0). Hyperaemia was refitted as before.

| A1 | Cell | First rest | G2 | Shape |
|---|---|---|---|---|
| Central (0.15) | Baseline | −0.91 | −0.89 | +0.02 |
| Central (0.15) | F1 | −0.90 | −1.38 | −0.49 |
| Off | Baseline | −0.86 | −0.63 | +0.23 |
| Off | F1 | −0.72 | −0.76 | −0.03 |

- **With A1 off, perfusion adds only 0.13 °C** of post-walk cooling, against 0.49 °C with A1 on. Most of F1's G2 gain is the arterial blood cooling with time in the cold room, carried to the skin by the stronger perfusion.
- **Coupling passes on a time-varying input; it does not create one.** The model's only time-varying input of that kind, A1's slow arterial cooling, acts on every phase, so it cannot hold the first rest level.

## What it means

- **Neither lever buffers the first rest within sourced ranges.**
  - Stronger skin–core coupling (perfusion, conduction) does not.
  - Weaker skin–liner coupling (the lowest measured liner conductivity) moves it by at most 0.15 °C.
  - The measured first rest stays 0.75 °C or more above every cell.
- **Perfusion at the IT'IS upper end moves G2 within |z| ≤ 1.** But it warms the bare limb by 2.2 °C (G4 z 2.5 → 5.2) and raises χ² from 23 to 37. G2 and G4 again pull perfusion in opposite directions, as A1 found.
- **The gap register records** that the buffered first rest and the post-walk cooling at 10 °C need a process that changes during the session. The candidates:
  - (i) skin or limb perfusion that falls after exercise in the cold;
  - (ii) a pre-session history the warm start does not capture. The first rest may still include re-warming after donning; Mathur did not report the history.
  - (iii) the thermistor's contact or a sweat film that changes after walking.

  Each needs a measurement the published data do not have: skin blood flow (laser Doppler) through a cold session, or a session with documented pre-conditioning.

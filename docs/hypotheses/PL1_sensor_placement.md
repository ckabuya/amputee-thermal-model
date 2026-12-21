# PL1: sensor placement and observability (pre-registration)

**Pre-registered 2026-12-22, before any run.** Roadmap 4.2, issue #90 (part of #76). It is the second of four sensor studies (Z1 zeroing, PL1 placement, ST1 the sensor's own thermal effect, MA1 motion artefacts and dropouts).

**Provisional.** Like Z1, PL1 runs on the current model (v0.4.0 physics, unchanged since). Its result is labelled provisional. The same script is re-run unchanged on the frozen baseline at roadmap 4.1, and the decision is confirmed or revised there.

## Question

How far does a lesion's thermal signal reach the sensors? Three parts:

1. **Coverage.** How much of the lesion must the localized sensor see before the lesion stops being detectable?
2. **Layer.** Does a sensor on the skin (the skin-liner interface) see more than a sensor embedded in the liner?
3. **Lesion size.** How does the contrast a perfect sensor sees depend on the size of the lesion?

## What the lumped model can and cannot say

The model has two regions per limb: intact and localized ([`core/solver.py`](../../src/amputee_thermal_model/core/solver.py)).

- **The localized region is a strip.** It is a sector of the circumference with angle 2π·α (`localized_fraction` α, 0.08–0.25 in the cohort), running the full residual-limb length. It is not a round patch. It exchanges heat with the intact sector through circumferential conduction within each layer (`lateral_G`).
- **There is no in-plane position.** A sensor is "on the lesion" or "on intact skin", and nothing in between. The sensor model represents partial coverage by a mixing weight, the overlap o: the localized sensor reads o·T_loc + (1 − o)·T_intact ([`data/sensors.py`](../../src/amputee_thermal_model/data/sensors.py)). In the cohort o ~ U(0.5, 1), drawn per session.
- **The liner is one node per region.** The model gives the interface (skin side of the liner) and the mid-liner temperature. It has no separate outer liner surface, so that layer is not studied.

So PL1 answers coverage in terms of o, not in millimetres. Turning o into a sensor–lesion distance needs an in-plane spatial model, which this model does not have. That mapping is left to a spatial model or the bench phantom, and is listed as a limitation. Likewise, the size results describe the width of a full-length strip. A round patch of the same width loses more heat sideways, so the strip is expected to overstate the contrast of a small patch.

## Settings

The cohort and evaluation are those of `scripts/ml_holdout_report.py`, row D, as in Z1:
- default basis, 8 subjects per condition, 4 conditions;
- ambients 10/20/25/30 °C, RH 0.35/0.60/0.85;
- cohort seed 42, benign regional variation SD 0.25;
- random forest with 200 trees, GroupKFold(6) by subject;
- climate holdout with the test subjects excluded from training, and the liner holdout.

### Part 1: coverage (fixed overlap)

| Setting | Sensor model | Features |
|---|---|---|
| **D** (baseline) | `SensorModel()`, o ~ U(0.5, 1) | sensor_only (9) |
| **O100** | `SensorModel()` with o fixed at 1.0 | sensor_only |
| **O75** | o fixed at 0.75 | sensor_only |
| **O50** | o fixed at 0.5 | sensor_only |
| **O25** | o fixed at 0.25 | sensor_only |
| **O0** | o fixed at 0 (the localized sensor sees no lesion) | sensor_only |
| **I** (reference) | `SensorModel.ideal()`: no sensor error, o = 1 | sensor_only |

- A fixed o is `SensorModel(overlap_min=o, overlap_max=o)`. No code change is needed. The overlap draw stays in the session stream, so the other draws are those of D.
- **Seeds.** D and O0–O100 run with sensor seeds 42, 43 and 44; I is deterministic and runs once. The decision uses the mean over the three seeds. The subject-label permutation test (39 permutations) runs at seed 42 for D and O0 only.
- **Primary metric:** the subject + climate holdout accuracy (mean over the four held-out climates), sensor_only. GroupKFold accuracy and the liner holdout are also reported.
- **Observability metric** (no classifier): the area under the ROC curve (AUC) of the single feature `mean_hotspot_diff_c` (localized − intact interface, mean over the session), lesion sessions against healthy sessions. It is computed separately for `pre_ulcer_hotspot` and `ulcer_wound`, with sessions as units, and is descriptive: sessions of one subject are not independent. AUC 0.5 means no information; the sign of the contrast is kept (AUC below 0.5 means the lesion reads cooler).
- **With zeroing (secondary).** Because the sensor offset may mask the effect of coverage, O100, O50 and O0 are repeated with the 2-min pre-donning zeroing recommended by Z1 (`zeroing_window_min=2.0`), seed 42.

### Part 2: layer

- The liner_only feature set (11 features, liner node) is run for D, O100 and I, seed 42.
- The two feature sets differ in content, not only in layer. The clean layer comparison is therefore the single-feature AUC of the liner contrast `mean_liner_loc_diff_c` (localized − intact liner) against the interface contrast `mean_hotspot_diff_c`, in the same sessions and with the same sensor model (O100, and I).
- With ideal sensors, the attenuation ratio is the session's mean liner contrast divided by its mean interface contrast, reported as the median over lesion sessions.

### Part 3: lesion size

- Each lesion subject of the cohort (8 `pre_ulcer_hotspot`, 8 `ulcer_wound`) is re-simulated with α replaced by 0.02, 0.05, 0.08, 0.15, 0.25 and 0.35, at 20 °C and RH 0.60; all other parameters are kept.
- The output is the session-mean contrast with ideal sensors at the interface and at the liner. For each condition and α, the median over the 8 subjects is reported.
- The detection floor is the 95th percentile of |`mean_hotspot_diff_c`| among healthy sessions under the D sensor model, seed 42. The smallest α whose median interface contrast exceeds it is reported, and again for the healthy floor of the Z1 zeroed sensors.
- α 0.02, 0.05 and 0.35 are outside the cohort range and labelled as such.

### Sourced check

O100 and O0 are repeated on the sourced basis, seed 42.

## Predictions

Written before any run.

- **P1.** The lesion strip carries information: O100 − O0 ≥ 0.05 in the primary metric.
- **P2.** Accuracy does not rise as coverage falls: each of O100, O75, O50, O25 is at least the next lower-coverage setting minus 0.02.
- **P3.** D is within 0.03 of O75 (its mean overlap is 0.75).
- **P4.** At O0 the interface contrast carries no lesion information: its AUC for each lesion condition against healthy is between 0.40 and 0.60. (A check of the implementation.)
- **P5.** The liner sees less than the interface. At O100, |AUC − 0.5| of the liner contrast is below that of the interface contrast for both lesion conditions, and the median ideal attenuation ratio is below 1 for both.
- **P6.** A wider strip gives a larger contrast. For both lesion conditions, the median ideal interface contrast increases in absolute value with α over the whole sweep.
- **P7.** On the sourced basis, O100 − O0 has the same sign as on the default basis and at least half its size.

## Decision rules

The coverage tolerance o* is the smallest fixed overlap (from 0, 0.25, 0.5, 0.75, 1.0) whose mean primary metric is within 0.03 of O100's.

- **D1. o* ≤ 0.5.** Placement is tolerant: a localized sensor that sees half the lesion keeps the accuracy. The recommendation is to place localized sensors where lesions are expected, without needing them centred.
- **D2. o* = 0.75.** Coverage matters: the sensor must sit mostly on the lesion. The recommendation is a sensor spacing no larger than the smallest lesion of interest (dense arrays).
- **D3. o* = 1.0.** Only a sensor centred on the lesion keeps the accuracy. Sparse sensors are then unlikely to work, and the recommendation is to plan for dense arrays or mapping.
- If P1 fails, the lesion strip carries no usable information on this cohort; D1–D3 are not applied and the result is recorded as such.

**Layer.** If P5 holds, interface sensors are recommended over liner-embedded ones for lesion detection. If it fails, the liner is recorded as adequate on the current model.

**Size.** The smallest detectable α is reported, with the strip caveat. It is not a decision.

**PL1 changes no default and adds no option.** It adds no row to the release ablation, because the ablation already contains the realistic overlap (row D) and the ideal case (row B).

**Guards.**
- D at seed 42 must reproduce the v0.4.0 values: sensor_only GroupKFold accuracy 0.518 and subject + climate holdout 0.448, to three decimals. Otherwise the run stops and the difference is explained first.
- All predictions are reported whatever D1–D3 decide.
- Nothing about the physics changes.

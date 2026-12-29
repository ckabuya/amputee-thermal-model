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

## Result (2026-12-22, provisional)

Run with `scripts/pl1_sensor_placement.py` on the configuration fixed above (pre-registration commit f9b31ac; code commit a53f935). Metrics: [`docs/changes/metrics/pl1_sensor_placement.json`](../changes/metrics/pl1_sensor_placement.json). Run time 20 min.

**Guard.** D at seed 42 reproduces v0.4.0 exactly: GroupKFold 0.518 and subject + climate holdout 0.448.

**Disclosure.** Before the full run, a smoke test of the script ran on a smaller cohort (4 subjects per condition, 2 permutations, guard skipped) to check that every code path works. It ran after the pre-registration was committed and changed nothing in it.

### Part 1: coverage (default basis, sensor_only, mean over sensor seeds 42–44, range in brackets)

| Setting | Subject + climate holdout | GroupKFold | Liner holdout | Interface-contrast AUC, pre-ulcer / ulcer (seed 42) |
|---|---|---|---|---|
| I (ideal sensors, o = 1; one run) | 0.560 | 0.596 | 0.509 | 0.99 / 0.97 |
| O100 | 0.452 [0.435, 0.482] | 0.541 | 0.490 | 0.82 / 0.90 |
| O75 | 0.433 [0.406, 0.464] | 0.515 | 0.455 | 0.78 / 0.86 |
| D (o ~ U(0.5, 1); baseline) | 0.434 [0.419, 0.448] | 0.515 | 0.468 | 0.78 / 0.85 |
| O50 | 0.395 [0.362, 0.411] | 0.477 | 0.424 | 0.71 / 0.79 |
| O25 | 0.347 [0.328, 0.359] | 0.403 | 0.356 | 0.61 / 0.66 |
| O0 | 0.322 [0.297, 0.362] | 0.339 | 0.320 | 0.48 / 0.50 |

Permutation p (seed 42, 39 permutations): D 0.025; O0 0.175.

**With the Z1 zeroing (seed 42 only).** O100 0.552, O50 0.513, O0 0.307. Without zeroing at the same seed: O100 0.482, O50 0.411. Zeroing narrows the O100 − O50 gap from 0.071 to 0.039.

### Part 2: layer (seed 42)

| | Pre-ulcer | Ulcer |
|---|---|---|
| Interface-contrast AUC at O100 | 0.825 | 0.897 |
| Liner-contrast AUC at O100 | 0.734 | 0.117 |
| Ideal liner/interface contrast ratio (median) | 0.61 | −1.07 |

- **Pre-ulcer:** the liner sees the same warm spot, at about 60 % of the interface contrast.
- **Ulcer:** the liner over the lesion reads *cooler* than the intact liner, while the interface reads warmer. The dressing/exudate layer insulates the liner from the warm wound bed. The reversed liner contrast is as large in magnitude as the interface contrast (ratio −1.07), and with ideal sensors it separates ulcers from healthy limbs perfectly (AUC 0.00, that is, 1.00 with the sign reversed).
- **liner_only features** (subject + climate holdout): D 0.357, O100 0.385, ideal 0.674. With ideal sensors, the liner feature set does better than the interface set (0.674 against 0.560), because it includes absolute liner levels. With realistic sensors, those levels carry the per-session offset, and the liner set falls well below the interface set (0.357 against 0.434 for D).

### Part 3: lesion size (ideal sensors, 20 °C, RH 0.60; median over 8 subjects per condition)

| α | 0.02* | 0.05* | 0.08 | 0.15 | 0.25 | 0.35* |
|---|---|---|---|---|---|---|
| Pre-ulcer, interface (°C) | 0.381 | 0.396 | 0.398 | 0.398 | 0.393 | 0.388 |
| Pre-ulcer, liner (°C) | 0.224 | 0.237 | 0.239 | 0.239 | 0.237 | 0.234 |
| Ulcer, interface (°C) | 0.653 | 0.675 | 0.683 | 0.693 | 0.704 | 0.714 |
| Ulcer, liner (°C) | −0.625 | −0.636 | −0.642 | −0.654 | −0.671 | −0.687 |

\* outside the cohort range (0.08–0.25).

- **Detection floor** (95th percentile of |`mean_hotspot_diff_c`| in healthy sessions, seed 42): 0.414 °C with the D sensor model, 0.118 °C with Z1 zeroing.
- **Smallest α above the floor:**
  - Without zeroing: ulcer at every α (0.02). Pre-ulcer at none: its median contrast (about 0.40 °C) stays just below the floor at every width.
  - With zeroing: both conditions at every α.

### Sourced check (seed 42)

O100 0.451, O0 0.323: a gap of 0.128, against 0.130 on the default basis.

### Predictions

| | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | O100 − O0 ≥ 0.05 | 0.130 | confirmed |
| P2 | no rise as coverage falls (tolerance 0.02) | 0.452, 0.433, 0.395, 0.347, 0.322 | confirmed |
| P3 | \|D − O75\| ≤ 0.03 | 0.001 | confirmed |
| P4 | O0 interface AUC in [0.40, 0.60] | 0.48 / 0.50 | confirmed |
| P5 | liner sees less than the interface | \|AUC − 0.5\|: pre-ulcer 0.23 vs 0.33, ulcer 0.38 vs 0.40; ratios 0.61 and −1.07 | confirmed as worded; see below |
| P6 | ideal contrast increases with α | ulcer yes; pre-ulcer flat (0.381–0.398), peaking at α 0.08–0.15 | **wrong** |
| P7 | sourced gap same sign, ≥ half size | 0.128 against 0.130 | confirmed |

**On P5.** The wording holds, but for ulcers only narrowly and partly for a reason the prediction did not foresee. The ratio criterion (below 1) is met because the liner contrast is reversed, not because it is weaker. In magnitude, the ulcer's liner contrast equals the interface contrast. P5 is confirmed for pre-ulcers. For ulcers, the honest reading is that the liner sees a reversed signal of the same size, and the noisy-sensor AUCs are nearly equal.

**On P6.** In this model the contrast hardly depends on strip width. Over a 17-fold range of α the pre-ulcer contrast changes by less than 0.02 °C, and the ulcer contrast by 0.06 °C. Circumferential conduction through the thin skin and liner layers is weak compared with the radial path, so each region's temperature is set almost entirely by its own heat balance. For the default geometry and liner, the lateral skin conductance is about 0.004 W/K at every α, against a radial muscle-to-skin conductance of the localized region of 0.031 W/K at α 0.02 and 0.23 W/K at α 0.15 (`compute_conductances`). Perfusion couples each region to arterial blood on top of that. The prediction assumed that lateral smoothing would make narrow strips markedly cooler; on this geometry it does not.

### Decision: D2

o* = 0.75 (O75 is within 0.019 of O100; O50 is 0.057 below). **Coverage matters:** the localized sensor must sit mostly on the lesion. The recommendation is a sensor spacing no larger than the smallest lesion of interest.

- **Layer.** P5 holds as worded, so interface sensors are recommended. One qualification: for ulcers under a dressing, a liner-embedded sensor sees a reversed contrast of about the same size. A detector built for liner sensors must expect a *cool* spot over a dressed wound, not a warm one.
- **Size.** On this model, lesion width does not limit observability within the cohort range. What limits it is the per-session sensor offset. A typical pre-ulcer's contrast (about 0.40 °C) sits just below the healthy-limb noise floor without zeroing (0.41 °C), and well above it with zeroing (0.12 °C). This is a second, independent argument for the Z1 procedure.
- **Zeroing also widens the placement tolerance** (O100 − O50 gap 0.071 → 0.039, seed 42 only). With zeroing, o* would probably be 0.5 or 0.75; this was a secondary setting and is not used for the decision.

### Limitations

- **Overlap is not distance.** The result is in terms of the fraction of the lesion signal the sensor sees, not millimetres. Turning o into sensor spacing needs an in-plane spatial model or the bench phantom.
- **The lesion is a full-length strip.** The flat size response is a property of the strip: a round patch of the same width loses heat sideways along the limb too, and its contrast is expected to fall faster as it shrinks. The size result therefore does not show that small round lesions are as visible as large ones. It shows that the lumped model cannot answer that question.
- **One liner node per region; no outer liner surface.**
- **Synthetic and assumed.** All values are synthetic, on a model with open gaps (limitations §6), with assumed sensor-error magnitudes.

**Provisional.** This result is confirmed or revised by re-running the same script on the frozen baseline at roadmap 4.1.

## Note from LC1 (2026-12-30)

[LC1](LC1_lesion_contrast.md) compared the lumped lesion contrast with a resolved round limb. The default model does not reproduce it within 20 %: it is typically 25 % too small for a pre-ulcer at the skin-liner interface. The statement that the contrast hardly depends on the strip width is a property of the lumped model: in the resolved limb the pre-ulcer interface contrast grows from 0.53 °C (23 mm) to 0.72 °C (71 mm). All decisions above stay as they are.

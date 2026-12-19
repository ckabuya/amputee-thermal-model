# Z1: pre-donning zeroing of in-socket temperature sensors (pre-registration)

**Pre-registered 2026-12-19, before any run.** Roadmap 4.2, issue #89 (part of #76). It is the first of four sensor studies (Z1 zeroing, PL1 placement, ST1 the sensor's own thermal effect, MA1 motion artefacts and dropouts).

**Provisional.** The roadmap places the sensor studies on the frozen, validated physics baseline (4.1). That baseline does not exist yet. Z1 is run now on the current model (v0.4.0 physics, unchanged since), and its result is labelled provisional. The same script is re-run unchanged on the frozen baseline at 4.1, and the decision is confirmed or revised there.

## Question

Under realistic sensors, sensor-only 4-class accuracy falls from 0.74 with ideal interface sensors (row B) to 0.52 (row D). On unseen climates *and* unseen subjects it falls from 0.67 to 0.45 (v0.4.0 [`ml_holdout.json`](../changes/metrics/release_v0.4.0/ml_holdout.json), seed 42). The sensor model ([`data/sensors.py`](../../src/amputee_thermal_model/data/sensors.py)) has five error terms: a per-session offset (SD 0.15 °C), drift (0.1 °C/h), white noise (0.05 °C), quantisation (0.0625 °C), and partial lesion overlap (50–100 %). Row D also adds benign regional variation in lesion-free limbs.

Does a cheap procedure, zeroing the sensors against each other before donning, recover the accuracy the offset costs? And is it better than using only features that a constant offset cannot affect?

**Why the offset matters.** Three of the nine sensor-only features compare two different sensors: `mean_hotspot_diff_c` (localized − intact interface), `mean_skin_liner_grad_c` (interface − liner, intact) and `loc_skin_liner_diff_mean` (interface − liner, localized). The difference of two independent offsets has SD 0.15·√2 = 0.21 °C. In v0.4.0, the healthy-limb SD of `mean_hotspot_diff_c` was 0.205 °C in row D, against 0.016 °C with ideal sensors (row B).

## The procedure (zeroing model)

- **Before donning,** the four sensors of a session (two interface, two liner) rest together at one temperature for a window of W minutes. For example, the liner with its sensors lies on the bench in the room. Each sensor samples at 0.5 Hz (the rate of the streaming demo), giving n = 30·W samples.
- **Reading during the window:** r_i,k = q(T_z + g_i + b_i + e_i,k), where:
  - T_z is the room temperature;
  - g_i is the departure of sensor i from a common temperature (0 if the bench is isothermal);
  - b_i is the sensor's session offset, the same b_i that then applies to the whole session;
  - e_i,k is white noise;
  - q is quantisation.
  - Drift starts at donning; over a 5-min window it would add at most about 0.01 °C (SD), which is neglected.
- **Correction (relative zeroing, no reference thermometer needed):** m_i = mean_k r_i,k, then b̂_i = m_i − mean_j m_j. Each session channel is corrected to y_i(t) − b̂_i.
  - The common offset, mean_j b_j (SD 0.075 °C), remains. It cancels in every sensor-only feature (all are differences, slopes or the room readings).
  - Drift, white noise, quantisation, overlap and benign variation remain.
  - Expected residual of b̂_i on the isothermal bench: about √(0.05² + 0.0625²/12)/√n, which is 0.007 °C for W = 2 min.
- **Assumed values,** labelled as such: W, the 0.5 Hz rate, an isothermal bench in the primary settings, and an offset that does not depend on temperature. A temperature-dependent error (gain error), which zeroing at room temperature cannot remove, is outside Z1 and is listed as a limitation.

**Implementation.** An opt-in field on `SensorModel`, `zeroing_window_min` (default 0 = off), plus `zeroing_gradient_sd` (default 0) and `zeroing_rate_hz` (default 0.5), applied in `observe()`. The zeroing draws come from the session generator *after* all existing draws, so every existing setting reproduces exactly. Tests:
- zeroing off equals the current output bit for bit;
- the ideal limit;
- a long window drives b̂_i − (b_i − mean b) toward 0;
- a gradient g_i leaves a residual of g_i − mean g.

## Settings

The cohort and evaluation are those of `scripts/ml_holdout_report.py`, row D:
- default basis, 8 subjects per condition, 4 conditions;
- ambients 10/20/25/30 °C, RH 0.35/0.60/0.85;
- cohort seed 42, benign variation SD 0.25;
- random forest with 200 trees, GroupKFold(6) by subject;
- climate holdout with the test subjects excluded from training, and the liner holdout.

| Setting | Sensor model | Features |
|---|---|---|
| **D** (baseline) | `SensorModel()` | sensor_only (9) |
| **Z0** (ceiling) | `SensorModel(offset_sd=0)` | sensor_only |
| **Z2** | D + zeroing, W = 2 min, isothermal | sensor_only |
| **Z5** | D + zeroing, W = 5 min, isothermal | sensor_only |
| **Z2g** (sensitivity) | Z2 with a non-isothermal bench, g_i ~ N(0, 0.1 °C) | sensor_only |
| **F** | `SensorModel()` | offset-invariant: `t_ambient_c`, `rh`, `delta_total_c`, `walk_ramp_c_per_min`, `rec_slope_c_per_min`, `hotspot_diff_walk_change` (6) |

- **Seeds.** Every setting is run with sensor seeds 42, 43 and 44 (the `FeatureExtractor` seed, which keys every session's sensor draws); the cohort stays fixed. The decision uses the mean over the three seeds. The subject-label permutation test (39 permutations) is run for seed 42 only.
- **Primary metric:** the subject + climate holdout accuracy (mean over the four held-out climates), sensor_only. Also reported: GroupKFold accuracy, macro F1, per-class recall, liner holdout, the healthy-limb SD of `mean_hotspot_diff_c`, and the liner_only feature set for D, Z0 and Z2.
- **Sourced check.** D and Z2 are repeated on the sourced basis (`SubjectGenerationConfig(basis="sourced")`), seed 42.

## Predictions

Written before any run, from the error arithmetic above.

- **P1.** Z2 raises the primary metric by at least 0.05 over D.
- **P2.** Z2 is within 0.03 of Z0: zeroing recovers essentially everything that removing the offset recovers.
- **P3.** F gains less than Z2 over D. F removes the offset's effect by dropping the three cross-sensor levels, including the lesion contrast `mean_hotspot_diff_c`; zeroing keeps them.
- **P4.** The healthy-limb SD of `mean_hotspot_diff_c` falls below 0.10 °C with Z2 (0.205 °C in D).
- **P5.** Z5 differs from Z2 by less than 0.02 in the primary metric: 2 min is enough.
- **P6.** On the sourced basis, Z2 − D has the same sign as on the default basis and at least half its size.

## Decision rules

The primary metric is the mean over seeds 42–44.

- **D1. P1 holds.** Pre-donning zeroing is recommended as a measurement procedure: in the sensor model's documentation, the limitations and draft 4.
  - `SensorModel` keeps zeroing opt-in, and the default sensor model is unchanged, so existing datasets do not change.
- **D2. P1 fails, but Z0 − D ≥ 0.05.** The offset matters, but this zeroing does not capture it. The decision is suspended until the cause is found; nothing is recommended.
- **D3. Z0 − D < 0.05.** The offset is not what limits accuracy. It is recorded that the remaining loss comes from other error terms or physiological variation, and zeroing is not recommended on accuracy grounds; the change in the healthy-limb hotspot SD is still reported.

**In every case,** row E "+ pre-donning zeroing (2 min)" is added to the ablation in `scripts/ml_holdout_report.py`, which also makes it part of the release reproduction.

**Guards.**
- D at seed 42 must reproduce the v0.4.0 values: sensor_only GroupKFold accuracy 0.518 and subject + climate holdout 0.448, to three decimals. Otherwise the run stops and the difference is explained first.
- P2–P6 are reported whatever D1–D3 decide.
- Nothing about the physics changes. No default changes.

## Result

*To be filled in after the run.*

# MA1: motion artefacts and dropouts (pre-registration)

**Pre-registered 2026-12-28, before any MA1 code or run.** Roadmap 4.2, issue #92 (part of #76). It is the last of the four sensor studies planned under 4.2 (Z1 zeroing, PL1 placement, ST1 the sensor's own thermal effect, MA1 motion artefacts and dropouts).

**Provisional.** Like Z1, PL1 and ST1, MA1 runs on the current model (v0.4.0 physics, unchanged since). Its result is labelled provisional. The same script is re-run unchanged on the frozen baseline at roadmap 4.1, and the decision is confirmed or revised there.

## Question

The sensor model has no error that depends on walking, and it never loses a sample ([limitations](../limitations.md) §3). Three parts:

1. **Features.** Which features survive walking-related contact artefacts and missing samples, and which do not?
2. **Classification.** How much accuracy do they cost, on top of the errors already modelled?
3. **Remedy.** Where they cost accuracy, does simple processing recover it, or does the hardware have to prevent it?

**Why this is not covered by Z1 or ST1.** Zeroing happens before donning, so it cannot see an error that starts with walking. ST1 took the contact of each sensor as fixed for the session; here it changes during the session.

## What is known, and what is assumed

| Mechanism | Evidence | Used here |
|---|---|---|
| The limb moves in the socket while walking | One transtibial participant: relative motion up to 3.1 mm peak to peak, almost none in stance, most of it in swing [M1] | Only that contact can come and go within each step. It is limb–socket motion, **not** a measured gap under a sensor |
| Poor sensor contact causes reading errors | In 25 cycling datasets with temperature-sensing yarns, 20 % had errors attributed to sweat together with poor contact [M2] | That the mechanism is real. It gives no size or duration for a socket |
| Wires break | Named as a difficulty of in-socket thermistor studies [M3] | The sensor-failure setting. No failure rate is given |
| Radio packets are lost | Bluetooth loss varies strongly between host devices; below 1 % after reducing the transmission frequency and bundling data [M4]. A packet error rate of 0.1 is used as an example of an acceptable limit [M5] | The bracket of 5–20 % is deliberately pessimistic |
| Sampling rate in a published in-socket study | 0.5 Hz [M6] | Context for the 10.55 s record (below) |

**No source found gives the size of a motion spike, the gap under a lifted sensor, or the time it stays lifted, inside a prosthetic socket.** All of these are assumed brackets, marked [A]. MA1 therefore shows which errors would matter and at what size. It does not estimate how often they occur.

## Error model

The simulated session is 35 min: rest 0–10, walking 10–20, rest 20–35. It has 200 samples, 10.55 s apart. Each sample stands for one stored record of a sensor.

**Walking samples** are the 57 samples *after* the one nearest 10 min, up to and including the one nearest 20 min. The features read the pre-walk value at the first of these two samples and the end-of-walk value at the second, so the pre-walk value is free of walking artefacts and the end-of-walk value is not.

### N: motion spikes

Wire strain and intermittent contact disturb the electrical reading. Each walking sample of each of the four channels is hit independently with probability p, and a hit adds N(0, s²).

### L: lift-off

The sensor loses contact with the skin and an air film of thickness δ opens under it. This is ST1's contact case K2. The reading changes by

  e_i(t) = −ΔR(δ) · d_i · q″_i(t)

- ΔR(δ) = R_eff(K2, film δ) − R_eff(K0), from the ST1 patch model.
- q″_i is the undisturbed skin-to-liner flux at that sensor, as in ST1, with the overlap-weighted mix for the localized sensor.
- d_i is the fraction of time the sensor is lifted, drawn once per sensor and session from U(0, 1). Lifting within a step (about 1 s) is much shorter than a 10.55 s record, so the record sees the time average.
- Only the two interface channels are affected; the liner sensors are embedded.

**Two durations.** *Walking only*: contact recovers when walking stops. *Persistent*: the sensor shifts at the start of walking and stays lifted, at the same d_i, to the end of the session.

**ΔR.** It is solved for S1a (thin probe) and S5 (printed film) at all their ST1 bracket corners and for each of the four liners. For each liner the largest value over types and corners is used. The sensor's K0 error itself is not added; it is ST1's subject.

### M: missing samples

- **Isolated loss:** each record is lost with probability m, for all four channels together (one packet), over the whole session.
- **Gap:** all channels are lost for 5 min during walking, starting at a time drawn from U(10, 15) min.
- **Sensor failure:** one of the two interface sensors, chosen at random in each session, gives no data from a time drawn from U(10, 35) min to the end.

## Settings

Everything else is that of Z1, PL1 and ST1 (`scripts/ml_holdout_report.py`, row D): default basis, 8 subjects per condition, 4 conditions, ambients 10/20/25/30 °C, RH 0.35/0.60/0.85, cohort seed 42, benign variation SD 0.25, sensor_only features (9), random forest with 200 trees, GroupKFold(6).

**Base.** The artefacts are added to **Z2**, the sensor model with the 2-min zeroing recommended by Z1. Without zeroing the offset may hide them, as it hid the flux error in ST1.

| Setting | Added to Z2 | Values, all [A] |
|---|---|---|
| **N1**, **N2** | spikes | p 0.05, s 0.5 °C; p 0.20, s 2 °C |
| **L1**, **L2** | lift-off, walking only | δ 0.05 mm (ST1's K2); δ 0.5 mm |
| **LP1**, **LP2** | lift-off, persistent | δ 0.05 mm; δ 0.5 mm |
| **M1**, **M2** | isolated loss | m 0.05; m 0.20 |
| **M3** | 5-min gap in walking | — |
| **M4** | one interface sensor fails | — |
| **C1** | N1 + L1 + M1 | mild combination |
| **C2** | N2 + LP2 + M2 | severe combination |

C1 and C2 are descriptive and take no part in the decision.

**Sensor seeds** 42, 43 and 44; all decisions use the mean. **Secondary runs:** D, C1 and C2 without zeroing (three seeds); Z2 and C2 on the sourced basis (seed 42). No permutation tests.

**Implementation.** Opt-in fields on `SensorModel`, all off by default. The artefact draws come from the session generator after every existing draw (zeroing and flux included). When any artefact is on, the draws for *all* kinds are made, in a fixed order, so every setting has the same underlying noise and comparisons are paired. Spikes and lift-off are added before quantisation; samples are removed after it.

### Processing of the readings

**Standard (S).** The features as computed today. Missing samples are first filled in each channel by linear interpolation; at the ends the nearest valid value is held. A failed sensor therefore holds its last value.

**Robust (R).** The same nine features, computed as follows. These choices are fixed now.

- **Filter:** each channel gets a running median over five records (about 53 s), using the valid ones.
- **Means of differences** (`mean_hotspot_diff_c`, `mean_skin_liner_grad_c`, `loc_skin_liner_diff_mean`): the difference is taken on filtered records where *both* sensors are valid; gaps are interpolated in the difference, not in the channels, and the ends are held.
- **Slopes** (`walk_ramp_c_per_min`, `rec_slope_c_per_min`): Theil–Sen on the valid filtered records of the same time windows. With fewer than three valid records, the standard value is used.
- **Point values** (in `delta_total_c` and `hotspot_diff_walk_change`): the median of the valid unfiltered records among the five ending at that time (the first five at the start of the session); if none is valid, the nearest valid record. For the hotspot difference, a record is valid when both sensors are.

## Metrics

**Features.** For each feature and setting, the *disturbance ratio* is

  ρ = RMS(feature with artefact − same feature in Z2) / SD_within

- Both features use the same session, the same draws and the same processing.
- SD_within is the pooled within-condition SD of the feature in Z2 with standard processing.
- ρ pools the three sensor seeds.
- A feature is called **robust** to a setting if ρ ≤ 0.33. An independent error of that size widens the feature's spread by about 5 % (√(1 + 0.33²) = 1.05).
- The room readings (`t_ambient_c`, `rh`) are not disturbed and are not rated. The other features of the extended_sensor and liner_only sets are reported for standard processing only, as a description.

**Classification.** Subject + climate holdout accuracy, mean over the seeds, in two forms:

- **Matched:** trained and tested on data with the artefact. This is the primary metric of Z1, PL1 and ST1.
- **Shifted:** trained on Z2, tested on data with the artefact, with the same folds and processing. This is a classifier that meets artefacts for the first time in use.

The **cost** of a setting is the Z2 accuracy with standard processing minus the accuracy of the setting. The larger of the matched and shifted costs counts. GroupKFold and the liner holdout are reported for the matched form.

## Predictions

Written before any MA1 run, from hand arithmetic and the committed Z1 and ST1 results. Costs are for standard processing unless stated.

From ST1: ΔR(0.05 mm) is about 0.0008–0.0018 m²K/W, and the median flux at the intact site is 133 W/m² at 10 °C and 33 W/m² at 30 °C. A full lift of 0.05 mm is then an error of at most about 0.24 °C, and usually less than 0.1 °C. For 0.5 mm, a plain air layer gives 0.0005/0.026 = 0.019 m²K/W, or up to 2.6 °C at 10 °C. The pre-ulcer contrast is about 0.40 °C.

- **P1.** Isolated loss is harmless: M1 and M2 each cost at most 0.02.
- **P2.** The 5-min gap (M3) costs at most 0.03.
- **P3.** Mild spikes (N1) cost at most 0.02. Severe spikes (N2) cost more than 0.03, and robust processing recovers at least half of that cost.
- **P4.** A thin film is tolerable: L1 and LP1 each cost at most 0.03.
- **P5.** A thick film is not: LP2 costs more than 0.05, and robust processing recovers less than half of it, because the error is a steady bias and not an outlier.
- **P6.** `hotspot_diff_walk_change` has the largest ρ of the seven sensor features in both N2 and L2. It is the difference of two single records, one of them during walking.
- **P7.** `mean_hotspot_diff_c` is robust to N2 (it averages 200 records) but not to LP2.
- **P8.** Sensor failure (M4) costs more than 0.03 with standard processing, and robust processing recovers at least half of that cost.
- **P9.** Artefacts not seen in training cost more: for N2, L2 and LP2 the shifted cost is at least the matched cost.
- **P10.** Without zeroing the artefacts matter less: the matched cost of C2 against D is smaller than its matched cost against Z2.
- **P11.** On the sourced basis (seed 42), the matched cost of C2 has the same sign as on the default basis (seed 42) and at least half its size.

"Recovers at least half" compares the cost of the setting under robust processing with its cost under standard processing, both against Z2 with standard processing. If the standard cost is not above the limit named in the prediction, that prediction has failed.

## Decision rules

Applied separately to four groups: **spikes** (N1, N2), **lift-off** (L1, L2, LP1, LP2), **missing samples** (M1, M2, M3) and **sensor failure** (M4). The limit is a cost of **0.03**, the tolerance used for equivalence in Z1 and PL1.

- **D1. Every setting of the group costs at most 0.03 with standard processing.** Tolerable within the assumed bracket. No requirement.
- **D2. Some setting costs more than 0.03 with standard processing, but every setting of the group costs at most 0.03 with robust processing.** Robust processing is recommended for that artefact.
- **D3. Some setting still costs more than 0.03 with robust processing.** Processing is not enough. The recommendation is a requirement on the hardware (contact, wiring or detection of the fault), with the settings that pass and those that fail named.

**Condition on the robust processing.** If robust processing on clean Z2 data costs more than 0.03 itself, it is not recommended, and D2 is recorded as D3 for the group.

**Features.** For each group, the features with ρ ≤ 0.33 in every setting of the group are listed as robust, for each kind of processing. No feature set is changed, and no accuracy is reported for a set chosen from these ratings, because it would be chosen and tested on the same data.

**Defaults.** The artefact fields and the robust processing stay opt-in, whatever the result. No ablation row is added.

**In every case** all predictions are reported, and nothing about the physics changes.

## Guards

The run stops, and the difference is explained first, if any of these fails:

- D at seed 42 reproduces v0.4.0: sensor_only GroupKFold accuracy 0.518 and subject + climate holdout 0.448, to three decimals. Z2 at seeds 42–44 reproduces the committed Z1 values.
- With every artefact off, the readings are identical bit for bit to those of the current sensor model. Standard processing without missing samples gives the current features exactly.
- R_eff for K0 and for K2 at 0.05 mm reproduces the committed ST1 values. The solutions at 0.5 mm pass ST1's amended grid and depth guards.
- `delta_total_c` with standard processing is unchanged (ρ = 0) in N1, N2, L1 and L2, because its two records lie outside walking.
- No feature is missing (NaN) in any session, because the holdout would silently drop that session.

A smoke run on a smaller cohort may be used to check the code. If it happens, it is disclosed in the result, with anything changed after it. The evaluations are independent and may run in parallel; every seed is fixed, so the order does not affect the result.

## Implementation notes (2026-12-28, added with the code, before the real run)

These settle details the text above leaves open. No prediction, bracket, limit or decision rule is changed.

- **ΔR** uses R_eff as ST1 defines it: for each contact, the shape (disc or strip) with the larger |R_eff|. The sourced check uses ΔR solved on the sourced basis.
- **Running median:** centred on the record and cut at the ends of the session. A missing record stays missing, so the filter never extends a failed sensor. A "valid filtered record" is one whose own reading is valid.
- **Interpolation** is linear in time.
- **SD_within** pools the sessions of all three sensor seeds within each condition.
- **Costs** are averaged over the seeds first; then the larger of matched and shifted counts.
- **Secondary runs** use standard processing and the matched form only. P6, P7 and P9 are judged on standard processing.
- **Guard on ST1 values:** a relative difference below 10⁻⁶.

**Smoke runs.** Two, to check the code. The first (2 subjects per condition) stopped with an error, because the liner holdout then leaves fewer subjects than folds. The second (3 subjects per condition, forests of 5 trees instead of 200) ran to the end. The script printed no result values, and only the guards and the structure of the result file were looked at. The patch and ST1 guards passed, on the full set of patches; no feature was missing; `delta_total_c` was unchanged as required. The D and Z2 guards cannot pass on a smaller cohort, so they are first tested in the real run. Nothing was changed because of a result.

## Limitations known in advance

- **Sizes are assumed.** The result holds for the brackets above. Real spikes and gaps need the bench phantom or a worn sensor.
- **ST1 was known.** The K2 results at 0.05 mm were seen before this was written. The 0.5 mm value was not computed.
- **Lift-off is quasi-steady.** The error follows the lifted fraction at once, and the heat flow that adjusts under a lifted sensor is that of the steady patch.
- **Air, not sweat.** Sweat in the gap conducts better than air, so air gives the larger error. Evaporation in the gap is not included.
- **The sensor does not slide.** A sensor that moves off the lesion loses coverage; PL1 gives the cost of low coverage, but not of coverage that changes during a session.
- **No motion heating.** Friction and pumping of air by the liner are not part of the sensor model.
- **One record every 10.55 s.** A real device averages or filters many samples into each record, which would reduce spikes and isolated losses.
- **Synthetic.** All sessions come from a model with open gaps (limitations §6).

## Sources

Checked in Scite on 28 December 2026: M1, M2, M4, M5 and M6 match their DOIs and have no editorial notice. M1, M2, M4 and M5 were read as abstracts and full-text excerpts, not in full.

- [M1] A sensor array for the measurement of relative motion in lower limb prosthetic sockets (2019). *Sensors* 19(12), 2658. https://doi.org/10.3390/s19122658. One participant, pin-lock suspension.
- [M2] An investigation of temperature-sensing textiles for temperature monitoring during sub-maximal cycling trials (2020). *Textile Research Journal*. https://doi.org/10.1177/0040517520938144
- [M3] Ghoseiri et al. 2021 ([references](../references.md) entry 11), Study limitations.
- [M4] Mitigation of data packet loss in Bluetooth Low Energy-based wearable healthcare ecosystem (2021). *Biosensors* 11(10), 350. https://doi.org/10.3390/bios11100350
- [M5] Investigation into off-body links for wrist mounted antennas in Bluetooth systems (2015). *LAPC 2015*. https://doi.org/10.1109/LAPC.2015.7366050
- [M6] Mathur et al. 2016 (references entry 10), Methods.

## Result (2026-12-28, provisional)

Run with `scripts/ma1_motion_artefacts.py` (pre-registration commit 76187fc; code and script 1cbaf1a). Metrics: [`docs/changes/metrics/ma1_motion_artefacts.json`](../changes/metrics/ma1_motion_artefacts.json). Run time 48 min.

**Guards.** All passed. D at seed 42 reproduces v0.4.0 (0.518 / 0.448), Z2 at seeds 42–44 the committed Z1 values, and all 160 R_eff values shared with ST1 are identical. The 0.5 mm solutions change by at most 0.4 % on a finer grid. `delta_total_c` is unchanged in N1, N2, L1 and L2, and no feature is missing.

### Lift-off resistance ΔR (10⁻³ m²K/W, largest over S1a and S5 at every ST1 corner)

| Film | Standard silicone | Polyurethane gel | TPE | Pelite foam |
|---|---|---|---|---|
| 0.05 mm, default | 1.54 | 1.57 | 1.51 | 1.82 |
| 0.5 mm, default | 12.9 | 13.4 | 12.4 | 15.4 |
| 0.05 mm, sourced | 1.43 | 1.48 | 1.40 | 1.79 |
| 0.5 mm, sourced | 12.2 | 12.7 | 11.7 | 14.9 |

At the ST1 median flux of 133 W/m² (10 °C room), a fully lifted sensor under standard silicone reads 0.2 °C too low with the thin film and 1.7 °C too low with the thick one.

### Classification (sensor_only, subject + climate holdout, mean over seeds 42–44)

Clean Z2 is 0.518 with standard and 0.503 with robust processing. The cost is relative to 0.518; a negative cost is a gain. The larger of the matched and shifted costs counts (bold: above the limit of 0.03).

| Setting | Matched, standard | Shifted, standard | Cost, standard | Matched, robust | Shifted, robust | Cost, robust |
|---|---|---|---|---|---|---|
| N1 | 0.524 | 0.521 | −0.003 | 0.507 | 0.503 | 0.015 |
| N2 | 0.518 | 0.507 | 0.011 | 0.498 | 0.504 | 0.020 |
| L1 | 0.516 | 0.531 | 0.003 | 0.502 | 0.508 | 0.016 |
| L2 | 0.491 | 0.505 | 0.027 | 0.482 | 0.509 | **0.036** |
| LP1 | 0.517 | 0.535 | 0.001 | 0.492 | 0.514 | 0.026 |
| LP2 | 0.412 | 0.405 | **0.113** | 0.420 | 0.418 | **0.100** |
| M1 | 0.515 | 0.514 | 0.004 | 0.510 | 0.509 | 0.010 |
| M2 | 0.513 | 0.510 | 0.009 | 0.509 | 0.507 | 0.011 |
| M3 | 0.515 | 0.519 | 0.003 | 0.493 | 0.502 | 0.025 |
| M4 | 0.451 | 0.431 | **0.088** | 0.490 | 0.474 | **0.044** |
| C1 | 0.515 | 0.535 | 0.003 | 0.516 | 0.514 | 0.004 |
| C2 | 0.397 | 0.397 | **0.122** | 0.409 | 0.415 | **0.109** |

- **Robust processing costs 0.015 on clean data.** It is within the limit, so it may be recommended, but no group needs it (see the decision).
- **Without zeroing:** D 0.434, C1 0.426, C2 0.407.
- **Sourced check (seed 42):** Z2 0.539, C2 0.307. The cost is 0.232, against 0.156 on the default basis at the same seed.
- GroupKFold and liner-holdout values are in the metrics file.

### Features: disturbance ratio ρ, standard / robust processing

Robust means ρ ≤ 0.33.

| Feature | N1 | N2 | L1 | L2 | LP1 | LP2 | M1 | M2 | M3 | M4 |
|---|---|---|---|---|---|---|---|---|---|---|
| `delta_total_c` | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.36 / 0.37 | 2.91 / 2.92 | 0.12 / 0.08 | 0.24 / 0.16 | 0.00 / 0.00 | 1.15 / 1.13 |
| `walk_ramp_c_per_min` | 0.21 / 0.05 | 1.80 / 0.13 | 0.15 / 0.16 | 1.20 / 0.99 | 0.15 / 0.16 | 1.18 / 0.99 | 0.03 / 0.04 | 0.06 / 0.09 | 0.18 / 0.24 | 0.94 / 0.77 |
| `rec_slope_c_per_min` | 0.04 / 0.01 | 0.39 / 0.03 | 0.05 / 0.07 | 0.39 / 0.08 | 0.18 / 0.28 | 1.34 / 1.28 | 0.05 / 0.15 | 0.10 / 0.24 | 0.00 / 0.01 | 0.80 / 2.20 |
| `mean_hotspot_diff_c` | 0.03 / 0.01 | 0.24 / 0.05 | 0.08 / 0.08 | 0.66 / 0.66 | 0.19 / 0.19 | 1.62 / 1.62 | 0.01 / 0.01 | 0.02 / 0.02 | 0.04 / 0.03 | 0.81 / 0.16 |
| `hotspot_diff_walk_change` | 1.24 / 0.25 | 10.98 / 2.32 | 0.60 / 0.58 | 4.38 / 4.35 | 0.60 / 0.58 | 4.38 / 4.35 | 0.25 / 0.17 | 0.51 / 0.36 | 0.07 / 0.15 | 2.38 / 0.48 |
| `mean_skin_liner_grad_c` | 0.01 / 0.00 | 0.06 / 0.01 | 0.03 / 0.03 | 0.21 / 0.21 | 0.06 / 0.06 | 0.53 / 0.53 | 0.00 / 0.00 | 0.00 / 0.00 | 0.01 / 0.01 | 0.13 / 0.07 |
| `loc_skin_liner_diff_mean` | 0.01 / 0.00 | 0.05 / 0.01 | 0.02 / 0.02 | 0.18 / 0.18 | 0.05 / 0.05 | 0.44 / 0.44 | 0.00 / 0.00 | 0.00 / 0.00 | 0.01 / 0.01 | 0.10 / 0.06 |

Features that are robust in every setting of the group:

| Group | Standard processing | Robust processing |
|---|---|---|
| Spikes | `delta_total_c`, `mean_hotspot_diff_c`, both skin–liner gradients | all except `hotspot_diff_walk_change` |
| Lift-off | none | none |
| Missing samples | all except `hotspot_diff_walk_change` | all except `hotspot_diff_walk_change` |
| Sensor failure | both skin–liner gradients | `mean_hotspot_diff_c`, both skin–liner gradients |

- **`hotspot_diff_walk_change` is the weakest feature.** It is the difference of two single records, one of them during walking. It fails in all four groups, with either processing.
- **The gradients look robust partly because they vary so much.** Their SD within a condition is about 0.9–1.0 °C, against 0.2 °C for `mean_hotspot_diff_c`. The same error is therefore a smaller fraction of it.
- **Robust processing makes one case worse.** After a sensor failure, ρ of `rec_slope_c_per_min` rises from 0.80 to 2.20. When the sensor fails early in recovery, the slope rests on a few records and is noisy.

Descriptive ratings of the other features (standard processing) are in the metrics file.

### Predictions

| | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | M1 and M2 each cost ≤ 0.02 | 0.004, 0.009 | confirmed |
| P2 | M3 costs ≤ 0.03 | 0.003 | confirmed |
| P3 | N1 costs ≤ 0.02; N2 > 0.03, half recovered | N1 −0.003; N2 0.011, robust 0.020 | **wrong**: N2 is also cheap |
| P4 | L1 and LP1 each cost ≤ 0.03 | 0.003, 0.001 | confirmed |
| P5 | LP2 costs > 0.05, less than half recovered | 0.113, robust 0.100 | confirmed |
| P6 | `hotspot_diff_walk_change` has the largest ρ in N2 and L2 | 11.0 and 4.4, the largest in both | confirmed |
| P7 | `mean_hotspot_diff_c` robust to N2, not to LP2 | 0.24 and 1.62 | confirmed |
| P8 | M4 costs > 0.03, half recovered | 0.088, robust 0.044 | **wrong**, narrowly: 49.5 % recovered |
| P9 | shifted cost ≥ matched cost in N2, L2 and LP2 | L2: 0.013 against 0.027 | **wrong** for L2 |
| P10 | C2 costs less without zeroing | 0.027 against 0.122 | confirmed |
| P11 | sourced cost of C2: same sign, at least half the size | 0.232 against 0.156 | confirmed |

**On P3.** Severe spikes ruin `hotspot_diff_walk_change` (ρ = 11) and the walking ramp (1.8), yet accuracy hardly falls. The features that average the whole session stay intact. This suggests that the classifier relies on those, but MA1 did not test it.

**On P10.** With severe artefacts the benefit of zeroing disappears: C2 scores 0.397 with it and 0.407 without. Zeroing pays only if the sensors then keep their contact.

### Decision

| Group | Decision | Meaning |
|---|---|---|
| **Spikes** | **D1** | Tolerable up to p 0.20 and 2 °C. No requirement |
| **Missing samples** | **D1** | Tolerable up to 20 % lost packets, or a 5-min gap in walking. No requirement |
| **Lift-off** | **D3** | Hardware requirement: LP2 fails with either processing |
| **Sensor failure** | **D3** | Hardware requirement: M4 fails with either processing |

- **Lift-off.** With standard processing L1, L2 and LP1 pass and only LP2 fails. A thin film (0.05 mm) is tolerable even if it lasts, and a thick one (0.5 mm) if contact recovers after walking. L2 is close to the limit (0.027). The requirement is that a sensor must not stay lifted by a film as thick as 0.5 mm. The limit between 0.05 and 0.5 mm was not studied. With robust processing L2 fails too (0.036).
- **Sensor failure.** The loss of one interface sensor must be prevented or detected. Robust processing halves the cost but leaves 0.044.
- **Robust processing is not recommended for any group.** It does not bring a failing group within the limit, and it costs a little on clean data.
- **Defaults.** The artefact fields and robust processing stay opt-in. No ablation row is added and no feature set is changed.

### Limitations of the result

- **Sizes are assumed.** D1 holds only up to the sizes tested, and nothing here says how often these errors occur in a socket.
- **Small differences are not resolved.** The three sensor seeds of clean Z2 span 0.505–0.544, on one cohort. Costs of 0.01–0.02 and the negative ones are within that spread. The narrow verdicts (L2, and M4 with robust processing) could change on another cohort.
- **D1 is about accuracy with these nine features.** A single feature can still be useless under the same artefact.
- **ΔR is the worst case** over two sensor types and their brackets.
- The points under *Limitations known in advance* apply unchanged.

**Provisional.** This result is confirmed or revised by re-running the same script on the frozen baseline at roadmap 4.1.

## Note from LC1 (2026-12-30)

[LC1](LC1_lesion_contrast.md) compared the lumped lesion contrast with a resolved round limb. The default model does not reproduce it within 20 %: it is typically 25 % too small for a pre-ulcer at the skin-liner interface. Artefact costs were not recomputed; the zeroed baseline (Z2) keeps its accuracy within 0.03 with the other two lumped settings on the default basis. All decisions above stay as they are.

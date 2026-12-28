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

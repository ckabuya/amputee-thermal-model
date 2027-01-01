# LS1: thin-film sensors between liner and socket (pre-registration)

**Pre-registered 2026-12-28, before any LS1 code or run.** Roadmap 4.2, issue #98 (part of #76). It follows the four earlier sensor studies (Z1 zeroing, PL1 placement, ST1 the sensor's own thermal effect, MA1 motion artefacts and dropouts).

**Provisional.** LS1 runs on the current model (v0.4.0 physics, unchanged since). The same script is re-run unchanged on the frozen baseline at roadmap 4.1, and the decisions are confirmed or revised there.

**General study.** The films are built from published ranges. They do not represent a particular product.

## Questions

1. **Signal.** How much of the lesion contrast is left between liner and socket, for pre-ulcers and for dressed ulcers?
2. **Size.** How does a large film compare with a small sensor when the lesion is small, or the sensor is not centred on it?
3. **Film build.** Does it matter whether the silver is a solid layer or a pattern of thin lines?
4. **Skin temperature.** How accurately can it be estimated from this position, at rest and during walking?
5. **Sensor pair.** Does a second sensor at the skin allow a heat-flux correction of the ST1 error?
6. **Contact.** What do the sensor's own body and an air gap do to the reading here?

A sensor in this position does not touch the skin, and published studies have used it: Mathur et al. placed thermocouples on the liner, inside the socket, to predict skin temperature [L1].

## A model limit that decides the method

The model has separate intact and localized nodes for skin and liner, but **one socket node shared by both** ([`core/solver.py`](../../src/amputee_thermal_model/core/solver.py)). The liner-socket temperature is T_liner + w (T_socket − T_liner), with w = 0.61 for the default geometry. A shared T_socket therefore removes 61 % of the liner contrast, whatever the lesion's size. This is the same as a socket that conducts perfectly sideways. A real socket wall (k 0.15 W/(m K), 4 mm) does not.

Hand arithmetic for a wide lesion (default geometry, 20 °C room, resistances per skin area: liner 0.035, socket 0.023, surface 0.093 m²K/W; interface contrasts from PL1):

| | Shared socket node | No sideways conduction |
|---|---|---|
| Pre-ulcer, liner-socket / interface contrast | 0.24 (0.09 °C) | 0.77 (0.31 °C) |
| Dressed ulcer, liner-socket contrast | −0.26 °C | −1.1 °C |

So the existing output `T_liner_socket_loc` cannot answer question 1. LS1 uses two tools instead:

- **A resolved patch with a lesion,** for the signal, size, build and contact questions. It is an extension of the ST1 patch.
- **An opt-in split socket node,** for time courses over the cohort. The socket gets an intact and a localized node, joined by circumferential conduction as in the skin and liner (`lateral_G`). It is off by default, and with it off every result is unchanged.

**Consequence for earlier studies.** The shared node also affects the localized *liner* temperature and the localized heat flux. PL1's liner contrast (ratio 0.61) and ST1's flux contrast (M2) may therefore change with a split node. LS1 reports both with and without the split, as a description. It does not change the PL1 or ST1 decisions; that would need its own pre-registration.

## Inputs

**[S]** sourced, **[D]** derived from sourced values, **[A]** assumed.

### Film sizes

Rectangular films are represented by a disc of the same area.

| Label | Film | Disc diameter | Status |
|---|---|---|---|
| **F2** | Small sensor, about the size of a bead or chip | 2 mm | [A] |
| **F17** | Printed silver thermometer, sensing area 2.3 cm² [L2] | 17.1 mm | [S] |
| **F26** | Printed thermistor, sensing area 21 × 26 mm [L3] | 26.4 mm | [S] |
| **F32** | Flat coil already used in a socket wall, 32 mm diameter, 0.15 mm thick [L4]. A distance sensor; only its size is used | 32 mm | [S] |
| **F55** | Whole device of [L3], 36.2 × 65.0 mm | 54.7 mm | [S], as an upper end |

### Silver layer

The effect of silver depends on the product of its conductivity and thickness, k·t. For comparison, liner and socket together have k·t = 1.56 × 10⁻³ W/K.

No thermal conductivity was found for the silver of a published temperature film. It is derived from the electrical resistivity ρ with the Wiedemann–Franz law, k = L₀T/ρ (L₀ = 2.44 × 10⁻⁸ WΩ/K², 300 K). For sintered inkjet silver this agrees well with a direct thermal measurement [L5].

| Build | Thickness | k, W/(m K) | k·t, W/K |
|---|---|---|---|
| **B0** | no silver (reference) | — | 0 |
| **B1** screen-printed | 8.5 µm [L2, SI] | 19 [D] | 1.6 × 10⁻⁴ |
| **B2** inkjet | 3.15 µm [L6] | 77 [D], from 1.05 × 10⁷ S/m [L6] | 2.4 × 10⁻⁴ |
| **B3** upper bound | 10 µm, hand-printed [L7] | 429, bulk silver [L8] | 4.3 × 10⁻³ |

- **B1 derivation.** [L2] gives dR/dT = 0.287 Ω/°C and a temperature coefficient of 0.25 %/°C, so R = 115 Ω. With line width 300 µm, thickness 8.5 µm and area 2.3 cm², k = 19·f, where f is the fraction of the area covered by lines. f is not reported. LS1 uses the upper limit, 19. A silver-flake paste of 3.5 × 10⁻⁷ Ωm [L9] gives 21, which supports the order of magnitude.
- **Range.** Printed silver of 0.15–1.5 µm (aerosol jet) and 0.37 µm (inkjet) is also reported [L10]. Its k·t is at most that of 1.5 µm of bulk silver, 6.4 × 10⁻⁴ W/K, so it lies between B0 and B3. B3 is not a real printed film: it bounds the effect.

**Two patterns** for B1, B2 and B3:

- **Solid:** the silver covers the whole film.
- **Lines:** a meander covering a fraction f of the film. Along the lines the layer conducts f·k·t; across them, almost only the substrate conducts. The patch cannot hold a direction, so both limits are run with the same value in all directions: f·k·t (upper) and zero (lower, the same as B0). f is 0.5, with 0.25 and 0.75 as bracket [A].

Both patterns read the mean temperature over the film's area. For lines this assumes that they cover the area evenly.

### Substrate

PET, 75 µm, k 0.147 W/(m K), measured [L2]. Bracket: 25 µm with k 0.16 and 125 µm with k 0.12. The thicknesses are the range of the Kapton film sheets [L11]; the two conductivities are those reported for Kapton HN by [L2] and [L11], which disagree. ρc is 1.63 MJ/(m³ K) for PET and 1.55 for Kapton (ST1 sources S11 and S10). The silver faces the liner; the opposite orientation is run for the nominal film.

### Lesion and placement

- **Lesion:** a round patch of 10, 20 or 40 mm diameter [A]. For comparison, the cohort's full-length strips are about 23–71 mm wide at the skin.
- **Pre-ulcer and dressed ulcer:** skin perfusion factor, skin conductivity and dressing resistance are the medians of the cohort's 8 pre-ulcer and 8 ulcer subjects.
- **Placement error E:** the film's centre lies at a random point, uniform over a disc of radius E = 0, 10 or 20 mm around the lesion's centre [A]. For scale, liner and socket moved about 9 mm against each other between no load and full weight in one study of five prostheses [L12]. A film fixed to the socket would move over the skin by such an amount.

### Contact

| Case | Description |
|---|---|
| **K0** | Liner and socket follow the film with no gap |
| **G05, G5** | An air gap of 0.05 or 0.5 mm between liner and socket, at the film and all around it (the MA1 values) [A] |

An air pocket between liner and socket has been described in unloaded limbs [L13], but no thickness is given there. In G05 and G5 the film sits either on the **liner side** or on the **socket side** of the gap.

## Method

### Part 1: checks of the model at this position

- **Time course.** The lumped liner-socket temperature is compared with the resolved 1-D reference (`validation/reference_fd.py`) for a healthy limb in the default protocol, at 10 and 25 °C, for all four liners.
- **Split socket node.** Its steady contrast at the liner-socket interface is compared with the resolved patch in the strip shape, at the cohort's median strip width.

### Part 2: signal, size and build (resolved patch, steady, 20 °C, standard silicone liner)

The ST1 patch is extended by a lesion in the skin layer and by the film at the liner-socket interface. The liner deforms around the film; the socket is rigid.

- **Signal.** Contrast (lesion minus no lesion) at the skin-liner interface, at the liner mid-thickness and at the liner-socket interface, for each lesion size, without a film. Repeated for the other three liners.
- **Centred films.** Every size and build is solved with the film in place (disc shape).
- **Films off centre.** The lesion field without a film is averaged over the displaced film's area. This leaves out spreading by the silver, so it represents B0. The error is checked in the strip shape, where a displaced B3 film can be solved exactly.
- **Detection probability.** For each size, lesion and E: the fraction of placements whose contrast exceeds the detection floor. The floor is the 95th percentile of the absolute session-mean contrast in the cohort's healthy sessions at the liner-socket interface, with Z1's 2-min zeroing and the split node (sensor seeds 42–44 pooled).
- **Skin disturbance.** The change that the film makes to the skin-liner interface temperature under its centre.

### Part 3: skin temperature from the liner-socket sensor

The cohort is that of Z1–MA1 (`scripts/ml_holdout_report.py`, row D: default basis, 8 subjects per condition, 4 conditions, ambients 10/20/25/30 °C, RH 0.35/0.60/0.85, cohort seed 42), with the split node. The target is the true interface temperature at the intact site. The sensor has the default error model with 2-min zeroing (seeds 42–44).

- **E1, resistance estimate.** T̂ = T_LS + g (T_LS − T_room), with g = R_liner/(R_socket + R_surface) for the session's liner, the default geometry and the resting surface coefficient. No fitting.
- **E2, fitted estimate.** Ordinary least squares on E1, T_LS, T_room, the change of T_LS over the last 5 min and a walking indicator, trained on other subjects (GroupKFold, 6 folds). In the first 5 min, the change since the start is used.
- **Metric:** the 95th percentile of the absolute error, separately for rest before walking, walking, and rest after walking.
- **Limit:** 0.8 °C, the accuracy Mathur et al. state for predicting skin temperature from the liner in one participant, with a separate model for each room temperature [L1].

### Part 4: sensor pair and flux correction

With a skin-side sensor and a liner-socket sensor at the same site, the flux is estimated as q̂ = (T_skin side − T_LS)/R_liner. The ST1 error is corrected by adding R_nom·q̂ to the skin-side reading, with R_nom the middle of the type's K0–K1 range. Run for S1a and for S5, each at its ST1 combination with the largest M3. ST1's contrast errors are then recomputed: **M2** (equal contact) and **M3** (unequal contact), at the 95th percentile, for pre-ulcers and ulcers separately, with zeroed sensors. Both use the split node, before and after correction. The dressing's resistance is taken as unknown to the correction.

### Part 5: the sensor's own effect here

R_eff is defined as in ST1, now against the undisturbed liner-socket temperature. It is solved for S1a, S5 (ST1 inputs, all bracket corners) and the films of LS1, in K0, G05 and G5, on both sides of the gap.

### Part 6: classification

All settings use Z2 (2-min zeroing), a random forest with 200 trees and the evaluation of Z1–MA1. The primary metric is the subject + climate holdout accuracy, mean over sensor seeds 42–44. GroupKFold and the liner holdout are also reported.

| Setting | Sensors | Features |
|---|---|---|
| **SK7** | skin side only | `t_ambient_c`, `rh`, `delta_total_c`, `walk_ramp_c_per_min`, `rec_slope_c_per_min`, `mean_hotspot_diff_c`, `hotspot_diff_walk_change` |
| **LS7** | liner-socket only | the same seven, computed from the liner-socket channels |
| **SK9** | skin side + embedded liner | sensor_only (9), as before |
| **PR9** | skin side + liner-socket | sensor_only (9), with the liner-socket channels in place of the liner channels in the two gradients |

All four use the split node. The classifier study keeps the overlap o ~ U(0.5, 1) and has no film size. **Sourced check:** SK7 and LS7 on the sourced basis, seed 42. **For comparison:** LS7 with the shared socket node, seed 42.

### Implementation

Two opt-in additions, both off by default: the split socket node in the solver, and the two liner-socket channels in `SensorModel`. The draws of the new channels come after every existing draw, so existing settings reproduce exactly. The new channels are zeroed in their own group, so the zeroing of the existing four does not change.

## Predictions

Written before any run, from hand arithmetic and the committed results of PL1, ST1 and MA1. The outer half of the liner and the socket spread heat over a length of about 5 mm.

- **P1.** After the first 10 min, the lumped liner-socket temperature is within 0.3 °C of the 1-D reference, for every liner and room.
- **P2.** With the split node, the contrast is within 20 % of the resolved strip, for both lesion types.
- **P3.** For a 40 mm pre-ulcer, the liner-socket contrast at the centre is 0.60–0.85 of the interface contrast. For a 10 mm pre-ulcer it is below 0.5.
- **P4.** Over a 40 mm dressed ulcer the liner-socket contrast is reversed (cooler) and larger in size than the interface contrast.
- **P5.** Large films dilute small lesions: a centred F55 film reads at most 0.06 °C over a 20 mm pre-ulcer, and F17 reads at least twice as much as F55.
- **P6.** Real printed silver hardly matters: for every size and lesion, solid B1 and B2 change the contrast reading by at most 5 % against B0. Solid and lines therefore differ by at most 5 %.
- **P7.** The upper bound does matter: solid B3 lowers the reading of a centred F26 film over a 20 mm lesion by more than 10 %.
- **P8.** E1 is within 0.8 °C at rest before walking, but not during walking. (Walking doubles the convection coefficient, which E1 does not know, and the liner delays the signal.)
- **P9.** E2 is within 0.8 °C in all three phases.
- **P10.** LS7 is at most 0.03 below SK7.
- **P11.** PR9 is within 0.03 of SK9.
- **P12.** The flux correction brings M2 to at most 0.03 °C for pre-ulcers, for S1a and S5. It does not for ulcers, because the unknown dressing makes q̂ too large. It leaves M3 of S1a above 0.03 °C.
- **P13.** In K0, R_eff of S1a is negative here: the probe sits in the liner and reads *warmer* than the interface. At the skin it was positive.
- **P14.** A 0.5 mm gap in a 10 °C room lowers a film on the socket side by 1–2.5 °C and raises a film on the liner side by less than 1 °C.
- **P15.** On the sourced basis (seed 42), LS7 − SK7 has the same sign as on the default basis (seed 42), or both differences are within 0.03.

## Decision rules

Four separate decisions. The limits are those of the earlier studies: 0.03 in accuracy, 0.03 °C for a contrast error.

**Position** (mean over the seeds)
- **D1.** LS7 ≥ SK7 − 0.03. The liner-socket position is adequate for lesion classification on this model.
- **D2.** LS7 is more than 0.03 below SK7, but PR9 ≥ SK9 − 0.03. It is useful only together with a skin-side sensor.
- **D3.** Neither holds. Skin-side sensors remain the recommendation.

**Size.** A size is *acceptable* if its detection probability is at least 0.9 for pre-ulcers of 20 and 40 mm, at E = 0 and E = 10 mm.
- **D1.** F2 is acceptable. A small sensor is enough; any larger acceptable sizes are named.
- **D2.** F2 is not acceptable but a larger size is. A film is recommended, with the acceptable sizes named.
- **D3.** No size is acceptable. A single sensor is not enough, and an array is needed.

The 10 mm lesion and E = 20 mm are reported, but take no part in this decision.

**Film build** (solid against lines, centred films, all sizes and lesions, f = 0.25–0.75)
- **D1.** Contrast readings differ by at most 0.03 °C for B1, B2 and B3. The pattern is free.
- **D2.** This holds for B1 and B2 but not for B3. The pattern is free for printed silver within the sourced range; a limit on k·t is reported.
- **D3.** It fails for B1 or B2. Thin lines are recommended.

**Skin temperature**
- **D1.** E1 is within 0.8 °C in all three phases. No training data are needed.
- **D2.** E1 is not, but E2 is. A fitted estimate is needed.
- **D3.** Neither is. The position does not give skin temperature to this accuracy.

**Conditions.** If P2 fails, Parts 3, 4 and 6 are reported as descriptive, and the position and skin-temperature decisions are not taken. If P1 fails, the skin-temperature decision is not taken.

**In every case** all predictions are reported, both additions stay opt-in, no default or calibration target changes, and no ablation row is added.

## Guards

The run stops, and the difference is explained first, if any of these fails:

- D at seed 42 reproduces v0.4.0: sensor_only GroupKFold accuracy 0.518 and subject + climate holdout 0.448, to three decimals. Z2 at seeds 42–44 reproduces the committed Z1 values.
- With both additions off, simulations and sensor readings are identical bit for bit to the current ones. With the new channels on, the existing channels are unchanged.
- With very large sideways conduction, the split socket node reproduces the shared node within 0.001 °C. A healthy limb with equal regions gives the same result with either.
- The patch without lesion or film matches the one-dimensional solution within 0.001 °C, and its heat balance closes within 0.1 %. A lesion covering the whole patch matches the one-dimensional lesion solution within 0.001 °C.
- ST1's committed R_eff values at the skin position are reproduced.
- Halving the grid spacing, increasing the muscle depth from 20 to 30 mm, or making the patch 1.5 times as wide changes each contrast by less than 2 % or 0.001 °C. For R_eff, ST1's amended guard applies.
- No feature is missing (NaN) in any session.

**Amendment to the depth guard (2026-12-29, before the full run).** For the lesion contrasts, the patch has 40 mm of muscle instead of 20 mm, and the depth guard compares 40 with 50 mm instead of 20 with 30 mm. The limits of 2 % and 0.001 °C do not change. R_eff is covered by the second amendment below.

- **Cause.** The patch holds the bottom of the muscle at a fixed temperature. At 20 mm this is too close to the skin: the temperature field of a lesion reaches it. ST1 had no lesion.
- **How it was found.** Unit tests with generic lesions (15 and 50 mm, disc and strip), not those of this study. From 20 to 30 mm the liner-socket contrast changed by 10–13 % for a warm lesion and 2–4 % for a dressed one; from 40 to 50 mm by less than 1 %.
- **What was seen.** A smoke run of the script (4 subjects per condition, with the 20 mm patch) was started before this amendment. It prints no result values, and none were read. No prediction, threshold, input or decision rule is changed.

**Second amendment to the depth guard (2026-12-29, before the full run).** R_eff in Part 5 also uses 40 mm of muscle, and its depth guard compares 40 with 50 mm. ST1's limits do not change. The check against ST1's committed values and the surface coefficient of E1 keep ST1's 20 mm.

- **Cause.** An air gap beside the sensor changes the temperature of the tissue under it, down to the fixed bottom of a 20 mm patch.
- **How it was found.** The guards were run on part of the Part 5 cases, with this study's sensors and films. From 20 to 30 mm, 30 of 320 checks failed, all with a gap. From 40 to 50 mm, none of the Part 5 cases failed the depth guard.
- **What was seen.** Whether each check passed, and the size of the change for the failed ones. No R_eff value was read. No prediction, threshold, input or decision rule is changed.
- **Grid.** The same checks showed that small sensors and films beside a gap need a finer grid. The grid spacing is not a registered setting; Part 5 uses a finer one, with the same guard.

A smoke run on a smaller cohort may be used to check the code. If it happens, it is disclosed in the result, with anything changed after it.

## Limitations known in advance

- **Earlier results were known.** PL1, ST1 and MA1 were seen before this was written. The arithmetic above used PL1's contrasts. No liner-socket contrast has been simulated.
- **Flat patch.** Curvature is neglected. F55 is as wide as the liner's radius of 51 mm, so this is weak for the largest film.
- **Steady lesion signal.** Size and build are studied at steady state only.
- **Same floor for every size.** A large film averages out some natural variation between skin sites, which this ignores. It counts slightly against large films.
- **Placement is assumed.** The offsets are not measured, and the film does not move during a session.
- **Even gap.** A real gap varies around the limb and within each step. Pumped air is not included.
- **Silver.** The Wiedemann–Franz value counts heat carried by electrons only; a polymer binder adds a little. Contact resistance between silver particles is included through the measured resistivity.
- **Lesion strips and discs.** The cohort's lesions are full-length strips and the patch's are round. The size result does not carry over to the classification.
- **Synthetic.** All results come from a model with open gaps (limitations §6). Whether the liner-socket level itself is right is part of gap G2.

## Sources

All DOIs were checked in Scite on 28 December 2026: they match, with no editorial notice. L5, L12 and L13 were read as abstracts; L4, L6 and L9 as abstracts and full-text excerpts. L10 was searched, not read in full.

- [L1] Mathur, N., Glesk, I., & Buis, A. (2016). Skin temperature prediction in lower limb prostheses. *IEEE J. Biomed. Health Inform.* 20(1), 158–165. https://doi.org/10.1109/JBHI.2014.2368774. "± 0.8 °C" is their stated accuracy, from a 95 % confidence interval.
- [L2] Fully printed sensors for in situ temperature, heat flow, and thermal conductivity measurements in flexible devices (2023). *ACS Omega*. https://doi.org/10.1021/acsomega.2c07590, with Supporting Information (silver thickness 8.5 ± 0.3 µm). The sensing area is printed as "2.3 cm⁻²" and read as cm².
- [L3] Männl et al. 2013, https://doi.org/10.7567/JJAP.52.05DA11 (ST1 source S13).
- [L4] An inductive sensing system to measure in-socket residual limb displacements for people using lower-limb prostheses (2018). *Sensors* 18(11), 3840. https://doi.org/10.3390/s18113840
- [L5] High-speed contactless sintering characterization for printed electronics by frequency-domain thermoreflectance (2020). *Flexible and Printed Electronics*. https://doi.org/10.1088/2058-8585/aba8ea
- [L6] Wound-dressing-based antenna inkjet-printed using nanosilver ink for wireless medical monitoring (2022). *Micromachines* 13(9), 1510. https://doi.org/10.3390/mi13091510
- [L7] Britton & Härting 2006 (ST1 source S14).
- [L8] Incropera et al., *Fundamentals of Heat and Mass Transfer*, Table A.1 (300 K).
- [L9] Copolymer engineering of elastic–rigid elastomers for wash-durable conductive pastes in wearable textile electronics (2026). *Polymers* 18(5), 609. https://doi.org/10.3390/polym18050609
- [L10] Printed flexible sensors for low-cost temperature and humidity monitoring: materials, processes, and applications (2025). IntechOpen. https://doi.org/10.5772/intechopen.1012577, table of printed temperature sensors.
- [L11] DuPont, *Kapton HN Polyimide Film* (ST1 source S10) and the Kapton FPC data sheet.
- [L12] A new approach for the pistoning measurement in transtibial prosthesis (2011). *Prosthetics and Orthotics International*. https://doi.org/10.1177/0309364611423130
- [L13] Axial bone–socket displacement for persons with a traumatic transtibial amputation (2016). *Prosthetics and Orthotics International*. https://doi.org/10.1177/0309364615605372

## Result (2026-12-29, provisional)

Run with `scripts/ls1_liner_socket_film.py` (pre-registration commit 7629840; amendments 0601f08 and 21eed7f; code and script 3170804). Metrics: [`docs/changes/metrics/ls1_liner_socket_film.json`](../changes/metrics/ls1_liner_socket_film.json). Run time 26 min.

**In short.** P2 failed: the split socket node overstates the lesion contrast by about 35 %. As registered, the **position** and **skin-temperature** decisions are therefore not taken, and Parts 3, 4 and 6 are descriptive. **Size: D3**, by a narrow margin. **Film build: D2**, the pattern is free for printed silver.

**Guards.** All passed. D at seed 42 and Z2 at seeds 42–44 reproduce the committed values, the 80 R_eff values shared with ST1 are identical, and with both additions off nothing changes. All 6,858 contrast checks and all 1,200 R_eff checks are within 2 % or 0.001 °C (or ST1's limits for R_eff). No feature is missing.

**Changes and checks before the run.** There were two amendments to the depth guard (see Guards). One smoke run (4 subjects per condition, 20 mm patch) checked the code; it printed no result values and none were read. After it, the patch depth and the grid of Part 5 were changed, both because of guards and not because of a result.

### Part 1: the model at this position

- **Time course.** After 10 min the lumped liner-socket temperature is within 0.12 °C of the 1-D reference, for every liner and room.
- **Split node.** Steady contrast of a strip of the cohort's median width (41 mm), mean over the strip, °C:

| | Resolved patch | Split node | Shared node |
|---|---|---|---|
| Pre-ulcer | 0.331 | 0.449 (+36 %) | 0.112 (−66 %) |
| Dressed ulcer | −0.810 | −1.090 (+34 %) | −0.226 (−72 %) |

Neither node is right: the shared one hides most of the contrast and the split one exaggerates it. An additional comparison, not pre-registered, shows that the socket is not the only cause. For the pre-ulcer the lumped model is already 33 % too high at the skin-liner interface (0.593 against 0.445 °C); for the ulcer it is 10 % too high there and 32 % too high in the liner. The cause was not studied.

### Part 2: signal, size and build

**Signal** without a film, standard silicone, round lesion, at its centre (°C):

| Lesion | Interface | Liner mid-thickness | Liner-socket | Liner-socket / interface |
|---|---|---|---|---|
| Pre-ulcer, 10 mm | 0.139 | 0.079 | 0.051 | 0.37 |
| Pre-ulcer, 20 mm | 0.269 | 0.194 | 0.146 | 0.54 |
| Pre-ulcer, 40 mm | 0.422 | 0.354 | 0.297 | 0.70 |
| Dressed ulcer, 10 mm | 0.296 | −0.310 | −0.147 | −0.50 |
| Dressed ulcer, 20 mm | 0.391 | −0.678 | −0.463 | −1.18 |
| Dressed ulcer, 40 mm | 0.422 | −1.035 | −0.864 | −2.05 |

A dressed ulcer is a *cool* spot here. The other liners give weaker signals: 0.254–0.257 °C over a 40 mm pre-ulcer with polyurethane and TPE, and 0.145 °C with Pelite foam.

**Reading of a centred film** without silver (B0), °C:

| Film | Pre-ulcer 10 / 20 / 40 mm | Dressed ulcer 10 / 20 / 40 mm |
|---|---|---|
| F2 | 0.051 / 0.147 / 0.298 | −0.148 / −0.466 / −0.868 |
| F17 | 0.040 / 0.128 / 0.287 | −0.081 / −0.364 / −0.830 |
| F26 | 0.031 / 0.107 / 0.270 | −0.047 / −0.253 / −0.769 |
| F32 | 0.027 / 0.094 / 0.256 | −0.034 / −0.197 / −0.713 |
| F55 | 0.015 / 0.054 / 0.179 | −0.012 / −0.077 / −0.396 |

**Detection probability** for pre-ulcers. The detection floor is 0.107 °C. "Critical floor" is the highest floor at which the size would be acceptable; it was computed after the run.

| Film | 20 mm, E = 0 | 20 mm, E = 10 mm | 20 mm, E = 20 mm | 40 mm, every E | Critical floor (°C) |
|---|---|---|---|---|---|
| F2 | 1.00 | **0.81** | 0.20 | 1.00 | 0.103 |
| F17 | 1.00 | **0.53** | 0.13 | 1.00 | 0.095 |
| F26 | **0.00** | **0.00** | 0.00 | 1.00 | 0.085 |
| F32 | **0.00** | **0.00** | 0.00 | 1.00 | 0.078 |
| F55 | **0.00** | **0.00** | 0.00 | 1.00 | 0.050 |

Bold: below the limit of 0.9 in a case that counts. No size detects a 10 mm pre-ulcer. Dressed ulcers of 20 mm are detected at E = 0 and 10 mm by every size except F55, and those of 40 mm always.

**Silver.** Largest difference of the reading from a film without silver, over all sizes and lesions: B1 0.008 °C, B2 0.012 °C, B3 0.074 °C. Turning the silver to the socket side changes a reading by at most 0.004 °C, and the substrate bracket by at most 0.004 °C. The film changes the skin-liner interface temperature by less than 0.001 °C.

**Films off centre.** The field average is within 0.004 °C of the solved strip for B0. For B3 it is up to 0.068 °C off (F55, 40 mm ulcer), so the detection probabilities do not apply to it.

### Part 3: skin temperature (descriptive)

95th percentile of the absolute error, °C (bias in brackets). Limit 0.8 °C; bold: above it.

| | Rest before walking | Walking | Rest after walking |
|---|---|---|---|
| E1, resistance estimate | 0.37 (0.00) | **1.56** (−0.63) | **1.18** (−0.43) |
| E2, fitted estimate | 0.64 (+0.19) | **0.91** (0.00) | 0.74 (−0.13) |

Neither estimate is within the limit in all three phases. The target is the intact site.

### Part 4: flux correction (descriptive)

Contrast error, 95th percentile, °C, split node, before → after correction (limit 0.03):

| Sensor | Pre-ulcer, M2 | Pre-ulcer, M3 | Dressed ulcer, M2 | Dressed ulcer, M3 |
|---|---|---|---|---|
| S1a | 0.027 → 0.011 | 0.170 → 0.167 | 0.108 → 0.363 | 0.215 → 0.474 |
| S5 | 0.018 → 0.007 | 0.025 → 0.013 | 0.069 → 0.256 | 0.074 → 0.262 |

The correction helps over a pre-ulcer and **makes the error over a dressed ulcer 3–4 times as large** (M2), because it does not know the dressing. With the shared node the uncorrected M2 is larger (pre-ulcer 0.066 for S1a and 0.042 for S5; ulcer 0.175 and 0.114).

**For PL1.** Median liner / interface contrast ratio over the cohort's pre-ulcer sessions: 0.61 with the shared node, 0.87 with the split node. The decisions of PL1 and ST1 are not changed.

### Part 5: the sensor's own effect

| Sensor | R_eff in K0 (10⁻³ m²K/W) | Error in K0, 25 °C room (°C) |
|---|---|---|
| S1a | −4.5 to −2.2 | +0.10 to +0.17 |
| S5 | −3.0 to +0.5 | −0.02 to +0.11 |
| LS1 films | −0.5 | +0.02 to +0.03 (+0.06 at 10 °C) |

A 0.5 mm gap in a 10 °C room lowers a film on the socket side by 1.32–1.36 °C and raises one on the liner side by 0.67 °C. That is larger than most lesion contrasts at this position. A 0.05 mm gap leaves the films within 0.13 °C of the undisturbed value.

### Part 6: classification (descriptive)

Mean over seeds 42–44, split node.

| Setting | Subject + climate holdout (range) | GroupKFold | Liner holdout |
|---|---|---|---|
| SK7 | 0.545 (0.536–0.552) | 0.574 | 0.492 |
| LS7 | 0.662 (0.635–0.693) | 0.756 | 0.672 |
| SK9 | 0.514 (0.497–0.523) | 0.621 | 0.545 |
| PR9 | 0.524 (0.516–0.531) | 0.581 | 0.510 |

- **LS7 scores higher than SK7, but this is not evidence that the position is better.** The split node exaggerates the contrast that LS7 relies on. With the shared node, which hides it, LS7 scores 0.492 at seed 42, against 0.536 for SK7 (split node). The ranking depends on how the socket is modelled.
- **Where the gain appears.** Recall of LS7 against SK7: ulcer 0.96 against 0.54, pre-ulcer 0.80 against 0.55, healthy 0.65 against 0.55, diabetic 0.61 against 0.66.
- **Sourced basis (seed 42):** LS7 0.602, SK7 0.529.

### Predictions

| | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | Lumped within 0.3 °C of the 1-D reference | 0.12 °C | confirmed |
| P2 | Split node within 20 % of the patch | +36 %, +34 % | **wrong** |
| P3 | Pre-ulcer ratio 0.60–0.85 at 40 mm, < 0.5 at 10 mm | 0.70, 0.37 | confirmed |
| P4 | 40 mm ulcer reversed and larger | −0.86 against 0.42 °C | confirmed |
| P5 | F55 ≤ 0.06 °C over 20 mm; F17 at least twice that | 0.054; 0.128 °C | confirmed |
| P6 | B1 and B2 change a reading by ≤ 5 % | 5.01 % | **wrong**, narrowly (B2, 10 mm ulcer; 0.004 °C) |
| P7 | B3 lowers F26 over 20 mm by > 10 % | pre-ulcer 7.7 %, ulcer 18 % | **wrong** for the pre-ulcer |
| P8 | E1 within 0.8 °C at rest before walking, not walking | 0.37, 1.56 °C | met, but descriptive |
| P9 | E2 within 0.8 °C in all phases | 0.91 °C in walking | **wrong** |
| P10 | LS7 at most 0.03 below SK7 | +0.117 | met, but descriptive |
| P11 | PR9 within 0.03 of SK9 | +0.010 | met, but descriptive |
| P12 | Correction: M2 ≤ 0.03 for pre-ulcers, not for ulcers; M3 of S1a stays above | 0.011, 0.007; 0.363, 0.256; 0.167, 0.474 | met, but descriptive |
| P13 | R_eff of S1a negative in K0 | −4.5 to −2.2 × 10⁻³ | confirmed |
| P14 | 0.5 mm gap: −1 to −2.5 °C on the socket side, below +1 °C on the liner side | −1.36 to −1.32; +0.67 °C | confirmed |
| P15 | Sourced LS7 − SK7 has the same sign | +0.073 against +0.122 | met, but descriptive |

Eleven of 15 hold; five of these are in the descriptive parts.

### Decision

| Question | Decision | Meaning |
|---|---|---|
| **Position** | **not taken** | P2 failed |
| **Size** | **D3** | No size is acceptable. A single sensor is not enough; an array is needed |
| **Film build** | **D2** | The pattern is free for printed silver in the sourced range, but not for the bulk-silver bound |
| **Skin temperature** | **not taken** | P2 failed |

- **Size is a narrow D3.** F2 misses only at a 20 mm pre-ulcer with 10 mm placement error (0.81, limit 0.9). It would pass with a floor of 0.103 °C instead of 0.107 °C. The floor is 0.112, 0.107 and 0.100 °C at the three sensor seeds, and 0.083 °C with the shared node (seed 42), so F2 passes in two of these four. The floor itself comes from the split node that failed P2. The rule does not withhold the decision for this, so D3 stands, but it should be read as "borderline for a small sensor".
- **What does not depend on that margin.** A smaller centred film reads more of the contrast at every lesion size, and films of 26 mm or more need a clearly lower floor to detect a 20 mm pre-ulcer.
- **Limit on k·t: 8.6 × 10⁻⁴ W/K,** interpolated between the cases at 2.4 × 10⁻⁴ (0.012 °C) and 1.07 × 10⁻³ (0.037 °C). The largest printed silver found, 6.4 × 10⁻⁴, is below it.
- **Defaults.** Both additions stay opt-in. No default, calibration target or ablation row changes.

### Limitations of the result

- **The main question stays open.** Whether this position is adequate for classification cannot be decided until the lumped lesion contrast agrees with the resolved patch. That needs a model change and its own pre-registration.
- **The lumped contrast may also be too high at the skin.** The comparison above is for one strip width, one liner and one room, on a flat patch. If it holds more widely, it also concerns the interface contrasts of the earlier studies.
- **Size was decided for one liner,** standard silicone, at steady state in a 20 °C room. The signal is weaker with the other three.
- **An array was not studied.** D3 follows from the failure of single sensors, not from a test of arrays.
- **Small differences in accuracy are not resolved,** with one cohort of 8 subjects per condition.
- The points under *Limitations known in advance* apply unchanged.

**Provisional.** This result is confirmed or revised by re-running the same script on the frozen baseline at roadmap 4.1.

## Note from LC1 (2026-12-30)

[LC1](LC1_lesion_contrast.md) compared the lumped lesion contrast with a resolved round limb. The default model does not reproduce it within 20 %: it is typically 25 % too small for a pre-ulcer at the skin-liner interface. **The flat patch is not a valid reference for lesion contrast.** For the pre-ulcer it gives 0.45 °C at the interface where a round limb gives 0.71 °C, so P2 cannot be read as an error of the lumped model alone. For the dressed ulcer the mismatch in the liner and at the liner-socket interface is real. The size result used the patch and is marked for re-examination. All decisions above stay as they are.

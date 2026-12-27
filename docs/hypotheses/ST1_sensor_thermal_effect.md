# ST1: the sensor's own thermal effect (pre-registration)

**Pre-registered 2026-12-27, before any code or run.** Roadmap 4.2, issue #91 (part of #76). It is the third of four sensor studies (Z1 zeroing, PL1 placement, ST1 the sensor's own thermal effect, MA1 motion artefacts and dropouts).

**Provisional.** Like Z1 and PL1, ST1 runs on the current model (v0.4.0 physics, unchanged since). Its result is labelled provisional. The same script is re-run unchanged on the frozen baseline at roadmap 4.1, and the decision is confirmed or revised there.

**Sensor values are not filled in yet.** The method, predictions and decision rules are fixed here. The sensor dimensions and properties (table "Sensor inputs") are entered from datasheets and papers in a second commit, still before any run. That commit may change only the table and its sources.

## Question

A sensor between the skin and the liner has its own thickness, conductivity and heat capacity. It changes the temperature it is there to measure. Three parts:

1. **Size.** How far does the reading differ from the interface temperature that would exist without the sensor?
2. **Lesion contrast.** How much of that error survives in the difference between the localized and the intact sensor, which is what detection uses?
3. **Published data.** Could the effect be large enough to matter for the in-socket measurements the model is compared with (gap G1(c), [limitations](../limitations.md) §6)?

**Why this is not covered by Z1.** The sensor's thermal error is proportional to the heat flux through it. On an isothermal bench the flux is zero, so pre-donning zeroing cannot see the error and cannot remove it.

## Error model

At steady state, with fixed material properties, the conduction problem is linear. The reading error is then

  e = T_sensor − T_undisturbed = −R_eff · q″ + P · S

- q″ is the undisturbed heat flux from skin to liner (W/m², positive outward).
- R_eff (m²K/W) is the *effective measurement resistance* of a sensor in its surroundings. It depends on the sensor, the contact and the layers, not on the climate.
- P is the electrical power dissipated in the sensor (W), and S the self-heating per watt (K/W).

R_eff can be positive (the sensing element sits away from the skin, towards the colder liner) or negative (the sensor insulates the skin and warms it).

### Local patch model (gives R_eff and S)

A resolved finite-volume patch around one sensor, solved with and without the sensor on the same grid. The error is the difference between the two.

- **Layers,** from the inside: muscle (20 mm, fixed temperature at the bottom), skin, liner, socket, room (convection plus linearised radiation). Thicknesses, properties and resting perfusion are the model's defaults. Limb curvature is neglected; the sensor is small against the 45 mm skin radius.
- **Sensor:** a flat body of thickness t on the skin, inside the liner volume, with a uniform k and ρc. Two shapes are solved: a **disc** with the sensor's footprint area, and an infinitely long **strip** with the sensor's width (for elongated probes). The shape with the larger |R_eff| is used.
- **Reading:** the mean temperature of the sensing element, at the depth given by the datasheet; mid-thickness if none is given.
- **Carrier, tape or encapsulation** is an added layer where the sensor has one.
- **Lateral size:** the larger of 30 mm and 10 sensor radii, with an insulated outer edge.
- **Not included:** evaporation under the sensor, liner stretch and pressure, and temperature-dependent properties.

**Contact cases**

| Case | Description | Status |
|---|---|---|
| **K0** conforming | The liner follows the sensor with no gap | ideal |
| **K1** tented | An air gap around the edge of the sensor, height t and width 2t | assumed geometry |
| **K2** lifted | K0 with a 0.05 mm air film between sensor and skin | assumed; descriptive only |

K2 is a partial loss of contact. It is reported here, but it belongs to MA1 (#92) and takes no part in the ST1 decision.

**Lead wires.** Heat conducted along the leads is bounded analytically as a fin embedded in the interface: decay length ℓ = √(k_w A_w / G′), where G′ is the conductance per unit length from the wire to its surroundings. Leads that run along the interface for more than 3ℓ before leaving it are taken to have no effect.

**Response time.** The patch is also run in time through a step from rest to walking heat production, with and without the sensor. The lag error is the largest difference between the transient error and the steady error −R_eff · q″(t) + P · S.

## Sensor inputs

S1–S3 are named or implied by published studies; S4 and S5 are types for a new device.

| | Type | Dimensions | k, ρc | Power | Sensing depth |
|---|---|---|---|---|---|
| **S1** | Thermistor probe MA100: Peery et al. 2005; Klute et al. 2014 used type MA100GG | 0.8 mm diameter × 9.5 mm, 38-gauge leads (Peery 2005) | to source | ≤ 0.0055 mW (Peery 2005) | to source |
| **S2** | Flexible-lead NTC NXFT15XH103: Ghoseiri et al. 2021 (bare limb) | to source | to source | to source | to source |
| **S3** | K-type thermocouple under tape: Mathur et al. 2016 | to source (not found in the paper or thesis) | to source | 0 | to source |
| **S4** | 12-bit-class digital temperature IC on a flexible carrier (the type behind the sensor model's 0.0625 °C resolution) | to source | to source | to source | to source |
| **S5** | Printed film on a polymer substrate | to source | to source | to source | to source |

**If a value cannot be found,** the assumed bracket below is used and both ends are run. The end that gives the larger error counts for the decision, and the value is labelled assumed in the result.

| Quantity | Assumed bracket |
|---|---|
| k of sensor body, encapsulant | 0.15–1.0 W/(m K) |
| ρc of sensor body | 1.5–3.0 MJ/(m³ K) |
| Tape or adhesive | 0.05–0.3 mm thick, k 0.1–0.3 W/(m K) |
| S3 junction under the tape | 0.25–1.0 mm |
| S5 total thickness (substrate + film + cover) | 0.05–0.3 mm |
| Power, S4 and S5 | 0–0.1 mW, time average |

A type whose dimensions stay unknown and have no bracket (S2, S4) is dropped, and this is stated.

## Settings

**Part 1: R_eff and S** for S1–S5, in cases K0, K1 and K2, for each of the four library liners on the default basis; repeated on the sourced basis with the standard silicone liner.

**Part 2: errors over the cohort.** The cohort is that of Z1 and PL1 (`scripts/ml_holdout_report.py`, row D): default basis, 8 subjects per condition, 4 conditions; ambients 10/20/25/30 °C, RH 0.35/0.60/0.85; cohort seed 42. For every session, q″(t) is taken from the simulated interface and liner temperatures and the network resistance between them (including the ulcer dressing), and R_eff is that of the session's liner. With R0 and R1 the values for K0 and K1, and all errors taken as session means:

- **M1, level:** the larger of |R0 · q″| and |R1 · q″| at the intact site, plus the self-heating P · S.
- **M2, contrast, identical contact:** max(|R0|, |R1|) · |q″_loc − q″_intact|.
- **M3, contrast, unequal contact:** one sensor conforming and the other tented; the larger of |R1 q″_loc − R0 q″_intact| and |R0 q″_loc − R1 q″_intact|.

Each is reported as the median, 95th percentile and maximum over sessions. **The decision uses the 95th percentile.**

**Part 3: published protocols.** S1 in the Klute 2014 protocol (60 min rest, 30 min walk, 60 min rest, 23 °C), and S3 in the Mathur 2016 protocol. The output is the change the sensor makes to the interface level and to the walking rise. No calibration target, observation or parameter is changed, whatever the result.

**Part 4: classification.** The flux error is added to the interface channels of the sensor model: e_i(t) = −R_i · q″_i(t), with R_i drawn once per sensor and session from U(min(R0, R1), max(R0, R1)). The localized sensor sees the same overlap-weighted mix of fluxes as it does of temperatures.

| Setting | Sensor model |
|---|---|
| **D** (baseline) | `SensorModel()` |
| **DW** | D + flux error of the type with the largest M3 |
| **DP** | D + flux error of S5 |
| **Z2** | D + 2-min pre-donning zeroing (as in Z1) |
| **Z2W**, **Z2P** | Z2 + the same flux errors |

- Features are sensor_only (9). The classifier and evaluation are those of Z1 and PL1. The primary metric is the subject + climate holdout accuracy, mean over sensor seeds 42, 43 and 44. GroupKFold and the liner holdout are also reported.
- If S5 itself has the largest M3, DW uses the type with the second largest.
- **Sourced check:** Z2 and Z2W on the sourced basis, seed 42.

**Implementation.** An opt-in range on `SensorModel` for R_i (default off). Its draws come from the session generator after all existing draws, so every existing setting reproduces exactly.

## Thresholds

All come from committed results, not from ST1.

- **0.03 °C** is the limit for a negligible contrast error. It is a quarter of the healthy-limb detection floor with zeroing (0.118 °C, PL1) and half the sensor resolution (0.0625 °C).
- For comparison: the pre-ulcer contrast is about 0.40 °C (PL1), and the per-session offset has SD 0.15 °C.

## Predictions

Written before any run, from hand arithmetic only. The resistance from the interface to the room is about 0.15 m²K/W (liner 0.035, socket 0.023, surface 0.094, per skin area), so q″ is about 130 W/m² at 10 °C and 25 W/m² at 30 °C. A 0.8 mm body with the conductivity of silicone, read at mid-thickness, has R_eff = 0.0004/0.16 = 0.0025 m²K/W.

- **P1.** For S1, the 95th percentile of M1 is between 0.1 and 0.5 °C: the level error is not negligible.
- **P2.** M2 is at most 0.03 °C for every type. (A contrast of 0.7 °C changes the flux by about 5 W/m², which gives about 0.01 °C.)
- **P3.** M3 exceeds 0.03 °C for S1: unequal contact matters more than the sensor itself.
- **P4.** M3 is at most 0.03 °C for S5: a thin film avoids the problem.
- **P5.** For S1 the sensor changes the 30-min walking rise in the Klute protocol by less than 0.1 °C, so it does not explain gap G1 (about 1.2 °C at the default basis).
- **P6.** Self-heating of S1 at 0.0055 mW is at most 0.01 °C, as Peery et al. state.
- **P7.** Without zeroing, DW is within 0.03 of D: the offset hides the flux error.
- **P8.** With zeroing, Z2W is at least 0.02 below Z2, because zeroing does not remove a flux error.
- **P9.** The lag error is below 0.03 °C for every type.

## Decision rules

Applied to each sensor type separately, at the 95th percentile over sessions.

- **D1. M2 ≤ 0.03 and M3 ≤ 0.03 °C.** The sensor's thermal effect is negligible for lesion detection. Recorded as closed for that type.
- **D2. M2 ≤ 0.03 but M3 > 0.03 °C.** The sensor is acceptable if its contact is uniform. The recommendation is a limit on the contact-to-contact spread of R_eff, computed as 0.03 °C divided by the 95th percentile of q″, and a statement that bench zeroing does not remove this error.
- **D3. M2 > 0.03 °C.** The sensor biases the contrast even with identical contact. The recommendation is a thinner or more conductive sensor, or a flux correction.

**Absolute temperatures.** If the 95th percentile of M1 exceeds 0.15 °C (the assumed offset SD), any absolute reading from that type must carry the bias as an uncertainty. This is reported separately from D1–D3.

**Sensor model.** The flux error stays opt-in and the default is unchanged, whatever the result. If P8 holds, the documentation of the zeroing option states the limit, and Z2W is proposed as an ablation row. If it fails, the option is kept for the re-run at 4.1 but no row is added.

**Guards.** The run stops, and the difference is explained first, if any of these fails:
- D at seed 42 reproduces v0.4.0: sensor_only GroupKFold accuracy 0.518 and subject + climate holdout 0.448, to three decimals. Z2 at seeds 42–44 reproduces the committed Z1 values.
- A patch whose sensor has the liner's properties gives R_eff = t/(2k_liner) in case K0, within 0.5 %.
- The patch without a sensor matches the one-dimensional solution within 0.001 °C, and the heat balance closes within 0.1 %.
- Halving the grid spacing changes each R_eff by less than 2 %; so does increasing the muscle depth from 20 to 30 mm.

All predictions are reported whatever D1–D3 decide. Nothing about the physics changes.

## Limitations known in advance

- The tented gap (K1) and lifted film (K2) are assumed geometries. Real contact depends on pressure and liner softness, and needs the bench phantom.
- R_eff is applied to the lumped model's flux, which carries that model's own errors.
- Sweat may replace air in the gaps. Air is used because it insulates most.
- The ulcer dressing enters through the flux, not through the patch geometry.

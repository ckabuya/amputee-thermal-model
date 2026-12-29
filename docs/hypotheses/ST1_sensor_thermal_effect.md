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

**Filled in on 2026-12-28, before any code or run.** Each value is marked **[S]** sourced, **[D]** derived from sourced values, or **[A]** assumed (brackets below). Numbers in brackets refer to the source list.

| | Type | Dimensions | k, ρc | Power | Sensing depth |
|---|---|---|---|---|---|
| **S1a** | Thermistor probe MA100, 38-gauge: Peery et al. 2005 | 0.8 mm diameter × 9.5 mm [S1]; Kapton sleeve [S3]; leads 2 × 38 AWG nickel (0.101 mm), bifilar [S2, S3] | Body [A]; lead k 90.7 [S8] | ≤ 0.0055 mW [S1] | Not given: mid-thickness, 0.40 mm |
| **S1b** | Thermistor probe MA100GG: Klute et al. 2014 [S4] | 2.03 mm (0.080 in) maximum diameter × 9.5 mm (0.375 in) maximum; moulded plastic tip; leads 2 × 28 AWG silver-plated copper (0.321 mm), twisted [S2, S3] | Body [A]; lead k 401 [S8] | Not reported: 0–0.1 mW [A] | Not given: mid-thickness, 1.02 mm |
| **S2** | Flexible-lead NTC NXFT15XH103: Ghoseiri et al. 2021 (bare limb) [S5] | Epoxy head 1.2 ± 0.4 mm wide, 1.2 ± 0.4 mm thick, length 1.2–2.4 mm [A]; leads 2 × 0.30 ± 0.05 mm copper, polyurethane coat [S6]. Nominal size is used | Body [A]; lead k 401 [S8] | 0.144 mW [D]: 0.12 mA operating current through 10 kΩ [S6] | Not given: mid-thickness, 0.60 mm |
| **S3** | K-type thermocouple under tape: Mathur et al. 2016 | Junction and wire size not reported [S7]: 0.25–1.0 mm [A]. Tape not named: 0.05–0.3 mm [A] | Junction k 0.15–23 W/(m K), ρc 1.5–3.4 MJ/(m³ K) [A]; tape k [A] | 0 | Mid-thickness of the junction |
| **S4** | Digital temperature IC on a flexible carrier; TMP117 (WSON) taken as the example | 2.0 × 2.0 × 0.8 mm (maximum height) [S9]; carrier 0.05–0.3 mm [A] | Package k 2.1 W/(m K), ρc 1.59 MJ/(m³ K) [D]; carrier k 0.12–0.20 W/(m K) [S10, S11, A] | 0.012 mW [D]: 3.5 µA at 1 Hz and 3.3 V [S9] | 0.10 mm above the thermal pad [D], plus the carrier |
| **S5** | Printed film on a flexible substrate; the printed silicon thermistor of Männl et al. 2013 taken as the example | Sensing area 21.0 × 26.0 mm, whole device 36.2 × 65.0 mm [S13]; total thickness 0.05–0.3 mm [A] | k 0.12–1.0 W/(m K) [A]; ρc 1.25–3.0 MJ/(m³ K) [A, lower end S8] | 0–0.1 mW [A] | Film on one face of the substrate [S13]; which face touches the skin is not known, so both faces are run |

**Notes on the table**

- **S1 is split in two.** The first version treated the Peery and Klute probes as one type. The manufacturer's sheets show two different products: 0.030 in diameter with 38-gauge leads (code BF) and 0.080 in with 28-gauge leads (code GG). Peery et al. give only "MA100", with dimensions that match the 0.030 in, 38-gauge probe. The decision rules apply to S1a and S1b separately. P1, P3 and P6 are judged on S1a, because their arithmetic used the 0.8 mm body and Peery's power. P5 and the Klute protocol in Part 3 use S1b, the probe used in that study. Both are reported throughout. No prediction, threshold or rule is changed.
- **S1 length.** The current sheet gives a 0.200 in maximum sleeve for the 0.030 in, 10 kΩ probes; the length Peery et al. report (9.5 mm) is used. The current sheets (2020–2022) are later than both studies, so the construction is assumed unchanged.
- **S2 check.** 0.144 mW divided by the dissipation constant of 1.5 mW/°C (still air) gives 0.10 °C, the self-heating the datasheet states at that current. The power Ghoseiri et al. used is not reported.
- **S2 length (added 2026-12-28, before any run).** The datasheet gives no head length; its drawing, which is not dimensioned, shows a head about 1.6 times as long as wide. The bracket is one to two widths. It sets the area of the disc only; the strip does not use it.
- **S3 bracket is widened.** The body bracket below (k up to 1.0 W/(m K), ρc up to 3.0) describes plastics and epoxy, but a bare thermocouple junction is metal. The upper ends are raised to constantan (k 23 W/(m K), ρc 3.4 MJ/(m³ K) [S8]) as a stand-in for the K-type alloys, which were not sourced. The HH1384 is the logger, not the probe. One measured tape, Medical Tape 1527, is about 0.17 mm thick [S12], inside the assumed bracket.
- **S4 choice.** TMP117 has 16-bit resolution (0.0078 °C), not 12-bit. It is used only for its package and power; the sensor model keeps its 0.0625 °C resolution. The carrier is placed against the skin with the IC on the liner side, which puts the element furthest from the skin. The carrier thickness is not in the datasheet, so the 0.05–0.3 mm bracket is applied to it.
- **S4 derivation.** Junction-to-case resistance is 11.7 K/W at the pad side and 82.3 K/W at the top; thermal mass is 5.1 mJ/K. Over 4 mm² and 0.8 mm, a uniform body with the same total resistance has k = 0.0008/(94.0 × 4×10⁻⁶) = 2.1 W/(m K); the junction sits at 11.7/94.0 of the height, 0.10 mm; ρc = 0.0051/(3.2×10⁻⁹) = 1.59 MJ/(m³ K).
- **S5 example (added 2026-12-28 in a second commit, still before any code or run).** The published device is two printed layers, silver contacts and nanoparticulate silicon in an acrylic binder, on 80 g/m² bond paper [S13]. It gives the footprint, which the first version of this table lacked. The layer thicknesses are not reported, so the bracket stays. It is consistent with what is known: 80 g/m² at a paper density of 930 kg/m³ [S8] is about 0.09 mm; earlier hand-made layers by the same group were about 0.01 mm (silver) and 0.1 mm (silicon) [S14]. Any laminate adds to this.
- **S5 k and ρc.** k runs from the lowest sourced polymer film (0.12) to the upper end of the body bracket, to allow for a conductive printed layer; paper (0.18 [S8]) lies inside. The lower end of ρc is that of paper (930 × 1340 = 1.25 MJ/(m³ K) [S8]), below the 1.5 of the body bracket.
- **S5 power.** The published device has a resistance of about 1 MΩ near skin temperature [S13, read from Fig. 3(b)]. 0.1 mW would then need about 10 V, so the bracket covers battery-powered readout.
- **S5 limits.** The device was not designed for a liner, and a purpose-made sensor may be smaller. At 21 × 26 mm it is not small against the 45 mm skin radius, so neglecting curvature is a weaker approximation for S5 than for the other types. If a real design becomes available it is run separately and labelled as such.
- **Substrate films.** Kapton HN: k 0.12 W/(m K), c 1090 J/(kg K), density 1420 kg/m³ [S10]. PET (Mylar A): k 0.15, c 1170 J/(kg K), density 1390 kg/m³ [S11]. The upper carrier value of 0.20 is assumed.

**Sources**

- [S1] Peery et al. 2005 ([references](../references.md) entry 8), Methods.
- [S2] Amphenol Advanced Sensors, *Type MA100 Series NTC Thermistors for Medical*, AAS-930-167C, 11/2022. Wire diameters are the standard AWG values.
- [S3] Amphenol Advanced Sensors, *Type MA Biomedical Chip NTC Thermistors*, AAS-920-321E, 03/2020.
- [S4] Klute et al. 2014 (references entry 9), Methods. Resistance code and power are not reported.
- [S5] Ghoseiri et al. 2021 (references entry 11), Methods.
- [S6] Murata, *Thermo String Type NTC Thermistor*, JWB01BT-0060.
- [S7] Mathur et al. 2016, *IEEE J. Biomed. Health Inform.* 20(1), 158–165, https://doi.org/10.1109/JBHI.2014.2368774, and Mathur's 2016 thesis: "K-type thermocouples via a data logger (type HH1384; Omega Engineering)", secured with tape. No size is given in either.
- [S8] Incropera et al., *Fundamentals of Heat and Mass Transfer*, Table A.1 (300 K): pure copper, pure nickel, constantan; Table A.3: paper.
- [S9] Texas Instruments, *TMP117*, SNOSD82D, rev. September 2022: thermal information, electrical characteristics, drawing DRV0006B. https://www.ti.com/lit/ds/symlink/tmp117.pdf
- [S10] DuPont, *Kapton HN Polyimide Film*, distributor copy, https://www.epectec.com/downloads/DuPont-Kapton-HN-Polyimide-Film.pdf
- [S11] *Mylar A* data sheet, distributor copy, https://www.sushengpolymer.com/media/pdf/aU6pI0_Mylar-A-92-guage-.pdf
- [S12] Solventum, *Medical Tape 1527/1527MS*, technical information sheet, April 2022.
- [S13] Männl, U., Chuvilin, A., Magunje, B., Jonah, E. O., Härting, M., & Britton, D. T. (2013). Interfacial and network characteristics of silicon nanoparticle layers used in printed electronics. *Jpn. J. Appl. Phys.* 52, 05DA11. https://doi.org/10.7567/JJAP.52.05DA11. Experimental procedure and Fig. 3.
- [S14] Britton, D. T., & Härting, M. (2006). Printed nanoparticulate composites for silicon thick-film electronics. *Pure Appl. Chem.* 78, 1723–1739. Layer thicknesses are for other devices (transistor, diode and Hall samples), not a thermistor.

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

**Choices settled for the script (2026-12-28, after the model code, before any run).** The text above leaves these open. No prediction, threshold or rule is changed.

- **Bracket ends.** Every combination of the bracket ends is run. Each metric (M1, M2, M3, lag) takes its worst combination per type. DW and DP use the combination with the largest M3 of their type, so R0 and R1 always belong to one and the same sensor.
- **Session means.** M1–M3 use the session mean of q″. The power is at its upper end, and S is the larger of K0 and K1, from the shape chosen for R_eff.
- **Footprints.** S1: diameter × length. S3: a disc of the junction diameter, junction against the skin and tape outside. S5: the 21 × 26 mm sensing area. Tape and carrier share the sensor's footprint.
- **Patch climate.** The patch is solved at 25 °C. The change of R_eff at 10 and 30 °C, through the radiation coefficient only, is reported.
- **Lag.** Run for K0 and K1 at both ends of ρc, with a step in muscle heat production only (resting perfusion). The tape's ρc is not sourced; it takes the body bracket 1.5–3.0 MJ/(m³ K). For films with sourced values (S4 carrier), 1420 × 1090 = 1.55 MJ/(m³ K).
- **Leads.** 3ℓ is reported for S1a, S1b and S2. The wires of S3 and the traces of S4 and S5 are not known, so they are not bounded.
- **Part 3.** Klute: the calibration's own run (default basis, standard silicone liner). Mathur: each subject's liner and socket, at 10 and 25 °C, averaged over the two subjects as in the calibration.
- **Sourced check.** R_eff on the sourced basis is solved for all four liners, not only the standard silicone one, because the cohort uses all four.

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

**Guard failure in the smoke run, and the amendment (2026-12-28, before the real run).** A smoke run of the script (2 subjects per condition, guards not stopping) failed the grid guard on 128 and the depth guard on 4 of 2160 solutions.

- **Cause 1, a real grid error.** Next to the air gap (K1), a metal junction of S3 (k 23 W/(m K)) makes a sharp corner that the grid resolves slowly. Halving the grid changed R_eff by up to 1.1×10⁻⁴ m²K/W (0.014 °C at 130 W/m²). The grid at the sensor faces is now 200 cells per layer instead of 12 for these cases. The lag runs keep the coarser grid.
- **Cause 2, division by a value near zero.** For some thin sensors R_eff passes through zero between brackets, so a relative change has no meaning. The amended guard accepts a change below 2 %, *or* one that moves the reading by less than 0.001 °C at 130 W/m² (7.7×10⁻⁶ m²K/W). 0.001 °C is the tolerance of the no-sensor guard above, and 130 W/m² the flux estimated for 10 °C in the predictions. Cases accepted this way are listed in the result file.
- **What was seen.** The smoke run also printed Part 1–3 values and M1–M3 for the small cohort before this amendment. No prediction, threshold, bracket or decision rule was changed after it.

All predictions are reported whatever D1–D3 decide. Nothing about the physics changes.

## Limitations known in advance

- The tented gap (K1) and lifted film (K2) are assumed geometries. Real contact depends on pressure and liner softness, and needs the bench phantom.
- R_eff is applied to the lumped model's flux, which carries that model's own errors.
- Sweat may replace air in the gaps. Air is used because it insulates most.
- The ulcer dressing enters through the flux, not through the patch geometry.

## Result (2026-12-28, provisional)

Run with `scripts/st1_sensor_thermal_effect.py` (pre-registration commit 136fe8a; sensor inputs c10a80d, 651768e and e777daa; script eef8ce2). Metrics: [`docs/changes/metrics/st1_sensor_thermal_effect.json`](../changes/metrics/st1_sensor_thermal_effect.json). Run time 9 min.

**Guards.** All passed.

- D at seed 42 reproduces v0.4.0 (0.518 / 0.448), and Z2 at seeds 42–44 reproduces the committed Z1 values.
- The patch without a sensor matches the one-dimensional solution within 0.0003 °C, and a sensor made of liner reads t/(2k).
- Near a zero of R_eff, 12 grid checks and 4 depth checks (of 2160 each) passed on the absolute change only. The amendment and the smoke run are described under Guards above.

### Part 1: R_eff (10⁻³ m²K/W; standard silicone liner; range over the bracket ends)

| Type | K0, default | K1, default | K2, default | K0, sourced | K1, sourced |
|---|---|---|---|---|---|
| S1a | 1.91 to 2.53 | 2.05 to 3.52 | 3.01 to 3.37 | 1.95 to 2.53 | 1.96 to 3.33 |
| S1b | 4.92 to 6.40 | 5.37 to 9.34 | 6.21 to 7.17 | 5.08 to 6.40 | 5.04 to 8.50 |
| S2 | 3.08 to 3.78 | 3.28 to 5.37 | 4.07 to 4.47 | 3.11 to 3.78 | 3.13 to 5.15 |
| S3 | 0.52 to 3.30 | −0.59 to 4.76 | 1.13 to 3.97 | 0.52 to 3.30 | −0.66 to 4.38 |
| S4 | 1.86 to 4.00 | 1.94 to 5.86 | 2.96 to 4.79 | 1.89 to 4.02 | 1.88 to 5.73 |
| S5 | −0.13 to 2.35 | −0.14 to 2.39 | 1.40 to 3.81 | −0.17 to 2.31 | −0.19 to 2.34 |

- **Self-heating** at the upper end of the power is at most 0.002 °C for S1a, 0.034 °C for S1b, 0.008 °C for S4 and 0.003 °C for S5. S2 is the exception: up to 0.37 °C at its datasheet operating current, if that current is continuous.
- **Lag** is at most 0.008 °C (S1b).
- **Leads.** 3ℓ is 8 mm for S1a, 48 mm for S1b and 46 mm for S2. Leads that run along the interface for less than this may add an error that is not included here.
- **Climate.** Solving the patch at 10 or 30 °C changes R_eff by at most 4 %.

### Part 2: errors over the cohort (384 sessions)

Worst combination of bracket ends for each metric; median / 95th percentile / maximum, in °C. The last column gives the range of the 95th percentile of M3 over all combinations.

| Type | M1, level | M2, equal contact | M3, unequal contact | M3 p95, all combinations |
|---|---|---|---|---|
| S1a | 0.24 / 0.52 / 0.56 | 0.008 / 0.110 / 0.186 | 0.084 / 0.214 / 0.275 | 0.069–0.214 |
| S1b | 0.67 / 1.37 / 1.49 | 0.021 / 0.288 / 0.485 | 0.241 / 0.594 / 0.733 | 0.188–0.594 |
| S2 | 0.68 / 1.12 / 1.17 | 0.013 / 0.171 / 0.288 | 0.136 / 0.337 / 0.433 | 0.110–0.337 |
| S3 | 0.33 / 0.70 / 0.81 | 0.011 / 0.150 / 0.253 | 0.124 / 0.307 / 0.383 | 0.038–0.307 |
| S4 | 0.41 / 0.84 / 0.91 | 0.013 / 0.178 / 0.300 | 0.150 / 0.368 / 0.454 | 0.062–0.368 |
| S5 | 0.16 / 0.34 / 0.36 | 0.005 / 0.072 / 0.119 | 0.009 / 0.075 / 0.123 | 0.001–0.075 |

- **Where M2 comes from.** The lesion changes the heat flux more than the predictions assumed. The median change is +6 W/m² for pre-ulcers and −17 W/m² for ulcers (the dressing insulates); the 95th percentile over all sessions is 30 W/m². With equal contact and a positive R_eff, the sensor therefore under-reads a pre-ulcer and exaggerates a dressed ulcer.
- **Both lesion types exceed the limit.** Taken alone, the pre-ulcer sessions have an M2 of 0.042 °C (S5) to 0.171 °C (S1b) at the 95th percentile.
- **S5 depends on its unknown build.** Seven of its eight combinations keep M2 and M3 at or below 0.021 °C. Only one fails: 0.3 mm thick, k 0.12 W/(m K), film on the face towards the liner. With the film against the skin, M3 is at most 0.012 °C at any thickness and conductivity in the bracket.

### Part 3: published protocols

Range over the bracket ends and K0/K1, in °C.

| Protocol | Sensor | Level before walking | Walking change |
|---|---|---|---|
| Klute 2014 | S1b | −0.56 to −0.29 | −0.31 to −0.16 |
| Klute 2014 | S1a | −0.22 to −0.12 | −0.12 to −0.06 |
| Mathur 2016, 10 °C | S3 | −0.77 to +0.02 | −0.23 to +0.01 |
| Mathur 2016, 25 °C | S3 | −0.32 to +0.01 | −0.13 to +0.005 |

The Klute probe *lowers* the measured walking rise, because the flux through it rises during walking. The undisturbed rise would be larger than the 3.1 °C measured, so the sensor does not explain gap G1; it widens it. No calibration target or observation is changed.

### Part 4: classification (sensor_only; mean over sensor seeds 42–44, range in brackets)

| Setting | Subject + climate holdout | GroupKFold | Liner holdout | Healthy hotspot SD (°C) |
|---|---|---|---|---|
| D | 0.434 [0.419, 0.448] | 0.515 | 0.468 | 0.208 |
| DW (S1b) | 0.438 [0.396, 0.461] | 0.491 | 0.480 | 0.241 |
| DP (S5) | 0.434 [0.422, 0.443] | 0.516 | 0.476 | 0.208 |
| Z2 | 0.518 [0.505, 0.544] | 0.590 | 0.542 | 0.063 |
| Z2W (S1b) | 0.490 [0.479, 0.503] | 0.566 | 0.527 | 0.123 |
| Z2P (S5) | 0.520 [0.500, 0.542] | 0.583 | 0.546 | 0.061 |

Sourced check (seed 42): Z2 0.539, Z2W 0.477.

### Predictions

| | Prediction | Result | Verdict |
|---|---|---|---|
| P1 | S1a: M1 between 0.1 and 0.5 °C | 0.515 | **wrong** (just above) |
| P2 | M2 ≤ 0.03 °C for every type | 0.072 to 0.288 | **wrong** |
| P3 | S1a: M3 > 0.03 °C | 0.214 | confirmed |
| P4 | S5: M3 ≤ 0.03 °C | 0.075 | **wrong** at the worst combination |
| P5 | S1b changes the Klute rise by < 0.1 °C | −0.31 to −0.16 | **wrong** in size; it does not explain G1 either way |
| P6 | S1a: self-heating ≤ 0.01 °C | 0.002 | confirmed |
| P7 | DW within 0.03 of D | +0.003 | confirmed |
| P8 | Z2W at least 0.02 below Z2 | −0.028 | confirmed |
| P9 | lag < 0.03 °C for every type | ≤ 0.008 | confirmed |

**On P2 and P4.** The hand arithmetic took a flux change of about 5 W/m². That is close to the median for pre-ulcers, but the decision uses the 95th percentile, which is six times larger.

**On P8.** The margin is small (0.028 against a limit of 0.02, three sensor seeds, one cohort). The three seeds and the sourced basis all agree in sign.

### Decision: D3 for every type

At its worst combination of bracket ends, every type has M2 above 0.03 °C: the sensor biases the contrast even with identical contact. The recommendation is a thinner or more conductive sensor, or a flux correction.

- **S1a, S1b, S2 and S4** exceed both contrast limits at every combination, so better knowledge of their properties would not change the decision within these brackets.
- **S3** exceeds the M3 limit at every combination. With the thin metal junction, M2 is below its limit.
- **S5** is D3 only because of the one failing combination. Its real thickness, conductivity and orientation decide it. The film should face the skin.
- **Absolute temperatures.** M1 exceeds 0.15 °C for every type, so an absolute reading must carry the bias as an uncertainty. For S5 this again comes from the one failing combination; the other seven are at or below 0.10 °C.
- **Zeroing.** P8 holds, so the documentation of the zeroing option states that it does not remove this error. Z2W is *proposed* as an ablation row; it is not added here.
- **Sensor model.** The flux error stays opt-in and the default is unchanged.

### Limitations of the result

- **Worst case by design.** The decision takes the worst end of assumed brackets. It bounds the error; it does not estimate a typical one.
- **Assumed contact.** K1 is an assumed geometry, and M3 rests on it. M2 does not need unequal contact.
- **A bias is not a detection loss.** In Part 4 the S5 error, at its worst combination, costs no accuracy, although it exceeds the 0.03 °C limit.
- **S2** was used on a bare limb. Its in-socket numbers are for the sensor type, not for that study.
- **Synthetic.** The flux comes from a model with open gaps (limitations §6).

**Provisional.** This result is confirmed or revised by re-running the same script on the frozen baseline at roadmap 4.1.

## Note from LC1 (2026-12-30)

[LC1](LC1_lesion_contrast.md) compared the lumped lesion contrast with a resolved round limb. The default model does not reproduce it within 20 %: it is typically 25 % too small for a pre-ulcer at the skin-liner interface. **The contrast part (M2, M3) is marked for re-running** once a corrected setting is available: its limit is in °C, and the lumped contrast is not accurate enough for it. All decisions above stay as they are.

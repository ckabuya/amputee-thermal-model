# Limitations & Known Simplifications
Explicitly documenting model boundaries prevents overclaiming and clarifies where this simulator fits in a research or engineering workflow. While the model captures core radial bioheat dynamics and pathology-driven thermal signatures, it relies on the following physical, clinical, and statistical simplifications:.

---

## 1. Physics & Physiological Simplifications

### 1-D Concentric Cylinder Geometry (No Proximal–Distal Gradient or Bony Prominences)

Real transtibial residual limbs are tapered (conical/frustum-shaped) and irregular, with thin soft tissue over the tibial crest, fibular head, and distal end—the exact spots where pressure and shear ulcers actually form.

Because our cylinder has uniform radial thickness along its length, it cannot capture proximal-to-distal temperature gradients (which Klute et al., 2014 observed) or focal pressure-induced ischemia over bony landmarks.

> **Note:** The model *does* include a `distal_taper_ratio` parameter for frustum geometry, but this applies only to the outer socket radius. The internal muscle/skin/liner layers remain concentric cylinders of uniform thickness.

### Simplified Pennes Perfusion & Fixed Core Temperature (37 °C)

**Lumping (v0.2.0 P2.3).** One temperature per layer is accurate to 0.03 °C in walking responses and to 0.17 °C after the first 10 min, judged against a resolved 1-D reference with the same physics. The exception is the first minutes after donning a cold liner (up to 1.2 °C). The reference is axisymmetric and 1-D: axial conduction and the distal end are not resolved.

Standard Pennes perfusion assumes blood enters tissue at systemic core temperature (37 °C), ignoring counter-current heat exchange between major arteries and veins in the lower leg (where arterial blood arrives cooler than 37 °C). Since v0.2.0 the arterial temperature is 35 °C at rest, approaches core temperature as flow rises (P0.5) and follows a first-order exercise rise of core temperature (P1.6, 0.3 °C at walking, an assumption). The core rise is prescribed from activity, not computed from a whole-body heat balance.

As we noticed during calibration, simply multiplying $\omega$ down (`perfusion_scale = 0.4–0.6`) reduces heat inflow from 37 °C blood, making `diabetic_vascular` limbs look cooler rather than modeling impaired vasodilation/heat clearance during thermal stress.

The model also omits:
- **Thermoregulatory vasodilation** ($\omega(T)$ increasing dynamically as skin warms)
- **Arteriovenous anastomoses (AVAs)** in peripheral skin
- Dynamic blood flow redistribution during exercise

> **Current workaround:** `t_arterial = 35 °C` (set in `ThermalParameters`) approximates counter-current cooling, but perfusion remains a static scalar.

### No Mechanical Friction / Shear Heating

Inside a prosthetic socket, walking generates heat not only from muscle metabolism, but also from **frictional shear and pistoning** between the skin, liner, and socket—especially when socket fit is poor. Right now, mechanical friction is lumped into `q_walk_muscle_vol` rather than applied at the skin–liner interface.

### Stateless Humidity / Moisture Model (No Sweat Accumulation)

Relative humidity (RH) acts as an instantaneous damping factor $(1 - \text{RH})$, without tracking trapped sweat volume inside a sealed liner over time. In reality, a sealed silicone liner quickly reaches ~100% microclimate humidity, and trapped liquid sweat changes contact thermal conductivity and skin maceration risk.

> **Current workaround:** The solver includes a moisture film state variable (`M_film_intact`, `M_film_loc`) that accumulates sweat and limits evaporation, but the ambient RH boundary condition remains an instantaneous clamp.

### Constant Initial Conditions

Initializing every run near fixed starting temperatures (e.g., `32.5 °C` skin) ignores pre-donning acclimation—in real life, a limb after sitting in a `10 °C` room starts cooler than after sitting in a `30 °C` room.

> **Addressed in v0.2.0 P1.3:** runs now start in steady state with the prosthesis on, at the run's own ambient (default), or from a bare-limb equilibrium with liner and socket at ambient (`initial_state="donning"`). The uniform start remains available as `initial_state="uniform"`. Remaining limitations:
> - A real limb rarely sits at either equilibrium, and the history before a protocol is generally unknown.
> - Sweat or liner moisture carried over from earlier activity is not represented.
> - The steady-state start holds the sweat films at zero. Since O3 (socket convection 3.4 W/m²K), the resting skin under the liner at 25 °C is 33.2 °C, just above sweat onset (33.0 °C). The start is therefore not an exact fixed point there: the skin drifts by about 2 mK in 30 min.
> - Since v0.2.0 P2.4, ML features use the skin-liner interface temperature seen through a sensor model, not the skin node.

---

## 2. Clinical & Pathological Realism Gaps

### Single-Label Conditions (No Comorbidities)

Real patients frequently have **overlapping conditions**—for example, a diabetic amputee with *both* reduced perfusion *and* a localized pre-ulcer hotspot or poor socket fit. Separating classes into mutually exclusive buckets (`diabetic_vascular` vs. `pre_ulcer_hotspot` vs. `ulcer_wound`) simplifies classification artificially.

The `VirtualSubjectGenerator` produces one condition per subject; multi-label cohorts are not yet supported.

### Heuristic Pathology Parameters

While healthy tissue and liner conductivities ($k, \rho, c_p$) come from solid experimental literature (IT'IS Foundation, Klute et al.), the pathology multipliers (`q_loc_extra_w`, `loc_gap_resistance`, `loc_moisture_boost`) are physically motivated engineering estimates rather than values directly measured from ulcerated residual limbs.

| Parameter | Source |
|-----------|--------|
| `q_loc_extra_w` | Engineering estimate: localized metabolic + inflammatory heat |
| `loc_gap_resistance` | Air-gap model: gap_thickness / k_air |
| `loc_moisture_boost` | Heuristic: increased local sweating at hotspot |

### Short, Single-Bout Protocol (35 min)

The default rest–walk–rest protocol matches Mathur et al. (2016), which is great for calibration, but real prosthesis users wear sockets for **8–14 hours** with irregular walking bursts, sitting, standing, and occasional socket doffing.

> **Available extension:** `ActivityProfile` supports arbitrary piecewise-constant profiles, and `ThermalParameters.doffing_active` / `doffing_start_min` / `doffing_duration_min` model one socket removal (a topology change since v0.2.0 P1.4; periodic removal is not built in), but long-duration validation data is not available.

---

## 3. Machine Learning & Validation Weaknesses

### Circularity Risk in Synthetic-Only ML Evaluation

Because the classifier is trained and tested on data generated by the same ODE equations, high accuracy (~92% in v0.1.x) proved only that the ML model can invert our physics equations. With realistic interface sensors and subject + climate holdouts (v0.2.0 P2.4), 4-class accuracy is about 0.54 in GroupKFold and 0.42 on unseen climates and subjects (chance 0.25). Even that does **not** show what the classifier would achieve on real patient thermistor data.

> **Mitigation:** Domain-shift tests (`validate-shift`) and unseen liner generalization (`validate-liner`) probe robustness, but real-world validation requires clinical deployment data.

### Thin Calibration Dataset

Public calibration data are thin. Mathur et al. (2016) covers only **2 subjects** at `10 °C` and `25 °C`, one session each, and their absolute skin temperatures differ by up to 5 °C between sessions. Since v0.2.0 (P2.1, P2.1a), calibration fits at most two shared parameters to 16 observations from four studies and reports dof, bounds and leave-one-study-out prediction; see `docs/changes/v0.2.0_physics_revision.md`.

| Benchmark | Subjects | Conditions |
|-----------|----------|------------|
| Mathur 2016 | 2 (Subject 1 & 2), one session per ambient | 10 °C, 25 °C chamber, 40 % RH; pre-protocol history undocumented |
| Klute 2014 | 9 (group mean) | 23 ± 3 °C laboratory, 50 % RH |

### Sensor Model (since v0.2.0 P2.4)

The ML features are computed from simulated interface and liner thermistors with per-session offset, drift, white noise, quantisation and partial lesion overlap (`data.sensors.SensorModel`). By default these are not modelled:
- **Motion artifacts** during heel strike (transient spikes); opt-in, with assumed sizes (MA1, below)
- **Thermal contact loss** when the liner shifts; opt-in, with assumed sizes (MA1, below)
- **Packet loss** (BLE); opt-in, with assumed rates (MA1, below)
- **Sampling jitter**; not available

The streaming demo (`examples/04_streaming_edge_inference.py`) adds simple dropout separately. The sensor error magnitudes are assumptions, bounded by wearable-sensor accuracy requirements, not by measurements of a specific device.

**Pre-donning zeroing (roadmap 4.2 Z1, opt-in; provisional).** `SensorModel(zeroing_window_min=2.0)` zeroes the sensors against each other before donning. On the current model it recovers the whole accuracy cost of the per-session offset (subject + climate holdout 0.43 → 0.52, equal to sensors with no offset), but only if the sensors share one temperature on the bench: a sensor-to-sensor spread of 0.1 °C loses almost all the gain. The offset is assumed independent of temperature; a gain error would not be removed. See [hypotheses/Z1_predonning_zeroing.md](hypotheses/Z1_predonning_zeroing.md).

**Sensor placement (roadmap 4.2 PL1; provisional).** In the two-region model a sensor is on the lesion or off it; partial coverage is the overlap weight o of the sensor model, not a distance. On the current model, accuracy falls steadily as coverage falls (subject + climate holdout 0.45 with the sensor fully on the lesion, 0.43 at 75 %, 0.40 at 50 %, 0.32 with no coverage), so a localized sensor must sit mostly on the lesion. Over a dressed ulcer, a liner-embedded sensor reads a *cool* spot, not a warm one. The lesion is a full-length strip of the circumference, and its contrast hardly depends on the strip width; this says nothing about small round lesions, which lose heat sideways in both directions. Turning coverage into sensor spacing needs an in-plane spatial model or the bench phantom. See [hypotheses/PL1_sensor_placement.md](hypotheses/PL1_sensor_placement.md).

**The sensor's own thermal effect (roadmap 4.2 ST1; provisional).** A sensor at the interface has its own thermal resistance and misreads in proportion to the heat flux through it. The default sensor model leaves this out; `SensorModel(flux_resistance_min=..., flux_resistance_max=...)` adds it. At the worst end of the assumed brackets, all six sensor types studied bias the lesion contrast by more than 0.03 °C (95th percentile 0.07–0.29 °C with equal contact) and the absolute reading by 0.3–1.4 °C. A printed film stays within the contrast limit unless it is thick, poorly conducting and read on its liner side. **Pre-donning zeroing does not remove this error,** because the flux is zero on the bench: with the thickest probe, the zeroed accuracy falls from 0.52 to 0.49. See [hypotheses/ST1_sensor_thermal_effect.md](hypotheses/ST1_sensor_thermal_effect.md).

**Motion artefacts and dropouts (roadmap 4.2 MA1; provisional).** The default sensor model has no error that depends on walking and never loses a sample; opt-in fields of `SensorModel` add spikes, lift-off, missing samples and the failure of one sensor. **Every size is an assumption: no in-socket measurement was found.** Within the assumed brackets, accuracy tolerates motion spikes (up to 20 % of walking records, 2 °C) and missing samples (up to 20 %, or a 5-min gap). It does not tolerate a sensor that stays lifted by a 0.5 mm air film (holdout accuracy 0.52 to 0.41) or one interface sensor failing (0.52 to 0.43 for a classifier that has not seen the fault). Robust processing does not repair either, so contact and wiring must be secured or faults detected. The walking change of the hotspot difference is unreliable in all four groups of artefacts. See [hypotheses/MA1_motion_artefacts.md](hypotheses/MA1_motion_artefacts.md).

**Sensors between liner and socket (roadmap 4.2 LS1; provisional).** By default the socket has one node shared by both regions, which hides most of a lesion's contrast at the liner-socket interface. The opt-in split node (`socket_nodes=2`) gives about 35 % more contrast than a resolved flat patch; LC1 (below) shows that for a pre-ulcer this is an error of the flat patch, and for a dressed ulcer one of the lumped model. **Neither is accurate enough to judge this position for classification,** and that decision was not taken. On the resolved flat patch, which understates a pre-ulcer's contrast on a round limb, the contrast at the centre of a round pre-ulcer falls to 0.70 (40 mm) or 0.37 (10 mm) of its interface value, a dressed ulcer reads as a cool spot, and no single sensor reliably detects a 20 mm pre-ulcer when placed up to 10 mm off centre; a 2 mm sensor misses the limit narrowly. A 0.5 mm air gap shifts a film's reading by 0.7–1.4 °C in a 10 °C room. See [hypotheses/LS1_liner_socket_film.md](hypotheses/LS1_liner_socket_film.md).

**Size of the lesion contrast (roadmap 4.2 LC1; provisional).** Against a resolved round cross-section, **no lumped setting gives the steady lesion contrast within 20 % for both lesion types.** Median ratio of lumped to resolved contrast over the study cohort:

| | Default model | Split socket | Split socket, edge formula |
|---|---|---|---|
| Pre-ulcer, skin-liner interface (default / sourced basis) | 0.75 / 0.52 | 0.92 / 0.64 | 0.71 / 0.50 |
| Pre-ulcer, liner | 0.55 / 0.38 | 0.96 / 0.67 | 0.62 / 0.44 |
| Dressed ulcer, skin-liner interface | 1.16 / 0.72 | 0.67 / 0.37 | 0.80 / 0.51 |
| Dressed ulcer, liner | 0.66 / 0.81 | 1.42 / 1.76 | 1.05 / 1.26 |

Two errors of opposite sign are involved: both regions share one muscle node, which holds the contrast down, and the sideways exchange is far too weak, which raises it. They cancel for a pre-ulcer with the split socket, so correcting one alone makes it worse. The lumped contrast also hardly depends on the lesion's width, unlike the resolved one. No correction is available yet. **Lesion contrasts in °C should not be read from the lumped model.** Classification accuracy is less sensitive: on the default basis it changes by at most 0.02 between the three settings. See [hypotheses/LC1_lesion_contrast.md](hypotheses/LC1_lesion_contrast.md).

---

## 4. Geometry & Boundary Condition Gaps

| Gap | Impact | Planned Improvement |
|-----|--------|---------------------|
| Convection coefficients not measured for the studies | The socket uses the still-air value (3.4 W/m²K, since O3) in every study, though only Mathur reports zero wind. Exposed skin uses an unsourced 6 W/m²K (about 0.4 m/s of air movement) | Studies that report air speed; per-study coefficients |
| No explicit bone geometry | Cannot model tibial crest hotspot | Add low-conductivity bone core + thin soft-tissue layer |
| Uniform socket thickness | Ignores socket wall variation (e.g., thicker at brim) | Frustum socket with variable thickness |
| No soft tissue compression | Contact resistance constant; ignores pressure-dependent $R_c$ | Pressure-dependent contact conductance |
| No residual limb volume fluctuation | Daily volume change alters fit/gap | Time-varying `interface_gap_resistance` |

---

## 5. What This Model *Can* Reliably Do

Despite the limitations above, the model is useful as a **physics-informed synthetic benchmark and sensor-placement testbed**:

- **Relative design comparisons**: Liner A vs. Liner B, tight fit vs. 1 mm gap — because systematic errors cancel
- **Sensor placement studies**: Which thermal features (spatial differential, ramp rate, recovery slope) carry discriminative signal in synthetic data
- **Protocol sensitivity analysis**: How much does 10 min vs. 20 min walk change peak temperature?
- **Virtual cohort generation**: Rapidly explore parameter space for power analysis before clinical trials
- **Physics-informed ML feature engineering**: The feature extractor codifies domain knowledge (gradients, differentials, ramp rates) that transfer to real data

These uses are within the model's validated scope as a synthetic benchmark. They do not constitute clinical validation or diagnostic performance claims.

---

## 6. Open Validation Gaps and Candidate Explanations (v0.2.0)

*Updated 14 December 2026: headline values are given on the sourced basis (the model basis, [model_formulation.md](model_formulation.md) §13.6), with the default-basis value alongside.*

Status after P2.3. P1.5 verified the numerics, and P2.3 verified that the lumped network solves its own equations (≤ 0.03 °C on the walking observables, against a resolved finite-volume reference). **The gaps below are therefore not mathematical:** they lie in the physics the model states, or in the data.

Every gap is a **strict expected failure** in the test suite. None was tuned away. Candidate explanations are hypotheses. Each comes with the evidence that would confirm or reject it, and the tag says how well the literature supports it.

| # | Gap (model vs measured) | Test | Candidate explanations, most likely first |
|---|---|---|---|
| G1 | **Klute 2014 30-min walking rise:** sourced basis +1.01 °C (z −2.30) vs +3.1 °C measured (95 % CI 2.4–3.8), interface, donning start. Default basis +1.9 °C | `test_solver.py` Klute CI (strict) | (a) residual-limb perfusion contrast; (b) interface friction and shear heating; (c) sensor and sampling effects; (d) 1-D geometry. Rejected: sweat in a sealed liner (P1.1), core-temperature rise (P1.6), lumping error (P2.3). The +1.9 °C is at default parameters. After calibration it is +2.46 °C, inside the 95 % CI, and +3.04 °C when the Mathur sessions use the warm start ([hypotheses/G3_warm_start.md](hypotheses/G3_warm_start.md)). The full paper shows 8 of 9 participants wore socks (1–10 ply) over the liner, which the model does not include |
| G2 | **Mathur 2016 10 °C post-walk cooling:** −1.69 °C measured; sourced basis −0.89 °C at the central setting. On the default basis no setting in the 13-factor box went below −1.24 °C (P2.2, P2.3). On the sourced basis the 19-factor box reaches −3.31 °C, mostly through the walking heat path, but not together with G1 and G4 ([SA1](hypotheses/SA1_sourced_sensitivity.md)) | Calibration χ² (`test_calibration.py`, strict) | (a) non-equilibrium start; (b) centrally driven sweating that evaporates after walking; (c) data limits; (d) cold-induced skin vasoconstriction (hypothesis). (a) tested ([hypotheses/G3_warm_start.md](hypotheses/G3_warm_start.md)): a warm start that matches the measured liner moves the recalibrated value from +0.38 to −0.46 °C. That is not enough for the pre-registered criterion, so it is not adopted. The measured skin stays level while the liner cools. The fat layer was tested together with the warm start ([hypotheses/G3b_warm_start_with_fat.md](hypotheses/G3b_warm_start_with_fat.md)) and made it worse: fat makes the skin follow the cooling liner more closely. The buffering needs stronger skin–core or weaker skin–liner coupling; not yet tested |
| G3 | **Mathur 2016 start temperature t0:** the equilibrium start misses by up to 5.6 °C | `test_benchmarks.py` (strict) | Pre-protocol history: the liner was at 28–30 °C in 10 °C air, so the sessions did not start in equilibrium (P2.1a). The `donning` or `uniform` start can be selected instead. `pre_ambient_c` (opt-in) computes the start at a warmer pre-session room. Warm arrival from 23 °C reproduces the warm liner at t0 and cuts χ²/dof from 3.26 to 1.38 and LOSO Σz² from 47.1 to 15.6, but it failed the pre-registered G2 criterion ([hypotheses/G3_warm_start.md](hypotheses/G3_warm_start.md)). Compared at the sensor location (between liner and socket; corrected 2026-12-13), the model prosthesis then cools about twice as fast as measured at 10 °C (liner RMSE 3.04 °C), so the prosthesis-side heat loss is the open question. Liner and socket material properties and the lumping are ruled out by a bench time-constant check against Mathur's thesis ([hypotheses/P1_prosthesis_time_constant.md](hypotheses/P1_prosthesis_time_constant.md)); the outer socket-to-air heat loss remains. Sourced still-air convection (h_base 3.4 against the default 6) halves the 10 °C liner misfit but warms the bare limb, worsening G4 ([hypotheses/O1_outer_convection.md](hypotheses/O1_outer_convection.md)). The socket in a still chamber needs less surface loss and the bare limb more, and the model uses one coefficient for both. A separate opt-in socket coefficient (`h_socket_base` = 3.4) keeps the liner gain (RMSE 1.79 °C) without touching the bare limb, at +8 % χ²/dof and +10 % LOSO; it passed its pre-registered criteria and has been the default since O3 ([hypotheses/O2_socket_skin_convection.md](hypotheses/O2_socket_skin_convection.md)). The liner still cools too fast (23.9 against 26.6 °C at 20 min). Bounds on the remaining outer candidates ([hypotheses/O4_outer_remainders.md](hypotheses/O4_outer_remainders.md)): emissivity is ruled out (sourced 0.81–0.97). Warmer walls or a warmer arrival raise only the level, and neither is reported. Less walking convection at the socket is the only candidate that corrects the walking and post-walk shape. Mapped to gait from Mathur's protocol and shank IMU data, the sourced walking coefficient is ×1.69–2.18 and includes the default 2, so walking convection is ruled out ([hypotheses/O5_walking_convection.md](hypotheses/O5_walking_convection.md)). With the outer surface accounted for, the remaining shape misfit (the model's liner warms after the walk, the measured one keeps cooling) points inside the limb, to the same post-walk heating as G2. Two participants (dataset record; Mathur thesis 2016, Table 3.1); subject 2 wore a 5 mm Pe-lite foam liner and is simulated with it. Neither the paper nor the thesis reports the pre-session conditions |
| G4 | **Ghoseiri 2021 bare limb after 30 min seated:** sourced basis 29.81 °C (z 2.54) vs 27.7 ± 0.8 °C measured. Default basis 30.8 °C | `test_solver.py` (strict) | (a) low resting perfusion of traumatic residual limbs; (b) distal and regional cooling missing in 1-D; (c) uncertain room conditions |
| G5 | **Population fit:** sourced basis χ²/dof 2.55 (χ² 22.97, hyperaemia fitted only). Default basis χ²/dof 3.3 (two-parameter fit) | `test_calibration.py` (strict) | Follows from G1, G2 and G4. More free parameters do not help (P2.2: the four walking factors are not identifiable from skin temperature alone). Roadmap 2.5 ([bayesian_calibration.md](bayesian_calibration.md)) reports the fit as posterior predictive intervals instead. Leave-one-study-out covers 8 of 10 held-out measurements on the default basis (misses G2 and G4) and 7 of 10 on the sourced basis (misses G4, G1 and the Mathur 25 °C walking change) |

### G1: Klute walking rise

- **(a) Perfusion contrast** [supported by the model's own analysis].
  - The walk rise is a contrast between a cool, poorly perfused resting limb and strong, warm exercise perfusion. On the default basis, P2.2 and P2.3 show the measured 3.1 °C is reachable inside the physiological box: reach up to 4.3 °C, but only with low resting perfusion, high hyperemia, a high arterial-flow exponent and a cool resting arterial temperature.
  - On the sourced basis ([SA1](hypotheses/SA1_sourced_sensitivity.md)), the fat layer screens the muscle: hyperaemia is no longer a leading factor. The rise is reachable (up to 4.5 °C) with sourced perfusion, but only with the walking heat path near the top of its sourced range (E 2.0–3.9, friction 23–53 W/m²) and a cool arterial inflow (34.0–34.9 °C, an assumed range). It is never reached without the walking heat path (at most 2.79 °C).
  - Residual limbs after amputation may well sit at that edge. That has not been measured in this population.
  - *Evidence that would decide it:* resting and walking blood flow (Doppler) or deep tissue temperature in transtibial residual limbs.
- **(b) Interface friction and shear heating** [hypothesis; no quantitative source found].
  - Pistoning and shear between skin, liner and socket dissipate mechanical work at the interface. The model lumps any such heat into `q_walk_muscle_vol` (see "No Mechanical Friction" above).
  - A Scite search (2026-12) found reviews of skin–prosthesis tribology (Hayes et al. 2026, doi:10.1098/rsif.2025.0549) but no measured interface heat flux during gait.
  - *Evidence:* the walk rise against socket fit or measured pistoning; an interface heat source in the model, sized from measured shear work.
- **(c) Sensor and sampling effects** [plausible, partly supported].
  - Sensors affixed to the skin change local heat exchange (Bach et al. 2026, doi:10.1113/ep093856).
  - The probe's own thermal resistance is ruled out as an explanation (ST1, provisional; [hypotheses/ST1_sensor_thermal_effect.md](hypotheses/ST1_sensor_thermal_effect.md)). It *lowers* the measured walking rise by 0.16–0.31 °C, which widens the gap. Contact that changes during walking is not covered.
  - Klute averaged 16 sites with significant regional differences (warmest over tibialis anterior, colder distally). The model gives one circumferential mean.
- **(d) Geometry** [plausible].
  - There is no bone and no proximal-distal gradient.

- **Status on the sourced basis (RS1, 2026-12-14; [hypotheses/RS1_sourced_rerun.md](hypotheses/RS1_sourced_rerun.md))** [tested]. On sourced anatomy with the verified fat node, the walking heat paths over their full sourced ranges leave the Klute rise at most 2.04 °C (z −1.16), with W1's decision now D2 ([hypotheses/W1_walking_heat_path.md](hypotheses/W1_walking_heat_path.md)).
  - G1 is therefore unexplained by the tissue and interface physics in the model.
  - The open explanations are the observation and the prosthesis side: socks over the liner (8 of 9 participants), sensor contact, the start state, and liner and socket heat exchange during gait.
  - *Evidence:* liner-surface temperature during walking, with and without socks, at a documented start state.
- **Socks (SK1, 2026-12-17; [hypotheses/SK1_sock_layer.md](hypotheses/SK1_sock_layer.md))** [tested, ruled out alone]. Each participant's sock (Klute Table 1 ply) is a series resistance between liner and socket. Thickness comes from Sanders et al. 2012 and Cagle et al. 2014 and 2016; conductivity runs from still air to the textile-fibre range.
  - The Klute walking rise reaches at most +1.21 °C (z −2.08) at the most insulating corner, and +1.09 °C at the central (used socks, cotton). The socks mainly lift the resting level.
  - Decision D2: socks alone are ruled out.
  - With every in-model mechanism at its generous end at once (socks at the still-air floor, exercise skin perfusion 3.9, friction 55 W/m²), the rise is +2.26 °C (z −0.93). That needs muscle hyperaemia fitted down to none, and it overshoots the Klute recovery.
  - G1 therefore points to the observation side: sensor contact, start state and regional sampling.

### G2: Mathur 10 °C post-walk cooling

- **(a) Non-equilibrium start** [supported by the raw data, P2.1a].
  - Liner and skin were far from equilibrium with the chamber at t0, so part of the "recovery" may be the continuing approach to the chamber temperature, not exercise physiology.
  - *Evidence:* a protocol with a documented pre-conditioning period.
- **(b) Centrally driven sweating** [physiological hypothesis].
  - The model only sweats when local skin is above 33 °C. In 10 °C air the residual-limb skin stays near 30 °C, so it never sweats.
  - Whole-body exercise drives sweating centrally. Sweat produced during the walk would evaporate or wick afterwards and cool the limb.
  - *Evidence:* liner humidity or sweat mass at 10 °C; a sweat drive from core temperature or activity.
- **(c) Data limits** [documented].
  - Two subjects, one session each.
  - Logger clock glitches.
  - One defective channel (S2, 25 °C).
- **(d) Cold-induced skin vasoconstriction** [reflex form tested, ruled out: VC1, 2026-12-18; [hypotheses/VC1_cold_vasoconstriction.md](hypotheses/VC1_cold_vasoconstriction.md)].
  - The model's skin perfusion follows activity only, never temperature. In the cold, skin blood flow falls, through a reflex response to whole-body cooling and through the direct effect of local cooling (Alvarez et al. 2006, doi:10.1152/japplphysiol.01265.2005).
  - Subjects sat in shorts in a 10 °C chamber for 35 min. A progressive reflex vasoconstriction would lower residual-limb perfusion as the session goes on, and the cooling would show most after the walk, when exercise hyperemia fades.
  - The sensitivity analysis supports the lever: on the default basis the 10 °C recovery change is controlled mostly by resting perfusion (Sobol S_T 0.77). On the sourced basis resting perfusion (S_T 0.32) shares control with exercise skin perfusion (0.29) and friction (0.13) ([SA1](hypotheses/SA1_sourced_sensitivity.md)). A constant perfusion cannot reproduce it; the hypothesis is a perfusion that falls over time in the cold.
  - Predicted signature: cooling during the final rest at 10 °C but not at 25 °C (measured: −1.54 and −1.84 °C at 10 °C; +1.01 and −0.05 °C at 25 °C), and a downward drift already in the first rest at 10 °C. The first-rest data are mixed: −0.19 °C for S1 but +0.15 °C for S2, so the hypothesis is not yet supported by them.
  - Trajectory comparison (roadmap 1.5, [verification.md](verification.md) §3.1a): the model is flat in the final rest (−0.003 °C/min) in all four sessions, while the measured skin cools at 0.11 and 0.17 °C/min at 10 °C and warms (+0.057) or stays flat (−0.006) at 25 °C. The gap is therefore a missing recovery process, not a level offset.
  - Roadmap 2.2 (pre-registered, [verification.md](verification.md) §3.1b): the **local** form (H2.2a) is rejected. Its 10 °C final-rest change stays at +0.40 to +0.42 °C across all pre-registered settings, and leave-one-study-out gets worse. The **reflex** form is bounded rather than tested: cutting skin perfusion to 0.1× lowers the steady interface temperature by only 1.2 °C at default perfusion, against a gap of about 2 °C. Skin vasomotor control alone is therefore unlikely to explain G2; the remaining candidates, such as post-exercise sweat evaporation (roadmap 2.3), move up.
  - Roadmap 2.3 ([hypotheses/H2.3_sweat_evaporation.md](hypotheses/H2.3_sweat_evaporation.md)): sweat evaporation is **ruled out by a bound** computed before any implementation. With the ledger seal factor it can cool the interface by at most 0.02 °C. Even a liner 100× leakier gives at most 1.8 °C, and the effect is equal at 10 and 25 °C, so it cannot produce the measured contrast. The bound also shows that the model holds the skin tightly to the core: removing 10 W/m² at the skin moves the interface by only 0.25 °C. This points to the missing subcutaneous fat layer (roadmap 2.1) as a common candidate for G2 and G4.
  - **VC1 (pre-registered, 2026-12-18).** The reflex form was tested on the sourced basis with sourced inputs:
    - the gain from Yamazaki 2015 (reflex calf CVC −18 % per °C of whole-body mean skin temperature);
    - the mean skin temperature time course from Inoue et al. 1992 (12 °C after 28 °C), scaled to the Mathur rooms.

    At the central gain, skin perfusion falls to 0.20 by 35 min at 10 °C, yet G2 moves only from −0.89 to −0.95 °C. The 10 °C first rest cools further, from −0.91 to −0.96 °C. No cell has |z| ≤ 1 for G2 or the first rest (decision D2).

    A post hoc run at IT'IS upper skin perfusion shows the same pattern. The time course is the wrong shape: whole-body skin cools fastest in the first minutes, so the reflex cuts perfusion mostly in the first rest, when the measured skin holds level.
  - *Evidence:* skin blood flow (laser Doppler) or skin–core temperature gradient during a cold session; a temperature-dependent perfusion option tested against all studies (roadmap Phase 2), not fitted to this gap alone.
- **(e) Same gap as the liner shape misfit** (diagnostic PW1, [hypotheses/PW1_post_walk_heat_budget.md](hypotheses/PW1_post_walk_heat_budget.md)). Even with every walking heat source removed, the model skin cools by at most 0.55 °C after the walk at 10 °C (measured 1.5–1.8). The Mathur liner keeps cooling after the walk because the limb does, not because of the prosthesis. The low resting perfusion that G4 favours keeps the hyperaemia heat in the limb, which works against G2.
- **(f) Arterial inflow temperature in the cold** [tested, A1, not adopted]. Bazett et al. 1948 measured arterial blood cooling in cold rooms. An opt-in, sourced inflow that cools with time (`arterial_cold_coeff`) improves the overall fit slightly but moves G2 by only 0.1–0.2 °C ([hypotheses/A1_arterial_inflow_cold.md](hypotheses/A1_arterial_inflow_cold.md)). At the fitted resting perfusion bound (0.3) the limb is only weakly coupled to its blood. The effect is two to three times larger at default perfusion (exploratory). G2 and G4 pull resting perfusion in opposite directions, and that conflict is now the main structural question.
- **(g) Skin buffering (SB1, 2026-12-18; [hypotheses/SB1_skin_buffering.md](hypotheses/SB1_skin_buffering.md))** [tested, ruled out]. At 10 °C the measured skin holds level in the first rest while the liner cools, then falls further than the liner after the walk. The model cools at the same rate in every phase.
  - Constant skin coupling at the buffering ends of its sourced ranges does not reproduce both phases. The levers were IT'IS upper skin and fat perfusion and conductivity, and the lowest measured liner conductivity. No cell brings the first rest within |z| ≤ 1; the closest is −0.76 against −0.02 °C. Decision D2.
  - Upper-end perfusion moves G2 within |z| ≤ 1 (−1.38 to −1.48 °C), mostly by passing on A1's arterial cooling. It warms the bare limb to 31.97 °C (G4 z 5.15).
  - G2 and the buffered first rest need a process that changes during the session: perfusion falling after exercise in the cold, an unreported pre-session history, or sensor contact changing after walking.

### G4: Ghoseiri bare limb

- Roadmap 2.1 bound ([hypotheses/H2.1_fat_layer.md](hypotheses/H2.1_fat_layer.md)): a subcutaneous fat layer of the measured size (Sherk et al. 2010: 10.6 mm, range 3–17 mm) brings the bare limb to the measured 27.7 °C at the upper end of that range. It also cuts the walking rises (Klute 3.1 °C measured, 1.3 °C modelled at 10.6 mm), and the fit fails. It is adopted only together with a walking heat path that bypasses the fat: exercise skin blood flow, or interface heat (2.4).
- Roadmap 2.4 bound ([hypotheses/H2.4_interface_friction.md](hypotheses/H2.4_interface_friction.md)): liner–socket friction heat, sized from published shear and slip data (0–55 W/m² at full activity), was tested together with the fat layer. With 10.6 mm of fat it lifts the Klute walking rise from 1.3 to 1.8 °C (3.1 °C measured), and the best 10 °C final-rest change is −0.45 °C (−1.69 °C measured). It also cools the 25 °C final rest, against the measured contrast. Friction is not adopted; it remains an opt-in parameter (`interface_friction_w_m2`, default 0). Exercise-driven skin blood flow is the remaining candidate and needs measured during-walking data.
- Hypothesis 2.2b bound ([hypotheses/H2.2b_exercise_skin_perfusion.md](hypotheses/H2.2b_exercise_skin_perfusion.md)): skin perfusion that rises with walking (opt-in `skin_exercise_factor`, default 1) was tested together with the fat layer. No measurement of calf skin blood flow during walking was found; the sourced range is 1.4× (Tew et al. 2010, thigh) to 3.9× (calf reactive hyperaemia, Hoffmann et al. 1995). Within it, with 10.6 mm of fat, the Klute walking rise reaches 1.8 °C (3.1 °C measured) and the 10 °C final rest stays above +0.1 °C (−1.69 °C measured). Even at 8× neither gap closes, and the Mathur 10 °C walking change grows to 1.6 °C (0.25 °C measured). Both bypass paths named by the 2.1 bound (friction and skin perfusion) are now bounded and neither is enough.


- **Status on the sourced basis (RS1, 2026-12-14; [hypotheses/RS1_sourced_rerun.md](hypotheses/RS1_sourced_rerun.md)).** With sourced anatomy and the verified fat node, the bare limb is 29.81 °C against 27.7 ± 0.83 °C (z 2.54). It is the largest remaining misfit, and every Bayesian set-up misses it out of sample. Candidate (b) below (regional and distal cooling) now carries more weight, together with the 1-D geometry: bone is not included, and there is no proximal–distal gradient. A central bone core is ruled out by a pre-registered bound (B1, [hypotheses/B1_bone_bound.md](hypotheses/B1_bone_bound.md)): in the resolved reference it moves the bare limb by at most 0.021 °C, and no observable by more than 0.025 °C, at a deliberately generous 707 mm². The measured residual tibia is 398 mm² (pQCT; Sherk et al. 2008, Table 4). What remains for G4 is what the 1-D model cannot represent: regional and distal variation, the subcutaneous anterior tibia, and the measurement conditions.

- **(a) Low resting perfusion** [supported by the model, not by sources]: P2.2 shows this observable is controlled by resting perfusion and the surface coefficient `h_base`, not by anything inside the socket. A lower residual-limb perfusion closes it, but conflicts with the walking observables at the default hyperemia. On the sourced basis ([SA1](hypotheses/SA1_sourced_sensitivity.md)) the bare limb is reached only with `perfusion_scale` 0.30–0.48, below every source (0.67–3.4), and never together with G1 and G2. That points to (b).
- **(b) Regional cooling** [geometry ruled out by DE1; explains at most 0.3 °C]: the 12-site measurement varies by 3.5 °C (distal anteromedial 26.3 °C, middle anteromedial 29.8 °C; Ghoseiri et al. 2021).
  - Ghoseiri's rows lie at ¼, ½ and ¾ of the knee-to-end distance. The row means are 28.3, 28.0 and 26.9 °C, so the 12-site mean (27.7 °C) is only 0.3 °C below the middle row, and the model (29.81 °C) is 1.8 °C above that row.
  - A pre-registered 2-D reference with a distal end (DE1, 2026-12-18; [hypotheses/DE1_distal_end_reference.md](hypotheses/DE1_distal_end_reference.md)) cools the skin only within about 4 cm of the end. At the distal row it gives 0.02 °C below mid-limb on a 25 cm limb and 0.16 °C on a 13 cm limb, against 1.1 °C measured.
  - The measured distal cooling therefore needs distal physiology (lower perfusion, more fat), which is untested and deferred to Phase 4 data. G4 itself is a mid-limb gap.
- **(c) Room conditions** [uncertain]: room conditions are only partly reported.

### What would close these gaps

Better maths will not close them; new kinds of measurement will:
- residual-limb blood flow or deep tissue temperature, at rest and while walking;
- interface humidity and sweat mass;
- sessions with documented pre-conditioning;
- regional or bone-aware geometry.

These are in scope for v0.3, not for the v0.2.0 revision.

---

## References

- Mathur, N., Glesk, I., & Buis, A. (2016). Skin temperature prediction in lower limb prostheses. *IEEE Journal of Biomedical and Health Informatics*, 20(1), 158–165. https://doi.org/10.1109/jbhi.2014.2368774 (dataset: https://doi.org/10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8)
- Klute, G. K., Huff, E. A., & Ledoux, W. R. (2014). Does activity affect residual limb skin temperatures? *Clinical Orthopaedics and Related Research*, 472, 3062–3067. https://doi.org/10.1007/s11999-014-3741-4
- IT'IS Foundation Database for Thermal and Electromagnetic Parameters of Biological Tissues.
- Pennes, H. H. (1948). *Analysis of tissue and arterial blood temperatures in the resting human forearm*. J Appl Physiol.

# SA1: global sensitivity and reach on the sourced configuration (pre-registration)

**Pre-registered 2026-12-14, before any sampling.** The sourced configuration is the headline model basis (owner decision, 2026-12-14). Its figures were re-run after S1 ([RS1](RS1_sourced_rerun.md)).

The global sensitivity analysis (P2.2, re-run as P2.3 with 13 factors) was done on the code defaults. That basis has no fat, uncalibrated skin heat and A1 off. Its rankings and reach figures are quoted in [limitations.md](../limitations.md) §6. That includes the statement that the 10 °C post-walk cooling (G2) lies outside the model's reach. SA1 repeats the analysis on the sourced basis, so those statements rest on the model actually used.

## Before registration

Only these were run before this document was written, and no sampling was done.
- `scripts/sa1_sourced_sensitivity.py --check`. At the central setting, the script reproduces the G4c central re-run to 2e-12 °C on all 10 observables.
- `tests/test_sa1_sourced_sensitivity.py`. It covers the same reproduction, the geometry, restoration of process state, the factor box, and the direction of the fat effect on the bare limb (more fat gives a cooler bare limb).
- One timing evaluation (0.2 s per run).

## Set-up

- **Estimators, sample sizes and seed** are unchanged from P2.2/P2.3: Morris with r = 40, Sobol (Saltelli) with N = 256, seed 0, and 200 bootstrap resamples for the 95 % intervals. The estimators are `validation.sensitivity`, verified against the Ishigami function. That gives n(k + 2) + r(k + 1) = 256·21 + 40·20 = 6176 runs.
- **Base: the G4c central configuration** (sourced).
  - Sherk 2010 composition at a 45 mm outer radius.
  - 2.5 mm of skin with dermis heat of 1827 W/m³.
  - perfusion_scale 0.7.
  - A1 on: k 0.15, τ 1800 s.
  - Warm Mathur start (23 °C).
  - The S1 fat ring (perfused, two nodes).
- **Factors (k = 19), each sampled uniformly.**
  - **The 14 factors of `DEFAULT_FACTORS`, with their existing ranges.** These are P2.3's 13 plus `h_socket_base` (O3). The ranges are kept so that SA1 can be compared with P2.3. On the sourced basis, `perfusion_scale` replaces the headline value 0.7 with its 0.3–2.0 calibration bound. Likewise `hyperemia_factor` replaces the refitted 8 with 1–8.
  - **Five factors that exist only on the sourced basis, with their sourced ranges:**

| Factor | Range | Source |
|---|---|---|
| `fat_area_mm2` | 465.5–3260.3 mm² | Sherk 2010 Table 2, mean ± 1 SD (as the G4b scenarios). The outer radius is fixed, so more fat means a smaller muscle core. |
| `arterial_cold_coeff` | 0.09–0.26 °C/K | A1 source audit (Bazett 1948, paired within subject) |
| `arterial_cold_tau_s` | 900–2700 s | A1: 15–45 min |
| `skin_exercise_factor` | 1.0–3.9 | H2.2b: none to calf reactive hyperaemia |
| `interface_friction_w_m2` | 0–55 W/m² | H2.4 |

- **Outputs.** The 10 calibration observables, with study conditions and protocols as in `validation.calibration`.
- **Reach.** The minimum and maximum of each output over all 6176 runs, with the factor settings that attain them.

## Questions

1. Can any setting inside the box reproduce each measurement, or does it lie outside the model's reach? The cases of interest are:
   - G1, the Klute walking rise of 3.1 °C;
   - G2, the Mathur 10 °C recovery of −1.69 °C;
   - G4, the bare limb at 27.7 °C;
   - the Mathur 25 °C walking change of 1.43 °C.
2. Which factors control each output on the sourced basis?
3. Do the factors that exist only on the sourced basis matter? These are fat, A1, exercise skin perfusion and friction.
4. Which factors could be fixed without changing any output's variance?

## Predictions

- **Q1. Bare limb (G4).**
  - **Reach:** 27.7 °C is in reach (reach minimum ≤ 27.7).
  - **Ranking:** the three factors with the largest S_T include `perfusion_scale`, `h_base` and `fat_area_mm2`.
- **Q2. Klute walking rise (G1).**
  - **Reach:** 3.1 °C is in reach.
  - **Where it is reached:** only at a corner with `perfusion_scale` below 0.67, the lower end of the sourced resting range (IT'IS 0.67–3.4 times the default). That is, the rise is reached only with a resting perfusion below the sourced range.
- **Q3. Mathur 10 °C recovery (G2).** It stays outside the reach: the reach minimum is above −1.69 °C. In P2.3 the minimum was −1.24 °C.
- **Q4. Mathur 25 °C walking change.** It is in reach.
- **Q5. Ranking.** For at least 7 of the 10 outputs, the factor with the largest S_T is `perfusion_scale` or `hyperemia_factor`, as in P2.3.
- **Q6. Fixable factors.** `interface_gap_resistance`, `core_tau_s`, `hyperemia_tau_s` and `arterial_cold_tau_s` each have S_T below 0.05 for every output.
- **Q7. Walking heat path.** `skin_exercise_factor` and `interface_friction_w_m2` each have S_T ≥ 0.05 for the Klute walking rise.

## Reporting and decision rules (report only: no default changes)

- **SR1. Reach.** Each output is classed as in or out of reach on the same rule as P2.3: the measured value lies within [minimum, maximum].
  - For each gap that is in reach, the attaining setting is reported. So is whether `perfusion_scale` there lies inside the sourced range 0.67–3.4.
  - A gap that is out of reach is recorded in the gap register ([limitations.md](../limitations.md) §6) as out of reach on the sourced basis: no setting in the box reproduces it.
- **SR2. Ranking.** For each output, S_T, S1 with bootstrap 95 % intervals and Morris μ* are reported.
  - An output's ranking counts as resolved only if the 95 % interval of its largest S_T is narrower than 0.2.
  - If any output fails this, the Sobol part is run once more with N = 512 (same seed), and both are reported. No other change of sample size is allowed.
- **SR3. Fixable factors.** A factor is listed as fixable when the upper end of its S_T interval is below 0.05 for every output. Nothing is removed from the code.
- **SR4. Replacing the P2.3 statements.** The SA1 rankings and reach replace the P2.3 statements in limitations §6 and the roadmap as the sourced-basis figures. The P2.3 JSON stays as the record of the default basis.
- **SR5. Validity.** The run is valid only if `--check` reproduces G4c central to within 1e-6 °C immediately before the run. Any failed model evaluation is reported, and stops the run if there are more than 1 % of them.

## Files

- `scripts/sa1_sourced_sensitivity.py`
- `tests/test_sa1_sourced_sensitivity.py`
- `docs/changes/metrics/sa1_sourced_sensitivity.json` (written by the run)

## Result (2026-12-14)

`--check` reproduced G4c central to within 2e-12 °C before each run (SR5). No model evaluation failed. The registered run used N = 256: 6176 runs, Morris 156 s, Sobol 1106 s. Its output is `docs/changes/metrics/sa1_sourced_sensitivity.json`.

### SR2: precision, and the N = 512 run

At N = 256, two outputs had a 95 % interval wider than 0.2 for their largest S_T:
- Klute rest level, 0.201 (`perfusion_scale`);
- Peery donning rise, 0.228 (`h_base`).

As the rule requires, the Sobol part was run once more with N = 512, same seed: 11 552 runs, output `sa1_sourced_sensitivity_n512.json`. At N = 512 every output is resolved (widest interval 0.152). The leading factor is the same for all 10 outputs, and no S_T changes by more than 0.031. The figures below are from N = 512.

**Change made after the registered run.** A `--save-samples` option was added to the script. It writes every factor setting and output, so that questions the summary JSON cannot answer can be checked on the samples. Such a question is the "only" in Q2. The analysis code did not change. A re-run of N = 256 with the option reproduced the registered JSON exactly (largest difference 0). The sample files are not committed: about 1 MB each, and they can be regenerated.

### Reach (SR1): every measurement is within reach

| Observable | Measured | Central | Reach (min, max) |
|---|---|---|---|
| Klute rest level | 31.00 | 31.25 | 28.25, 34.30 |
| Klute walking rise (G1) | +3.10 | +1.01 | −0.42, +4.52 |
| Klute recovery | −0.90 | −0.27 | −4.31, +0.87 |
| Peery donning rise | +0.80 | +0.44 | −0.17, +1.84 |
| Peery walking rise | +0.90 | +0.99 | +0.39, +3.90 |
| Ghoseiri bare limb (G4) | 27.70 | 29.81 | 27.02, 33.34 |
| Mathur 10 °C walk | +0.25 | −0.82 | −2.04, +2.76 |
| Mathur 10 °C recovery (G2) | −1.69 | −0.89 | −3.31, −0.58 |
| Mathur 25 °C walk | +1.43 | +0.42 | −0.04, +3.06 |
| Mathur 25 °C recovery | +0.48 | +0.28 | −1.68, +0.57 |

Where the gaps are reached (N = 512 samples):

- **G4, bare limb.** 182 of 11 552 runs reach 27.7 °C. Every one has `perfusion_scale` between 0.30 and 0.48, below every source (sourced range 0.67–3.4). Within the sourced perfusion range, the bare limb is not reproduced.
- **G1, Klute walking rise.** 306 runs reach 3.1 °C, and 210 of them have perfusion within the sourced range.
  - In those 210 runs (10th–90th percentile):
    - exercise skin perfusion E is 2.0–3.9 and friction is 23–53 W/m², both in the upper part of their sourced ranges;
    - the resting arterial temperature is 34.0–34.9 °C, the cool end of its assumed range;
    - the arterial-flow exponent is 0.7–2.0.
  - **No run reaches G1 without the walking heat path.** With E ≤ 1.5 and friction ≤ 10 W/m², the largest rise is 2.79 °C.
  - This is consistent with W1 (D2), which held arterial temperature and the flow exponent at their central values. SA1 shows that the rise needs the walking heat path near the top of its sourced range together with the cool end of two *assumed* arterial ranges.
- **G2, Mathur 10 °C recovery.** 4303 runs reach −1.69 °C, 4126 of them with sourced perfusion. The minimum is −3.31 °C. Most of these runs use the walking heat path, but 22 reach it without (E ≤ 1.5 and friction ≤ 10 W/m²; minimum −2.09 °C there).
- **Jointly.** No run reaches G1, G2 and G4 together. G1 and G4 are reached together in 21 runs, G2 and G4 in 6. The gaps pull the factors in different directions, so the misfit is not one missing parameter setting.

### Ranking (SR2, N = 512)

Total-order S_T, three largest per output:

| Observable | Factors |
|---|---|
| Klute rest level | perfusion 0.68, arterial temperature 0.24, socket h 0.05 |
| Klute walking rise | friction 0.25, arterial temperature 0.21, flow exponent 0.17 (E 0.13) |
| Klute recovery | perfusion 0.25, friction 0.22, arterial temperature 0.18 |
| Peery donning rise | exposed-skin h 0.76, perfusion 0.17, liner k 0.04 |
| Peery walking rise | E 0.29, perfusion 0.26, friction 0.19 |
| Ghoseiri bare limb | perfusion 0.57, exposed-skin h 0.28, arterial temperature 0.15 (fat area 0.004) |
| Mathur 10 °C walk | perfusion 0.26, E 0.19, flow exponent 0.16 |
| Mathur 10 °C recovery | perfusion 0.32, E 0.29, friction 0.13 |
| Mathur 25 °C walk | friction 0.28, arterial temperature 0.22, E 0.19 |
| Mathur 25 °C recovery | perfusion 0.50, friction 0.22, E 0.21 |

Muscle hyperaemia is not a leading factor for any output (largest S_T 0.13). On the default basis (P2.3) it was the leading factor for five of them.

### Fixable factors (SR3)

The upper end of S_T's 95 % interval is below 0.05 for every output, at both N = 256 and N = 512, for these seven factors:
- `hyperemia_tau_s`;
- `q_basal_muscle_vol` and `q_walk_muscle_vol`;
- `core_rise_walk_c` and `core_tau_s`;
- `interface_gap_resistance`;
- `arterial_cold_tau_s`.

`liner_k_scale` is borderline (0.0503) and is not listed. Nothing is removed from the code.

### Predictions

- **Q1 partly confirmed.** The bare limb is in reach. But fat area is not among the three largest factors (S_T 0.004, fourth). The top three are perfusion, exposed-skin h and arterial temperature.
- **Q2 partly confirmed.** The walking rise is in reach. But not "only" below sourced perfusion: 210 of 306 runs that reach it have perfusion ≥ 0.67. What it needs is the walking heat path, as above.
- **Q3 not confirmed.** G2 is in reach on the sourced basis (minimum −3.31 °C). On the default basis it was out of reach (−1.24 °C).
- **Q4 confirmed.** The 25 °C walking change reaches 3.06 °C.
- **Q5 not confirmed.** Perfusion leads 6 of 10 outputs and hyperaemia none (prediction: at least 7 of 10).
- **Q6 confirmed.** The four named factors have S_T upper ends of 0.007, 0.010, 0.011 and 0.037.
- **Q7 confirmed.** For the Klute walking rise, E has S_T 0.13 and friction 0.25.

## What it means

- **On the sourced basis, the walking responses are controlled at the skin and the interface, not in the muscle.**
  - The fat layer screens the muscle. Muscle hyperaemia and walking metabolism matter little: walking metabolism is even fixable.
  - The walking and recovery changes are instead set by liner–socket friction, exercise skin perfusion and the arterial inflow temperature.
  - These are the quantities a measurement would need to pin down: interface heat flux or shear during gait, calf skin blood flow during walking, and arterial inflow temperature.
- **The bare limb (G4) can be reproduced only with resting perfusion below every source.** Either residual-limb perfusion really is that low, or the 1-D model misses regional and distal cooling. Rink et al. (2017) found no significant difference in skin perfusion between residual and intact limbs (laser Doppler, small samples, skin microcirculation only; see [R1](R1_sourced_resting_perfusion.md)). That favours the second explanation, but does not settle it. This is the same conclusion as RS1 and B1, now with the whole factor box behind it.
- **G2 is no longer out of reach.** On the default basis the 10 °C post-walk cooling could not be reproduced anywhere in the box. On the sourced basis it can, mostly through the walking heat path. It therefore moves from "structurally out of reach" to "reachable, but not at the central setting and not together with G1 and G4".
- **No setting fits all the gaps at once.** This supports reporting the fit as posterior predictive intervals (Bayes, roadmap 2.5) rather than searching for a best corner, and it points to the measurement requests above.

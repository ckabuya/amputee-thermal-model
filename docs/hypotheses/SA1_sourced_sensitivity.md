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

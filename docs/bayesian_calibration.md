# Bayesian calibration with posterior predictive intervals (roadmap 2.5)

**2026-12-13.** Code: `src/amputee_thermal_model/validation/bayes.py`. Run: `scripts/bayes_calibration.py` → `docs/changes/metrics/bayes_calibration.json`.

## Method

- **Calibrated parameters only.** perfusion_scale and hyperemia_factor get a posterior. Every other parameter stays at its ledger value.
- **Prior:** uniform over the calibration bounds (perfusion_scale 0.3–2.0, hyperemia_factor 1–8).
- **Likelihood:** independent Gaussians on the 10 observations, with the same SDs as the least-squares calibration (`calibration.OBSERVATIONS`), so log L = −χ²/2.
- **Exact grid.** With two parameters the posterior is evaluated on a 41 × 41 grid: 1681 model runs per set-up, about 5 min. No sampler and no extra dependency, and every run gives the same result.
- **Two intervals per observation:**
  - **model 95 %**, from parameter uncertainty only;
  - **predictive 95 %**, which adds a N(0, sd²) draw for the scatter of a new observation.
- **Leave-one-study-out** reuses the same grid. Each study is predicted from the posterior of the other three.
- Tests: `tests/test_bayes.py` (5). They check the analytic linear-Gaussian posterior and its predictive width, the held-out likelihood, LOSO bookkeeping, mass at a bound, and a real-model smoke run.

## Results (2026-12-13, superseded by the refresh below; kept for the record)

Two set-ups: the default (equilibrium start of the Mathur sessions) and the G3 warm start from 23 °C (opt-in, see [hypotheses/G3_warm_start.md](hypotheses/G3_warm_start.md)).

**Posterior of the parameters:**

| Set-up | perfusion_scale mean ± sd [95 %] | mass at lower bound | hyperemia_factor mean ± sd [95 %] | mass at upper bound |
|---|---|---|---|---|
| Default | 0.48 ± 0.15 [0.30, 0.85] | 0.10 | 5.2 ± 1.3 [2.9, 7.7] | 0.01 |
| Warm start | 0.39 ± 0.09 [0.30, 0.64] | 0.24 | 6.2 ± 1.2 [3.8, 8.0] | 0.04 |

The lower end of the perfusion_scale interval is set by the prior bound, not by the data, in both set-ups. Hyperemia is constrained by the data in the default set-up. The warm start narrows perfusion_scale.

**Predictive intervals, all studies in the likelihood:**

| Observation | Measured | Default: model 95 % / predictive 95 % | Warm start: model 95 % / predictive 95 % |
|---|---|---|---|
| Klute rest level | 31.00 | [29.39, 31.55] / [27.15, 33.52] | [29.39, 31.03] / [26.86, 33.04] |
| Klute walking rise | +3.10 | [1.54, 3.05] / [0.42, 4.29] | [1.91, 3.13] / [0.79, 4.54] |
| Klute recovery | −0.90 | [−1.40, −0.23] / [−1.86, 0.28] | [−1.29, −0.34] / [−1.81, 0.20] |
| Peery rest | +0.80 | [0.92, 1.31] / [0.08, 2.09] | [0.92, 1.20] / [0.02, 2.01] |
| Peery walk | +0.90 | [0.92, 1.85] / [0.29, 2.46] | [1.05, 1.82] / [0.41, 2.49] |
| Ghoseiri bare limb | 27.70 | [28.63, 30.59] / [27.56, 31.44] | [28.63, 30.10] / [27.34, 30.98] |
| Mathur walk 10 °C | +0.25 | [0.48, 1.67] / [−0.54, 2.73] | [−0.49, 0.23] / [−1.64, 1.44] |
| **Mathur recovery 10 °C** | **−1.69** | [−0.03, 0.51] / [−0.74, 1.31] **outside** | [−0.57, −0.43] / [−1.47, 0.52] **outside** |
| Mathur walk 25 °C | +1.43 | [0.36, 1.02] / [−0.33, 1.71] | [0.64, 1.23] / [−0.06, 1.97] |
| Mathur recovery 25 °C | +0.48 | [−0.01, 0.27] / [−1.32, 1.63] | [0.19, 0.43] / [−1.14, 1.81] |

**Leave-one-study-out:** 8 of 10 held-out measurements fall inside their 95 % predictive interval in both set-ups. The two misses are the known gaps:

- **G4, Ghoseiri bare limb:** predicted [28.82, 32.93] (default) and [27.90, 32.29] (warm), measured 27.70. Without Ghoseiri in the likelihood the model predicts the bare limb too warm.
- **G2, Mathur 10 °C recovery:** predicted [−0.62, 1.40] (default) and [−1.46, 0.52] (warm), measured −1.69. The warm start brings the interval within 0.23 °C of the measurement.

The Klute walking rise (G1) is covered in both set-ups, in and out of sample.

## Reading

- With uncertainty propagated, **the model is consistent with 8 of the 10 published observations out of sample**. It fails on exactly the two gaps the hypothesis work has isolated: the bare limb (G4) and the 10 °C post-walk cooling (G2). The coverage check and the gap register agree.
- The **parameter (model) intervals are narrow and the predictive intervals are wide**, because the between-subject scatter dominates. With four public studies, the data cannot separate model discrepancy from subject variability. This is the uncertainty statement the model can honestly make today.
- G5 (population χ²/dof above 2) is now reported as intervals rather than a single fit.

## Caveats

- **Independent observations.** The likelihood treats the observations as independent. They are not: the three Klute changes come from the same 9 people, and the four Mathur changes from the same 2. The intervals are therefore somewhat too narrow on the parameters.
- **The predictive scatter uses each observation's SD.** That is the between-subject SD, not the standard error of the study mean. It is the same weighting as the least-squares calibration and is conservative for predicting a study mean. It is the right scale for predicting one person.
- **Several SDs are derived or floored:**
  - Peery: from the per-subject means of the paper's Table 2 (0.40 and 0.57 °C; until v0.4.0, 0.5 °C assumed, see the Peery SD refresh below);
  - Mathur: the SD of 2 people, floored at 0.5 °C;
  - Klute changes: derived from the reported 95 % CIs.
- **The prior is a hard box.** Posterior mass at the perfusion_scale lower bound (10–24 %) means the bound, a physiological judgement, shapes the interval.

## Refresh after O3–W1 (pre-registered 2026-12-14, before the run)

The results above were computed on 2026-12-13, at commit 87a4947. Since then, two changes alter the default model:
- the liner sensor position was corrected (277add7);
- O3 made the socket convection coefficient 3.4 W/m²K the default.

The opt-in sourced configuration has also been built: R1, A1, the fat node in G4b, dermis values in G4c, and W1.

The refresh uses the same method, prior box (perfusion_scale 0.3–2.0, hyperemia_factor 1–8) and 41 × 41 grid, in four set-ups:

| Set-up | What it is |
|---|---|
| **A. Default** | Current main defaults, equilibrium start. Replaces the table above. |
| **B. Warm start** | Current defaults, Mathur warm start from 23 °C. Replaces the table above. |
| **C. Sourced** | Fat node (Sherk composition, skin 2.5 mm), dermis heat 1827 W/m³, A1 central, warm start. Perfusion_scale is **not** fixed here: the posterior shows where the data put it once the anatomy is sourced. |
| **D. Sourced + walking heat path** | C with exercise skin perfusion E 1.4 (Tew 2010) and friction 20 W/m². This is the W1 cell that keeps muscle hyperaemia at its sourced level. It is a sensitivity, not a candidate basis. |

**Predictions**
- **P1.** A and B keep LOSO coverage of 8/10, with the same two misses: G4 (bare limb) and G2 (10 °C recovery).
- **P2.** In C, the posterior mean of perfusion_scale is below the sourced 0.7, because the bare limb is still too warm at 0.7 (z 2.08 in G4c). Its mass at the lower bound is smaller than in B.
- **P3.** In C, the hyperaemia posterior has more than 20 % of its mass at the upper bound (8).
- **P4.** In C, LOSO coverage is at least 8/10, the Ghoseiri bare limb is covered out of sample (it was missed before), and G2 is still missed.
- **P5.** In D, LOSO coverage is at least 9/10.

**Decision rule.** This is a refresh, not an adoption test:
- A and B replace the 2026-12-13 tables.
- C and D are reported beside them as evidence for the choice of model basis (sourced configuration or calibrated defaults), which the owner and the mentor make.
- No default changes.

### Result of the refresh (2026-12-14)

`scripts/bayes_calibration.py` writes `docs/changes/metrics/bayes_calibration.json` (four set-ups, 41 × 41 each).

**Posterior of the parameters**

| Set-up | perfusion_scale mean ± sd [95 %] | mass at lower bound | hyperemia_factor mean ± sd [95 %] | mass at upper bound | LOSO coverage |
|---|---|---|---|---|---|
| A. Default | 0.46 ± 0.14 [0.30, 0.81] | 0.11 | 5.2 ± 1.3 [2.8, 7.7] | 0.01 | 8/10 |
| B. Warm start | 0.39 ± 0.09 [0.30, 0.60] | 0.24 | 6.1 ± 1.2 [3.6, 8.0] | 0.04 | 8/10 |
| C. Sourced | **1.14 ± 0.40 [0.47, 1.92]** | 0.001 | 6.2 ± 1.4 [3.1, 8.0] | 0.06 | 7/10 |
| D. Sourced + E 1.4, friction 20 | **0.68 ± 0.26 [0.34, 1.36]** | 0.02 | 5.6 ± 1.7 [2.1, 8.0] | 0.04 | **9/10** |

**Leave-one-study-out misses** (measured value against the 95 % predictive interval)

| Set-up | Ghoseiri bare limb (27.70) | Mathur 10 °C recovery, G2 (−1.69) | Klute walk (3.10) | Mathur 25 °C walk (1.43) |
|---|---|---|---|---|
| A | miss [28.64, 32.83] | miss [−0.65, 1.36] | covered | covered |
| B | miss [27.86, 32.21] | miss [−1.42, 0.56] | covered | covered |
| C | miss [28.77, 32.21] | **covered** [−1.91, 0.08] | miss [−1.06, 2.60] | miss [−0.60, 1.38] |
| D | miss [28.10, 31.90] | **covered** [−2.15, −0.16] | covered [−0.37, 3.28] | covered [−0.26, 1.71] |

A and B are close to the 2026-12-13 results: perfusion means 0.46 and 0.39, against 0.48 and 0.39 then; predictive intervals shift by up to 0.2 °C; coverage and misses are the same. The changes since then (sensor position, O3) do not alter the conclusions.

**Predictions:** P1 and P5 confirmed; P2, P3 and P4 not confirmed.
- **P1 confirmed.** A and B: 8/10, missing G4 and G2.
- **P2 not confirmed.** In C, the posterior perfusion mean is 1.14, above 0.7, not below. Its mass at the lower bound falls to 0.001 (B: 0.24).
- **P3 not confirmed.** In C, hyperaemia has 6 % of its mass at the upper bound.
- **P4 not confirmed.** In C, coverage is 7/10. The bare limb is still missed, G2 is covered, and the two walking rises are missed.
- **P5 confirmed.** In D, coverage is 9/10. Only the bare limb is missed, its interval ending 0.40 °C above the measurement.

### What the refresh shows

- **On sourced anatomy, the data no longer push perfusion below its sources.** With the calibrated defaults, the posterior piles up at the 0.3 bound (11–24 % of its mass), below every source. With the fat node, the posterior lies inside the sourced range: C gives 0.47–1.92, D gives 0.34–1.36, and Gulati gives 0.7 with IT'IS 0.67–3.4. The low perfusion was the fit compensating for missing anatomy, as R1 and G4 suggested. This is now shown by the posterior itself, with perfusion free.
- **With the walking heat path, the perfusion posterior is centred on the sourced value**, at 0.68 against Gulati's 0.7. D predicts 9 of the 10 observations out of sample. That is more than the calibrated defaults (8/10), and with physically defensible parameters.
- **Caveat on D.** E 1.4 and friction 20 W/m² were chosen after W1, as the cell that keeps hyperaemia at its sourced level. They were not fitted here, but they were not chosen blind either. D is evidence for the sourced basis with a walking heat path. It is not a calibration of E or q.
- **The gap that remains in every set-up is the bare limb (G4).** In D the predictive interval misses the measurement by 0.4 °C.
- **No default changes.** These results are evidence for the basis decision, which the owner and mentor make.

### Re-run after S1 (2026-12-14)

Re-run with the verified fat node (perfused ring, two nodes), as pre-registered in [hypotheses/RS1_sourced_rerun.md](hypotheses/RS1_sourced_rerun.md). Metrics: `docs/changes/metrics/rerun_s1/bayes_calibration.json`.

**A and B** have no fat and reproduce the refresh exactly.

| Set-up | perfusion_scale mean [95 %] | mass at 0.3 | hyperemia_factor mean [95 %] | LOSO | Misses |
|---|---|---|---|---|---|
| C. sourced | 1.14 [0.47, 1.92] → **0.87 [0.39, 1.66]** | 0.001 → 0.005 | 6.18 → 6.19 [3.1, 8] | 7/10 → 7/10 | bare limb, Klute walk, Mathur 25 °C walk (unchanged) |
| D. sourced + E 1.4, q 20 | 0.68 [0.34, 1.36] → **0.56 [0.30, 1.02]** | 0.02 → 0.04 | 5.61 → 5.70 [2.2, 8] | 9/10 → 9/10 | bare limb: interval [28.42, 32.42] against 27.70, missed by 0.72 °C (was 0.40) |

**Reading.**
- The warmer bare limb pulls the perfusion posterior down in both set-ups.
- Both 95 % intervals still contain the sourced 0.7. The conclusion above holds with a qualification: on sourced anatomy most of the posterior lies inside the sourced range, but in D the interval now reaches the 0.3 bound (4 % of the mass there, against 11–24 % with the calibrated defaults).
- The bare limb remains the one gap that every set-up misses. It is missed by more now that the fat node is verified.

### Peery SD refresh (2026-12-19)

Until now, Peery's two SDs were assumed (0.5 °C), because the abstract gives none. The full paper (Table 2) lists per-subject means at donning, rest end and walk end. The between-subject SDs of the two changes follow from them: **0.40 °C** (donning to rest end: 0.2, 0.9, 0.6, 1.3, 0.7 °C) and **0.57 °C** (rest end to walk end: 1.3, 0.6, 0.5, 1.8, 0.6 °C). The registry now derives both from the table (`validation/calibration.py`). The measured values are unchanged. This replaces an assumed input with the source's own data; it was not chosen for its effect.

Before the change, the scripts were re-run on `main` and reproduced the committed RS1 metrics exactly, so the differences below come from the SDs alone. Metrics: `docs/changes/metrics/peery_sd/` (`g4c_dermis_skin.json`, `bayes_calibration.json`).

| Result | Before (SD 0.5) | After (Table 2) |
|---|---|---|
| Sourced central fit: χ² (χ²/dof) | 22.97 (2.55) | 23.25 (2.58) |
| Sourced central fit: leave-one-study-out Σz² | 23.0 | 23.2 |
| Peery donning rise z / walk rise z | −0.71 / +0.19 | −0.89 / +0.17 |
| Hyperaemia factor (central fit) | 8.0, at its bound | 8.0, at its bound |
| C. sourced: perfusion_scale mean [95 %] | 0.87 [0.39, 1.66] | 0.89 [0.39, 1.70] |
| C. sourced: hyperemia_factor mean [95 %] | 6.19 [3.1, 8] | 6.19 [3.1, 8] |
| C. sourced: LOSO coverage | 7/10 | 7/10 (same misses) |
| D. sourced + E 1.4, q 20: perfusion_scale mean [95 %] | 0.56 [0.30, 1.02] | 0.58 [0.30, 1.06] |
| D: LOSO coverage | 9/10 | 9/10 (bare limb) |

A and B move slightly (perfusion 0.461 → 0.457 and 0.390 → 0.390; LOSO coverage unchanged, 8/10).

**One edge case.** In C, with all studies in the likelihood, the Mathur 25 °C walking change (+1.43 °C) now lies on the upper edge of the 95 % predictive interval ([−0.55, 1.43]; before, [−0.56, 1.42]). It counts as inside, but this is a rounding-level shift, not an improvement: the out-of-sample prediction still misses it.

**Reading.** No conclusion changes. The narrower donning SD makes the Peery donning rise a slightly larger miss, which nudges perfusion up by 0.02–0.03. The tables above this section are kept as they were computed.

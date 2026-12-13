# Gap G3: warm start of the Mathur sessions (pre-registration)

**Pre-registered 2026-12-13, before the recalibrated evaluation was run.** Gaps G3 and G2 in [limitations.md](../limitations.md).

Disclosure: an audit run on the same day computed the **non-recalibrated** effect of a warm-arrival start at 23 and 25 °C (Mathur 10 °C final rest +0.38 → −0.51 and −0.65 °C). The predictions below were made with those numbers known. The recalibrated results, LOSO results and all secondary scenarios had not been computed.

## Hypothesis

The Mathur 10 °C sessions began out of equilibrium: the limb and prosthesis arrived warm in a cold chamber. The cooling drift this produces explains a large part of the 10 °C post-walk cooling (G2). The model currently starts each session in equilibrium at the chamber temperature.

## Evidence

- **Raw data** (`docs/changes/metrics/mathur_2016_targets.json`, mean of the two recordings). The liner sensor (between liner and socket) at the end of the initial rest, walk and final rest:

  | Chamber | 0 min | 10 min | 20 min | 35 min |
  |---|---|---|---|---|
  | 10 °C | 29.87 | 27.59 | 26.56 | 25.34 |
  | 25 °C | 28.22 | 28.76 | 29.98 | 30.68 |

  At 10 °C the liner falls throughout, walking included, by 2.3 °C in the initial rest alone. At equilibrium it would be flat. The current model start puts it at 23.6 °C.
- **Mathur, Glesk & Buis 2016** (IEEE J Biomed Health Inform 20(1):158–165, doi:10.1109/JBHI.2014.2368774):
  - The thermocouples were taped on with the prosthesis off, then the prosthesis was donned.
  - Climate chamber at 10, 15, 20 or 25 °C, zero wind, 40 % RH; shorts, with no clothing over the prosthesis.
  - Protocol: 10 min rest, 10 min treadmill at 0.62 m/s, 15 min rest.
  - The paper does **not** state where the donning took place, how long the subject was in the chamber before t = 0, or the prosthesis temperature before donning.
- **Participants.** The journal paper describes one participant. The dataset record (University of Strathclyde, data produced 14 Feb 2014 to 23 Sep 2015) and Mathur's PhD thesis (University of Strathclyde 2016, Table 3.1) describe **two**, so the two data files are two people:
  - Subject 1: 68 years, 70 kg, Otto Bock Technogel polyurethane liner 6 mm, thermoset socket 4 mm.
  - Subject 2: 63 years, 69.8 kg, **Pe-lite closed-cell foam liner 5 mm**, thermoplastic socket 4.7 mm.
  The model simulates both with the 6 mm gel liner. That is corrected separately; without a refit it changes the Mathur predictions by at most 0.15 °C. The thesis does not describe the pre-session conditions either.

## Implementation (opt-in, off by default)

- `ThermalParameters.pre_ambient_c` (default `None`, so nothing changes). When set, the `steady_state` and `donning` initial states are computed at this room temperature instead of `t_ambient`. The `uniform` start ignores it.
  - **Warm arrival** = `steady_state` + `pre_ambient_c`: the prosthesis has been worn in a warm room.
  - **Warm donning** = `donning` + `pre_ambient_c`: a fresh donning in a warm room. The tissue is at the bare-limb equilibrium and the liner and socket are at room temperature.
- `calibration.MATHUR_START` selects the Mathur start for calibration. Default: `steady_state` at the chamber ambient, as in v0.3.0.
- Tests: `tests/test_pre_ambient_start.py` (6 tests). The tests check that:
  - the default is unchanged;
  - `pre_ambient_c` equal to the ambient changes nothing;
  - warm arrival starts at the warm-room equilibrium and cools;
  - warm donning puts the liner at room temperature;
  - the uniform start ignores `pre_ambient_c`.

## Scenarios

- **Primary (fixed now): warm arrival from 23 °C.** This is the laboratory temperature of Klute 2014 and Ghoseiri 2021, and a typical indoor value.
- Secondary: warm arrival from 20 and 25 °C, and warm donning at 23 °C.

Each scenario refits perfusion_scale and hyperemia_factor on all 10 observations, as in the baseline.

## Predictions

- **P1.** Primary scenario, recalibrated: Mathur 10 °C final-rest change between **−0.4 and −1.1 °C** (measured −1.69, baseline +0.38). G2 is reduced but not closed.
- **P2.** The 25 °C observables change by less than 0.2 °C.
- **P3.** The initial-rest skin change at 10 °C is **not** reproduced (measured −0.02 °C mean; model about −0.9 °C). The measured skin is buffered early while the liner cools. This is reported, not a criterion. If confirmed, it points to a slower tissue response, such as the fat layer of H2.1.
- **P4.** Warm donning fits the 10 °C liner trajectory worse than warm arrival, because a freshly donned liner starts at room temperature (23 °C), not 30 °C.

## Adoption criteria (all required)

- **C1, start consistency.** In the primary scenario, the RMSE of the model liner against the measured liner over the four time points is ≤ 1.0 °C at **both** 10 and 25 °C (the level tolerance of protocol O1).
- **C2, G2.** The 10 °C final-rest change moves at least halfway from the baseline toward the measured value: ≤ −0.65 °C.
- **C3, no harm.**
  - χ²/dof ≤ 3.26 (baseline);
  - LOSO held-out Σz² ≤ 47.1 (baseline);
  - no other observation's |z| increases by more than 0.5.

If C1–C3 hold, the warm start is proposed as the Mathur calibration default. That is a change to the setup recorded on 2026-12-11, so it is the owner's decision. If they do not hold, the option stays opt-in and the result is recorded.

## Result (2026-12-13)

`scripts/g3_warm_start.py` writes `docs/changes/metrics/g3_warm_start.json`. All scenarios are recalibrated on the 10 observations.

| Scenario | χ²/dof | LOSO Σz² | Liner RMSE 10 / 25 °C | Mathur final rest 10 °C | Mathur walk 25 °C | Klute walk | At bound |
|---|---|---|---|---|---|---|---|
| **Measured** | | | | **−1.69** | **+1.43** | **+3.10** | |
| Baseline (equilibrium at chamber) | 3.26 | 47.1 | 4.00 / 1.58 | +0.38 | +0.61 | 2.46 | — |
| **Warm arrival 23 °C (primary)** | **1.38** | **15.6** | **0.58 / 0.65** | **−0.46** | **+1.00** | **3.04** | perfusion_scale (lower) |
| Warm arrival 20 °C | 1.55 | — | 1.40 / 0.49 | −0.24 | +1.25 | 2.82 | perfusion_scale |
| Warm arrival 25 °C | 1.38 | — | 0.66 / 1.33 | −0.62 | +0.80 | 3.13 | both |
| Warm donning 23 °C | 1.99 | — | 3.86 / 2.91 | −0.00 | +1.57 | 2.52 | perfusion_scale |

**Criteria, primary scenario:**

- **C1 passed.** The liner RMSE is 0.58 °C at 10 °C and 0.65 °C at 25 °C. The equilibrium start misses by 4.00 °C and 1.58 °C.
- **C2 failed.** The 10 °C final rest is −0.46 °C against the pre-registered threshold of −0.65 °C, 41 % of the way from baseline to measurement.
- **C3 passed.**
  - χ²/dof fell from 3.26 to 1.38.
  - LOSO held-out Σz² fell from 47.1 to 15.6.
  - The largest |z| increase is +0.39 (Klute rest level, −0.68 → −1.07).

**Predictions:**

- **P1 confirmed.** The 10 °C final rest of −0.46 °C is within the predicted −0.4 to −1.1 °C.
- **P2 not confirmed.** The 25 °C observables changed by more than 0.2 °C (walk +0.61 → +1.00, final rest +0.22 → +0.45). Both moved toward the measurement, because the refit changed once the 10 °C sessions stopped pulling hyperemia down.
- **P3 confirmed.** The initial-rest skin change at 10 °C is −0.91 °C in the model against −0.02 °C measured.
- **P4 confirmed.** Warm donning fits the liner far worse (RMSE 3.86 / 2.91 °C). A fresh donning in a warm room cannot explain a liner already at 30 °C at t0, so the prosthesis had been worn before the recording.

**Decision under the pre-registered rule: not adopted as the Mathur calibration default** (C2 failed). The option stays opt-in.

What the result shows:

- The **start of the Mathur sessions is the largest single source of misfit** found so far. A start that matches the measured liner cuts χ²/dof by more than half and held-out error by two thirds.
- It also **closes G1**: the Klute walking rise is 3.04 °C (measured 3.1) once the 10 °C sessions are no longer fitted under a wrong start.
- Two caveats:
  - perfusion_scale sits at its lower bound (0.3) in every warm scenario;
  - the pre-session room temperature is not reported. 23 °C is assumed; 20–25 °C spans χ²/dof 1.38–1.55.
- **G2 is reduced but not closed.** The measured skin stays level for the first 10 min while the liner cools, and the model skin cools at once (P3). The skin is buffered in a way the model is not, which points to the slower tissue response of the fat layer (H2.1). The next test, to be pre-registered separately, is the warm start together with the fat layer.

### After the subject 2 liner correction

Subject 2 wore a 5 mm Pe-lite foam liner and a 4.7 mm thermoplastic socket (thesis Table 3.1). The Mathur sessions are now simulated per subject with each subject's own prosthesis, and the two results are averaged. `docs/changes/metrics/g3_warm_start.json` holds this re-run; the table above is the run before the correction. The changes are small and the decision stands:

| Scenario | χ²/dof | LOSO Σz² | Liner RMSE 10 / 25 °C | Mathur final rest 10 °C | Klute walk |
|---|---|---|---|---|---|
| Baseline | 3.22 | 46.8 | 3.87 / 1.64 | +0.37 | 2.46 |
| Warm arrival 23 °C (primary) | 1.39 | 15.8 | 0.59 / 0.72 | −0.43 | 3.03 |

C1 and C3 still pass. C2 still fails (−0.43 against ≤ −0.65).

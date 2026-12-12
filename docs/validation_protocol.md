# Validation Protocol

**Version 1.0, 2026-12-12.** Roadmap item 1.6.

This protocol fixes how model predictions are compared with measurements **before** any new data are seen: the benchtop phantom (roadmap 3.3) and any future human data (3.4). For each observable it states the tolerance, how measurement and model uncertainty enter, and which patterns of disagreement point to a missing mechanism rather than to noise or parameter uncertainty.

The values are also in `src/amputee_thermal_model/validation/acceptance.py`, and `tests/test_validation_protocol.py` checks that the two agree.

## 1. Rules

1. **Freeze first.** Before the data are opened, the following are archived (git tag or Zenodo):
   - the model commit;
   - the parameter values, with their ledger status;
   - the initial-state choice;
   - the predicted traces.
2. **No fitting to the test data.** No parameter is changed using the data being judged. A parameter may be recalibrated only on separate data, and the result is then a new prediction for new data.
3. **Everything is reported.** Every observable in every phase and repeat gets a verdict, and the report is published whatever the outcome. There is no combined score; the report gives the counts of pass, fail and inconclusive.
4. **Amendments.** A change to this protocol needs a new version with a date and a reason. It applies only to data not yet seen.

## 2. Observables

Each comparison uses the skin–liner interface temperature at the sensor site. Phases follow the activity protocol, for example rest, walk (or heating step) and rest.

| ID | Observable | Definition | Tolerance T |
|---|---|---|---|
| O1 | Level | Phase-mean temperature | 1.0 °C |
| O2 | Change | End minus start of a phase, each a 1 min mean | 0.5 °C |
| O3 | Slope | Least-squares rate within a phase | 0.5 °C divided by the phase duration (0.05 °C/min for 10 min) |
| O4 | Shape RMSE | RMSE within a phase after subtracting each series' mean over the last minute before the first activity change | 0.5 °C |
| O5 | Donning step | Largest deviation within 10 min after donning, relative to the pre-donning value | 0.5 °C |
| O6 | Time scale | Model/measured ratio of a fitted time constant or half-time | within 1/1.5 to 1.5 |

Reported but not judged in this version:

- whole-record RMSE, MAE and maximum error, which mix level and shape;
- the liner temperature;
- interface humidity, because the moisture model is a hypothesis-level component. Criteria will follow once a humidity sensor and its uncertainty are chosen.

**Why these tolerances:**

- **O1:** 1.0 °C is under half of the 2.2 °C side-to-side difference used as a warning threshold in foot-temperature monitoring (Liew et al. 2024). A model error of this size cannot by itself move a reading across that threshold. Liew et al. also found differences of 2.2 °C or more in ulcer-free feet, so 2.2 °C sets the scale here; it is not a validated criterion for the residual limb.
- **O2–O5:** 0.5 °C is about half the median change measured over a phase in the Mathur sessions (median |change| 1.1 °C over walk and recovery). A looser tolerance would accept a model that misses half of the response. O3 spreads the same 0.5 °C over the phase.
- **O6:** a time-scale error of a factor 1.5 changes the response at one time constant by about 0.15 of the step: e^−1/1.5 = 0.51 against e^−1 = 0.37. For a 2 °C step that is 0.3 °C, inside the O2 tolerance.

O6 is judged only when the measured time scale is **identifiable**: the fit must not sit at a bound, and the phase must last at least three predicted time constants. Section 3.1a of [verification.md](verification.md) shows that 10–15 min phases do not meet this.

## 3. Uncertainty

For each observable:

- **Measurement:** u_meas = √(u_sensor² + u_site² + u_rep²).
  - u_sensor is the calibration uncertainty against a reference thermometer (roadmap 3.2).
  - u_site is half the mean difference between two sensors at the same level.
  - u_rep is the standard deviation across repeats. It is divided by √n when the mean of n repeats is compared, and kept as is for a single session.
- **Model:** u_model is the standard deviation of the predicted observable when the parameters that were not measured for this experiment are sampled across their ledger ranges ([parameters.md](parameters.md)). For the phantom, the sampling uses the measurement uncertainty of its parameters instead. Numerical and lumping errors (at most 1e-5 °C and 0.03 °C, [verification.md](verification.md) §1.1, §1.5a) are negligible beside these and are left out.
- **Expanded:** U = k·√(u_meas² + u_model²), with k = 2.

**Verdict for an error e (model minus measured):**

| Verdict | Condition |
|---|---|
| fail | \|e\| > T + U |
| pass | \|e\| ≤ T and U ≤ T |
| inconclusive | otherwise |

When U > T, the data cannot resolve the tolerance, so no comparison can pass however small the error. This stops a wide uncertainty from producing a pass.

## 4. What a disagreement points to

The rules below are applied to fails and inconclusive results. The **model envelope** is the range of the observable over the same parameter sampling used for u_model.

| Class | Pre-specified signature | Action |
|---|---|---|
| Noise | \|e\| ≤ U, and the sign of e is not consistent across repeats | None |
| Parameter uncertainty | The default prediction fails or is inconclusive, but the measured value lies inside the model envelope (allowing for U_meas = k·u_meas) | Calibration candidate, to be tested on separate data |
| Missing mechanism | Any of M1–M3, holding in at least 2 of 3 repeats (both, if there are only two) | A new gap in [limitations.md](limitations.md) with a hypothesis and the measurement that would test it. No tuning |

Missing-mechanism signatures:

- **M1, outside the reach:** the measured value lies outside the model envelope by more than U_meas.
- **M2, confined to one phase:** O3 or O4 fails in one type of phase only (for example walking, or the final rest), with the same sign in every repeat, while the other phases pass or are inconclusive.
- **M3, wrong sign:** the measured change or slope exceeds U in magnitude and has a sign that the envelope does not contain.

## 5. Data requirements

A dataset can be judged under this protocol only if it provides the following.

- **Conditioning:** pre-conditioning is documented: room, clothing, time since donning and activity before the record.
- **Stable baseline:** the baseline slope over its last 5 min is at most 0.02 °C/min.
- **Repeats and sites:** at least 3 repeats per condition, and at least two sensors at the same level (for u_site).
- **Sensor calibration:** sensors are calibrated against a reference thermometer, with u_sensor stated.
- **Sampling:** the interval is 10 s or shorter.
- **Room conditions:** temperature, humidity and air speed are logged.
- **Phase length:** if a time scale is to be judged, each phase lasts at least three predicted time constants.

## 6. Retrospective illustration on the Mathur data (not a test)

The Mathur data were seen during development (calibration and roadmap 1.5), so they cannot test the model under this protocol. Applying the rules to them shows how the protocol works, and why the data requirements matter.

- **Level (O1).** The two sessions at 10 °C start 31.31 and 34.44 °C, so u_rep = 3.13/√2 = 2.2 °C. At 25 °C they start 29.05 and 33.42 °C, so u_rep = 3.1 °C. Even with u_model = 0, U is above 4 °C, far above T = 1.0 °C. **No level comparison can pass**: these data cannot resolve a 1 °C tolerance. This is why section 5 requires documented pre-conditioning and repeats.
- **Final-rest change at 10 °C (M1).** The model cannot go below −1.24 °C anywhere in the 13-factor box ([limitations.md](limitations.md) G2).
  - S2 measured −1.84 °C, with site u = 0.26 °C. That is below −1.24 − 2·0.26 = −1.76 °C, so it is outside the reach.
  - S1 measured −1.54 °C, with site u = 1.10 °C. That is inside the reach.
  - One of two sessions meets M1, so a missing mechanism is **suspected but not established**. This matches the status of G2 hypothesis (d).
- **Time scales (O6).** Not judged: 10–15 min phases do not make them identifiable.

## References

- Liew, H., Tang, W., Plassmann, P., et al. (2024). Infrared thermography shows that a temperature difference of 2.2 °C (4 °F) or greater between corresponding sites of neuropathic feet does not always lead to a diabetic foot ulcer. *Journal of Diabetes Science and Technology*, 19(6), 1624–1634. https://doi.org/10.1177/19322968241249970
- Mathur et al. (2016) and the other studies: see [references.md](references.md).

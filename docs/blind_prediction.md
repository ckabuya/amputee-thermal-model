# Blind prediction pipeline

**Roadmap 3.3.** This is the machinery that applies the [validation protocol](validation_protocol.md) (v1.0) to a new experiment. It is generic: it knows nothing about any particular test article. The description of an experiment is written by the experimenter and kept with the data, not in this repository.

## Workflow

1. **Describe the experiment** in a JSON file (format below): geometry, parameter overrides, liner, initial state, protocol phases, the signal compared, the parameters that are uncertain with their standard uncertainties, and the sensor calibration uncertainty.
2. **Freeze the prediction** before the data are opened:

   ```bash
   amputee-thermal blind freeze description.json -o prediction/
   ```

   This runs the central prediction and an envelope (the uncertain parameters sampled from their stated distributions), computes the predicted observables per phase, and writes a sealed record:

   | File | Content |
   |---|---|
   | `prediction.json` | model version and commit, protocol version, the description and its SHA-256, every parameter value with its ledger status, the initial-state choice, predicted observables, envelope and u_model |
   | `traces.csv` | central predicted trace with the envelope minimum and maximum |
   | `envelope_traces.csv` | every envelope member's trace (for the shape comparison) |
   | `MANIFEST.sha256` | SHA-256 of the three files above |

   `freeze` refuses to run on a checkout with uncommitted changes (the commit would not identify the model) and refuses to overwrite an existing record.
3. **Archive the record** (protocol rule 1): commit it and tag the commit, or deposit it on Zenodo, and note the hash in `MANIFEST.sha256`. Only then open the data.
4. **Score** the measurements against the frozen record:

   ```bash
   amputee-thermal blind score prediction/ measured.csv -o report/
   ```

   `score` checks the manifest first and stops if any file of the record has changed, or if the record was frozen under another protocol version. It never changes a prediction. It writes `report.json` and `report.md`: every observable in every phase, for each repeat and for the mean of the repeats, with its verdict; the counts of pass, fail and inconclusive (no combined score); the classification of each disagreement; and the data-requirement checks of protocol section 5. The report is to be published whatever the outcome (rule 3).

## Experiment description

```json
{
  "name": "example_rest_walk_rest",
  "description": "free text",
  "geometry": {"length": 0.14},
  "params": {"t_ambient": 23.0, "rh": 0.5},
  "liner": "silicone_standard",
  "initial_state": "donning",
  "protocol": [
    {"phase": "rest", "minutes": 10, "activity": 0},
    {"phase": "walk", "minutes": 15, "activity": 1},
    {"phase": "rest", "minutes": 20, "activity": 0}
  ],
  "signal": "interface_intact",
  "t_step_s": 10,
  "uncertain": [
    {"target": "params.t_ambient", "sd": 0.3},
    {"target": "liner.k", "sd": 0.02, "low": 0.05, "high": 0.4}
  ],
  "n_envelope": 100,
  "seed": 1,
  "u_sensor_c": 0.1
}
```

- `geometry`, `params`: overrides of `Geometry` and `ThermalParameters`; anything not given keeps the code default. A test article without blood flow is described with `perfusion_scale` 0 and its heater as heat generation; `activity` then switches between the basal and the active heat generation.
- `liner`: a name from the liner library, or an object with every `LinerSpec` field.
- `initial_state`: `steady_state`, `donning` or `uniform` (see `simulate_subject`). With `donning`, the donning step O5 is predicted.
- `uncertain`: each target is sampled from a normal distribution with the given SD, truncated to `low`–`high` when given. For a phantom these are the measurement uncertainties of its parameters (protocol section 3). The envelope is the range of each observable over the samples; u_model is their standard deviation.
- `u_sensor_c`: the calibration uncertainty of the sensors against a reference thermometer.

## Measured data

A CSV with the columns `time_min`, `repeat`, `sensor` and `temperature_c`. Time is in minutes from donning (or from the start of the protocol). Rows before time 0 are the pre-donning record. Two or more sensors at the same level give u_site.

## How the observables are computed

These are the protocol's definitions, made operational. They are fixed here before any data are seen.

| ID | Computation |
|---|---|
| O1 level | Mean of the samples within the phase |
| O2 change | Mean over the last minute of the phase minus mean over its first minute |
| O3 slope | Least-squares slope within the phase; tolerance 0.5 °C divided by the phase duration |
| O4 shape RMSE | Each series minus its own mean over the last minute before the first activity change; RMSE of the difference within the phase, the model trace interpolated at the measured times. Compared with 0 (the error is the RMSE itself). u_model is the SD of the envelope members' shape RMSE against the central trace |
| O5 donning step | Signed largest deviation from the pre-donning value within the first 10 min. Measured pre-donning value: mean over the minute before time 0. Model pre-donning value: the skin temperature at time 0 under the `donning` initial state, which starts the tissue at its bare-limb equilibrium. Judged only with `initial_state` `donning` and a pre-donning record |
| O6 time scale | Exponential fit T∞ + (T₀ − T∞)·e^(−t/τ) within each phase that starts with an activity change. Judged only if both fits converge away from their bounds and the phase lasts at least three predicted τ (otherwise "not judged") |

**Uncertainty.** u_meas = √(u_sensor² + u_site² + u_rep²), with u_site half the mean absolute difference between sensors and u_rep the SD across repeats, divided by √n for the mean of n repeats and kept whole for a single repeat. U = 2·√(u_meas² + u_model²). u_sensor is a temperature; for the slope O3 it is divided by the phase duration, as the O3 tolerance is (the protocol gives one formula for every observable and does not state the unit conversion).

**Verdicts.** From `validation/acceptance.py`: fail if |e| > T + U; pass if |e| ≤ T and U ≤ T; otherwise inconclusive.

**Classification of fails and inconclusive results** (protocol section 4):

- *Noise*: |e| ≤ U and the per-repeat errors do not share one sign.
- *Parameter uncertainty*: the measured mean lies inside the envelope widened by U_meas = 2·u_meas.
- *Missing mechanism*, if in at least 2 of 3 repeats (both, with two repeats):
  - M1: the measured value lies outside the envelope by more than U_meas;
  - M2: O3 or O4 fails only in phases of one type (active or rest), with the same sign in every repeat, while the other type passes or is inconclusive;
  - M3: the measured O2 or O3 exceeds U in magnitude with a sign the envelope does not contain.

A result can carry more than one class; all are reported.

## What is not here

No experiment description, measurement or prediction of any test article is kept in this repository. `examples/blind_prediction/` holds an illustrative description of a residual limb only, to show the format.

# Amputee Thermal Model

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25097430.svg)](https://doi.org/10.5281/zenodo.25097430)

A physics-based lumped thermal model of transtibial (below-knee) residual limbs inside prosthetic sockets. The package simulates residual-limb temperature, generates synthetic datasets seen through a realistic wearable-sensor model, benchmarks classifiers for skin-integrity screening, and checks the model against published measurements.

This is a **synthetic benchmark and design testbed**. It is not a validated clinical tool, and no result here is a diagnostic performance claim.

> **Current release: v0.4.0** ([DOI 10.5281/zenodo.25308924](https://doi.org/10.5281/zenodo.25308924)). Since v0.4.0, every candidate explanation of an open gap is tested against a rule written down before the run ([`docs/hypotheses/`](docs/hypotheses/)), and new physics is added only as an opt-in option. Work merged after v0.4.0 (listed under *Unreleased* in [`CHANGELOG.md`](CHANGELOG.md)) leaves the default model unchanged. It adds four more pre-registered tests (socks, skin buffering, cold vasoconstriction, a 2-D distal end; none explains its gap), a web page for building datasets, ready-made datasets, a blind-prediction pipeline, and standard deviations for the Peery 2005 observations taken from the paper's Table 2 instead of assumed. The history of every number is in the CHANGELOG.

## At a glance

| Question | Answer | Source |
|---|---|---|
| Are the numerics right? | Yes. They match the exact solution of an independently assembled RC network to about 1e-7 °C, energy closes, and the results agree with Radau and LSODA | `amputee-thermal validate`; [verification.md](docs/verification.md) |
| Does the lumped network solve its own equations? | Yes. Against a 1-D radial finite-volume reference, the walking rises agree within 0.03 °C on both bases, and after the first 10 min the traces agree within 0.16 °C (default) and 0.08 °C (sourced) | `scripts/lumping_error_report.py`; [`lumping.log`](docs/changes/metrics/release_v0.4.0/lumping.log) |
| Does it reproduce measurements? | Partly. Against 10 observations from 4 studies, the sourced basis gives χ²/dof = 2.58 (central fit). The Klute 2014 30-min walking rise is under-predicted (+1.01 °C vs +3.1 °C, CI 2.4–3.8). Every open gap is a strict expected failure with candidate explanations, and the tested ones are recorded | [Results](#results); [limitations.md §6](docs/limitations.md) |
| Can a classifier detect pathology from realistic sensors? | Weakly. With interface thermistors (offset, drift, noise, quantisation, partial lesion overlap), 4-class accuracy is 0.52 in subject-wise CV and 0.45 on unseen climates *and* unseen subjects (chance 0.25). With ideal sensors it was 0.72: most of the apparent skill came from information a real sensor pair does not have | `scripts/ml_holdout_report.py`; [`ml_holdout.json`](docs/changes/metrics/release_v0.4.0/ml_holdout.json) |

## Two parameter bases

- **Default** (`Geometry()`, `ThermalParameters()`): the calibrated v0.2.0 physics with the v0.4.0 socket convection coefficient (`h_socket_base` = 3.4 W/m²K, still air). Muscle, skin, liner and socket, with no fat layer. Datasets, the CLI and the examples use it unless told otherwise.
- **Sourced** (`amputee_thermal_model.core.presets.sourced()`): the anatomy and physiology are taken from cited sources: Sherk's muscle-to-fat share with a perfused subcutaneous fat layer, 2.5 mm skin with the dermis's own heat production, resting perfusion × 0.7, and cooler arterial inflow after time in a cold room. One value is fitted, not sourced: muscle hyperemia (× 8, at the upper bound of its range). The physics paper reports this basis; the default is the comparison. `SubjectGenerationConfig(basis="sourced")` and the web page use it for cohorts.

The sources of every value are in the [parameter ledger](docs/parameters.md).

## Features

- **Physics**:
  - Concentric-cylinder lumped model (muscle, optional subcutaneous fat, skin, liner, socket) with a localized lesion zone in the skin and liner.
  - Half-layer series conductances, and perfused-cylinder (Bessel) resistances for the muscle core and the fat ring.
  - Pennes perfusion with exercise hyperemia and flow-dependent arterial temperature; opt-in arterial cold response and reflex skin vasoconstriction.
  - Exercise rise of core temperature.
  - Microclimate vapour model with sweat film and seal escape.
  - Convection and radiation; socket doffing as a topology change.
  - Steady-state, donning or uniform start.
- **Verification**: 11 automated checks (`amputee-thermal validate`), an analytic RC-network test, an energy budget with every source on, solver cross-checks, a 1-D finite-volume reference (`validation.reference_fd`) and a 2-D axisymmetric reference with a distal end (`validation.reference_2d`).
- **Calibration and sensitivity**: a registry of verified observations (Klute 2014, Peery 2005, Ghoseiri 2021, Mathur 2016 raw data), least-squares and Bayesian grid calibration with leave-one-study-out prediction, and Morris and Sobol global sensitivity.
- **Blind prediction**: `amputee-thermal blind freeze` seals a prediction (commit, parameters, initial state, envelope, SHA-256 manifest) before any data are seen; `blind score` checks the seal and scores measured data against the [validation protocol](docs/validation_protocol.md).
- **Virtual subjects**: variability in limb geometry, liner (silicone, polyurethane gel, TPE, foam/fabric), perfusion and condition. Physiological pathology priors, with benign regional variation in lesion-free limbs.
- **Sensor model**: interface and liner thermistors with offset, drift, white noise, quantisation and partial lesion overlap.
- **ML benchmark**: GroupKFold CV, subject-label permutation tests, subject + climate and liner holdouts, subject-grouped probability calibration, and split conformal prediction. All preprocessing is fitted inside the training folds.
- **Interfaces**: CLI (`amputee-thermal`), a local web page and JSON API (`amputee-thermal-web`), and three ready-made datasets (`amputee-thermal catalog`). One dataset spec gives the same data from the page, the CLI and Python.

## Motivation

Thermal data from residual limbs inside sockets are scarce:
- Studies are small: n = 2 in Mathur et al. 2016, n = 9 in Klute et al. 2014.
- Sessions are short, and climate conditions vary.
- No public dataset covers pathology.

A physics-based simulator lets you explore liner, fit, climate and sensor-placement questions, and test analysis pipelines, before collecting clinical data. It cannot replace that data. What the synthetic data encode is set by the model's assumptions; [docs/limitations.md](docs/limitations.md) lists them, and §6 lists the measurements that would resolve the remaining gaps.

| Aspect | Published measurements (Mathur 2016; Klute 2014) | This model |
|---|---|---|
| Subjects | 2 (Mathur), 9 (Klute, group mean) | Any number of virtual subjects |
| Ambient | 10 and 25 °C chamber, 40 % RH (Mathur); about 23 °C laboratory (Klute) | Any; datasets default to 10–30 °C, 35–85 % RH |
| Conditions | Lesion-free limbs | Healthy, diabetic/vascular, pre-ulcer hotspot, ulcer/wound |
| Sensors | Thermocouples or thermistors on the skin under the liner | Simulated interface and liner thermistors with a stated error model |

## Where this model can be used

- **Liner and socket design**: relative comparisons of liner material, thickness and fit across climates. Systematic model errors largely cancel in comparisons.
- **Sensor placement and signal processing**: test which features survive sensor offset, drift and partial lesion coverage, and test calibration or zeroing strategies before building hardware.
- **Benchmarking ML pipelines without leakage**: subject-wise and subject + regime holdouts and permutation tests on data with known ground truth.
- **Teaching and research**: a transparent bioheat model with verification, calibration and sensitivity tooling, and a documented gap register.

## Feature Reference

The dataset generator extracts about 30 run-level features per simulation.

Since v0.2.0, the `skin_*` and `hotspot_*` features are computed from **simulated thermistors at the skin-liner interface**, not from the skin node. The sensor model adds per-session offset (0.15 °C SD), drift (0.1 °C/h), white noise (0.05 °C), 0.0625 °C quantisation and partial lesion overlap (50–100 %); see `data.sensors.SensorModel`. The names are kept for compatibility. `FeatureExtractor(signal="skin", sensor_model=SensorModel.ideal())` reproduces the v0.1 features.

Features are grouped by availability:

### Sensor-Only Features (Deployable)
*Available from wearable thermistors only — no subject-specific geometry needed*

| Feature | Units | Description |
|---------|-------|-------------|
| `t_ambient_c` | °C | Ambient temperature |
| `rh` | 0–1 | Relative humidity |
| `delta_total_c` | °C | Net skin temp change (end – start) |
| `walk_ramp_c_per_min` | °C/min | Linear slope during walk (10–20 min) |
| `rec_slope_c_per_min` | °C/min | Linear slope during recovery (20–35 min) |
| `mean_hotspot_diff_c` | °C | Mean localized − intact interface-sensor difference |
| `hotspot_diff_walk_change` | °C | Hotspot change during walk |
| `mean_skin_liner_grad_c` | °C | Mean skin–liner gradient (intact) |
| `loc_skin_liner_diff_mean` | °C | Localized skin–liner gradient |

### Extended Sensor Features
*Adds temporal detail at key timepoints*

| Feature | Units | Description |
|---------|-------|-------------|
| `skin_t0_c`, `skin_pre_walk_10m_c`, `skin_max_c`, `skin_end_c` | °C | Skin temp at rest, walk onset, peak, end |
| `post_walk_recovery_c` | °C | Temp change during 20–35 min recovery |
| `max_hotspot_diff_c` | °C | Peak localized–intact difference |
| `hotspot_diff_10m_c`, `hotspot_diff_20m_c`, `hotspot_diff_35m_c` | °C | Hotspot at walk start/end/recovery end |
| `skin_liner_grad_10m_c`, `skin_liner_grad_20m_c`, `skin_liner_grad_35m_c` | °C | Gradient at key timepoints |
| `liner_lag_c` | °C | Skin–liner difference at walk end |

### Oracle Features (Training/Analysis Only)
*Require ground-truth subject parameters — not available in deployment*

| Feature | Description |
|---------|-------------|
| `length_m`, `r_muscle_out_m` | Limb geometry |
| `localized_fraction` | Pathology zone size (α) |
| `perfusion_scale` | Global perfusion multiplier |
| `hotspot_heat_w` | Localized inflammatory power |
| `loc_gap_resistance` | Ulcer air-gap resistance |
| `loc_moisture_boost` | Exudate evaporation multiplier |
| `loc_perfusion_scale` | Local (inflammatory) skin perfusion multiplier |

### Predefined Feature Sets

```python
from amputee_thermal_model import get_feature_set

get_feature_set("sensor_only")     # 9 features
get_feature_set("liner_only")      # 11 features (liner-embedded sensors only)
get_feature_set("basic_sensor")    # 10 features
get_feature_set("extended_sensor") # 23 features
get_feature_set("all")             # 31 features (adds geometry and hidden parameters)
```

## Installation

### Python Environment Setup

```bash
# Create virtual environment
python -m venv .venv

# Activate (Windows PowerShell)
.venv\Scripts\Activate.ps1

# Activate (Windows CMD)
.venv\Scripts\activate.bat

# Activate (Git Bash / Linux / macOS)
source .venv/bin/activate

# Install package in editable mode
pip install -e .

# Or install with development dependencies
pip install -e .[dev]

# Or install with web interface dependencies
pip install -e .[web]

# Or install from requirements.txt
pip install -r requirements.txt
```

### PowerShell Execution Policy (if activation fails)
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Verify Installation

```bash
# Test CLI
amputee-thermal --help

# Test Python import
python -c "from amputee_thermal_model import ThermalSimulator; print('OK')"

# Run validation (two ML checks are tracked findings; see below)
amputee-thermal validate --allow-fail cv_beats_permutation --allow-fail unseen_climate_shift

# Start web API
amputee-thermal-web
```


## Quick Start

### Command line

```bash
# Generate a synthetic dataset (48 subjects × 4 ambients × 3 RH = 576 sessions)
amputee-thermal generate -n 12 --output-dir ./data

# Train and cross-validate a classifier (subject-wise GroupKFold)
amputee-thermal train --data-dir ./data --model rf --output ./models

# Run the 11 validation checks. Two ML checks are tracked findings since
# v0.2.0 (they fail with realistic sensors); allow them explicitly:
amputee-thermal validate --allow-fail cv_beats_permutation --allow-fail unseen_climate_shift

# Start the web API
amputee-thermal-web
```

### Python API

```python
from amputee_thermal_model import DatasetConfig, DatasetGenerator, ModelConfig, ThermalClassifier
from amputee_thermal_model.data.features import get_feature_set

# Simulate a cohort across climates; features come from simulated interface
# thermistors with realistic sensor error (default sensor model).
config = DatasetConfig(n_per_condition=4, ambient_temps=[10, 25], humidities=[0.5],
                       t_eval_points=100, output_dir="./data")
timeseries, features = DatasetGenerator(config, seed=42).generate()

# Subject-wise cross-validation (no subject appears in both train and test).
clf = ThermalClassifier(ModelConfig(model_type="rf", n_splits=4))
results = clf.cross_validate(features, get_feature_set("sensor_only"), compute_permutation=False)
print(f"GroupKFold accuracy: {results.accuracy:.2f} (chance 0.25)")
```

The snippet runs as shown and prints `GroupKFold accuracy: 0.50 (chance 0.25)` for this small 16-subject cohort.

### Web interface and API

`amputee-thermal-web` serves a page at http://127.0.0.1:5000/ for users who do not program. It has forms for the physics basis (default or sourced), cohort, limb, liner and socket, room, activity and sensor model; limits and status tags (*sourced*, *calibrated*, *assumed*) come from the parameter ledger. It shows job progress, a preview plot and a feature summary, and offers a zip with a metadata file. Three ready-made datasets (condition comparison, liner comparison, cold-room session) are built once per model version and cached; `amputee-thermal catalog` gives the same data from the command line. The page saves its spec as JSON, and `amputee-thermal generate --spec spec.json` gives the same dataset from the command line.

```bash
amputee-thermal-web
curl -X POST http://localhost:5000/api/generate -H "Content-Type: application/json" \
  -d '{"n_per_condition": 12, "ambient_temps": [10,20,25,30], "humidities": [0.35,0.6,0.85]}'
```

Endpoints: `/`, `/health`, `/api/form`, `/api/catalog`, `/api/liners`, `/api/conditions`, `/api/feature_sets`, `/api/generate`, `/api/jobs/<job_id>` (with `/preview` and `/summary`), `/api/download/<job_id>/<file_type>`, `/api/simulate`, `/api/predict`, `/api/calibrate`, `/api/conformal`. The server listens on 127.0.0.1 only. Dataset jobs write under `AMPUTEE_WEB_OUTPUT_ROOT`, and model and data directories are read only from inside `AMPUTEE_WEB_FILE_ROOT`; both default to the directory the server starts in. See [docs/api_reference.md](docs/api_reference.md#web-api-endpoints).

## Reproducing the release numbers

```bash
python scripts/reproduce_release.py      # ~1 h; requires a clean code tree
```

The script runs these steps and writes their outputs, logs and a manifest (commit hash, package versions, exit codes, run times) to `docs/changes/metrics/release_v<version>/`:
1. The test suite and `amputee-thermal validate`.
2. The physics baseline, calibration, lumping-error, Mathur-derivation, ML-holdout and sensitivity reports, and a runtime benchmark.
3. Every example and demo.

The Mathur derivation needs the raw Strathclyde files in `data/mathur_2016/` (not redistributed; [DOI](https://doi.org/10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8)). Each pre-registered test has its own script in `scripts/` and its metrics in `docs/changes/metrics/`.

## Results

### Model vs published observations

z = (model − measured)/SD. The default column is the model at its defaults with nothing fitted, from [`peery_sd/calibration.json`](docs/changes/metrics/peery_sd/calibration.json). The sourced column is the central fit on the sourced basis, in which only muscle hyperemia is fitted, from [`peery_sd/g4c_dermis_skin.json`](docs/changes/metrics/peery_sd/g4c_dermis_skin.json). Both use the current observation registry, with the Peery SDs from the paper's Table 2. The default model values are those of the v0.4.0 release; only the Peery z values differ from its `calibration.json`, which used an assumed SD of 0.5 °C.

| Study | Observable | Measured | Default | z | Sourced | z |
|---|---|---|---|---|---|---|
| Klute 2014 (n = 9, ~23 °C) | Skin at end of 60-min rest | 31.0 °C | 32.08 °C | +0.72 | 31.25 °C | +0.17 |
| | Rise after 30-min walk | +3.1 °C | +2.01 °C | −1.20 | +1.01 °C | −2.30 |
| | Change in 60-min recovery | −0.9 °C | −1.23 °C | −0.72 | −0.27 °C | +1.39 |
| Peery 2005 (n = 5) | Rise after donning and rest | +0.8 °C | +1.43 °C | +1.57 | +0.44 °C | −0.89 |
| | Rise over the walk | +0.9 °C | +1.63 °C | +1.29 | +0.99 °C | +0.17 |
| Ghoseiri 2021 (n = 8) | Bare limb after 30 min seated | 27.7 °C | 30.85 °C | +3.79 | 29.81 °C | +2.54 |
| Mathur 2016 (n = 2), 10 °C | Walk change | +0.25 °C | +1.06 °C | +1.07 | −0.82 °C | −1.40 |
| | Recovery change | −1.69 °C | −0.09 °C | +3.20 | −0.89 °C | +1.61 |
| Mathur 2016 (n = 2), 25 °C | Walk change | +1.43 °C | +0.79 °C | −1.29 | +0.42 °C | −2.02 |
| | Recovery change | +0.48 °C | −0.05 °C | −0.71 | +0.28 °C | −0.27 |
| | **χ²** | | **34.5** (10 dof) | | **23.2** (9 dof) | |

- **Fits.** The best two-parameter fit of the default basis (resting perfusion × 0.38, hyperemia × 5.5) gives χ²/dof = 3.18. The sourced central fit gives χ²/dof = 2.58, with hyperemia on its upper bound.
- **Bayesian calibration** ([bayesian_calibration.md](docs/bayesian_calibration.md)). On the sourced basis the posterior resting perfusion is 0.89 (95 % interval 0.39–1.70). Leave-one-study-out, 7 of 10 held-out observations fall inside the predictive interval (8 of 10 on the default basis).
- **What the sourced basis changes.** It is closer on the bare limb, the Klute resting level and the Mathur 10 °C recovery, and further off on the walking rises: Klute, and Mathur at 25 °C.
- **Open gaps.** The largest remaining misfits are the Klute walking rise (G1), the Mathur 10 °C post-walk cooling and buffered first rest (G2), and the bare limb (G4). The pre-registered tests that ruled out socks, constant skin coupling, reflex vasoconstriction and the distal end are recorded with each gap in [limitations.md §6](docs/limitations.md), with the measurement that would decide what remains.

### Synthetic pathology classification with realistic sensors

From the v0.4.0 [`ml_holdout.json`](docs/changes/metrics/release_v0.4.0/ml_holdout.json) (default basis). 32 subjects × 12 sessions, random forest, 4 classes, chance 0.25, sensor-only features. Each row adds one change; holdout columns are means over the held-out climates or liners:

| Setting | Subject-wise CV | Unseen climate *and* subjects | Unseen liner |
|---|---|---|---|
| A: skin node, ideal sensors (v0.1 behaviour) | 0.72 | 0.66 | 0.49 |
| B: interface temperature, ideal sensors | 0.74 | 0.67 | 0.45 |
| C: + realistic sensor error | 0.55 | 0.48 | 0.32 |
| **D: + benign regional variation (default)** | **0.52** | **0.45** | **0.49** |

- **Ideal sensors:** a healthy limb's localized-minus-intact difference had an SD of 0.003 °C, so any difference at all identified a lesion. With realistic sensors it is about 0.2 °C, comparable to an early hotspot.
- **Signal remains:** p = 0.025 against subject-label permutations in every setting. It is weak.


## Proof-of-Concept Demos

```bash
python examples/run_all_demos.py   # writes ./assets/demos/*.png and sample_telemetry.json
```

The figures below are from the v0.4.0 release run ([`demos.log`](docs/changes/metrics/release_v0.4.0/demos.log)) on the default basis.

| Benchmark comparison | Liner and fit trade-offs |
|:---|:---|
| ![Benchmark](assets/demos/01_physics_fidelity.png) | ![Liner and fit](assets/demos/02_liner_fit_tradeoff.png) |
| Mathur 25 °C subject 1, fitting the socket convection coefficient, walking muscle heat and perfusion. RMSE falls from 3.34 to 0.83 °C, but **the convection coefficient and perfusion end on their bounds**: three sparse points cannot identify three parameters. This is not validation; see the calibration table above. | Peak skin temperature and cooling time across liner material, thickness and socket fit. A relative design comparison. |

| Hotspot detection and sensor placement | Streaming edge inference |
|:---|:---|
| ![Hotspot](assets/demos/03_early_hotspot_sensor_placement.png) | ![Streaming](assets/demos/04_streaming_edge_inference.png) |
| Diabetic pre-ulcer vs healthy, 40 subjects, realistic sensors. Out-of-fold ROC-AUC is 0.76 for a skin-interface array, 0.81 for an outer-liner array and 0.77 for a single point. These come from 40 subjects, so differences of a few hundredths are noise. The robustness panel re-scores both arrays as the per-session sensor offset grows (about 0.9 with no offset, 0.75–0.8 at the default 0.15 °C). The feature panel shows held-out permutation importance, coloured by the channel each feature comes from (the skin-interface array also uses liner sensors). Use `scripts/ml_holdout_report.py` for the quantified benchmark. | A 0.5 Hz telemetry simulation with a sliding-window classifier and alert tiers, plus `sample_telemetry.json` for hardware integration tests. |

## Examples

| Script | What it shows | Output of the release run |
|---|---|---|
| `examples/basic_simulation.py` | One subject through rest-walk-rest; conditions compared | [`basic_simulation.log`](docs/changes/metrics/release_v0.4.0/basic_simulation.log) |
| `examples/generate_virtual_cohort.py` | Cohort and dataset generation with an environmental sweep (writes CSVs and figures) | [`generate_virtual_cohort.log`](docs/changes/metrics/release_v0.4.0/generate_virtual_cohort.log) |
| `examples/train_and_evaluate.py` | Model comparison, climate and liner holdouts (writes figures to `example_output/`) | [`train_and_evaluate.log`](docs/changes/metrics/release_v0.4.0/train_and_evaluate.log) |
| `examples/benchmark_validation.py` | Model vs the Mathur 2016 and Klute 2014 benchmarks | [`benchmark_validation.log`](docs/changes/metrics/release_v0.4.0/benchmark_validation.log) |
| `examples/blind_prediction/example_description.json` | The experiment description format for `amputee-thermal blind freeze` | [blind_prediction.md](docs/blind_prediction.md) |

The outputs are linked rather than copied, so they cannot drift from the code.

## Documentation

- [Background and Glossary](docs/background.md): the kinds of thermal model (whole-body, finite-element, data-driven, lumped) and where this one sits; a glossary of terms from physics, anatomy, physiology, prosthetics, modelling, statistics and sensors
- [Model Description](docs/model_description.md): physics and assumptions
- [Model Formulation](docs/model_formulation.md) ([PDF](docs/model_formulation.pdf)): the physics and mathematics without code: governing equations, derivations, assumptions, initial and boundary conditions, and every variable and parameter
- [Parameter Ledger](docs/parameters.md) ([CSV](docs/parameters.csv)): every parameter with its default, role (fixed, population, calibrated, sensitivity, scenario), model ranges, literature range and verified source
- [Mathematical Formulation](docs/mathematics.md): equations, conductances, dimensionless groups, lumping error
- [Validation & Verification](docs/verification.md): what is verified and how
- [Bayesian Calibration](docs/bayesian_calibration.md): posteriors and leave-one-study-out prediction on both bases
- [Validation Protocol](docs/validation_protocol.md) and [Blind Prediction](docs/blind_prediction.md): acceptance criteria fixed before new data are seen, and the tool that seals a prediction and scores it
- [Hypotheses](docs/hypotheses/): every pre-registered test, with its predictions and decision rule
- [Datasets](docs/datasets.md): the columns of the time-series and feature files, and the predefined feature sets
- [Testing](docs/testing.md): the test suite and every tracked expected failure
- [Limitations](docs/limitations.md), including the **gap register (§6)**: open physics and data gaps, candidate explanations, the tests already run, and the measurements that would decide them
- [References](docs/references.md): verified literature with DOIs
- [API Reference](docs/api_reference.md)
- [Change record](CHANGELOG.md), with the v0.2.0 physics revision in [docs/changes/v0.2.0_physics_revision.md](docs/changes/v0.2.0_physics_revision.md)
- [Roadmap](docs/roadmap.md): the 12-month plan (December 2026 – December 2027) to v1.0

## Project Structure

```
src/amputee_thermal_model/
├── core/         # parameters, presets (sourced basis), ODE system and solver
├── subjects/     # virtual subjects and condition priors
├── data/         # dataset spec and generation, sensor model, features, ready-made datasets
├── ml/           # classifiers, leakage-free evaluation
├── validation/   # checks, calibration, sensitivity, 1-D and 2-D references, blind prediction
├── cli/          # command-line interface
└── web/          # local web page and JSON API
scripts/          # reports, pre-registered tests and the release reproduction script
examples/         # runnable examples and demos
tests/            # pytest suite (strict expected failures for every open gap)
docs/             # documentation, hypotheses and metrics
```

## Model Overview

Concentric layers: muscle → (fat) → skin → liner → socket → ambient. The skin and liner have an intact zone and a localized (lesion) zone, coupled laterally. The fat layer is absent in the default basis and present in the sourced one.

- **Radial conductances** are series sums of half-layer resistances, ln(r₂/r₁)/(2πkL), each using its own layer's conductivity. The muscle core resistance is the perfused-cylinder value G = 2πkL·x·I₁(x)/(I₀(x) − 2I₁(x)/x), with x = R√(ωρ_b c_b/k). It is recomputed as perfusion changes.
- **Perfusion** follows Pennes. Exercise hyperemia (×4 by default, first-order lag) raises muscle flow while walking, and arterial temperature moves toward core temperature as flow rises. Core temperature rises during exercise (0.3 °C, τ = 15 min).
- **Moisture**: a microclimate vapour state, evaporation driven by the vapour-pressure deficit, a sweat film, and escape through the liner seal.
- **Boundary**: convection and radiation from the socket surface. Doffing removes the liner and socket as a topology change.

The equations are in [docs/model_formulation.md](docs/model_formulation.md) and [docs/mathematics.md](docs/mathematics.md).

## Liner Library

| Liner | k (W/m·K) | ρ (kg/m³) | c_p (J/kg·K) | Thickness (mm) | Moisture escape factor |
|---|---|---|---|---|---|
| Silicone standard | 0.16 | 1120 | 1350 | 6 | 0.002 |
| Polyurethane gel | 0.14 | 1080 | 1450 | 7 | 0.002 |
| TPE cushion | 0.18 | 960 | 1600 | 8 | 0.001 |
| Pelite foam/fabric | 0.085 | 350 | 1300 | 9 | 0.05 |

The conductivities lie within the range measured for liners, 0.085–0.266 W/m·K (Klute et al. 2007, doi:10.1080/03093640601042554).

## Condition Priors

Defaults from `subjects.generator.CONDITION_PARAMS`, given as mean ± SD (truncated normal):

| Parameter | Healthy | Diabetic/vascular | Pre-ulcer hotspot | Ulcer/wound |
|---|---|---|---|---|
| Perfusion scale | 1.0 ± 0.3 | 0.5 ± 0.15 | 1.0 ± 0.3 | 0.8 ± 0.24 |
| Local skin perfusion (×) | 1.0 ± 0.25 (benign) | 1.0 ± 0.25 (benign) | 3.0 ± 1.0 | 2.0 ± 0.5 |
| Dressing/exudate resistance (m²K/W) | 0 | 0 | 0 | 0.03 ± 0.015 |
| Local moisture boost | 1.0 | 1.0 | 1.0 | 2.0 ± 0.5 |
| Local skin k (W/m·K) | 0.42 ± 0.02 | 0.42 ± 0.02 | 0.42 ± 0.02 | 0.30 ± 0.03 |

The combined classes `diabetic_pre_ulcer` and `diabetic_ulcer` use diabetic perfusion with the lesion priors. Sources and reasoning are in the change record (P1.2, P2.4). The v0.1 priors remain available with `pathology_priors="legacy"`.

## License

MIT. See [LICENSE](LICENSE).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to report problems, the development setup, the checks to run before a pull request, the project rules and how the project is maintained. Everyone taking part agrees to the [Code of Conduct](CODE_OF_CONDUCT.md).

## Citation

If you use this model in research, please cite the software (see also [CITATION.cff](CITATION.cff)):

```bibtex
@software{amputee_thermal_model,
  title   = {Amputee Thermal Model: Physics-Based Residual Limb Temperature Simulation},
  author  = {Chrispin Kabuya and Batsirai Magunje},
  version = {0.4.0},
  year    = {2026},
  doi     = {10.5281/zenodo.25308924},
  url     = {https://github.com/ckabuya/amputee-thermal-model}
}
```

The DOI above is for v0.4.0. To cite all versions, use the concept DOI [10.5281/zenodo.25097430](https://doi.org/10.5281/zenodo.25097430), which always resolves to the latest release. Earlier versions: v0.3.0 [10.5281/zenodo.25129903](https://doi.org/10.5281/zenodo.25129903), v0.2.0 [10.5281/zenodo.25097431](https://doi.org/10.5281/zenodo.25097431).

The archived v0.2.0 and v0.3.0 records list one author. Batsirai Magunje (iYunivesithi Walter Sisulu) joined the project as co-author in December 2026; releases from v0.4.0 list both authors.

Key data and literature: Mathur et al. 2016 (dataset doi:10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8; protocol doi:10.1109/jbhi.2014.2368774), Klute et al. 2014 (doi:10.1007/s11999-014-3741-4), Peery et al. 2005 (doi:10.1682/jrrd.2004.01.0013), Ghoseiri et al. 2021 (doi:10.33137/cpoj.v4i1.35070) and Pennes 1948 (doi:10.1152/jappl.1948.1.2.93). The full list is in [docs/references.md](docs/references.md).

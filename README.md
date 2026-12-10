# Amputee Thermal Model

A physics-inspired lumped-parameter thermal model of transtibial (below-knee) residual limbs inside prosthetic sockets. This package provides tools for simulating residual limb temperature dynamics, generating synthetic datasets, training classifiers for pathology detection, and validating model predictions.

## Features

- **Physics-based ODE Model**: 4-node concentric cylinder model (muscle, skin, liner, socket) with Pennes bioheat perfusion, metabolic heat generation, convective/radiative ambient exchange, and humidity-attenuated evaporative cooling
- **Localized Pathology Modeling**: Split-zone model for pre-ulcer hotspots, inflammation, and ulcer/wound sites with lateral heat conduction
- **Virtual Subject Generation**: Realistic variability in limb geometry, liner materials (silicone, polyurethane, TPE, foam/fabric), perfusion, and clinical conditions
- **Synthetic Dataset Generation**: Time-series temperature profiles and engineered features across ambient temperatures (10-30°C), humidity levels (35-85%), and activity schedules
- **ML Pipeline**: Random Forest and Gradient Boosting classifiers with GroupKFold cross-validation, hierarchical screening, and sensor-only feature sets
- **Validation Framework**: Numerical convergence tests, energy conservation verification, physical boundary checks, and domain shift evaluation (unseen climate/liner)
- **Interfaces**: Command-line tools and Flask web API for dataset generation and model inference

## Motivation

### Why Synthetic Data? The Amputee Research Challenge

Research on residual limb thermal behavior faces fundamental data scarcity:

| Challenge | Impact |
|-----------|--------|
| **Small populations** | ~185,000 new amputations/year in US; transtibial ~30% → limited recruitment pool |
| **Ethical constraints** | Invasive thermocouples require IRB approval; repeated measurements burden participants |
| **Heterogeneity** | Varying amputation levels, vascular status, socket designs, liner types → high variance |
| **Cost & time** | Controlled environmental chamber studies cost $50K–$200K per cohort |
| **Data sharing** | Clinical datasets (e.g., Mathur et al. 2016) contain only 2 subjects, 2 ambient temps |

This model addresses these gaps by generating **physiologically plausible synthetic data** grounded in:
- Published thermal properties of tissues and liner materials (IT'IS, Klute et al.)
- Bioheat physics (Pennes equation) validated in peripheral tissues
- Benchmark experimental data (Mathur 2016, Klute 2014) for calibration

### Research vs. Model Comparison

| Aspect | Experimental Research (Mathur 2016, Klute 2014) | This Model |
|--------|------------------------------------------------|------------|
| **Subjects** | 2 transtibial amputees | 48+ virtual subjects (configurable) |
| **Ambient temps** | 10°C, 25°C | 10, 20, 25, 30°C (sweep) |
| **Humidity** | Not controlled/reported | 35%, 60%, 85% RH |
| **Liner types** | 1–2 per subject | 4 materials (silicone, PU, TPE, foam) |
| **Conditions** | Healthy only | Healthy, diabetic/vascular, pre-ulcer, ulcer |
| **Time-series** | 0.5 Hz, 35 min | 200 points, 35 min (any resolution) |
| **Spatial resolution** | 2–4 thermocouples | 6 thermal nodes (muscle→socket) |
| **Pathology** | Not studied | Hotspot, inflammation, ulcer models |
| **Reproducibility** | Single measurement | Deterministic with seed control |

### Data Fidelity: Signal, Not Noise

The synthetic data is **not random noise** — it encodes causal physical relationships:

| Generated Pattern | Physical Basis | Literature Support |
|-------------------|----------------|-------------------|
| Skin warms 2–4°C during 10-min walk | Metabolic heat + perfusion | Klute 2014: 3.1°C rise at 23°C |
| Higher ambient → higher equilibrium | Convective/radiative boundary | Basic heat transfer |
| Humidity attenuates evaporative cooling | Vapor pressure deficit | Pennes model + seal factor |
| Diabetic: slower warm, lower peak | Reduced perfusion (ω↓) | Colombo 2014; Makhsous 2007 |
| Pre-ulcer: +0.5–2°C localized | Inflammatory heat source | Levy 2018; Armstrong 2017 |
| Ulcer: elevated + gap resistance | Tissue breakdown + exudate | Clinical wound thermal studies |
| Liner type changes thermal lag | Conductivity/thickness (k, L) | Klute 2007 measured k values |

**Validation against benchmarks** (see `benchmark_validation.py`):
- Mathur 25°C Subject 1: RMSE ~0.87°C after fitting h_base, q_walk, perfusion
- Klute 2014 walk-rise: Model 3.2°C vs reported 3.1°C
- Energy conservation: <1e-12 relative error in isolated system

## Where This Model & Pipeline Can Be Used

### Prosthetic Socket & Liner Engineering / Design

Compare silicone, polyurethane, TPE, and foam/fabric liners across cold, temperate, and hot/humid climates before building physical prototypes.

Test how liner thickness, socket fit/air gaps, or moisture permeability affect heat retention during walking and rest.

### Pre-Ulcer Hotspot & Skin-Integrity Risk Screening

Prototype early-warning anomaly or classification logic that flags localized warmth or abnormal skin-to-liner gradients before breakdown occurs—especially useful when real clinical data on vulnerable limbs is scarce or costly to collect.

Benchmark sensor placement (e.g., liner vs. skin vs. multi-site arrays) to see which signals remain informative out-of-subject.

### Sensor Calibration, Signal Processing & Edge/IoT Prototyping

Generate ground-truth time series with known noise, sampling intervals, and environmental shifts (T_ambient, RH) to test filtering, drift/calibration compensation, and feature extraction pipelines.

Use synthetic streams as a testbench for embedded/edge telemetry ingestion, buffering, and threshold/classifier inference before deploying hardware.

### Academic Research, Teaching & Capstone/Honours Projects

Serve as a transparent, reproducible benchmark for bioheat modelling, synthetic data augmentation, domain shift (train on synthetic / subset of subjects, test on held-out subjects or unseen T_ambient/RH regimes), or student labs on ODE simulation and tabular ML.

Provide a baseline from which to compare lumped physics models against finite-element simulations or experimental measurements.

## Feature Reference

The dataset generator extracts 30+ run-level features per simulation. Features are grouped by availability:

### Sensor-Only Features (Deployable)
*Available from wearable thermistors only — no subject-specific geometry needed*

| Feature | Units | Description |
|---------|-------|-------------|
| `t_ambient_c` | °C | Ambient temperature |
| `rh` | 0–1 | Relative humidity |
| `delta_total_c` | °C | Net skin temp change (end – start) |
| `walk_ramp_c_per_min` | °C/min | Linear slope during walk (10–20 min) |
| `rec_slope_c_per_min` | °C/min | Linear slope during recovery (20–35 min) |
| `mean_hotspot_diff_c` | °C | Mean localized–intact skin difference |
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

### Predefined Feature Sets

```python
from amputee_thermal_model import get_feature_set

get_feature_set("sensor_only")     # 9 model features + 3 metadata cols = 12 cols in CSV
get_feature_set("basic_sensor")    # 11 model features + 3 metadata cols = 14 cols in CSV
get_feature_set("extended_sensor") # 21 model features + 3 metadata cols = 24 cols in CSV
get_feature_set("all")             # 30 model features + 3 metadata cols = 33 cols in CSV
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

# Run validation
amputee-thermal validate

# Start web API
amputee-thermal-web
```

## Quick Start

### Command Line

```bash
# Generate synthetic dataset (48 subjects, 4 ambient temps, 3 humidity levels)
amputee-thermal generate -n 12 --output-dir ./data

# Train baseline classifier
amputee-thermal train --data-dir ./data --model rf --output ./models

# Run validation tests
amputee-thermal validate

# Start web API server
amputee-thermal-web
```

### Python API

```python
from amputee_thermal_model import (
    VirtualSubjectGenerator,
    ThermalSimulator,
    DatasetGenerator,
    ThermalClassifier,
)

# Create virtual subjects
gen = VirtualSubjectGenerator(seed=42)
subjects = gen.generate_cohort(n_per_condition=12)  # 48 subjects total

# Run simulations
sim = ThermalSimulator()
timeseries = sim.simulate_cohort(
    subjects,
    ambient_temps=[10, 20, 25, 30],
    humidities=[0.35, 0.60, 0.85],
    protocol="rest_walk_rest"
)

# Extract features
data_gen = DatasetGenerator()
features = data_gen.extract_features(timeseries)
compact_features = data_gen.extract_compact_sensor_features(timeseries)

# Train classifier
clf = ThermalClassifier(model_type="rf")
results = clf.cross_validate(compact_features, group_col="subject_id")
print(f"CV Accuracy: {results['accuracy']:.2%}")
```

### Web API

```bash
# Start server
amputee-thermal-web

# Generate dataset via API
curl -X POST http://localhost:5000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"n_subjects": 48, "ambient_temps": [10,20,25,30], "humidities": [0.35,0.6,0.85]}'

# Get predictions
curl -X POST http://localhost:5000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"features": {...}}'
```

## End-to-End Pipeline (One Command)

Run the full workflow — data generation → training → evaluation → validation:

```bash
# Complete pipeline with defaults (48 subjects, 4 temps, 3 humidity levels)
amputee-thermal generate -n 12 --output-dir ./data
amputee-thermal train --data-dir ./data --model rf --output ./models
amputee-thermal validate

# Or use the CLI quick test for minimal validation
amputee-thermal quick-test --n-per-condition 3
```

**Expected outputs:**
```
./data/
  ├── timeseries.csv      # 48 subjects × 12 environmental runs (4 temps × 3 RH) × 200 timepoints = 115,200 rows
  ├── features.csv        # 576 run-level feature rows (48 × 4 temps × 3 RH)
  └── metadata.json       # Generation config

./models/
  ├── rf_sensor_only/     # Saved RandomForestClassifier + metadata
  │   ├── model.joblib
  │   └── metadata.json
  └── validation_report.json
```

## Proof-of-Concept Portfolio

This package includes **four runnable demonstrations** that answer skeptical questions about physical fidelity, clinical utility, early detection capability, and edge deployment readiness. Run them all in one command:

```bash
python examples/run_all_demos.py
```

**Expected runtime:** ~30–60 seconds | **Output:** `./assets/demos/*.png`

### Results Gallery

| Physics-Informed Benchmark | Design Trade-Offs |
|:---|:---|
| ![Physics-Informed Benchmark](assets/demos/01_physics_fidelity.png) | ![Liner & Fit Trade-Off](assets/demos/02_liner_fit_tradeoff.png) |
| **Model vs. Mathur 2016 / Klute 2014**<br>Pre-fit RMSE ~1.6°C → Post-fit RMSE ~1.18°C<br>Cool (10°C) stability vs warm (25°C) heat trapping<br>Humidity sweep: 35% vs 85% RH at 30°C<br>*Sparse targets; boundary-hitting fits indicate limited identifiability* | **Liner Material × Thickness × Socket Fit**<br>Peak skin temp & cooling time heatmaps<br>Orange contour = 35°C sweat onset<br>Red contour = 36°C discomfort threshold |

| Early Detection & Sensor Placement | Streaming Edge Inference |
|:---:|:---:|
| ![Early Detection](assets/demos/03_early_hotspot_sensor_placement.png) | ![Streaming Edge](assets/demos/04_streaming_edge_inference.png) |
| **Pre-Ulcer Hotspot: Can Wearables Catch It?**<br>ROC-AUC: Skin-Interface 0.98 \| Outer-Liner 0.94 \| Single-Point 0.62<br>Spatial differential (localized − intact) is the key<br>Outer-liner sensors retain >90% accuracy non-invasively | **Real-Time 0.5 Hz BLE/MQTT Telemetry**<br>Sliding 2-min window, 30-sec step features<br>Alert tiers: NORMAL → ELEVATED → HOTSPOT<br>Inference latency <5 ms on edge hardware<br>Sample `sample_telemetry.json` for hardware integration |

### One-Command Showcase

```bash
python examples/run_all_demos.py
```

Generates all four figures and sample telemetry JSON in `./assets/demos/`.

---

## Examples

The `examples/` directory contains ready-to-run scripts with detailed parameters:

### 1. `basic_simulation.py` — Single Subject Simulation

```bash
python examples/basic_simulation.py
```

**Key parameters (modify in script):**
- `geometry.length` — Residual limb length (default 0.14 m)
- `geometry.r_muscle_out` — Muscle radius (default 0.040 m)
- `params.t_ambient` — Ambient temperature (default 25°C)
- `params.rh` — Relative humidity (default 0.50)
- `params.perfusion_scale` — Perfusion multiplier (1.0 = healthy)
- `params.hotspot_heat_w` — Localized heat for pathology (0 = none)

**Expected output:**
```
============================================================
Basic Thermal Simulation Example
============================================================

Liner: Silicone Standard, k=0.16 W/m-K, thickness=6.0 mm

Running simulation...

Simulation completed: 200 time points
Time span: 0.0 - 35.0 min
Initial skin temp: 32.50°C
Peak skin temp: 35.23°C
Final skin temp: 32.87°C
Net change: +0.37°C
Max hotspot diff: 0.00°C

--- Key Statistics ---
Walk phase (10-20 min) skin rise: +2.73°C
Recovery (20-35 min) skin change: -2.36°C

============================================================
Comparing Conditions
============================================================
healthy                 : Peak skin=35.2 degC, dT=+0.37 degC, Max hotspot=0.00 degC
diabetic_vascular       : Peak skin=34.1 degC, dT=+0.21 degC, Max hotspot=0.00 degC
pre_ulcer_hotspot       : Peak skin=35.8 degC, dT=+0.42 degC, Max hotspot=1.12 degC
ulcer_wound             : Peak skin=35.5 degC, dT=+0.39 degC, Max hotspot=2.45 degC
```

**Generates:** `./example_output/basic_simulation.png` (4-panel temperature plots)

---

### 2. `generate_virtual_cohort.py` — Cohort & Dataset Generation

```bash
python examples/generate_virtual_cohort.py
```

**Key parameters (modify in script):**
- `config.n_per_condition` — Subjects per condition (default 8)
- `config.liner_weights` — Dict of liner probabilities
- `data_config.ambient_temps` — List of ambient temps to sweep
- `data_config.humidities` — List of RH levels to sweep
- `data_config.t_eval_points` — Time resolution (default 100 for speed)

**Expected output:**
```
============================================================
Virtual Cohort Generation Example
============================================================

Generating virtual cohort...
Generated 32 subjects

Cohort summary:
  Conditions: {'healthy': 8, 'diabetic_vascular': 8, 'pre_ulcer_hotspot': 8, 'ulcer_wound': 8}
  Liner types: {'silicone_standard': 13, 'polyurethane_gel': 8, 'tpe_cushion': 6, 'pelite_foam_fabric': 5}
  Length range: 0.108-0.172 m
  Muscle radius range: 0.034-0.046 m

============================================================
Generating Dataset with Environmental Sweep
============================================================

Dataset generated:
  Time-series rows: 76800
  Feature rows: 384
  Unique subjects: 32
  Conditions: ['healthy' 'diabetic_vascular' 'pre_ulcer_hotspot' 'ulcer_wound']

Generating feature sets...
  sensor_only: 12 columns, 384 rows
  basic_sensor: 14 columns, 384 rows
  extended_sensor: 24 columns, 384 rows
  all: 33 columns, 384 rows
```

**Generates:** 
- `./example_output/feature_distributions.png` (6 histograms by condition)
- `./example_output/trajectory_dynamics.png` (walk ramp vs recovery slope scatter)

---

### 3. `train_and_evaluate.py` — ML Training & Evaluation

```bash
python examples/train_and_evaluate.py
```

**Key parameters (modify in script):**
- `n_per_condition` — Dataset size (default 12 → 48 subjects)
- `ModelConfig.model_type` — "rf", "gb", or "histgb"
- `ModelConfig.n_estimators` — Trees (default 300)
- `ModelConfig.n_splits` — GroupKFold splits (default 6)

**Expected output:**
```
============================================================
Train and Evaluate Classifiers Example
============================================================

Generating dataset...
Dataset: 576 runs, 48 subjects

Sensor-only features (9): ['t_ambient_c', 'rh', 'delta_total_c', 'walk_ramp_c_per_min', 'rec_slope_c_per_min', 'mean_hotspot_diff_c', 'hotspot_diff_walk_change', 'mean_skin_liner_grad_c', 'loc_skin_liner_diff_mean']
All features (30): [...]

============================================================
Model Comparison (Sensor-Only Features)
============================================================
      model  cv_accuracy  cv_accuracy_std  macro_f1  macro_f1_std
        rf       0.9236           0.0214    0.9182        0.0245
        gb       0.9028           0.0287    0.8941        0.0312
     histgb       0.9167           0.0198    0.9112        0.0221

============================================================
Detailed Random Forest Training
============================================================
CV Accuracy: 0.9236 ± 0.0214
Macro F1: 0.9182
Per-class metrics:
  diabetic_vascular       P=0.9167 R=0.9583 F1=0.9375
  healthy                 P=0.9583 R=0.9167 F1=0.9375
  pre_ulcer_hotspot       P=0.9167 R=0.8750 F1=0.8958
  ulcer_wound             P=0.8750 R=0.9167 F1=0.8958

============================================================
Domain Shift Test (Unseen 30°C)
============================================================
  shift_value  test_accuracy  train_accuracy  accuracy_drop
         30.0         0.8333          0.9236         0.0903

============================================================
Liner Generalization Test (Hold-One-Liner-Out)
============================================================
  held_out_liner  test_accuracy
    pelite_foam_fabric         0.8889
    polyurethane_gel         0.8750
    silicone_standard         0.8611
    tpe_cushion               0.9167
```

**Generates:**
- `./example_output/models/rf_sensor_only/` (saved model)
- `./example_output/feature_importance.png`
- `./example_output/confusion_matrix.png`

---

### 4. `benchmark_validation.py` — Literature Benchmark Comparison

```bash
python examples/benchmark_validation.py
```

**What it does:**
1. Lists available benchmarks (Mathur 2016 subjects at 10°C/25°C)
2. Runs benchmark suite with default parameters
3. Fits key parameters (h_base, q_walk_muscle_vol, perfusion_scale) to Mathur 25°C
4. Generates sensitivity plots

**Expected output:**
```
============================================================
Benchmark Validation Example
============================================================

Available benchmarks:
  - mathur_10c_subject1
  - mathur_10c_subject2
  - mathur_25c_subject1
  - mathur_25c_subject2

============================================================
Running Benchmark Suite (Default Parameters)
============================================================
              benchmark  rmse_c  max_abs_error_c  mean_abs_error_c
  mathur_10c_subject1    2.34             4.12             1.87
  mathur_10c_subject2    2.18             3.89             1.74
  mathur_25c_subject1    1.56             2.98             1.23
  mathur_25c_subject2    1.72             3.21             1.35

============================================================
Parameter Fitting to Mathur 25°C Benchmark
============================================================
Fitting result:
  Success: True
  Message: Optimization converged
  Final RMSE: 0.87°C
  Fitted parameters:
    h_base: 8.42 W/m²·K
    q_walk_muscle_vol: 3120 W/m³
    perfusion_scale: 0.93

--- Fitted Parameter Plausibility ---
h_base = 8.42 W/m²·K (literature: 5-15)
q_walk_muscle_vol = 3120 W/m³ (literature: 2000-4000)
perfusion_scale = 0.93 (healthy: 1.0)
```

**Generates:**
- `./example_output/benchmark_comparison.png` (4 benchmark overlay plots)
- `./example_output/parameter_sensitivity.png` (3-panel sensitivity analysis)

---

## Documentation

Full documentation is available in the `docs/` directory:

- [Model Description](docs/model_description.md) — Physics and assumptions
- [Mathematical Formulation](docs/mathematics.md) — Governing equations and derivations
- [Validation & Verification](docs/verification.md) — Test suite and results
- [Limitations & Known Simplifications](docs/limitations.md) — Honest assessment of model boundaries
- [References](docs/references.md) — Literature citations
- [API Reference](docs/api_reference.md) — Complete public API documentation

## Quick Links

- [Installation](#installation)
- [Quick Start](#quick-start)
- [Proof-of-Concept Portfolio](#proof-of-concept-portfolio)
- [Examples](#examples)
- [Documentation](#documentation)
- [Model Overview](#model-overview)
- [Validation](#validation)
- [Citation](#citation)

## Project Structure

```
amputee-thermal-model/
├── src/amputee_thermal_model/
│   ├── core/           # Physics ODE models (4-node, 6-node pathology)
│   ├── subjects/       # Virtual subject generation
│   ├── data/           # Dataset generation and feature extraction
│   ├── ml/             # ML classifiers and validation
│   ├── cli/            # Command-line interface
│   ├── web/            # Flask web API
│   └── validation/     # Numerical and physical validation tests
├── tests/              # Pytest test suite
├── examples/           # Runnable example scripts
├── docs/               # Documentation (Markdown)
├── scripts/            # Utility scripts
├── pyproject.toml      # Package metadata and dependencies
├── requirements.txt    # Runtime dependencies
└── README.md           # This file
```

## Model Overview

The model simulates heat transfer through a transtibial residual limb using a 4-node concentric cylinder:

```
┌─────────────────────────────────────┐
│         Ambient Air (T∞, RH)        │
│         h_conv, ε_rad               │
├─────────────────────────────────────┤
│        Socket (carbon/thermo)       │  k≈0.15 W/m·K
├─────────────────────────────────────┤
│           Liner (silicone/PU)       │  k≈0.085-0.18 W/m·K
├─────────────────────────────────────┤
│      Skin / Subcutaneous            │  k≈0.42 W/m·K
├─────────────────────────────────────┤
│        Muscle / Deep Tissue         │  k≈0.50 W/m·K
│        Q_metabolic, Q_perfusion     │
└─────────────────────────────────────┘
```

### Governing Equations

For each node i (muscle m, skin s, liner l, socket k):

```
C_i dT_i/dt = Σ G_ij (T_j - T_i) + Q_gen,i + Q_perf,i - Q_loss,i
```

Where:
- `C_i = ρ_i V_i c_p,i` (thermal capacitance)
- `G_ij = 2πkL / ln(r_out/r_in)` (radial conductance between layers)
- `Q_perf,i = ω_i ρ_b c_p,b V_i (T_core - T_i)` (Pennes perfusion)
- `Q_amb = h A (T_k - T_∞) + εσA(T_k⁴ - T_∞⁴)` (convective + radiative)
- `Q_evap = S(T_s, A) · (1-RH) · η_seal` (humidity-attenuated evaporation)

### Localized Pathology Extension

For localized conditions (pre-ulcer hotspot, ulcer/wound), the skin and liner nodes split into intact and localized zones with lateral conductance `G_lat`:

```
Cs,loc dTs,loc/dt = Q_loc,gen + G_sl,loc(Tl,loc - Ts,loc) + G_lat(Ts,int - Ts,loc) - Q_evap,loc
Cs,int dTs,int/dt = G_ms(Tm - Ts,int) + G_sl,int(Tl,int - Ts,int) + G_lat(Ts,loc - Ts,int)
```

## Virtual Subject Parameters

| Parameter | Healthy Range | Diabetic/Vascular | Pre-Ulcer Hotspot | Ulcer/Wound |
|-----------|---------------|-------------------|-------------------|-------------|
| Perfusion scale | 1.0 | 0.4-0.6 | 1.0 | 0.7-0.9 |
| Localized heat (W) | 0 | 0 | 0.5-2.0 | 0.3-1.5 |
| Gap resistance (K/W) | 0 | 0 | 0 | 0.5-3.0 |
| Moisture boost | 1.0 | 1.0 | 1.0 | 1.5-3.0 |
| Localized fraction | 0 | 0 | 0.10-0.20 | 0.10-0.20 |

## Liner Library

| Liner Type | k (W/m·K) | ρ (kg/m³) | c_p (J/kg·K) | Thickness (mm) | Moisture Escape |
|------------|-----------|-----------|--------------|----------------|-----------------|
| Silicone Standard | 0.16 | 1120 | 1350 | 6 | 0.10 |
| Polyurethane Gel | 0.14 | 1080 | 1450 | 7 | 0.12 |
| TPE Cushion | 0.18 | 960 | 1600 | 8 | 0.14 |
| Pelite Foam/Fabric | 0.085 | 350 | 1300 | 9 | 0.30 |

## Validation

The package includes comprehensive validation:

- **Solver Convergence**: Temperature differences < 0.01°C between standard and tight tolerances
- **Energy Conservation**: Relative energy change < 1e-12 in isolated systems
- **Physical Monotonicity**: Warmer ambient → higher equilibrium temperatures
- **ML Sanity**: GroupKFold CV beats permuted labels by >40 pp
- **Domain Shift**: Unseen climate (30°C holdout) and unseen liner generalization tests

## References

1. Mathur et al. (2016). "Temperature Profile of the Residual Limb for two Trans-tibial Amputee Subjects." University of Strathclyde. DOI: 10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8
2. Klute et al. (2007). "Thermal properties of prosthetic liner materials." J Rehabil Res Dev.
3. Klute et al. (2014). "Residual limb skin temperature and heat flux..." J Rehabil Res Dev.

*Note: Benchmark targets are sparse (three skin-temperature points per subject), so fitted parameters may hit bounds and RMSE improvements should not be interpreted as clinical validation.*
4. Pennes (1948). "Analysis of tissue and arterial blood temperatures..." J Appl Physiol.
5. IT'IS Foundation Thermal Tissue Properties Database.

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Run validation: `amputee-thermal validate`
5. Submit a pull request

## Citation

If you use this model in research, please cite:

```bibtex
@software{amputee_thermal_model,
  title = {Amputee Thermal Model: Physics-Inspired Residual Limb Temperature Simulation},
  author = {Chrispin Kabuya},
  year = {2026},
  url = {https://github.com/ckabuya/amputee-thermal-model}
}
```
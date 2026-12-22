# Amputee Thermal Model Documentation

## Overview

This package implements a physics-based lumped-parameter thermal model of transtibial (below-knee) residual limbs inside prosthetic sockets. The model simulates heat transfer through concentric cylindrical layers representing muscle, skin, liner, and socket, with metabolic heat generation, blood perfusion, convective/radiative ambient exchange, and humidity-attenuated evaporative cooling.

## Table of Contents

1. [Model Description](model_description.md)
2. [Mathematical Formulation](mathematics.md)
3. [Dataset Documentation](datasets.md)
4. [Validation & Verification](verification.md)
5. [Limitations & Known Simplifications](limitations.md)
6. [References](references.md)
7. [API Reference](api_reference.md)
8. [Physics vs. ML Generation](physics_vs_ml_generation.md)
9. [Roadmap, December 2026 – December 2027](roadmap.md)
10. [Validation Protocol](validation_protocol.md)
11. [Background and Glossary](background.md): kinds of thermal model, and terms from physics, anatomy, physiology, prosthetics, statistics and sensors

## Quick Links
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Command Line Interface](#command-line-interface)
- [Web API](#web-api)
- [Examples](../examples/)
- [Physics vs. ML Generation](physics_vs_ml_generation.md)

## Key Features

- **4-Node Concentric Cylinder Model**: Muscle, skin, liner, socket thermal nodes
- **Localized Pathology Extension**: Split-zone model for hotspots, inflammation, ulcers
- **Virtual Subject Generation**: Realistic variability in geometry, materials, physiology
- **Synthetic Dataset Generation**: Time-series and engineered features across environmental conditions
- **ML Pipeline**: Random Forest, Gradient Boosting with GroupKFold cross-validation
- **Validation Framework**: Numerical, physical, and ML pipeline verification
- **Interfaces**: CLI and Flask web API

## Model Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Ambient Environment                       │
│                    T∞, RH, h_conv, ε_rad                    │
├─────────────────────────────────────────────────────────────┤
│                    Prosthetic Socket                         │
│              (carbon fiber / thermoplastic)                 │
│                    k ≈ 0.15 W/m·K                           │
├─────────────────────────────────────────────────────────────┤
│                     Prosthetic Liner                         │
│         (silicone / polyurethane / TPE / foam)              │
│                    k ≈ 0.085–0.18 W/m·K                     │
├─────────────────────────────────────────────────────────────┤
│                  Skin / Subcutaneous                        │
│                         k ≈ 0.42 W/m·K                      │
├─────────────────────────────────────────────────────────────┤
│                   Muscle / Deep Tissue                      │
│                    Q_metabolic, Q_perfusion                 │
│                         k ≈ 0.50 W/m·K                      │
└─────────────────────────────────────────────────────────────┘
```

## Localized Pathology Extension

For pre-ulcer hotspots and ulcer/wound conditions, the outer layers split into intact and localized zones with lateral heat conduction:

```
Intact Zone (1-α)          Localized Zone (α)
     │                          │
     ├── Skin_intact ────────── Skin_localized
     │      │                      │
     ├── Liner_intact ────────── Liner_localized
     │      │                      │
     └────── Socket (shared) ──────┘
```

## Where This Model & Pipeline Can Be Used

### Prosthetic Socket & Liner Engineering / Design

Compare silicone, polyurethane, TPE, and foam/fabric liners across cold, temperate, and hot/humid climates before building physical prototypes.

Test how liner thickness, socket fit/air gaps, or moisture permeability affect heat retention during walking and rest.

### Prototyping Skin-Integrity Monitoring (synthetic data)

The model simulates the temperature signature of a localised inflamed or ulcerated zone under the liner. It can be used to prototype early-warning anomaly or classification logic that flags localised warmth or abnormal skin-to-liner gradients, while real clinical data on vulnerable limbs are scarce or costly to collect. The model does not predict who will develop a skin problem, and any logic developed this way must be validated on clinical data before use.

Benchmark sensor placement (e.g., liner vs. skin vs. multi-site arrays) to see which signals remain informative out-of-subject.

### Sensor Calibration, Signal Processing & Edge/IoT Prototyping

Generate ground-truth time series with known noise, sampling intervals, and environmental shifts (T_ambient, RH) to test filtering, drift/calibration compensation, and feature extraction pipelines.

Use synthetic streams as a testbench for embedded/edge telemetry ingestion, buffering, and threshold/classifier inference before deploying hardware.

### Academic Research, Teaching & Capstone/Honours Projects

Serve as a transparent, reproducible benchmark for bioheat modelling, synthetic data augmentation, domain shift (train on synthetic / subset of subjects, test on held-out subjects or unseen T_ambient/RH regimes), or student labs on ODE simulation and tabular ML.

Provide a baseline from which to compare lumped physics models against finite-element simulations or experimental measurements.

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

### Command Line Interface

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
from amputee_thermal_model import DatasetConfig, DatasetGenerator, ModelConfig, ThermalClassifier
from amputee_thermal_model.data.features import get_feature_set

# Simulate a cohort across climates; features come from simulated interface
# thermistors with realistic sensor error (the default SensorModel(); see
# data/sensors.py and docs/limitations.md).
config = DatasetConfig(n_per_condition=4, ambient_temps=[10, 25], humidities=[0.5],
                       t_eval_points=100, output_dir="./data")
timeseries, features = DatasetGenerator(config, seed=42).generate()

# Subject-wise cross-validation (no subject appears in both train and test).
clf = ThermalClassifier(ModelConfig(model_type="rf", n_splits=4))
results = clf.cross_validate(features, get_feature_set("sensor_only"), compute_permutation=False)
print(f"GroupKFold accuracy: {results.accuracy:.2f} (chance 0.25)")
```

### Web interface and API

`amputee-thermal-web` also serves a dataset generation page at http://127.0.0.1:5000/ (forms, progress, preview, zip with metadata). The dataset spec is described in [api_reference.md](api_reference.md#dataset-spec).

```bash
# Start server (page at http://127.0.0.1:5000/)
amputee-thermal-web

# Generate dataset via API
curl -X POST http://localhost:5000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"n_per_condition": 12, "ambient_temps": [10,20,25,30], "humidities": [0.35,0.6,0.85]}'

# Get predictions
curl -X POST http://localhost:5000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"features": {...}}'
```

## Citation

If you use this model in your research, please cite:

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

## License

MIT License - see LICENSE file for details.
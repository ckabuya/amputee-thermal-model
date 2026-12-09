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
amputee-thermal generate --subjects 48 --output-dir ./data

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

## Examples

The `examples/` directory contains ready-to-run scripts:

| Example | Description |
|---------|-------------|
| `basic_simulation.py` | Single-subject simulation with custom parameters |
| `generate_virtual_cohort.py` | Generate a cohort of virtual subjects |
| `train_and_evaluate.py` | End-to-end ML training and evaluation |
| `benchmark_validation.py` | Run validation benchmarks |

Run any example:
```bash
python examples/basic_simulation.py
python examples/train_and_evaluate.py
```

## Documentation

Full documentation is available in the `docs/` directory:

- [Model Description](docs/model_description.md) — Physics and assumptions
- [Mathematical Formulation](docs/mathematics.md) — Governing equations and derivations
- [Validation & Verification](docs/verification.md) — Test suite and results
- [References](docs/references.md) — Literature citations
- [API Reference](docs/api_reference.md) — Complete public API documentation

## Quick Links

- [Installation](#installation)
- [Quick Start](#quick-start)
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
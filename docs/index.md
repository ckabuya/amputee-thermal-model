# Amputee Thermal Model Documentation

## Overview

This package implements a physics-inspired lumped-parameter thermal model of transtibial (below-knee) residual limbs inside prosthetic sockets. The model simulates heat transfer through concentric cylindrical layers representing muscle, skin, liner, and socket, with metabolic heat generation, blood perfusion, convective/radiative ambient exchange, and humidity-attenuated evaporative cooling.

## Table of Contents

1. [Model Description](model_description.md)
2. [Mathematical Formulation](mathematics.md)
3. [Validation & Verification](verification.md)
4. [References](references.md)
5. [API Reference](api_reference.md)

## Quick Links

- [Installation](../README.md#installation)
- [Quick Start](../README.md#quick-start)
- [Command Line Interface](../README.md#command-line)
- [Web API](../README.md#web-api)
- [Examples](../examples/)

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

## Installation

```bash
pip install -e .              # Base installation
pip install -e .[dev]         # With development tools
pip install -e .[web]         # With web API dependencies
```

## Citation

If you use this model in your research, please cite:

```bibtex
@software{amputee_thermal_model,
  title = {Amputee Thermal Model: Physics-Inspired Residual Limb Temperature Simulation},
  author = {Chris},
  year = {2024},
  url = {https://github.com/yourusername/amputee-thermal-model}
}
```

## License

MIT License - see LICENSE file for details.
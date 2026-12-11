---

# Physics-Informed Simulation vs. ML/DL for Synthetic Dataset Generation

**Date**: 2026-12-10  
**Context**: Comparison for JOSS paper / documentation

This comparison positions the package as a **physics-informed synthetic benchmark and sensor-placement testbed**, not a clinically validated diagnostic tool. It does not require full 3-D finite-element modeling for a `v0.1.0` software release; such spatial validation is planned future work.

---
## Comparison Table

| Aspect | **Physics-Based (This Package)** | **ML/DL Generative (GAN/VAE/Diffusion)** |
|--------|----------------------------------|------------------------------------------|
| **Core Principle** | Solves bioheat PDE/ODEs (Pennes equation) with known physical laws | Learns statistical distribution from real data samples |
| **Input Required** | Physical parameters (k, ρ, c_p, ω, geometry, boundary conditions) | Large labeled dataset of real measurements |
| **Output** | Time-series temperature traces + ground-truth parameters | Synthetic samples mimicking training distribution |
| **Interpretability** | **High** — every feature has physical meaning (perfusion, conductivity, etc.) | **Low** — latent space lacks direct physical correspondence |
| **Extrapolation** | **Valid** — can simulate unseen climates, liners, pathologies by changing parameters | **Risky** — fails outside training distribution (no physics constraints) |
| **Data Scarcity** | **Works with zero real data** — only needs literature values for parameters | **Needs substantial real data** — typically 100s–1000s of samples |
| **Causal Structure** | **Preserved** — metabolic heat → temperature rise is causal | **Correlative only** — learns associations, not causation |
| **Validation** | Against physical laws (energy conservation, monotonicity) + benchmarks | Against statistical similarity (FID, precision/recall) |
| **Parameter Control** | **Full control** — set perfusion=0.5×, gap_resistance=2 K/W explicitly | **Limited/Indirect** — conditional generation possible but entangled |
| **Computational Cost** | Low (seconds per subject on CPU) | High (GPU hours for training, fast inference) |
| **Uncertainty Quantification** | Natural via parameter distributions + solver tolerances | Requires Bayesian/ensemble methods |

---

## When to Use Each

| Scenario | Recommended Approach |
|----------|---------------------|
| **No/few real subjects** (this domain) | Physics-based |
| **Exploring "what-if" scenarios** (new liner, 30°C climate, doffing protocol) | Physics-based |
| **Need ground-truth parameters for ML training** (perfusion, gap resistance) | Physics-based |
| **Abundant high-quality real data** (>500 subjects, multi-site) | ML/DL generative |
| **Capturing complex unmodeled phenomena** (motion artifacts, sensor drift, individual vascular patterns) | ML/DL (or hybrid) |
| **Real-time digital twin** (patient-specific calibration) | Hybrid: physics prior + ML correction |

---

## Hybrid Approach (Best of Both)

```
Real Data (sparse) 
    │
    ▼
┌─────────────────────────────────────┐
│  Physics Model (this package)       │
│  • Generates 1000s of synthetic     │
│  • Provides ground-truth parameters │
│  • Enforces physical constraints    │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  ML/DL Refinement                   │
│  • GAN/VAE learns residual error    │
│  • Adds realistic noise/artifacts   │
│  • Calibrates to real distribution  │
└─────────────────────────────────────┘
    │
    ▼
Enhanced synthetic dataset → ML training
```

This package is designed as the **physics backbone** for such a hybrid pipeline. The `hidden_params` (perfusion_scale, hotspot_heat_w, loc_gap_resistance, loc_moisture_boost) are explicitly preserved so you can:

1. Train ML on synthetic data with known ground truth
2. Use domain adaptation to bridge to real data
3. Interpret model predictions in physical terms

---

## Key Differentiators for JOSS Paper

### 1. **Zero-Data Start**
Unlike ML generative models requiring hundreds of real samples, this package generates physiologically plausible synthetic data from **literature values alone** (IT'IS tissue properties, Klute liner measurements, Pennes perfusion rates). This is a synthetic benchmark capability, not clinical validation.

### 2. **Ground-Truth Parameters for ML**
Every synthetic sample includes `hidden_params`:
- `perfusion_scale` — global vascular health
- `hotspot_heat_w` — inflammatory power
- `loc_gap_resistance` — ulcer air-gap severity
- `loc_moisture_boost` — exudate evaporation multiplier

These enable **supervised learning with known labels** — impossible with pure ML generation.

### 3. **Valid Extrapolation**
- **Unseen climate**: simulate 30 °C by changing `t_ambient`. Whether a classifier transfers is a separate question. v0.2.0 measures it with a subject + climate holdout under realistic sensors: about 0.42 for 4 classes, chance 0.25 (`docs/changes/metrics/release_v0.2.0/ml_holdout.json`).
- **Unseen liner**: simulate a new liner by changing `k`, `ρ`, `c_p`. With realistic sensors, the liner holdout is about 0.49 (same source).
- **New pathology**: Combine diabetic perfusion + hotspot heat (comorbid conditions)

ML generative models cannot reliably extrapolate beyond training distribution.

### 4. **Physics-Based Validation**
The 9 automated validation tests verify **physical correctness**, not just statistical similarity:
- Energy conservation (relative change = 0.0)
- Solver convergence (ΔT < 0.01°C)
- Ambient monotonicity (warmer → higher temps)
- Thermal resistance transients (thicker liner → slower cooling)

### 5. **Causal Interpretability (Synthetic)**
When the classifier flags a "pre_ulcer_hotspot" in synthetic data, you know **why**: elevated `hotspot_heat_w` + `loc_skin_liner_diff_mean` + `hotspot_diff_walk_change`. This maps to the model's internal parameter regimes, not to clinical pathophysiology in real patients. Real-world diagnostic interpretation requires independent clinical validation.

---

## Citation for This Comparison

If referencing in the JOSS paper:

> **Physics-informed synthetic data generation** (this work): Generates synthetic data by solving the Pennes bioheat equation with known parameters, enabling valid extrapolation within the model's assumptions, ground-truth labels for synthetic experiments, and causal interpretability of model-internal parameters. Contrasts with ML generative models (GAN/VAE/Diffusion) which require large real datasets, lack physical constraints, and provide only correlative patterns. Not a substitute for clinical validation.
# Physics-Based Simulation vs. ML Generative Models for Synthetic Data

This note compares two ways of producing synthetic residual-limb temperature data:

- solving a physical model, as this package does;
- learning a generative model (GAN, VAE, diffusion) from measured data.

The package is a physics-based synthetic benchmark and sensor-placement testbed, not a clinically validated diagnostic tool. Its predictions are bounded by the validation record in [verification.md](verification.md) and the gaps listed in [limitations.md](limitations.md).

## Comparison

| Aspect | Physics-based (this package) | ML generative (GAN / VAE / diffusion) |
|--------|------------------------------|----------------------------------------|
| **Principle** | Solves a lumped Pennes bioheat model ([model_formulation.md](model_formulation.md)) | Learns the distribution of measured samples |
| **Inputs** | Physical parameters: conductivity, density, heat capacity, perfusion, geometry, boundary conditions ([parameters.md](parameters.md)) | A labelled set of real measurements |
| **Output** | Temperature time series and the parameters that produced them (`hidden_params`) | Samples resembling the training data |
| **Real data needed** | None to run. Parameter values come from the literature; two parameters are calibrated on published studies, and many values remain assumed (see the ledger) | Enough real data to learn the distribution |
| **Interpretability** | Every parameter has a physical meaning and unit | The latent space has no direct physical meaning |
| **Outside the observed conditions** | New climates, liners or conditions are set through parameters. The results are only as good as the physics: the model misses known responses, such as cooling after walking at 10 °C ([verification.md](verification.md) §3.1a) | No physical constraint outside the training distribution |
| **Cause and effect** | Built in: for example, metabolic heat raises temperature through the model equations | Learned associations only |
| **Validation** | Physical laws (energy conservation, exact solutions, limits) and comparison with measured studies | Statistical similarity to held-out data |
| **Parameter control** | Explicit: e.g. perfusion at 0.5×, or a set air-gap resistance | Indirect, through conditioning |
| **Computational cost** | Seconds per subject on a CPU | Training is costly; sampling is fast |
| **Uncertainty** | Propagated from parameter ranges (population priors, Sobol sensitivity) | Needs Bayesian or ensemble methods |

## When to Use Each

| Situation | Approach |
|-----------|----------|
| Few or no measured subjects | Physics-based |
| "What if" questions (new liner, warmer climate, doffing protocol) | Physics-based, within the validated range |
| Ground-truth parameters needed for ML experiments | Physics-based |
| Large, high-quality measured datasets | ML generative |
| Effects the physics leaves out (motion artefacts, sensor drift, individual vascular patterns) | ML, or a hybrid |
| Patient-specific digital twin | Hybrid: physics prior plus a learned correction |

## Transfer of Classifiers Trained on Synthetic Data

Changing a parameter creates new conditions in the simulation. Whether a classifier trained on synthetic data transfers to them is a separate question.

v0.2.0 tests this with held-out subjects and realistic sensor models (4 classes, chance 0.25):

- held-out climate: accuracy about 0.42;
- held-out liner: accuracy about 0.49.

The numbers are in `docs/changes/metrics/release_v0.2.0/ml_holdout.json`. Explanations given for a synthetic classifier refer to the model's parameters, not to pathophysiology in patients. Transfer to real data needs independent clinical validation.

## Possible Hybrid Pipeline (not implemented)

```
Real data (sparse)
    │
    ▼
┌──────────────────────────────────────┐
│  Physics model (this package)        │
│  • Generates many synthetic subjects │
│  • Records ground-truth parameters   │
│  • Enforces energy conservation      │
└──────────────────────────────────────┘
    │
    ▼
┌──────────────────────────────────────┐
│  Learned correction (future work)    │
│  • Models the physics residual       │
│  • Adds realistic noise and artefacts│
│  • Calibrates to measured data       │
└──────────────────────────────────────┘
    │
    ▼
Corrected synthetic dataset → ML training
```

The package supplies the physics stage. The learned correction would need measured data from the target sensors. Without that data, the trajectory errors in [verification.md](verification.md) §3.1a are the expected gap between synthetic and real records.

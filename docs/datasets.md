# Dataset Documentation

This document provides comprehensive documentation for the three datasets produced by the `amputee_thermal_model` pipeline:

1. **Time-Series Dataset** — Raw temperature traces from thermal simulations
2. **Full Feature Dataset** — 56 engineered features per simulation run
3. **Predefined Feature Sets** — Curated subsets for different ML use cases

---

## 1. Time-Series Dataset (`timeseries.csv`)

### Description
Raw temperature outputs from the thermal simulator for each subject/run combination. Each row represents one time point in a 35-minute simulation (0–2100 seconds).

### Generation
```bash
amputee-thermal generate -n 12 --output-dir ./data
# Creates: data/timeseries.csv
```

### Schema
| Column | Type | Description |
|--------|------|-------------|
| `subject_id` | str | Unique subject identifier (e.g., "HEA_000", "PRE_015") |
| `condition` | str | Pathology condition: `healthy`, `diabetic_vascular`, `pre_ulcer_hotspot`, `ulcer_wound`, `diabetic_pre_ulcer`, `diabetic_ulcer` |
| `time_sec` | float | Time in seconds (0–2100) |
| `time_min` | float | Time in minutes (0–35) |
| `activity` | float | Activity level: 0.0 (rest) or 1.0 (walk) |
| `T_muscle_c` | float | Muscle/deep tissue temperature (°C) |
| `T_skin_intact_c` | float | Intact skin temperature (°C) |
| `T_liner_intact_c` | float | Intact zone liner inner surface temperature (°C) |
| `T_socket_c` | float | Socket outer surface temperature (°C) |
| `T_skin_mean_c` | float | Area-weighted mean skin temperature (°C) |
| `T_liner_mean_c` | float | Area-weighted mean liner temperature (°C) |
| `hotspot_diff_c` | float | Localized - intact skin temperature difference (°C) |
| `skin_liner_grad_c` | float | Intact skin-to-liner temperature gradient (°C) |
| `length_m` | float | Residual limb length (m) |
| `r_muscle_out_m` | float | Muscle outer radius (m) |
| `skin_thickness_m` | float | Skin/subcutaneous thickness (m) |
| `socket_thickness_m` | float | Socket wall thickness (m) |
| `liner_type` | str | Liner material: `silicone_standard`, `polyurethane_gel`, `tpe_cushion`, `foam_fabric` |
| `liner_thickness_m` | float | Liner thickness (m) |
| `t_ambient_c` | float | Ambient temperature (°C) |
| `rh` | float | Relative humidity (0–1) |
| `perfusion_scale` | float | Perfusion scaling factor (0.45–1.2) |
| `hotspot_heat_w` | float | Localized inflammatory heat generation (W) |
| `loc_gap_resistance` | float | Air-gap thermal resistance at localized zone (K/W) |
| `loc_moisture_boost` | float | Localized zone moisture multiplier (≥1.0) |
| `localized_fraction` | float | Fraction of circumference affected (0.05–0.25) |

### Size
- **Standard dataset**: 48 subjects × 4 ambient temps × 3 humidities = 576 runs
- **Time points per run**: 200 (default `t_eval_points`)
- **Total rows**: ~115,200
- **File size**: ~15 MB (CSV), ~5 MB (Parquet)

### Example
```csv
subject_id,condition,time_sec,time_min,activity,T_muscle_c,T_skin_intact_c,T_liner_intact_c,T_socket_c,T_skin_mean_c,T_liner_mean_c,hotspot_diff_c,skin_liner_grad_c,length_m,r_muscle_out_m,skin_thickness_m,socket_thickness_m,liner_type,liner_thickness_m,t_ambient_c,rh,perfusion_scale,hotspot_heat_w,loc_gap_resistance,loc_moisture_boost,localized_fraction
HEA_000,healthy,0.0,0.0,0.0,32.5,32.5,32.5,32.5,32.5,32.5,0.0,0.0,0.14,0.04,0.005,0.004,silicone_standard,0.006,25.0,0.5,1.0,0.0,0.0,1.0,0.176
HEA_000,healthy,10.55,0.176,0.0,32.51,32.51,32.5,32.5,32.51,32.5,0.0,0.01,0.14,0.04,0.005,0.004,silicone_standard,0.006,25.0,0.5,1.0,0.0,0.0,1.0,0.176
```

---

## 2. Full Feature Dataset (`features.csv`)

### Description
Engineered features extracted from each simulation run. One row per subject/run combination. Features capture thermal dynamics, environmental conditions, and subject parameters.

### Generation
```bash
amputee-thermal generate -n 12 --output-dir ./data
# Creates: data/features.csv (and all feature sets)
```

### Feature Categories

#### A. Environmental & Metadata (5 features)
| Feature | Description |
|---------|-------------|
| `t_ambient_c` | Ambient temperature (°C) |
| `rh` | Relative humidity (0–1) |
| `liner_type` | Liner material (categorical) |
| `subject_id` | Subject identifier |
| `condition` | Pathology condition (target label) |

#### B. Skin Temperature Dynamics (11 features)
| Feature | Description |
|---------|-------------|
| `skin_t0_c` | Initial skin temperature at t=0 (°C) |
| `skin_pre_walk_10m_c` | Skin temperature at 10 min (end of rest) (°C) |
| `skin_max_c` | Maximum skin temperature during simulation (°C) |
| `skin_end_c` | Final skin temperature at 35 min (°C) |
| `delta_total_c` | Total change: `skin_end_c - skin_t0_c` (°C) |
| `post_walk_recovery_c` | Recovery slope: `(skin_end_c - skin_max_c) / 15 min` (°C/min) |
| `walk_ramp_c_per_min` | Heating rate during walk (linear fit slope, 10–20 min) (°C/min) |
| `rec_slope_c_per_min` | Cooling rate during recovery (linear fit slope, 20–35 min) (°C/min) |
| `mean_hotspot_diff_c` | Mean localized-intact skin difference during walk (°C) |
| `hotspot_diff_walk_change` | Change in hotspot diff from rest to walk (°C) |
| `hotspot_diff_rec_change` | Change in hotspot diff from walk to recovery (°C) |

#### C. Liner Temperature Dynamics (10 features)
| Feature | Description |
|---------|-------------|
| `liner_t0_c` | Initial liner temperature at t=0 (°C) |
| `liner_pre_walk_10m_c` | Liner temperature at 10 min (°C) |
| `liner_max_c` | Maximum liner temperature (°C) |
| `liner_end_c` | Final liner temperature at 35 min (°C) |
| `liner_delta_total_c` | Total liner temperature change (°C) |
| `liner_post_walk_recovery_c` | Liner recovery slope (°C/min) |
| `liner_walk_ramp_c_per_min` | Liner heating rate during walk (°C/min) |
| `liner_rec_slope_c_per_min` | Liner cooling rate during recovery (°C/min) |

#### D. Localized Zone Features (10 features)
| Feature | Description |
|---------|-------------|
| `liner_loc_t0_c` | Initial localized liner temperature (°C) |
| `liner_loc_pre_walk_10m_c` | Localized liner at 10 min (°C) |
| `liner_loc_max_c` | Maximum localized liner temperature (°C) |
| `liner_loc_end_c` | Final localized liner temperature (°C) |
| `liner_loc_delta_total_c` | Localized liner total change (°C) |
| `mean_liner_loc_diff_c` | Mean localized-intact liner difference (°C) |
| `max_liner_loc_diff_c` | Maximum localized-intact liner difference (°C) |
| `liner_loc_diff_10m_c` | Localized-intact diff at 10 min (°C) |
| `liner_loc_diff_20m_c` | Localized-intact diff at 20 min (°C) |
| `liner_loc_diff_35m_c` | Localized-intact diff at 35 min (°C) |

#### E. Liner Localized Difference Dynamics (2 features)
| Feature | Description |
|---------|-------------|
| `liner_loc_diff_walk_change` | Change in liner diff from rest to walk (°C) |
| `liner_loc_diff_rec_change` | Change in liner diff from walk to recovery (°C) |

#### F. Cross-Modal & Gradient Features (5 features)
| Feature | Description |
|---------|-------------|
| `max_hotspot_diff_c` | Maximum skin hotspot difference (°C) |
| `mean_skin_liner_grad_c` | Mean intact skin-to-liner gradient during walk (°C) |
| `skin_liner_grad_10m_c` | Skin-to-liner gradient at 10 min (°C) |
| `skin_liner_grad_20m_c` | Skin-to-liner gradient at 20 min (°C) |
| `skin_liner_grad_35m_c` | Skin-to-liner gradient at 35 min (°C) |

#### G. Aggregate & Derived Features (3 features)
| Feature | Description |
|---------|-------------|
| `loc_skin_liner_diff_mean` | Mean localized skin-to-liner gradient (°C) |
| `muscle_mean_c` | Mean muscle temperature over simulation (°C) |
| `socket_mean_c` | Mean socket temperature over simulation (°C) |
| `socket_end_c` | Final socket temperature at 35 min (°C) |
| `liner_lag_c` | Liner temperature lag vs skin at peak (°C) |

#### H. Hidden Physiological Parameters (4 features)
| Feature | Description |
|---------|-------------|
| `length_m` | Limb length (m) |
| `r_muscle_out_m` | Muscle outer radius (m) |
| `localized_fraction` | Localized zone circumferential fraction |
| `perfusion_scale` | Perfusion scaling factor |
| `hotspot_heat_w` | Localized heat generation (W) |
| `loc_gap_resistance` | Localized gap resistance (K/W) |
| `loc_moisture_boost` | Localized moisture multiplier |

**Note**: These 7 features (H) are **excluded by default** from ML feature sets to prevent label leakage. They represent ground-truth physiological parameters that would not be available in clinical deployment.

### Size
- **Standard dataset**: 576 runs × 56 features = 576 rows
- **File size**: ~1 MB (CSV), ~400 KB (Parquet)

---

## 3. Predefined Feature Sets

Five curated feature sets are provided for different ML scenarios. Each set is available as a separate CSV file.

### Feature Set Summary

| Set Name | Features | Use Case |
|----------|----------|----------|
| `sensor_only` | 9 | Minimal sensor array (skin temps only) |
| `liner_only` | 11 | Liner-integrated sensor array |
| `basic_sensor` | 10 | Standard skin sensor array |
| `extended_sensor` | 23 | Comprehensive skin + liner sensors |
| `all` | 30 | All non-hidden features (default for ML) |

### Detailed Feature Lists

#### `sensor_only` (9 features) — **Minimal Skin Sensors**
> Only skin-surface temperature measurements. No liner sensors.
| # | Feature | Type |
|---|---------|------|
| 1 | `t_ambient_c` | Environmental |
| 2 | `rh` | Environmental |
| 3 | `delta_total_c` | Skin dynamics |
| 4 | `walk_ramp_c_per_min` | Skin dynamics |
| 5 | `rec_slope_c_per_min` | Skin dynamics |
| 6 | `mean_hotspot_diff_c` | Skin localized |
| 7 | `hotspot_diff_walk_change` | Skin localized |
| 8 | `mean_skin_liner_grad_c` | Cross-modal |
| 9 | `loc_skin_liner_diff_mean` | Cross-modal |

**Best for**: Wearable skin-temperature patches, single-sensor deployments, baseline comparison.

---

#### `liner_only` (11 features) — **Liner-Integrated Sensors**
> Only liner-integrated temperature measurements. No skin sensors.
| # | Feature | Type |
|---|---------|------|
| 1 | `t_ambient_c` | Environmental |
| 2 | `rh` | Environmental |
| 3 | `liner_delta_total_c` | Liner dynamics |
| 4 | `liner_walk_ramp_c_per_min` | Liner dynamics |
| 5 | `liner_rec_slope_c_per_min` | Liner dynamics |
| 6 | `mean_liner_loc_diff_c` | Liner localized |
| 7 | `liner_loc_diff_walk_change` | Liner localized |
| 8 | `liner_loc_t0_c` | Liner localized |
| 9 | `liner_loc_pre_walk_10m_c` | Liner localized |
| 10 | `liner_loc_max_c` | Liner localized |
| 11 | `liner_loc_end_c` | Liner localized |

**Best for**: Commercial liner products with embedded sensors, socket-integrated monitoring.

---

#### `basic_sensor` (10 features) — **Standard Skin Sensor Array**
> Core skin temperature features + environment. Most commonly used.
| # | Feature | Type |
|---|---------|------|
| 1 | `t_ambient_c` | Environmental |
| 2 | `rh` | Environmental |
| 3 | `skin_t0_c` | Skin dynamics |
| 4 | `skin_pre_walk_10m_c` | Skin dynamics |
| 5 | `skin_max_c` | Skin dynamics |
| 6 | `skin_end_c` | Skin dynamics |
| 7 | `delta_total_c` | Skin dynamics |
| 8 | `post_walk_recovery_c` | Skin dynamics |
| 9 | `max_hotspot_diff_c` | Skin localized |
| 10 | `mean_skin_liner_grad_c` | Cross-modal |

**Best for**: Standard clinical deployment, research baseline, paper comparisons.

---

#### `extended_sensor` (23 features) — **Comprehensive Skin + Liner**
> All skin and liner dynamic features. Maximum information without hidden params.
| # | Feature | Type |
|---|---------|------|
| 1 | `t_ambient_c` | Environmental |
| 2 | `rh` | Environmental |
| 3 | `skin_t0_c` | Skin dynamics |
| 4 | `skin_pre_walk_10m_c` | Skin dynamics |
| 5 | `skin_max_c` | Skin dynamics |
| 6 | `skin_end_c` | Skin dynamics |
| 7 | `delta_total_c` | Skin dynamics |
| 8 | `post_walk_recovery_c` | Skin dynamics |
| 9 | `max_hotspot_diff_c` | Skin localized |
| 10 | `mean_skin_liner_grad_c` | Cross-modal |
| 11 | `walk_ramp_c_per_min` | Skin dynamics |
| 12 | `rec_slope_c_per_min` | Skin dynamics |
| 13 | `mean_hotspot_diff_c` | Skin localized |
| 14 | `hotspot_diff_walk_change` | Skin localized |
| 15 | `hotspot_diff_rec_change` | Skin localized |
| 16 | `skin_liner_grad_10m_c` | Cross-modal |
| 17 | `skin_liner_grad_20m_c` | Cross-modal |
| 18 | `skin_liner_grad_35m_c` | Cross-modal |
| 19 | `hotspot_diff_10m_c` | Skin localized |
| 20 | `hotspot_diff_20m_c` | Skin localized |
| 21 | `hotspot_diff_35m_c` | Skin localized |
| 22 | `loc_skin_liner_diff_mean` | Cross-modal |
| 23 | `liner_lag_c` | Cross-modal |

**Best for**: High-performance models, ablation studies, sensor selection research.

---

#### `all` (30 features) — **Full Non-Hidden Feature Set**
> All engineered features except the 7 hidden physiological parameters.
| Category | Count | Features |
|----------|-------|----------|
| Environmental | 2 | `t_ambient_c`, `rh` |
| Skin dynamics | 11 | All B. features |
| Liner dynamics | 10 | All C. features |
| Localized zone | 10 | All D. features |
| Localized diffs | 2 | All E. features |
| Cross-modal | 5 | All F. features |
| Aggregate/derived | 4 | `loc_skin_liner_diff_mean`, `muscle_mean_c`, `socket_mean_c`, `socket_end_c`, `liner_lag_c` |
| **Total** | **30** | |

**Note**: The `liner_type` and `condition` columns are included as metadata in all feature set CSVs but are not used as ML features (condition is the target).

---

## Accessing Feature Sets in Python

```python
from amputee_thermal_model import DatasetGenerator, get_feature_set
from amputee_thermal_model.data.features import (
    SENSOR_ONLY_FEATURES,
    LINER_ONLY_FEATURES,
    BASIC_SENSOR_FEATURES,
    EXTENDED_SENSOR_FEATURES,
    ALL_FEATURES,
    HIDDEN_PARAMS,
)

# Get feature list by name
sensor_features = get_feature_set("sensor_only")
all_features = get_feature_set("all")

# Generate all feature sets from features DataFrame
gen = DatasetGenerator()
feature_sets = gen.generate_all_feature_sets(features_df)
# Returns dict: {"sensor_only": df, "liner_only": df, "basic_sensor": df, 
#                "extended_sensor": df, "all": df}

# Hidden parameters (excluded from ML by default)
print(HIDDEN_PARAMS)
# ['perfusion_scale', 'hotspot_heat_w', 'loc_gap_resistance', 'loc_moisture_boost']
```

---

## Dataset Reproducibility

All datasets are fully reproducible via seed:

```bash
# Same seed = identical results
amputee-thermal generate -n 12 --seed 42 --output-dir ./data
```

The generator uses:
- `numpy.random.Generator` with PCG64 bit generator
- Seeded `VirtualSubjectGenerator` for subject variability
- Deterministic ODE solver (`RK45` with fixed tolerances)

---

## Export Formats

| Format | Command | Notes |
|--------|---------|-------|
| CSV (default) | `amputee-thermal generate -o ./data` | Human-readable, larger |
| Parquet | `pip install -e .[parquet]` then generate | Columnar, compressed, faster I/O |

Parquet export requires `pyarrow>=14.0` (optional dependency).

---

## Target Labels

The classification target is the `condition` column. The dataset generator uses 4 classes by default; 2 combined classes are available. Priors are in `subjects.generator.CONDITION_PARAMS` (v0.2.0, P1.2/P2.4):

| Class | Description | Default |
|-------|-------------|---------|
| `healthy` | Perfusion 1.0 ± 0.3; benign local perfusion variation (1.0 ± 0.25) | yes |
| `diabetic_vascular` | Reduced perfusion (0.5 ± 0.15); benign local variation | yes |
| `pre_ulcer_hotspot` | Local inflammatory hyperemia (local skin perfusion 3.0 ± 1.0×) | yes |
| `ulcer_wound` | Wound-bed hyperemia (2.0 ± 0.5×), dressing/exudate resistance, exudate moisture, lower local skin k | yes |
| `diabetic_pre_ulcer` | Diabetic perfusion + pre-ulcer lesion | no |
| `diabetic_ulcer` | Diabetic perfusion + ulcer lesion | no |

**Balanced design**: Equal subjects per condition (default `n_per_condition=12`).

---

## Citation

When using these datasets in research, please cite the synthetic data generation methodology:

```bibtex
@software{amputee_thermal_model_data,
  title = {Amputee Thermal Model Synthetic Dataset},
  author = {Chrispin Kabuya and Batsirai Magunje},
  year = {2026},
  note = {Generated with amputee-thermal-model v0.1.0},
  url = {https://github.com/ckabuya/amputee-thermal-model}
}
```
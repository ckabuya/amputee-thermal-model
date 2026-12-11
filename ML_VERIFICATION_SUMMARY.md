# ML Verification Summary

> **Superseded (v0.2.0).** This is a v0.1.x documentation audit, kept for history. Its accuracy ratings and results (e.g. 86–93 % classification accuracy) do not describe v0.2.0. Current verification: [docs/verification.md](docs/verification.md) and [docs/testing.md](docs/testing.md). Current numbers: [docs/changes/metrics/release_v0.2.0/](docs/changes/metrics/release_v0.2.0/). Open gaps: [docs/limitations.md §6](docs/limitations.md).


## Overall Assessment

| Documentation File | Accuracy | Notes |
|-------------------|----------|-------|
| `verification.md` (ML section) | **95%** | Excellent match with code; minor omissions on calibration/conformal |
| `api_reference.md` (ML section) | **95%** | ✅ Updated: added calibration, conformal prediction, `predict_proba`, fixed `HierarchicalClassifier.load` |
| `limitations.md` (ML section) | **100%** | Honest about circularity, thin calibration data, noise model gaps |
| `model_description.md` | **N/A** | No ML content (physics-only) |

---

## Key ML Discrepancies Found (NOW FIXED)

### 1. Missing from api_reference.md (Present in Code) ✅ FIXED

| Component | Code Has | Docs Status |
|-----------|----------|-------------|
| **Calibration** | `ThermalClassifier.calibrate()` with `CalibratedClassifierCV` (isotonic/sigmoid) | ✅ Added |
| **Conformal Prediction** | `compute_conformal_scores()`, `get_conformal_threshold()`, `predict(..., conformal_alpha=...)` | ✅ Added |
| **Probability Prediction** | `predict_proba()` method, `predict(..., return_proba=True)` | ✅ Added |
| **HierarchicalClassifier.load()** | Requires 5 args + feature_cols | ✅ Fixed signature |

### 2. Minor Inaccuracies in verification.md ✅ FIXED

| Claim in verification.md | Code Reality | Status |
|--------------------------|--------------|--------|
| "Extended sensor: 25 features" | EXTENDED_SENSOR_FEATURES has 24 features | ✅ Fixed to 24 |
| "Sensor-only: 9 features, 92-93%" | SENSOR_ONLY_FEATURES has 9 features | ✅ Confirmed correct |
| "All: 25 features" | ALL_FEATURES has 25 features | ✅ Confirmed correct |
| Added LINER_ONLY_FEATURES (11) | LINER_ONLY_FEATURES has 11 features | ✅ Added to table |

### 3. Bug Fixed in Code

| Issue | Location | Fix |
|-------|----------|-----|
| `get_conformal_threshold` quantile > 1 | `classifier.py:554` | Fixed formula to `ceil((n+1)*(1-alpha))/n` with clamping |

### 3. Feature Sets: Code vs Docs

| Feature Set | Code Count | verification.md Claim | Status |
|-------------|------------|----------------------|--------|
| SENSOR_ONLY_FEATURES | 9 | 9 ✓ | ✅ |
| BASIC_SENSOR_FEATURES | 11 | Not listed | ⚠️ Not in ablation table |
| EXTENDED_SENSOR_FEATURES | 24 | "25" ⚠️ | ✅ Fixed to 24 |
| LINER_ONLY_FEATURES | 11 | Not listed | ✅ Added (88-90% accuracy) |
| ALL_FEATURES | 25 | 25 ✓ | ✅ |
| HIDDEN_PARAMS | 4 | Not listed | ⚠️ Not in ablation table |

---

## Equations/Logic Verified Correct ✅

All of the following match **exactly** between documentation and code:

| Category | Verification |
|----------|--------------|
| **GroupKFold CV** | `sklearn.model_selection.GroupKFold(n_splits=6)` with `groups=subject_id` |
| **Permutation Baseline** | 100 permutations, shuffle labels, same CV splits, ~25% chance for 4-class |
| **Domain Shift (temp)** | Hold out one ambient temp value, train on rest, test on held-out |
| **Domain Shift (liner)** | Hold one liner out, train on 3, test on 1 |
| **Hierarchical Stages** | Stage 1: diffuse vs localized; Stage 2a: healthy vs diabetic; Stage 2b: hotspot vs ulcer |
| **Calibration** | `CalibratedClassifierCV(model, method="isotonic", cv=3, ensemble=True)` |
| **Conformal (split)** | Split by subject groups; non-conformity = 1 - p_true; finite-sample quantile correction |
| **Feature Extraction** | All RunFeatures fields extracted from SimulationResult with smoothing |
| **Support Vector** | `np.bincount([np.where(classes == c)[0][0] for c in y])` for per-class support |

---

## Code Quality Observations

### Strengths ✅
1. **Subject-independent CV**: Proper GroupKFold prevents data leakage
2. **Multiple model types**: RF, GB, HistGB with appropriate param handling
3. **Calibration built-in**: Isotonic/Platt scaling via sklearn
4. **Conformal prediction**: Split conformal with group-aware splitting
5. **Hierarchical classifier**: Clinically meaningful 2-stage approach
6. **Domain shift tests**: Both temperature and liner generalization
7. **Feature engineering**: Domain-informed features (gradients, ramps, differentials)

### Issues to Note ⚠️

| Issue | Location | Impact |
|-------|----------|--------|
| `max_features="sqrt"` for HistGB | `create_model()` line 86-87 | HistGB only accepts float/None; silently converts to 0.5 |
| `class_weight="balanced"` for HistGB | `create_model()` line 94 | HistGB supports it but behavior differs from RF/GB |
| `permutation_baseline` refits model per permutation | `permutation_baseline()` line 202-208 | Slow (100× CV); could cache splits |
| `HierarchicalClassifier.load()` | `load()` line 359-384 | Requires configs at load time; can't auto-infer |
| `CVResults.support` calculation | `group_cross_validate()` line 158 | Complex list comprehension; could use `np.bincount(y)` directly |
| `print_results()` mostly empty | `ThermalClassifier.print_results()` | Has loop placeholders but no actual printing |

---

## Documentation Update Priority (COMPLETED)

| Priority | File | Action | Status |
|---|---|---|---|
| **HIGH** | `api_reference.md` | Add calibration, conformal prediction, `predict_proba`, fix `HierarchicalClassifier.load` | ✅ DONE |
| **MEDIUM** | `verification.md` | Fix EXTENDED_SENSOR_FEATURES count (24 not 25); add LINER_ONLY_FEATURES | ✅ DONE |
| **LOW** | `limitations.md` | Already excellent; consider adding note about HistGB max_features conversion | ⏳ Optional |

---

## Confidence in ML Pipeline

| Component | Confidence | Notes |
|---|---|---|
| GroupKFold CV | **High** | Proper subject separation |
| Permutation baseline | **High** | Correct implementation |
| Domain shift tests | **High** | Both temp and liner shifts |
| Feature extraction | **High** | Comprehensive RunFeatures |
| Calibration | **High** | Uses sklearn CalibratedClassifierCV |
| Conformal prediction | **High** | Split conformal with finite-sample correction (fixed) |
| Hierarchical classifier | **High** | Clinically motivated 2-stage |
| Model comparison | **High** | Automated RF/GB/HistGB comparison |
| ROC/confusion plotting | **Medium** | Functions exist but basic |

---

## Recommendations

1. **Code improvements** (optional):
   - Add warning when HistGB max_features converts "sqrt"→0.5
   - Optimize permutation_baseline with cached CV splits
   - Implement actual printing in `print_results()`
   - Allow `HierarchicalClassifier.load()` to infer configs from saved files

2. **Documentation** is now current and accurate ✅
# B1: does a bone core change what the model predicts? A bound (pre-registration)

**Pre-registered 2026-12-14, before any run.**

Roadmap 2.1 lists bone (tibia and fibula) as a missing anatomical layer. The owner decided (2026-12-14) to bound bone before dropping it from Phase 2.

After [RS1](RS1_sourced_rerun.md), the bare limb (G4) is the largest misfit on the sourced basis: the model is 2.1 °C too warm (z 2.54). This bound asks whether a bone core could matter for the observables, and for G4 in particular.

## Method: a bone core in the resolved reference, not in the lumped model

The 1-D finite-volume reference ([V1](V1_fat_lumping_error.md)) gets an optional central bone core of radius r_b. The lumped model is unchanged.

- **Geometry.** Bone replaces the inner part of the muscle cylinder. The outer muscle radius stays fixed, because it comes from the measured limb composition (Sherk et al. 2010).
- **Physics.** The bone core has its own properties, heat generation and resting perfusion at the arterial temperature. It has no exercise hyperaemia, as for fat.
- **The measured quantity.** For each observable, the difference between the reference with and without bone. That difference is the effect a bone node would have in an exact model, free of lumping error.

**Bone properties.** From IT'IS V5.0, from the local database; perfusion converted from ml/min/kg as ×ρ/6·10⁷, heat from W/kg as ×ρ. The shaft is a cortical ring around marrow, and the two extremes are run as homogeneous cores:

| Tissue | k (W/m·K) | ρc (J/m³K) | perfusion (1/s) | heat (W/m³) |
|---|---|---|---|---|
| Cortical bone | 0.32 | 2.50·10⁶ | 3.18·10⁻⁴ | 295 |
| Yellow marrow | 0.192 | 2.02·10⁶ | 4.90·10⁻⁴ | 455 |
| Model muscle (for comparison) | 0.50 | 3.82·10⁶ | 5.0·10⁻⁴ × perfusion_scale, ×hyperaemia when walking | 700 + walking heat |

Bone perfusion is scaled by `perfusion_scale`, as every other tissue is.

**Bone size.**
- **r_b = 15 mm is the bound.** That is 707 mm², 27 % of the 29 mm muscle cylinder. It is chosen to exceed the tibia and fibula together.
- **r_b = 10 mm (314 mm²) is reported for context.**
- **The size is not yet sourced.** Sherk et al. 2008 (*J Bone Miner Res* 23(9):1449, doi:10.1359/jbmr.080402) measured bone geometry by pQCT at the end of transtibial residual limbs. The full text was not accessible here, so the owner checks its total bone area before the result is interpreted (see D1).

**Configuration.** The sourced configuration as in RS1, on a cylinder:
- Sherk composition at 45 mm: muscle 28.991 mm, fat 13.509 mm, skin 2.5 mm;
- dermis 1827 W/m³, perfusion 0.7, hyperaemia 8;
- A1 central, from a 23 °C pre-session room;
- silicone liner.

The reference resolves the fat, so the fat-node settings play no part.

**Observables, each as with bone minus without:**
- **O1, Ghoseiri bare limb.** Skin surface temperature in steady state, bare, seated, 23 °C.
- **O2, Klute protocol.** 60 min rest, 30 min walk, 60 min rest at 23 °C, donning start: the interface at the end of the rest, the walking change, and the recovery change.
- **O3, Mathur protocol.** 10 min rest, 10 min walk, 15 min rest at 10 °C and at 25 °C, steady start in the 23 °C pre-session room: the walking change and the recovery change.

That is nine numbers per scenario, for 2 tissues × 2 sizes.

## Predictions (r_b = 15 mm)

- **P1.** The bare limb (O1) changes by less than 0.1 °C for both tissues. The bone lies deep, within a well-perfused muscle.
- **P2.** The Klute rest level changes by less than 0.1 °C.
- **P3.** The walking rises fall, because bone has no hyperaemia, but each by less than 0.15 °C.
- **P4.** Bone cannot close G4: |ΔO1| is below 0.3 °C, against a misfit of 2.1 °C.

## Decision rules (r_b = 15 mm, both tissues)

- **D1.** If every |Δ| of the nine observables is below 0.1 °C for both tissues, bone is **dropped** from the Phase 2 lumped model.
  - The bound is recorded in the gap register and the roadmap.
  - This holds provided the sourced bone area (Sherk 2008) does not exceed 707 mm². If it does, the bound is re-run at the sourced size before closing, with the same rule.
- **D2.** Otherwise, the sourced bone area is obtained and the bound is repeated at that size. If an observable still changes by 0.1 °C or more, an opt-in bone core is added to the lumped model under its own pre-registration.

## Out of scope

**The anterior tibia lies just under the skin, eccentric to the limb axis.** A 1-D axisymmetric model cannot represent that. Neither can the distal bone end, nor the proximal–distal gradient (Ghoseiri's 12 sites span 3.5 °C). Both belong to the distal-end and regional scope note (owner decision 2026-12-14), not to this bound.

A null result here therefore means a central bone core does not matter. It does not mean the bone's position near the skin is irrelevant to a regional measurement.

## Result (2026-12-14)

`scripts/b1_bone_bound.py` → `docs/changes/metrics/b1_bone_bound.json`, grid scale 2.

Without bone, the reference gives a bare limb of 29.806 °C. The lumped model gives 29.81 °C on the same configuration ([RS1](RS1_sourced_rerun.md)), so the verified fat node also holds for the bare limb.

Change with bone (°C, with minus without):

| Observable | Cortical, 15 mm | Marrow, 15 mm | Cortical, 10 mm | Marrow, 10 mm |
|---|---|---|---|---|
| O1 bare limb surface | −0.021 | −0.009 | −0.008 | −0.003 |
| O2 Klute rest level | −0.025 | −0.012 | −0.010 | −0.004 |
| O2 Klute walking change | +0.003 | −0.001 | +0.003 | +0.001 |
| O2 Klute recovery change | −0.003 | −0.019 | −0.001 | −0.008 |
| O3 Mathur 10 °C walking change | +0.001 | +0.000 | +0.001 | +0.000 |
| O3 Mathur 10 °C recovery change | −0.008 | −0.008 | −0.002 | −0.002 |
| O3 Mathur 25 °C walking change | +0.001 | +0.001 | +0.001 | +0.000 |
| O3 Mathur 25 °C recovery change | −0.009 | −0.007 | −0.002 | −0.002 |
| **Largest \|Δ\|** | **0.025** | **0.019** | 0.010 | 0.008 |

**Predictions:** P1, P2 and P4 confirmed; P3 confirmed in size, not in direction.
- **P1 confirmed.** The bare limb changes by at most 0.021 °C.
- **P2 confirmed.** The Klute rest level changes by at most 0.025 °C.
- **P3.** The walking changes move by at most 0.003 °C, within the predicted 0.15 °C. But they did not fall consistently: cortical bone raises the Klute rise by 0.003 °C. A likely reason, not tested separately: the walking rise at the interface comes from the outer muscle, within about one perfusion penetration length of the fat, and the bone core lies deeper.
- **P4 confirmed.** |ΔO1| is 0.021 °C, against a 2.1 °C misfit.

**Decision: D1.** Every |Δ| is below 0.1 °C for both tissues at the bound size; the largest is 0.025 °C.
- **A central bone core is dropped from the Phase 2 lumped model.**
- **This is conditional on Sherk et al. 2008.** The pQCT total bone area at the end of the transtibial residual limb must not exceed 707 mm². If it does, the bound is re-run at that size before closing.
- Linear extrapolation is not part of the rule. For reference, the effect grows roughly with area: 0.010 → 0.025 °C from 314 to 707 mm² (cortical). Even a much larger bone would stay well below 0.1 °C.

## What it means

- **A central bone core does not matter for any observable here.** It cannot explain the bare-limb misfit (G4), which it moves by about 1 % of the gap.
- **G4 now points to what a 1-D model cannot represent.** That is:
  - the regional and distal variation of the bare limb (Ghoseiri's 12 sites span 3.5 °C, with the distal anteromedial site coldest);
  - the eccentric, subcutaneous anterior tibia;
  - the measurement conditions.

  These belong to the distal-end and regional scope note, and to Phase 4 data.
- **The reference keeps the bone option** (`BoneSpec`, `BONE_TISSUES`). It can be re-run at a sourced size.

## Source check of the bone area (2026-12-14, after the result)

Sherk et al. 2008, *J Bone Miner Res* 23(9):1449–1457, doi:10.1359/jbmr.080402. Read from the page image of Table 4 (p. 1454): pQCT at 5 % of the residual limb length from its distal end.

| Bone | Total area, mm² (mean ± SE) |
|---|---|
| Residual tibia, below-knee amputees (n = 7) | 397.6 ± 40.6 (SD about 107) |
| Intact tibia, comparable slice | 567.1 ± 24.5 |
| Below-knee controls | 597.1 ± 37.4 and 584.1 ± 39.0 |

- **The D1 condition is met for the measured bone.** The residual tibia is 398 mm² (mean + 2 SD ≈ 612 mm²), below the 707 mm² of the bound.
- **The fibula was not measured** in that study, so the tibia and fibula together are not sourced. They would have to exceed the bound by more than the fibula's share before the conclusion could change.
- **A larger bone would still stay below 0.1 °C.** The effect grows roughly with area (0.010 °C at 314 mm², 0.025 °C at 707 mm²; cortical bone). Even about 1000 mm² would give roughly 0.04 °C.

**D1 stands.** A central bone core is dropped from the Phase 2 lumped model.

The bound size is also generous for another reason: the scan site is the distal end of the residual limb. Sherk found the bone there atrophied: 397.6 against 567.1 mm² at the comparable slice of the intact tibia, about 30 % less (Table 4).

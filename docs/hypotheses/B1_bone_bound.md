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

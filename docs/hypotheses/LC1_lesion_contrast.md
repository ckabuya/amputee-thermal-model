# LC1: lesion contrast in the lumped model against a resolved limb (pre-registration)

**Pre-registered 2026-12-29, before any LC1 code or run.** Roadmap 4.2, issue #101 (part of #76). It follows LS1 (#98), whose condition P2 failed.

**Provisional.** LC1 runs on the current model (v0.4.0 physics). The script is re-run unchanged on the frozen baseline at roadmap 4.1.

## Questions

1. **Size.** How far is the lumped lesion contrast from a resolved one, over the lesions, liners and rooms that the sensor studies use?
2. **Cause.** Which simplification produces the difference?
3. **Consequence.** Does the lumped model need a correction before the physics baseline is frozen, and are the sensor studies affected?

## Background

LS1 compared the lumped model, with the split socket node, with a resolved **flat** patch. For a 41 mm strip, standard silicone and a 20 °C room, the lumped contrast was 33–36 % larger for a pre-ulcer at all three positions. For a dressed ulcer it was 10 % larger at the skin-liner interface and 32–34 % larger in the liner and at the liner-socket interface.

Two points decide the design:

- **The reference may be part of the problem.** The patch is flat and the limb is a cylinder. The patch has not been checked against a cylinder.
- **Z1, PL1, ST1 and MA1 used the shared socket node**, the default. The issue's table covers only the split node. Both are tested here.

## Hand arithmetic

Done by hand from the committed inputs, before any LC1 code. Default geometry, 41 mm strip, standard silicone, 20 °C, LS1's median lesions.

**1. Curvature.** Per area of skin, a cylinder has a larger outer surface than a flat patch (factor 55/45) and less muscle behind it. Its skin is therefore cooler: about 32.2 °C in the middle of the skin layer, against 33.1 °C in the flat patch. A pre-ulcer warms the skin in proportion to (arterial temperature − skin temperature), with arterial blood at 35 °C. That difference is 2.8 °C in the cylinder and 1.9 °C in the patch.

**2. Sideways exchange.** `lateral_G` conducts from the middle of the lesion to the middle of the intact sector. Heat actually crosses the edge over a decay length of about 6 mm in the skin and 4–5 mm in the liner. The formula in Part 3 gives about 14 times (skin) and 19 times (liner) the present conductance.

**3. Tissue under the lesion.** Both regions share one muscle node. The lesion's skin is thus tied to a muscle temperature that hardly responds to it, which holds the contrast down. This acts **against** the weak sideways exchange.

Adding up the resolved temperature field in angular harmonics gives these rough interface contrasts for the pre-ulcer:

| | By hand (°C) | LS1 (°C) |
|---|---|---|
| Flat patch | 0.45 | 0.445 |
| Lumped, split node | 0.62 | 0.593 |
| Resolved cylinder | **0.6–0.7** | not computed |

So for the pre-ulcer the lumped model may be close to the cylinder, for the wrong reason: two errors that cancel. For the ulcer's cool spot in the liner, the sideways exchange dominates and the mismatch should remain. **Correcting only the sideways exchange could then make the pre-ulcer worse.** The design below can show this.

## Method

### The reference: a resolved ring

A steady two-dimensional (r, θ) cross-section of the limb: solid muscle core, fat if present, skin, liner, socket, then the room. The lesion is a full-length strip, as in the lumped model, with its own skin conductivity, perfusion and dressing. Layers, properties and the linearised surface coefficient are defined as in the LS1 patch, with the coefficient taken from the ring's own undisturbed solution. There is no fixed temperature under the tissue.

**Contrast** is the mean over the lesion sector minus the mean over the intact sector, in the same solution. This is what the lumped nodes represent. LS1 used lesion minus *no lesion*; the ring reports that too.

**Positions:** skin-liner interface, liner (the quantity of the lumped liner node: the layer mean) and liner-socket interface.

**Lumped settings**

| | Socket node | Sideways exchange |
|---|---|---|
| **N0** | shared (default; used by Z1, PL1, ST1, MA1) | as now |
| **N1** | split (used by LS1) | as now |
| **N2** | split | edge formula (Part 3) |

With a shared node the liner-socket contrast is known to be wrong (LS1), so N0 is judged at the interface and liner only.

### Part 1: map

All cases are steady, at rest, with the default geometry.

| Factor | Values |
|---|---|
| Strip width at the skin | 23, 32, 41, 56, 71 mm (the cohort prior's range, 0.08–0.25 of the circumference) |
| Liner | the four of the library |
| Room | 10, 20, 25, 30 °C |
| Lesion | pre-ulcer, dressed ulcer (LS1's cohort medians) |

That is 160 cases, each with N0, N1, N2 and the ring. The **central case** is 41 mm, standard silicone, 20 °C.

Added around the central case, for description only:

- **Lesion strength:** pre-ulcer perfusion factor 2 and 4; dressing 0.015 and 0.045 m²K/W (prior mean ± 1 SD).
- **Walking:** the steady state with activity held at 1.
- **Sourced basis:** widths 23, 41 and 71 mm, both lesions. This basis has fat, which the lumped regions also share.

**Cohort cases.** The 8 pre-ulcer and 8 ulcer subjects of Z1–LS1 (cohort seed 42), each with their own geometry, liner and lesion, in the four rooms: 32 cases per lesion type. Steady, at rest, on the default and the sourced basis. **Acceptance is judged on these**, because they are what the studies used. The map shows where the model fails.

### Part 2: causes

The two physical simplifications are switched separately in the ring, in all four combinations:

| | Outer layers resolved | Outer layers as two uniform sectors, joined by `lateral_G` |
|---|---|---|
| **Tissue resolved** | **R** (reference) | **Rs** |
| **Tissue shared, as in the lumped model** | **Rt** | **Rst** |

"Outer layers" are skin, liner and socket. All four resolve the layers through their thickness.

The difference between N1 and the LS1 patch is then an exact sum of five steps:

| Step | Definition | Issue #101 |
|---|---|---|
| **Curvature** | ring − patch, both as lesion minus no lesion | cause 3 |
| **Mean** | ring: lesion minus intact, less lesion minus no lesion | cause 4 |
| **Tissue** | mean of (Rt − R) and (Rst − Rs) | cause 2 |
| **Sideways** | mean of (Rs − R) and (Rst − Rt) | cause 1 |
| **Layers** | N1 − Rst: one node per layer, and any other remaining difference | new |

The two orders are averaged because tissue and sideways exchange interact. Both orders are reported. N1 has evaporation switched off here, because the ring has none; the change this makes is reported separately.

Curvature and mean concern the **patch**. Tissue, sideways and layers are errors of the **lumped model**, and their sum is N1 − R.

The steps are computed at the central case and at 23 and 71 mm, for both lesions and all three positions.

### Part 3: a candidate correction, with no fitted number

For one layer, let K = k·t be its sheet conductance, U its conductance per area to its neighbours (radial conduction plus perfusion, at rest), λ = √(K/U), and w half the arc length of a sector. For a sector with uniform surroundings, the exact resistance from the sector's **mean** to its edge, per metre of limb, is

  R = (λ/K) · [coth(w/λ) − λ/w]

and the conductance over the two edges is G = 2/(R_loc + R_int). This replaces `lateral_G` in skin, liner and socket (**N2**).

- For weak exchange with the neighbours, R tends to w/(3K). The present formula uses w/K, so it is at least three times too weak for any material.
- It treats the neighbouring layers as uniform. In reality they vary sideways together, so N2 probably overstates the exchange.

It would be an opt-in option, off by default. The formula is fixed here and is not adjusted after the ring has been seen. No correction for the tissue is proposed; if one is needed, it gets its own pre-registration.

### Part 4: consequence for the studies

Classification with N0, N1 and N2: Z2 sensor (2-min zeroing), feature sets sensor_only and liner_only, and the evaluation of Z1–LS1 (random forest, 200 trees, subject + climate holdout, sensor seeds 42–44). N1 and N2 are run whether or not they are acceptable. Sourced basis at seed 42, for description.

## Acceptance limit

**A case passes if the lumped contrast is within 20 % of the ring's, or within 0.03 °C of it.**

- **20 %** is the limit registered in LS1, kept so that it does not move after a failure. For scale, the pre-ulcer prior (perfusion factor 3 ± 1) spreads the source of the contrast, factor − 1, by ± 50 %. A 20 % bias is less than half of that.
- **0.03 °C** is the contrast limit of ST1 and LS1. It applies where the contrast is small, for example in a 30 °C room.

**A setting is acceptable at a position** if at least 90 % of the cohort cases pass (29 of 32), for pre-ulcers and ulcers separately. An average over both could hide opposite errors.

## Predictions

From the hand arithmetic. All concern the default basis; P1–P7 are at rest.

- **P1.** The flat patch's undisturbed interface is 0.5–1.5 °C warmer than the ring's (20 °C, standard silicone).
- **P2.** At the central case, the ring's pre-ulcer interface contrast is at least 20 % larger than the patch's, both as lesion minus no lesion.
- **P3.** At the central case, N1 is within 20 % of the ring for the pre-ulcer, at all three positions.
- **P4.** At the central case, N1 is still more than 20 % too large for the ulcer, in the liner and at the liner-socket interface.
- **P5.** For the pre-ulcer at the interface, tissue and sideways have opposite signs: tissue lowers the lumped contrast, sideways raises it.
- **P6.** For the ulcer at the liner-socket interface, sideways is the largest of the three lumped-model steps.
- **P7.** The ratio N1 / ring falls as the strip widens, for both lesions and at all three positions. The lumped contrast hardly depends on the width; the resolved one does.
- **P8.** N2 brings the central ulcer within 20 % at the liner-socket interface, but lowers the pre-ulcer's interface contrast to below the ring's.
- **P9.** N0 is not acceptable at the skin-liner interface.
- **P10.** With sensor_only, N1 and N2 each change the holdout accuracy by at most 0.03 against N0.

## Decision rules

**1. Reference**
- **R1.** The patch is within the acceptance limit of the ring at the central case, for both lesions and all three positions (both as lesion minus no lesion). LS1's comparison stands.
- **R2.** It is not. The flat patch is not a valid reference for lesion contrast, and LS1's P2 cannot be read as an error of the lumped model alone. LS1's size result, which used the patch, is marked for re-examination.

**2. Cause** of the lumped error (tissue, sideways, layers), for each lesion and position at the central case. The share of a step is its size divided by the summed sizes of the three.
- **C1.** One step has a share of at least 50 %, and does so in both orders where it has two. It is named the main cause.
- **C2.** No such step. The causes are reported as mixed.
- In either case, if two steps of opposite sign each have a share of at least 25 %, the lumped contrast is reported as **compensating**. A correction of one alone is then not recommended, even if it passes.

**3. Correction before the freeze**
- **F1.** N0 is acceptable at the interface and the liner. No correction. The range is documented.
- **F2.** N0 is not acceptable, but N1 or N2 is acceptable at all three positions on both bases, and decision 2 does not advise against it. The simpler one that qualifies (N1 before N2) is proposed as the default at the freeze.
- **F3.** Neither qualifies. A correction is needed but not available. The defaults stay, the size and range of the error go into `docs/limitations.md`, and the largest remaining cause becomes its own pre-registered item. Whether the freeze waits for it is the owner's decision.

LC1 itself changes no default. Under F2, the change is made separately, with its effect on the validation cases reported.

**4. Sensor studies**
- **S1.** Decision 3 is F1. The studies are not affected.
- **S2.** N0 is not acceptable, but N1 and N2 each change the holdout accuracy by at most 0.03 against N0, for both feature sets. The studies' accuracy results are robust to this error. They carry a note and are not re-run for it.
- **S3.** Some change is larger than 0.03. Z1, PL1, MA1 and LS1 are re-run once a corrected setting is available, each with its own amendment.

ST1's contrast limit is in °C, not in accuracy. LS1 already showed that its M2 for pre-ulcers passes or fails depending on the socket node (S1a: 0.066 °C shared, 0.027 °C split). ST1's contrast part is therefore marked for re-running unless decision 3 is F1.

Until any re-run, all decisions of Z1, PL1, ST1, MA1 and LS1 stay as they are. LS1's position and skin-temperature decisions stay "not taken", whatever LC1 finds.

**In every case** all predictions are reported, and no calibration target or ablation row changes.

## Guards

The run stops, and the difference is explained first, if any of these fails:

- **Exact solutions.** The ring without a lesion, and with a lesion around the whole limb, matches the exact layered cylinder within 0.001 °C. A smooth cos(nθ) source, n = 1–5, matches the exact Bessel solution within 0.5 %.
- **Flat limit.** With a skin radius of 2 m and the same strip and outer layers, the ring reproduces LS1's strip contrasts within 2 % or 0.001 °C.
- **Numerics.** Halving the grid spacing changes each contrast by less than 2 % or 0.001 °C. The heat balance closes within 0.1 %.
- **LS1 values.** The committed patch and lumped contrasts (N0 and N1) are reproduced to 10⁻⁶ relative.
- **Decomposition.** The five steps add up to N1 − patch within 10⁻⁹ °C.
- **Nothing else changes.** With the new option off, simulations and sensor readings are identical bit for bit. With it on, a healthy limb with equal regions changes by less than 0.001 °C.
- **Classification.** N0 at seeds 42–44 reproduces the committed Z2 values of Z1. No feature is missing.

A smoke run on fewer cases may check the code. If it happens, it is disclosed, with anything changed after it.

## Limitations known in advance

- **Earlier results were known.** The LS1 contrasts were used in the arithmetic. LS1 also gives sensor_only accuracy with the split node (0.514, against 0.518 for Z2 with the shared node in Z1), so P10 is partly known for N1. Its cohort medians suggested P9.
- **Steady state.** The cause and the acceptance are judged at steady state. The studies' features come from 35-minute sessions, in which the contrast may not follow the steady error. Only a time-dependent ring could show this.
- **The ring is a model too.** Its cross-section is round, with uniform layers and no bone, evaporation or axial conduction. It shares the lumped model's properties and perfusion, so agreement does not validate the contrast against people.
- **Full-length strips.** Real lesions are round or irregular. The ring cannot replace the patch for LS1's round lesions.
- **Sharp edges.** The lesion's properties change abruptly at its edge.
- **One correction is tested.** Failure of N2 does not show that no simple correction exists.

## Sources

No new external data are used. All inputs are those of the model, the cohort priors and LS1. The edge resistance is the standard fin solution, averaged over the sector.

## Notes before the run (2026-12-30)

Written after the code and before any registered case was read. The code was tried on a generic lesion, on the guards, and in a smoke run (4 subjects per condition, no result printed). No rule, limit, prediction or lumped setting has changed.

**Flat-limit guard: missed, and explained.** At a skin radius of 2 m the ring's contrasts are up to 2.4 % above LS1's patch; the guard allows 2 %. Two known effects add up:

| Interface contrast (°C) | Pre-ulcer | Ulcer |
|---|---|---|
| LS1 patch, 40 mm of muscle | 0.4452 | 0.3956 |
| Ring, skin radius 2 m | 0.4558 | 0.4042 |
| Patch, 100 mm of muscle | 0.4509 | 0.3998 |
| Ring, extrapolated to infinite radius (2 m and 4 m) | 0.4514 | 0.4002 |

- About 1 % is curvature that is still left at 2 m. It halves with every doubling of the radius.
- About 1 % is the patch: its fixed temperature under 40 mm of muscle keeps the skin slightly too warm.

Without both effects, ring and patch agree within 0.15 %. The script reports the registered guard as failed. It stops if ring and patch differ by more than 0.5 % without the two effects. The patch's own share is part of the *curvature* step.

**Uniform outer sectors (Rs, Rst).** The text above does not say how a uniform sector meets resolved tissue. With a uniform *temperature* in each sector, the tissue sees a step at the lesion's edge. The flux there has no finite limit, and the result moved by about 0.02 °C with every halving of the grid. The sectors therefore exchange a uniform *flux*, set by the mean tissue temperature under them, as a lumped node does. This converges, and it changes Rs only.

**N2 against the hand arithmetic.** The code gives 15–17 times (skin) and 21–23 times (liner) the present conductance; the hand arithmetic said about 14 and 19. The formula is as registered. The hand values used rounded decay lengths.

**Other choices left open above.** "41 mm" is LS1's median width, 41.35 mm. The cohort cases use 60 % humidity. The liner contrast is the layer mean in both ring and patch. F1 needs both bases, like F2. Decision 2 advises against N2 if sideways exchange is one of two compensating steps at any central case.

## Result (2026-12-30, provisional)

`scripts/lc1_lesion_contrast.py` → [`lc1_lesion_contrast.json`](../changes/metrics/lc1_lesion_contrast.json).

| Decision | Outcome |
|---|---|
| **1. Reference** | **R2.** The flat patch is not a valid reference for lesion contrast. |
| **2. Cause** | Pre-ulcer: **C2**, mixed and **compensating** at all three positions. Ulcer: **C1**, tissue at the interface, sideways exchange in the liner and at the liner-socket interface. |
| **3. Correction** | **F3.** No setting is acceptable. The defaults stay; a correction is needed but not available. |
| **4. Studies** | **S2.** The accuracy results of the sensor studies are robust to this error on the default basis. ST1's contrast part is marked for re-running. |

All ten predictions hold. The hand arithmetic and LS1's values were known beforehand, so this is weaker evidence than ten blind predictions; P10 was partly known for N1.

**Guards.** All pass except the flat limit as registered (2.4 % against 2 %), which was explained before the run; the check of that explanation passes. Largest error against the exact solutions 0.0005 °C; largest change on the finer grid 0.003 °C, within the 2 % limit in every case (2616 contrasts); LS1's values reproduced to 10⁻¹⁴.

### Size

Cohort cases within the limit (32 per cell; 29 needed), and the median ratio of lumped to resolved contrast:

| Default basis | N0 (default) | N1 (split socket) | N2 (split, edge formula) |
|---|---|---|---|
| Pre-ulcer, interface | 6 (0.75) | **32** (0.92) | 1 (0.71) |
| Pre-ulcer, liner | 1 (0.55) | **32** (0.96) | 1 (0.62) |
| Pre-ulcer, liner-socket | 1 (0.20) | **32** (0.98) | 2 (0.60) |
| Ulcer, interface | 21 (1.16) | 2 (0.67) | 18 (0.80) |
| Ulcer, liner | 4 (0.66) | 0 (1.42) | 28 (1.05) |
| Ulcer, liner-socket | 0 (0.29) | 1 (1.51) | 28 (1.04) |

| Sourced basis | N0 | N1 | N2 |
|---|---|---|---|
| Pre-ulcer, interface | 1 (0.52) | 1 (0.64) | 1 (0.50) |
| Pre-ulcer, liner | 1 (0.38) | 2 (0.67) | 1 (0.44) |
| Pre-ulcer, liner-socket | 1 (0.14) | 5 (0.68) | 1 (0.42) |
| Ulcer, interface | 2 (0.72) | 0 (0.37) | 0 (0.51) |
| Ulcer, liner | 17 (0.81) | 0 (1.76) | 15 (1.26) |
| Ulcer, liner-socket | 0 (0.36) | 0 (1.86) | 15 (1.26) |

- **The default model understates the pre-ulcer's contrast**: by about a quarter at the interface and nearly half in the liner. On the sourced basis it is about half and more than 60 %.
- **N1 passes every pre-ulcer case and almost no ulcer case.** N2 does nearly the opposite. No single setting serves both lesions.
- **The sourced basis is worse.** There the two regions share the fat as well as the muscle. That is a likely reason, but the steps were computed without fat, so it was not tested.
- **Width.** The resolved pre-ulcer interface contrast grows from 0.53 °C (23 mm) to 0.72 °C (71 mm). N1 stays at 0.59 °C.

### Cause

Central case (41 mm, standard silicone, 20 °C), °C:

| | Patch | Curvature | Mean | Ring | Tissue | Sideways | Layers | N1 |
|---|---|---|---|---|---|---|---|---|
| Pre-ulcer, interface | 0.445 | +0.261 | −0.060 | **0.646** | −0.122 | +0.106 | −0.041 | 0.589 |
| Pre-ulcer, liner | 0.385 | +0.219 | −0.056 | **0.548** | −0.107 | +0.110 | −0.035 | 0.516 |
| Pre-ulcer, liner-socket | 0.331 | +0.186 | −0.051 | **0.466** | −0.093 | +0.106 | −0.033 | 0.446 |
| Ulcer, interface | 0.396 | +0.227 | −0.031 | **0.592** | −0.130 | +0.003 | −0.032 | 0.434 |
| Ulcer, liner | −0.966 | +0.082 | −0.015 | **−0.899** | −0.099 | −0.243 | −0.021 | −1.263 |
| Ulcer, liner-socket | −0.810 | +0.074 | −0.007 | **−0.743** | −0.087 | −0.251 | −0.012 | −1.093 |

N1 is without evaporation here; evaporation changes it by less than 0.004 °C.

- **LS1's mismatch for the pre-ulcer came from the flat patch.** The patch gives 0.45 °C where the round limb gives 0.71 °C (both against no lesion). LS1's "33–36 % too large" is really 4–8 % too small.
- **N1's agreement for the pre-ulcer is two errors that cancel.** The shared muscle node lowers the contrast by about as much as the weak sideways exchange raises it. The agreement depends on the width and is lost with fat.
- **LS1's mismatch for the dressed ulcer is real.** In the liner and at the liner-socket interface it is mainly the weak sideways exchange. The edge formula removes it at the central case (N2 +3 to +4 %).
- **The edge formula alone makes the pre-ulcer worse** (−32 % at the interface), because the tissue error is no longer cancelled.
- The two orders of tissue and sideways agree within 0.004 °C at the central case. The decisions are also the same without variant Rs, the one that needed a definition before the run.

### Consequence

Mean subject + climate holdout accuracy, seeds 42–44:

| | N0 | N1 | N2 |
|---|---|---|---|
| sensor_only | 0.518 | 0.514 | 0.498 |
| liner_only | 0.569 | 0.584 | 0.579 |

The largest change of a mean is 0.020, within the limit of 0.03. **On the sourced basis (seed 42 only, for description), sensor_only falls by 0.044 with both N1 and N2** (0.539 to 0.495), which is beyond that limit. One seed does not decide it (seeds of one setting differ by up to 0.10), but S2 should not be read as covering the sourced basis. "Robust" also means only that three imperfect models agree. None of them has the resolved contrast.

### What follows

- **Remaining cause.** The shared tissue is the largest error at the interface for both lesions, and the only one without a candidate correction. It becomes its own pre-registered item. It should be tested together with the edge formula. The edge formula alone makes the pre-ulcer worse than N1. Removing only the tissue step would, from the table above, turn N1 from 4–8 % too small into 10–16 % too large; this was not run.
- **LS1's size result used the flat patch** and is marked for re-examination. The ring cannot replace it, because it holds full-length strips and not round lesions.
- **LS1's position and skin-temperature decisions stay "not taken".** All other decisions stay as they are until any re-run.
- **For the owner:** whether the physics freeze waits for the tissue correction.

# S1: splitting the fat node in two (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [F1](F1_perfused_fat_ring.md). With the exact perfused-annulus ring, the steady-state lumping offset found by [V1](V1_fat_lumping_error.md) is gone (0.004–0.016 °C). What remains is transient:
- the donning step in the first minutes, up to 0.71 °C;
- in a 10 °C room, a walking rise up to 0.10 °C too large. The worst walking error was 0.102 °C, which missed F1's 0.10 °C threshold by 0.002 °C.

Both come from representing 13.5 mm of slow, perfused fat with a single heat capacity. A second fat node halves the thickness each capacity spans.

## The change

`ThermalParameters.fat_nodes` takes 1 (the current node, default) or 2.

With 2, the fat ring is split at mid-thickness, r_mid = (r_m + r_f)/2, into an inner and an outer sub-ring:
- **Each sub-ring is modelled with the chosen `fat_ring_model`.** That is either the half-annulus resistances or the exact perfused T-network of F1, with its own shunt factor f and volume.
- **The two nodes are joined by the sum of the facing resistances:** the outer element of the inner ring plus the inner element of the outer ring.
  - The surface at r_mid holds no capacity.
  - In steady state the chained networks are therefore exact, because each sub-ring is exact as a two-port.
- **The muscle couples to the inner node and the skin to the outer node.** The skin coupling stays sectored, as before.
- **The heat capacity is split by volume:** each node carries its sub-ring's frustum.
- **The extra node is appended to the temperature block.** Every other index is unchanged. `SimulationResult.T_fat` stays the outer node, and `T_fat_inner` is added.

With `fat_nodes = 1` nothing changes.

## Checks (tests)

- `fat_nodes = 1` gives results identical to the current model.
- The energy identity holds with two fat nodes, for both ring models, in the localized and doffed combinations.
- In steady state, the chained perfused network reproduces the analytic face fluxes of the whole Bessel ring to 1e-9 relative. The split surface is not a material boundary, so the exact two-ports compose exactly.
- The ODE Jacobian stays cooperative, and the network decays monotonically to ambient with fat on.
- `fat_nodes` other than 1 or 2 raises an error.

## Comparison (as V1 and F1)

`scripts/lumping_error_report.py` adds two sets on the sourced configuration: the same 18 cases, grid and reference.
- **`sourced_perfused_split`**: perfused ring, 2 fat nodes. This is the set the decision rests on.
- **`sourced_split`**: half-annulus ring, 2 fat nodes. It is reported for context only.

**Predictions (`sourced_perfused_split`)**
- **P1.** The worst walking-response error is at most 0.05 °C (F1: 0.102).
- **P2.** The worst error after 10 min is at most 0.10 °C (F1: 0.191).
- **P3.** The worst overall error, the donning step, falls below F1's 0.71 °C, to at most 0.40 °C.
- **P4.** The steady-state interface error of the V1 diagnostic (23 °C and 10 °C, A1 off) stays at most 0.05 °C.

**Decision rules**

The verification bar for the fat node is F1's, unchanged: worst walking-response error at most 0.10 °C, and worst error after 10 min at most 0.20 °C. P1–P3 are tighter predictions about how much the split helps. They are reported, but they do not decide.

- **D1.** If `sourced_perfused_split` meets the F1 bar, the fat node is verified for these observables. Its defaults become `fat_ring_model = "perfused"` and `fat_nodes = 2`, and the current settings stay available as opt-in. The default model has no fat, so default results do not change. The sourced-configuration results (G4b, G4c, W1, the H2.3 recompute, Bayes set-ups C and D) are re-run as the next item.
- **D2.** Otherwise no default changes. The remaining error is characterised and reported. The fat node stays unverified at that bar, and the choice of fat representation for the re-runs goes to the owner with the numbers.

## Result (2026-12-14)

`scripts/lumping_error_report.py --steady --json docs/changes/metrics/s1_split_fat_node.json` runs all six sets and the steady-state diagnostic. The "sourced" and "sourced_perfused_ring" sets reproduce V1 and F1 exactly, including the steady-state diagnostic (−0.33/−0.69 °C and −0.004/−0.016 °C).

**Tests.** `tests/test_split_fat_node.py` has 26 tests, all passing:
- the chained sub-ring networks reproduce the whole ring's face flows and total perfusion heat to 1e-9 relative;
- with the perfused ring, the steady muscle and skin temperatures of one and two nodes agree to 1e-7 °C, for the bare limb and the worn prosthesis;
- the energy identity holds for both ring models, localized and doffed;
- the Jacobian stays cooperative, and the network decays monotonically to ambient;
- simulations run from all three starts;
- invalid `fat_nodes` raises an error.

**One limit of exactness, found while writing the tests.** The steady state is exact only for a uniform circumference. The two skin sectors share the fat nodes, which is not exact when the sectors differ: with the default localized zone, the sectors move by about 0.01 °C in opposite directions between one and two nodes. The one-node network makes the same approximation. The comparison here uses the 4-node (uniform) configuration, as V1 and F1 did.

| Set (18 cases) | Walking-response error (reference − lumped) | Max after 10 min | Max overall | Steady error, 23 / 10 °C |
|---|---|---|---|---|
| Sourced, half-annulus, 1 node (V1) | 0.008 to 0.138 °C | 0.739 °C | 0.739 °C | −0.33 / −0.69 °C |
| Sourced, perfused, 1 node (F1) | −0.102 to 0.035 °C | 0.191 °C | 0.710 °C | −0.004 / −0.016 °C |
| Sourced, half-annulus, 2 nodes (context) | −0.006 to 0.034 °C | 0.205 °C | 0.636 °C | −0.092 / −0.197 °C |
| **Sourced, perfused, 2 nodes** | **−0.029 to 0.005 °C** | **0.084 °C** | 0.726 °C | **−0.004 / −0.016 °C** |

**Predictions:** P1, P2 and P4 confirmed; P3 not confirmed.
- **P1 confirmed.** The worst walking-response error is 0.029 °C (limit 0.05).
- **P2 confirmed.** The worst error after 10 min is 0.084 °C (limit 0.10).
- **P3 not confirmed.** The worst overall error is 0.726 °C (limit 0.40), with TPE cushion liner on donning; it was 0.710 °C with one node.
- **P4 confirmed.** The steady-state errors are identical to the one-node perfused ring to 1e-13 °C, as the exactness requires.

**Why P3 failed: the donning error is not a fat error.** It lasts 1–2 min after donning. For example, TPE liner at 23 °C, interface error lumped − reference at 0, 0.5, 1, 1.5 and 2 min:
- perfused, 2 nodes: +0.30, +0.72, +0.46, +0.29, +0.19 °C;
- the P2.3 set without fat: +0.55, +0.53, +0.36, +0.23, +0.13 °C.

The P2.3 set without fat reaches 1.16 °C overall in the same comparison. The error is the step contact between the warm skin and the room-temperature liner, which one liner node cannot resolve. A second fat node cannot remove it. P3 rested on the F1 attribution of this error to the fat, and that attribution was wrong.

**Decision: D1, by the pre-registered rule.** The F1 bar is met: worst walking error 0.029 °C (bar 0.10) and worst error after 10 min 0.084 °C (bar 0.20).
- **New defaults:** `fat_ring_model = "perfused"` and `fat_nodes = 2`.
- **Kept as opt-in:** the previous settings, `"half_annulus"` and 1.
- The default model has no fat (`fat_thickness = 0`), so default results do not change.

## What it means

- **The fat node is verified against the resolved reference for these observables.** After the first 10 minutes, the lumped interface is within 0.08 °C of the resolved one, and the walking rise within 0.03 °C. That is at least six times smaller than the observation SDs (0.5–1.2 °C).
- **Both parts were needed.**
  - The perfused ring removes the steady-state offset; the split alone leaves up to 0.2 °C.
  - The split removes the transient error of a single fat capacity; the perfused ring alone leaves 0.10 °C on the walking rise.
- **What remains is the donning transient,** up to 0.73 °C for 1–2 minutes. It is a liner-contact lumping error that exists without fat. It matters only for observations in the first minutes after donning. It is reported as a known limit of the lumped liner.
- **The sourced-configuration results must now be re-run with the new defaults, as D1 requires.** These are G4b, G4c, W1, the H2.3 recompute, and Bayes set-ups C and D. Their committed metrics were produced with the single half-annulus node. To reproduce those, set `fat_ring_model = "half_annulus"` and `fat_nodes = 1`, or use the commit before S1.

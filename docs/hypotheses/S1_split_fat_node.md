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

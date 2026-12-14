# F1: an exact perfused-annulus conductance for the fat ring (pre-registration)

**Pre-registered 2026-12-14, before any run.** It follows [V1](V1_fat_lumping_error.md). V1 found that the single fat node leaves a level offset of up to 0.74 °C on the sourced configuration, with the lumped interface too cold. A diagnostic traced it to perfusion in the fat. Its penetration length (about 12.6 mm) is about the fat thickness, so the conduction-only half-annulus resistances are not exact. P2.3 met the same problem in the muscle core and solved it with the exact perfused-cylinder resistance.

## The fix

In steady state, a perfused annulus with uniform k, ω and q (inner radius r₁, outer r₂, length L) satisfies the Pennes equation:

  k (θ'' + θ'/r) − ωρ_b c_b θ = 0,  where θ = T − T∞ and T∞ = T_art + q/(ωρ_b c_b).

Its solution is θ = A I₀(mr) + B K₀(mr), with m = √(ωρ_b c_b / k). The fluxes at the two faces are linear in θ(r₁) and θ(r₂), so the ring is a reciprocal two-port, with admittance matrix Y from the Bessel solution.

**Why a T-network.** A T-network fits that two-port exactly in steady state with three positive elements:
- an inner resistance R_in;
- an outer resistance R_out;
- a shunt resistance R_s from the fat node to T∞.

They come from the impedance matrix Z = Y⁻¹: R_s = Z₁₂, R_in = Z₁₁ − Z₁₂ and R_out = Z₂₂ − Z₁₂.

**The rejected alternative.** A network whose node is the volume-mean temperature would need a negative muscle–skin conductance. That was checked numerically before this pre-registration, over fat 2–18 mm and perfusion_scale 0.3–2, and the conductance was negative in every case. It would break the cooperative network property that the decay-to-ambient test relies on, so it is rejected.

**Changes to the lumped fat node**
- R_in replaces the inner half-annulus resistance in the muscle–fat conductance (in series with the perfused core resistance, as before).
- R_out replaces the outer half-annulus resistance in the fat–skin conductances (sectored as before).
- The fat source becomes 1/R_s · (T∞ − T_f), split for the energy identity as:
  - metabolic heat q·V (the physical value);
  - perfusion heat 1/R_s · (T_art − T_f) + (f − 1)·q·V, where f = 1/(R_s ωρ_b c_b V) ≥ 1.

  In steady state this perfusion term equals the exact ωρ_b c_b ∫(T_art − T) dV.
- The node's heat capacity stays the full fat capacity.
- The node temperature is the T-network value. As ω → 0 it becomes the volume mean, and in general it is a weighted mean.

**Conduction limit.** As ω → 0, the network tends to a closed form: the node at the volume mean of the logarithmic profile, with f = 1. That form is used when m(r₂ − r₁) < 10⁻⁴.

**Option.** `fat_ring_model` takes `"perfused"` (the fix, proposed default for the fat node) or `"half_annulus"` (the V1 behaviour, kept as opt-in). The default model has no fat, so default results do not change.

## Checks (tests)

- The energy identity holds with the new fat terms, for all localized and doffed combinations.
- In steady state, the T-network reproduces the analytic face fluxes and the total perfusion heat of the Bessel solution to 1e-9 relative.
- The conduction limit is continuous: the network at m(r₂ − r₁) = 10⁻³ is within 0.1 % of the closed form.
- All three elements are positive over fat 1–25 mm and perfusion_scale 0.1–3.
- The decay-to-ambient and steady-state-limit tests pass with fat on.

## Comparison (as V1)

`scripts/lumping_error_report.py` runs the sourced set of V1 again: 18 cases, the same configuration and grid, with `fat_ring_model = "perfused"`.

**Predictions**
- **P1.** The worst error after 10 min falls from 0.74 °C to at most 0.20 °C.
- **P2.** The worst walking-response error is at most 0.10 °C (V1: 0.14).
- **P3.** The steady-state interface error of the V1 diagnostic (23 °C and 10 °C, A1 off) is at most 0.05 °C.

**Decision rules**
- **D1.** If P1 and P2 hold, the fix verifies the fat node for these observables. `"perfused"` becomes the fat node's default, with `"half_annulus"` kept as opt-in. The sourced-configuration results (G4b, G4c, W1, the H2.3 recompute, Bayes set-ups C and D) are then re-run as the next item.
- **D2.** Otherwise the fat node stays unverified. The remaining error is characterised, and splitting the node is considered next. No default changes.

## Result (2026-12-14)

`scripts/lumping_error_report.py --json docs/changes/metrics/f1_fat_ring.json` runs four sets. The "sourced" set reproduces V1 exactly.

**Tests.** `tests/test_fat_node.py` has 34 tests, all passing:
- the T-network reproduces the analytic Bessel face fluxes and total perfusion heat to 1e-9 relative;
- the conduction limit is continuous to 1e-3;
- all elements are positive over fat 1–25 mm and perfusion_scale 0.1–3;
- the ODE Jacobian stays cooperative;
- the energy identity holds for both ring models;
- with fat on, the network decays monotonically to ambient and a 24 h integration ends at the algebraic steady state.

| Set (18 cases) | Walking-response error (reference − lumped) | Max after 10 min | Max overall |
|---|---|---|---|
| Sourced, half-annulus ring (V1) | 0.01 to 0.14 °C | 0.74 °C | 0.74 °C |
| **Sourced, perfused ring (F1)** | **−0.10 to 0.04 °C** | **0.19 °C** | 0.71 °C (donning, first minutes) |

Steady-state interface error from the V1 diagnostic (A1 off, grid scale 4): at 23 °C it falls from −0.33 °C to −0.004 °C, and at 10 °C from −0.69 °C to −0.016 °C.

**Predictions:** P1 and P3 confirmed; P2 not confirmed, by 0.002 °C.
- **P1 confirmed.** The worst error after 10 min is 0.191 °C (limit 0.20).
- **P2 not confirmed.** The worst walking-response error is 0.102 °C (limit 0.10). In the 10 °C cases the lumped walking rise is now 0.05–0.10 °C too large. V1's error had the other sign.
- **P3 confirmed.** The steady-state errors are 0.004 and 0.016 °C.

**Decision: D2, by the pre-registered rule.** D1 required both P1 and P2, and P2 missed by 0.002 °C. `fat_ring_model` therefore stays `"half_annulus"` by default, and `"perfused"` is available as an opt-in. No default changes.

## What it means

- **The steady-state cause found by V1 is removed.** The steady-state offset falls 43- to 77-fold. Every remaining error after 10 min is at most 0.19 °C, smaller than any observation SD (0.5–1.2 °C).
- **What remains is transient.** It is the donning step in the first minutes (up to 0.71 °C), and in a 10 °C room a walking rise up to 0.10 °C too large. Both come from representing 13.5 mm of slow, perfused fat with one heat capacity. Splitting the node is the remaining option for these.
- **The threshold miss is reported, not overridden.** The perfused ring is better than the default by every measure here: walking error 0.10 against 0.14 °C, error after 10 min 0.19 against 0.74 °C, steady error 0.016 against 0.69 °C. But the pre-registered rule was not met, and changing the threshold after the result would defeat the pre-registration. Whether to adopt the perfused ring as the fat node's default is the owner's decision. That decision, or a split fat node, comes before the sourced-configuration results (G4b–W1, Bayes C and D) are re-run.

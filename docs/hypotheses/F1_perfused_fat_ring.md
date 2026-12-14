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

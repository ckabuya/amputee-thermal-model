# A1: arterial inflow that cools with time in a cold room (pre-registration)

**Pre-registered 2026-12-13 (commit 1cb7500, 23:55), before any implementation or run.** The date first read 2026-12-14 in error and was corrected in the result commit. It follows [PW1](PW1_post_walk_heat_budget.md). That diagnostic found that the model limb cannot cool after the walk at 10 °C (at most 0.55 °C, measured 1.5–1.8), so the liner shape misfit and G2 are the same gap. It also noted that the model's resting arterial inflow is a fixed 35 °C in every room.

## Evidence

Bazett et al. 1948, "Temperature changes in blood flowing in arteries and veins in man", J Appl Physiol 1:3–19. Direct needle-thermocouple measurements in the arm, with subjects lightly clad and seated (Table I, checked against the page image):

| Room | Exposure | Brachial artery (upper arm) | Radial artery (forearm) |
|---|---|---|---|
| 22 °C | 30–105 min | 36.3–37.1 °C | 35.5–36.2 °C |
| 13–13.6 °C | 45–55 min | 35.5–35.8 °C | 29.1–30.5 °C; **34.2–34.3 with the hand warmed** |
| 7–11.5 °C | 90 min | 33.9 °C | 25.4 °C |
| 9–10 °C | 20–56 min | — | 28.1–28.7 °C |

- Vessel temperatures "are lower the colder the environment and the longer the time of exposure to such cold conditions".
- The authors attribute the cooling to heat exchange with the adjacent venae comitantes.
- Faster flow reduces the cooling. The model already represents this through `arterial_flow_exponent`.
- Experiment 12: the brachial artery was still falling slowly after 80 min in a 13.3 °C room (34.7 → 34.0 °C in 20 min).

**Transfer to the residual limb.** The residual limb sits inside an insulating socket, like the "hand warmed" cases. Its venous return is therefore warm, and its inflow should resemble the proximal (brachial) or hand-warmed radial values, not the cold-hand radial values. From warm to cold rooms, the drop in inflow is:
- 0.5–3.2 °C at the brachial artery;
- 1.2–2.0 °C at the hand-warmed radial artery.

For a 13 K drop in room temperature (23 → 10 °C) that is **1–3 °C**, so the drop per kelvin is **k = 0.08–0.23 °C/K, central 0.15**. The time course is tens of minutes. The radial was already low at 20 min, and the brachial was still falling after 80 min. **τ = 15–45 min, central 30.**

## Change (opt-in, off by default)

- The resting arterial inflow moves from its pre-session value `t_arterial` towards
  `t_arterial − k·(T_pre − T_room)` with time constant τ:

  T_a0(t) = t_arterial − k·(T_pre − T_room)·(1 − e^(−t/τ))

- New parameters: `arterial_cold_coeff` (k, default 0 = off) and `arterial_cold_tau_s` (τ, default 1800 s).
- T_pre is `pre_ambient_c`. When it is unset, T_pre = T_room and there is no change. In the calibration set, only the Mathur sessions have a pre-session room. At 10 °C the shift is −k·13 K (cooler); at 25 °C it is +k·2 K (slightly warmer).
- The flow dependence is unchanged: T_art = t_core − (t_core − T_a0(t))/F^n.
- The initial state (t = 0) uses `t_arterial`, as now.

## Scenarios

Warm start (23 °C). perfusion_scale and hyperemia_factor are refitted. The liner sensor is read at the liner–socket interface.

- Baseline (k = 0).
- **Central:** k = 0.15, τ = 30 min.
- **Grid:** k ∈ {0.08, 0.23} × τ ∈ {15, 45} min.
- LOSO for the central case.

## Predictions

- **P1.** At the central setting, the Mathur 10 °C skin recovery change moves towards the measured value (−1.69, mean of the two subjects) by 0.2–0.8 °C, from −0.39 °C. It does not close the gap: |z| falls from 2.61 to between 1.8 and 2.4.
- **P2.** The 10 °C post-walk liner change becomes 0.2–0.8 °C more negative than the baseline (+0.49), so the post-walk rise shrinks or reverses.
- **P3.** The 25 °C session changes by less than 0.2 °C in every Mathur observable, because the shift there is only +k·2 K.
- **P4.** Klute, Peery and Ghoseiri change only through the refit, by less than 0.3 in |z|.

## Criteria for proposing it as a default mechanism (central setting, all required)

- **C1.** The |z| of the Mathur 10 °C recovery (G2) improves by at least 0.5.
- **C2.** χ²/dof and LOSO Σz² are no more than 10 % worse than the baseline (1.50 and 17.4).
- **C3.** No observation's |z| increases by more than 0.5.

If they pass, the result is a proposal, and the owner decides on a change of default. If they fail, the grid shows whether any setting within the sourced ranges passes. That would be reported but not adopted, because choosing the best grid point would be tuning.

## Result (2026-12-14)

`scripts/a1_arterial_inflow_cold.py` writes `docs/changes/metrics/a1_arterial_inflow_cold.json`. Warm start, two-parameter refit.

| Setting | χ²/dof | LOSO Σz² | G2: Mathur 10 °C recovery (meas −1.69) | G2 \|z\| | Liner post-walk change 10 °C (meas −1.23) |
|---|---|---|---|---|---|
| Baseline (k 0) | 1.50 | 17.4 | −0.39 | 2.61 | +0.49 |
| **Central (k 0.15, τ 30 min)** | **1.38** | **17.4** | −0.49 | 2.40 | +0.44 |
| k 0.08, τ 15 min | 1.41 | | −0.46 | 2.46 | +0.46 |
| k 0.08, τ 45 min | 1.45 | | −0.43 | 2.53 | +0.47 |
| k 0.23, τ 15 min | 1.25 | | −0.61 | 2.15 | +0.38 |
| k 0.23, τ 45 min | 1.36 | | −0.51 | 2.36 | +0.43 |

In every fit perfusion_scale stays at or just above its lower bound (0.30–0.31). At the central setting no other observation's |z| changes by more than 0.03.

**Predictions:**

- **P1 not confirmed.** The recovery change moves 0.10 °C towards the measurement (predicted 0.2–0.8). |z| 2.40 lies at the edge of the predicted 1.8–2.4.
- **P2 not confirmed.** The post-walk liner change moves by −0.05 °C (predicted −0.2 to −0.8).
- **P3 confirmed.** Every 25 °C observable changes by at most 0.02 °C.
- **P4 confirmed.** Klute, Peery and Ghoseiri change by at most 0.03 in |z|.

**Criteria (central):**

- **C1 failed.** G2 |z| improves by 0.21, against 0.5 required.
- **C2 passed.** χ²/dof 1.38 against 1.50; LOSO unchanged at 17.4.
- **C3 passed.**

No grid setting passes C1 either; the best, k 0.23 with τ 15 min, improves |z| by 0.46. **Not adopted.** It stays an opt-in mechanism (`arterial_cold_coeff`, default 0).

## Exploratory, not pre-registered: the perfusion bound mutes the mechanism

With the parameters held fixed (no refit), the 10 °C skin recovery change for the k = 0 / central / (k 0.23, τ 15 min) settings is:

| perfusion_scale, hyperemia_factor | k 0 | Central | k 0.23, τ 15 min |
|---|---|---|---|
| 0.3, 7.44 (the warm-start fit) | −0.39 | −0.49 | −0.60 |
| 0.6, 5.0 | −0.50 | −0.68 | −0.89 |
| 1.0, 4.0 (defaults) | −0.59 | −0.85 | −1.15 |

At the default perfusion, the same sourced inflow change has two to three times the effect it has at the fitted bound. It still does not reach −1.69.

## What it means

- **Bazett's cold-room arterial inflow is physical, but in this model it is too weak to explain G2.** Within the sourced range it moves the post-walk cooling by 0.1–0.2 °C. It improves the overall fit slightly (χ²/dof −8 % at the central setting) without harming any study.
- **The limiting factor is again the resting perfusion bound.** The fit holds resting perfusion at 0.3 (pushed by the Ghoseiri bare limb, G4). That leaves the limb only weakly coupled to its blood, so any change in blood temperature barely reaches the skin. G2 and G4 pull resting perfusion in opposite directions. That conflict, not a missing outer or arterial process, is now the main structural question for the Mathur and Ghoseiri gaps.

## Source audit (2026-12-14)

Table I and Experiment 12 were re-read against the page images (pp. 6–7, 10). The quotations and the Experiment 12 values are correct. Three corrections:

- **Room temperature.** The coldest brachial row is at **7.2–11.9 °C**, not 7–11.5 °C.
- **Rows omitted.** The evidence table is a selection. Table I also has radial values of 28.9 °C (4 °C, 35 min), 25.1 °C (6 °C, 51 min) and 21.5–22.2 °C (9 °C, 95–103 min), all without brachial values. They concern the cold hand and do not change the transfer, which uses the brachial and the hand-warmed radial values.
- **Per-kelvin derivation.** The drops were divided by Mathur's 13 K room change rather than by Bazett's own room changes (8.4–14.8 K). Paired within subject, Table I gives:
  - 0.09 °C/K (subject D, brachial, 22.0 → 13.0 °C);
  - 0.13 °C/K (subject D, hand-warmed radial);
  - 0.26 °C/K (subject B, brachial, 22.0 → 7.2–11.9 °C at the midpoint; 0.22–0.32 over that room range).

  The central value (mean 0.16) is essentially the 0.15 used, but the **upper end is about 0.26, not 0.23**. The grid's top corner (k 0.23, τ 15 min, |z| improvement 0.46) therefore does not cover the whole sourced range.

The pre-registered decision was made at the central setting, which is unchanged, so A1 stays not adopted. The grid is not re-run, because changing it after seeing the result would be post hoc. A re-test of A1 should use 0.09–0.26 and, after R1, sourced resting perfusion. The ledger row is corrected.

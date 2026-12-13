# A1: arterial inflow that cools with time in a cold room (pre-registration)

**Pre-registered 2026-12-14, before any implementation or run.** It follows [PW1](PW1_post_walk_heat_budget.md). That diagnostic found that the model limb cannot cool after the walk at 10 °C (at most 0.55 °C, measured 1.5–1.8), so the liner shape misfit and G2 are the same gap. It also noted that the model's resting arterial inflow is a fixed 35 °C in every room.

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

## Result

To be added after the run.

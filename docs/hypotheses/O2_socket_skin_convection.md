# O2: separate convection coefficients for the socket and the exposed skin (pre-registration)

**Pre-registered 2026-12-13, before any run.** It follows [O1](O1_outer_convection.md).

## Why

In O1 the sourced still-air coefficient (`h_base` = 3.4 W/m²K) halved the Mathur 10 °C liner misfit (3.04 → 1.77 °C) but was not proposed as default. Under the warm start, the per-observation z-scores at `h_base` 6 and 3.4 (from `docs/changes/metrics/o1_outer_convection.json`) show the cause:

| Observation | z at 6.0 | z at 3.4 |
|---|---|---|
| Ghoseiri bare limb | +1.12 | **+2.03** |
| Klute end of initial rest | −1.07 | −0.76 |
| Peery initial-rest change | +0.24 | +0.03 |
| Mathur 10 °C walk change | −0.40 | −0.20 |
| other six | change ≤ 0.14 | |

Almost all of O1's loss in χ²/dof came from one observation: the Ghoseiri bare limb, where the coefficient acts on exposed skin and not on a socket. The model uses one coefficient (`h_base`) for two different surfaces:
- a hard socket in the Mathur chamber, which had zero wind velocity (Mathur et al. 2016);
- bare skin in a room where Ghoseiri et al. 2021 report no air speed.

## Change (opt-in, off by default)

New parameter `h_socket_base` (W/m²K, default `None`, meaning use `h_base`). It sets the convection coefficient at rest for the socket outer surface only. It is scaled by `h_walk_scale` while walking, as `h_base` is. Exposed skin, and the liner's inner face when doffed, keep `h_base`. Radiation is unchanged.

Places that use it: the socket-to-ambient loss in the ODE (`ambient_heat_loss`, including the doffed socket), the linearised network (`analysis._ambient_conductance`) and the socket surface in the layer time-constant analysis. Legacy doffed mode (`legacy_doffed`) is left unchanged. The vapour escape conductance stays on `h_base`.

## Scenario (values fixed before the run)

- `h_socket_base` = **3.4** (de Dear et al. 1997, standing manikin in still air; Churchill–Chu for a vertical 0.14 m surface gives 3.3–4.6, see O1).
- `h_base` (skin) stays at the default **6.0**. This value is **not sourced**. With the de Dear forced-convection relation already in the ledger (h_c = 10.3 v^0.6), 6 W/m²K corresponds to an air speed of about 0.4 m/s. That is a higher air speed than a still room, so the skin value remains an open question. It is not tuned here.
- Warm start (23 °C, G3) is the primary case, and the equilibrium start is reported too. perfusion_scale and hyperemia_factor are refitted, and LOSO is run for the warm start. The liner sensor is compared at the liner–socket interface.

## Predictions (warm start)

- **P1.** The 10 °C liner sensor RMSE is between 1.6 and 2.0 °C, close to O1's 1.77. The Mathur sessions never expose the skin, so the skin coefficient does not affect them.
- **P2.** The Ghoseiri bare limb returns to within 0.25 °C of the `h_base` = 6 value (28.63 °C), so |z| ≤ 1.4.
- **P3.** χ²/dof is below 1.39 and LOSO Σz² is below 15.8 (the `h_base` = 6 values). The socket-side gains seen in O1 (Klute rest, Peery rest) are kept, and the Ghoseiri loss is removed.

## Criteria for proposing `h_socket_base` = 3.4 as default (all required)

- **C1.** The 10 °C liner sensor RMSE (warm start) improves by at least 0.5 °C compared with 3.04.
- **C2.** χ²/dof and LOSO Σz² (warm start) are no more than 10 % worse than 1.39 and 15.8.
- **C3.** No observation's |z| increases by more than 0.5 (warm start, compared with `h_base` = 6).
- **C4.** With the equilibrium start (the current default), χ²/dof is no more than 10 % worse than 3.22.

If all four pass, the result is a proposal. Changing the default is the owner's decision, because it moves every reference output.

## Result

To be added after the run.

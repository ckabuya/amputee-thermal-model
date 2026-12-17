# SK1: prosthetic socks over the liner in the Klute 2014 session (pre-registration)

**Pre-registered 2026-12-17, before any run.** It follows [W1](W1_walking_heat_path.md), whose re-run after S1 ([RS1](RS1_sourced_rerun.md)) left G1 unexplained by the tissue and interface physics in the model. It names socks over the liner as one of the open explanations on the observation and prosthesis side.

**The gap (G1).** Klute et al. (2014) measured a 30-min walking rise of +3.1 °C (95 % CI 2.4–3.8) at the skin under the liner. The sourced basis gives +1.01 °C (z −2.30; χ² 22.97; `docs/changes/metrics/rerun_s1/w1_walking_heat_path.json`, cell E 1, q 0).

**The candidate.** Eight of Klute's nine participants wore prosthetic socks (Knit-Rite) over the liner, between the liner and the socket (Table 1, p. 3064, read from the page image):

| Participant | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| Sock ply | 6 | 5 | 3 | 3 | none | 3 | 1 | 10 | 1 |

The model has no sock. A sock is a thin textile layer in series between the liner and the socket. It adds a thermal resistance per unit area R'' = t / k (thickness over conductivity) to the outward heat path from the skin.

**Mechanism in the code.** The existing parameter `interface_gap_resistance` (m²K/W) adds R'' in series between the liner and socket nodes, in both the lumped model and the finite-volume reference (`validation/reference_fd.py`). No model code changes. The sock's heat capacity is neglected: at most 3 mm of textile against a 6 mm silicone liner and a socket.

**Why it is not already ruled out.** SA1 found `interface_gap_resistance` fixable (S_T < 0.05 for every output). It used 0–0.01 m²K/W, an air gap of up to about 0.25 mm. Sourced socks reach about 0.115 m²K/W, more than ten times that range.

## Sources

**Thickness under walking stance phase loading (about 100 kPa with in-plane stretch).** Knit-Rite socks, the brand Klute's participants wore.

| Set | 1-ply | 3-ply | 5-ply | Source |
|---|---|---|---|---|
| Used (participants' own socks; central) | 0.5 ± 0.2 mm | 0.9 ± 0.3 mm | 1.2 ± 0.3 mm | Cagle et al. 2016, doi:10.1177/0309364614568412 (used socks, mean age 8–15 months) |
| New, thick (single material: cotton, wool) | 0.7 mm | 1.2 mm | 1.5 mm | Sanders et al. 2012, doi:10.1177/0309364611431290 |
| New, thin (blends with Lycra Spandex) | 0.4 mm | 0.7 mm | 0.8 mm | Sanders et al. 2012 |

- **6- and 10-ply.** These are taken as stacks: 6 = 5 + 1 and 10 = 5 + 5. Stacked socks sum in thickness (Cagle et al. 2014, doi:10.1177/0309364613506915), and one sock of ply P is typically thinner than a stack of total ply P (same source). Stacking therefore overstates these two participants, which is the generous direction.
- **Sock material and age.** Klute does not report either. The three sets span it.

**Conductivity k of a compressed knit.**

| Level | k (W/mK) | Source |
|---|---|---|
| Floor (generous) | 0.026 | Still air at 300 K (Incropera et al., 7th ed., Table A.4). A dry textile, being fibre plus trapped air, cannot conduct less than still air. |
| Central | 0.06 | Cotton, 300 K, 80 kg/m³ (Incropera et al., 7th ed., Table A.3, p. 993, read from the page image) |
| Upper | 0.10 | The top of the range for conventional textile fibres, "around 0.033 to 0.10 W m K" (Vasile et al. 2023, doi:10.3390/ma16052028) |

- **Klute 2007 (doi:10.1080/03093640601042554)** measured liners and sockets but not socks. It notes that the trapped air in socks "may significantly influence the measured thermal conductivity", depending on load.
- **Compression** removes trapped air, which raises k. The floor is therefore generous twice over: thickest set, least conductive.

**Resistance per participant.** R''_i = t_i / k, with 0 for participant 5.

| Set | k 0.026 (mean / max) | k 0.06 | k 0.10 |
|---|---|---|---|
| New, thin (mean t 0.72 mm) | 0.028 / 0.062 | 0.012 / 0.027 | 0.007 / 0.016 |
| Used (mean t 1.00 mm) | 0.039 / 0.092 | **0.017 / 0.040 (central)** | 0.010 / 0.024 |
| New, thick (mean t 1.30 mm) | **0.050 / 0.115 (sock corner)** | 0.022 / 0.050 | 0.013 / 0.030 |

All values in m²K/W.

## Configuration

- **Basis.** The sourced basis exactly as in the W1 re-run cell E 1, q 0:
  - Sherk 2010 composition at a 45 mm outer radius;
  - 2.5 mm skin with dermis heat 1827 W/m³;
  - perfusion 0.7; A1 central;
  - warm Mathur start (23 °C);
  - the verified two-node perfused fat ring (code defaults);
  - only `hyperemia_factor` refitted (1–8).
- **Socks apply to the Klute study only.** The other studies are left as they are:
  - Peery 2005 lists socks for some subjects but no ply.
  - Mathur's thesis does not report socks.
  - Ghoseiri is a bare limb.
- **The Klute observations** (end of rest, walking rise, recovery change) are averaged over the nine participants, each simulated with their own R''_i. The cohort mean is what Klute reports. The Klute liner stays the model's standard silicone liner for every participant: Table 1's liners are a separate question, outside SK1.
- **Grid.**
  - 3 thickness sets × 3 conductivities = 9 cells, plus the no-sock baseline.
  - **Two joint cells with W1's sourced walking heat path:**
    - J1: used socks at k 0.06 with E 1.4 and q 20 W/m², the sourced central of both;
    - J2: the sock corner with E 3.9 and q 55 W/m², the generous end of everything.
  - LOSO is run for the sock corner and for J2.
- **Lumping check.** At the largest single resistance (0.115 m²K/W), the lumped Klute walking change is compared with the finite-volume reference: same protocol, sourced geometry, 23 °C, donning start (`lumping_error_report.py` setup, grid scale 2).

## Predictions

- **P1.** The central cell (used, k 0.06) changes the Klute walking rise by less than 0.3 °C.
- **P2.** At the sock corner (thick, k 0.026), the Klute walking rise stays below 2.0 °C, so |z| > 1 remains.
- **P3.** In every cell with socks, the sock raises Klute's end-of-rest temperature by more than it raises the walking rise. The sock acts mainly on the level, not on the change.
- **P4.** J2 reaches Klute |z| ≤ 1 (walking rise ≥ 2.19 °C); the W1 corner alone gave 2.04 °C.

## Decision rules

These rules apply to the Klute walking rise (z against SD 0.911 °C, from the reported 95 % CI).

- **D1.** The central cell reaches |z| ≤ 1. The socks Klute's participants wore then explain G1 within sources.
  - The owner decides whether the Klute study model includes the socks, as an opt-in study condition like the Mathur prosthesis per subject.
  - No model default changes.
- **D2.** The sock corner leaves |z| > 1. Socks alone are then ruled out as the explanation of G1 within sourced ranges.
  - The gap register records socks as bounded.
  - No change.
- **D3.** Otherwise, the corner reaches |z| ≤ 1 but the central cell does not. Socks then close G1 only at the insulating extreme.
  - The deciding measurement is the in-situ thermal resistance of a worn sock under socket pressure.
  - No change.

**Joint cells, reported alongside D1–D3.**
- **J1 reaches |z| ≤ 1:** G1 is within reach of the sourced central mechanisms together.
- **Only J2 reaches |z| ≤ 1:** G1 is within reach only with every in-model mechanism at its generous end.
- **Neither reaches it:** G1 is recorded as unexplained by every in-model mechanism, which points to the observation itself (sensor contact, start state).

**Guards.**
- If the lumping check differs by more than 0.1 °C in the walking change, the decision is suspended until that is understood.
- χ², LOSO and every other observation are reported for every cell. A sock that helps Klute but worsens end of rest beyond |z| 1 is reported as such.
- Nothing is adopted by this pre-registration.

## Result (2026-12-17)

Run with `scripts/sk1_sock_layer.py` on the pre-registration commit's configuration. Metrics: `docs/changes/metrics/sk1_sock_layer.json`. The no-sock cell reproduces the W1 re-run (χ² 22.97, Klute walking rise +1.005 °C).

| Cell | R'' mean (m²K/W) | χ² | Klute end of rest, z | Klute walking rise, z | Klute recovery, z |
|---|---|---|---|---|---|
| No sock | 0 | 22.97 | 31.25, +0.17 | +1.01, −2.30 | −0.27, +1.39 |
| Thin, k 0.10 | 0.007 | 22.65 | 31.35, +0.23 | +1.05, −2.26 | −0.29, +1.34 |
| Used, k 0.06 (**central**) | 0.017 | 22.33 | 31.46, +0.31 | +1.09, −2.21 | −0.31, +1.29 |
| Thick, k 0.06 | 0.022 | 22.20 | 31.52, +0.35 | +1.11, −2.18 | −0.32, +1.26 |
| Used, k 0.026 | 0.039 | 21.86 | 31.68, +0.46 | +1.17, −2.12 | −0.35, +1.21 |
| Thick, k 0.026 (**sock corner**) | 0.050 | 21.70 | 31.79, +0.52 | +1.21, −2.08 | −0.37, +1.17 |
| J1: central + E 1.4, q 20 | 0.017 | 14.06 | 31.46, +0.31 | +1.77, −1.46 | −0.93, −0.06 |
| J2: corner + E 3.9, q 55 | 0.050 | 15.73 | 31.79, +0.52 | +2.26, −0.93 | −1.48, −1.27 |

The remaining three cells (thin at k 0.026 and 0.06, used at k 0.10) fall between their neighbours; all nine are in the JSON.

- **Hyperaemia.** The refitted muscle hyperaemia is 8 (upper bound) in every sock cell and in J1. In J2 it is 1 (lower bound): no muscle hyperaemia during walking at all.
- **LOSO.** Sock corner 21.7; J2 15.7. Each equals its in-sample χ², because the fitted hyperaemia sits at the same bound in every fold, so each held-out prediction is the full-fit prediction.
- **Lumping check** (single resistance 0.115 m²K/W, 23 °C, donning start):
  - walking change lumped +1.375 °C, reference +1.373 °C, error +0.002 °C;
  - no sock: error +0.002 °C;
  - largest interface error after 10 min: 0.023 °C.

  **The guard passes.**

**Predictions.**
- **P1 confirmed.** Central cell: +0.09 °C.
- **P2 confirmed.** Corner: +1.21 °C.
- **P3 confirmed.** In every sock cell the end-of-rest level rises more than the walking rise: at the corner, +0.54 against +0.20 °C.
- **P4 confirmed.** J2: +2.26 °C, z −0.93.

**Decision: D2.** At the sock corner the Klute walking rise is +1.21 °C (z −2.08), so |z| > 1.
- Socks over the liner are **ruled out as the explanation of G1** within sourced ranges.
- The documented socks lift the resting level and the walking rise in the right direction, and χ² improves slightly (22.97 → 22.33 central). But they close at most 0.20 °C of a 2.1 °C gap.
- No change.

**Joint cells: J2 only.** G1 comes within reach (|z| ≤ 1) only with every in-model mechanism at its generous end at once:
- socks at the still-air floor;
- exercise skin perfusion at the post-occlusive ceiling;
- friction at peak shear;
- muscle hyperaemia fitted down to none.

J2 also moves the Klute recovery past the measurement (−1.48 against −0.9 °C, z −1.27). J1, the sourced central of the same mechanisms, reaches +1.77 °C (z −1.46).

## What it means

- **What the sock does.** It is a series resistance outside the liner. It raises the interface level more than it amplifies the walking change, as the steady-state divider between the core and the room predicts.
- **The cohort's resistance is small.** At most 0.05 m²K/W on average. From the skin surface to the room the model has about 0.13 m²K/W at rest: the liner, the socket, and the outer surface with still-air convection and linearised radiation, most of it at the outer surface. So the sock cannot triple the walking rise.
- **G1 stays unexplained by the physics in the model.** Socks join friction, exercise skin perfusion and the fat layer as bounded candidates. The remaining explanations are on the observation side:
  - sensor contact (Bach et al. 2026);
  - Klute's start state;
  - regional sampling (16 sites against one circumferential mean).
- **The deciding measurement** is a skin-interface temperature under the liner during walking with a documented start state. It needs a sensor whose own thermal effect is known. Skin perfusion during walking and liner–socket slip remain the deciding measurements for the walking heat path.

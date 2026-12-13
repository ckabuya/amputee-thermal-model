# Prosthesis time-constant check against Mathur's bench measurements (pre-registration)

**Pre-registered 2026-12-13, before any run.** It follows the [G3 correction](G3_warm_start.md#correction-liner-sensor-location): at the liner sensor, the model prosthesis cools about twice as fast as measured in the 10 °C chamber. Model code is unchanged by this check.

## Question

Are the model's liner and socket material properties consistent with independent bench measurements on the same materials? The densities and specific heats in the ledger are **assumed** ("to source"); only the conductivities are sourced (Klute et al. 2007).

## Data: Mathur PhD thesis, University of Strathclyde 2016, chapter 4

- **Set-up.** A 100 × 100 mm sample at room temperature (22 °C) is placed on a flat heater (heating tape between aluminium sheets, PID-controlled) at a source temperature T1. A thermocouple measures the top surface (for a liner–socket stack: the top of the socket).
- **Definition of τ.** The time for the top surface to reach 63.2 % of its final rise.
- **Repeats.** Six source temperatures (30–40 °C) per stack.
- **Measurements:**

| Stack (thesis table) | τ (min) | Steady top surface (°C) at source 30 / 32 / 34 / 36 / 38 / 40 °C |
|---|---|---|
| Technogel polyurethane 6 mm (4.2) | 2.7–2.9 | 27.5 / 29.3 / 29.7 / 30.0 / 32.4 / 32.6 |
| Technogel 6 mm + thermoset socket 4 mm (4.3) | 5.2–5.7 | 27.9 / 28.6 / 30.5 / 32.5 / 32.2 / 34.1 |
| Pe-lite foam 5 mm (4.4) | 1.5–1.7 | 25.8 / 26.9 / 28.0 / 28.6 / 29.4 / 30.5 |
| Pe-lite 5 mm + thermoplastic socket 4.7 mm (4.5) | 6.6–6.7 | 25.7 / 26.1 / 26.7 / 27.7 / 28.3 / 29.4 |

The two stacks are the prostheses of Mathur subjects 1 and 2.

## Method

- **Recreate the bench test** with the ledger properties of the model. Technogel is `polyurethane_gel` at 6 mm; Pe-lite is `pelite_foam_fabric` at 5 mm; both sockets use the ledger socket material at their own thickness.
- **Resolved 1-D conduction** (finite differences, 40 cells per layer) with:
  - the bottom held at the source temperature;
  - the top losing heat to 22 °C air with a combined convection and radiation coefficient h;
  - the sample starting at 22 °C.
- **The top-surface coefficient h is not taken from the model.** It is inferred for each stack from that stack's own measured steady state: (T_top − 22)/(T1 − 22) = 1 / (1 + h R), with R the stack's resistance from the ledger conductivities. The six source temperatures give a range of h; τ is computed over that range.
- **Also reported:** the model's two-node lumped version of the same stack, with half-layer resistances and node capacities as in `compute_conductances`, to show the lumping error separately.

## Prediction and criteria

- **Criterion (per combined stack).** The measured τ lies within the resolved-model τ range obtained over the h range inferred from that stack's steady states, widened by ±25 % for method uncertainty (contact with the heater, lateral losses from a 100 mm sample, thermocouple size).
- **Interpretation rule, fixed now:**
  - Model τ **below** the band (too fast) for both combined stacks: the ledger heat capacities, or the conductivities, are inconsistent with the bench data. The prosthesis properties are then a sourced candidate for the fast in-vivo cooling, and the next step is to source ρ·c for gel, foam and socket.
  - Model τ **within** the band: the material properties are not the cause. The fast in-vivo cooling must then come from the outer heat loss (socket to chamber air) or from the lumping, and the lumped comparison tells which.
  - Model τ **above** the band: the properties make the prosthesis too slow, which is the opposite of the in-vivo finding. Recorded as an inconsistency.
- No prediction of the direction is made.

## Result (2026-12-13)

`scripts/prosthesis_time_constant.py` writes `docs/changes/metrics/p1_prosthesis_time_constant.json`. Tests: `tests/test_prosthesis_time_constant.py` (3). They check the single-node lumped τ against its exact value, the convergence of the resolved solver with grid refinement, and that the inferred h reproduces the measured steady states.

τ in minutes:

| Stack | h inferred (W/m²K) | τ measured | τ model, resolved | τ model, lumped (median h) | Band (±25 %) | Verdict |
|---|---|---|---|---|---|---|
| **Technogel 6 mm + thermoset 4 mm** (subject 1) | 4.8–8.2 | **5.40** | 7.66–8.44 | 8.30 | 5.75–10.55 | **model too slow** |
| **Pe-lite 5 mm + thermoplastic 4.7 mm** (subject 2) | 12.9–17.2 | **6.67** | 6.00–6.66 | 6.31 | 4.50–8.32 | **within** |
| Technogel 6 mm alone | 8.6–17.5 | 2.82 | 2.43–2.78 | 2.76 | 1.82–3.48 | within |
| Pe-lite 5 mm alone | 17.0–19.8 | 1.62 | 0.73–0.76 | 0.82 | 0.55–0.95 | model too fast |

**Under the pre-registered rule** (combined stacks):

- Subject 2's prosthesis is **within** the band.
- Subject 1's prosthesis is **too slow** in the model: 7.7–8.4 min against 5.4 measured, just outside the band's lower edge of 5.75.
- **Neither is too fast.** The ledger properties of liner and socket do **not** make the prosthesis respond faster than the bench measurements; for the gel stack they make it slower. **The material properties are ruled out as the cause of the fast in-vivo cooling.**
- **Lumping is ruled out too.** The two-node lumped τ is within 0.1–0.6 min of the resolved τ for every stack.

**Diagnostics** (not criteria):

- The Pe-lite foam alone responds too fast in the model (0.75 against 1.62 min). Its inferred h (17–20 W/m²K) is far above the gel's (5–17), and the same bench should give similar h. That suggests the ledger foam properties are off: k = 0.085 is at the bottom of the Klute range, and ρc = 4.6 × 10⁵ J/m³K is assumed. In the combined stack this is masked by the socket.
- The bench steady states are not fully consistent. At the same source the Technogel + thermoset top surface is sometimes warmer than Technogel alone, which a passive extra layer cannot produce. So the inferred h carries the bench's own scatter. The ±25 % band was set for this before the run.

## What it means

The fast cooling of the model prosthesis in the 10 °C chamber (G3 correction) does not come from the liner and socket materials or from lumping. What remains is the **outer heat loss**: the heat-transfer coefficient and area between the socket and the chamber air, including radiation, and any heat path the model lacks or overstates at the socket surface. That is the next check. It should compare the model's socket-to-air coefficient with a sourced value for a vertical cylinder in still air (natural convection plus radiation) at the chamber temperatures.

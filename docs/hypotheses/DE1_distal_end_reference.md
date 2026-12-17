# DE1: a 2-D reference with a distal end (pre-registration)

**Pre-registered 2026-12-18, before the 2-D reference is written or run.**

The 1-D model treats the residual limb as an infinitely long cylinder: radial heat flow only, with adiabatic ends ([model_formulation.md](../model_formulation.md), assumption 1). On 14 December the owner decided that the distal end stays outside the lumped model and waits for Phase 4 sensor data. DE1 does not change that. It is a **verification reference**, like V1, S1 and B1. It measures what the 1-D assumption costs, and it tests the gap register's candidate G4(b), "regional and distal cooling" ([limitations.md](../limitations.md)).

## The observation

Ghoseiri et al. 2021 (CPOJ 4(1), doi:10.33137/cpoj.v4i1.35070), read in the original PDF (open access, CC-BY):
- **Subjects and protocol.** Eight male veterans with traumatic transtibial amputation; the inclusion criterion was a residual limb at least 25 cm long from the knee axis. They sat for 30 min with the prosthesis removed, in a room at 23 °C. Twelve thermistors then recorded skin temperature for 11 min.
- **Sensor layout.** Three rows (Z1–Z3, proximal to distal) at ¼, ½ and ¾ of the distance from the knee centre to the distal end, on four columns (anteromedial, anterolateral, posteromedial, posterolateral). The "distal" row is therefore a quarter of the length *above* the end, not on it.

| Row (Table 3) | Proximal (¼ L) | Middle (½ L) | Distal (¾ L) | All 12 sites |
|---|---|---|---|---|
| Mean (SD), °C | 28.3 (1.6) | 28.0 (1.7) | 26.9 (1.7) | **27.7** (0.8) |

- **The distal row is 1.1 °C colder than the middle row** (Table 3). The four participants with all 12 sites in Table 2 (cases 1, 2, 7 and 8) give per-subject deficits of 2.35, 1.55, 1.85 and −0.18 °C: mean 1.39 °C, SD 1.1 °C.
  - These per-subject row means were checked against Table 2's own per-subject means (26.8, 26.9, 27.4 and 29.5 °C).
- **The calibration target G4 is the 12-site grand mean, 27.7 °C.** The sourced model gives 29.81 °C (z 2.54).
- **Distal cooling cannot be most of G4 if the model represents mid-limb.** The grand mean is only 0.3 °C below the middle row (28.0 °C), and the model is 1.8 °C above that row. DE1 tests whether a resolved distal end in the model changes that reading.

## The reference

A new module, `validation/reference_2d.py`, implements a steady axisymmetric (r, z) finite-volume model of the bare limb. Its physics is the same as the 1-D bare-limb reference (`reference_fd.bare_limb_surface_temperature`):
- conduction;
- metabolic heat;
- perfusion at the arterial temperature;
- convection and radiation from the skin surface, with transepidermal evaporation as in the 1-D version.

**Geometry:**
- **Radial layers:** the sourced radial composition, as in SB1 and VC1 (Sherk composition at 45 mm outer radius, skin 2.5 mm, fat as the sourced basis). There is no bone (B1).
- **Ends:** the knee end (z = 0) is adiabatic, as if the limb continued into a thigh at the same temperature. The distal end (z = L) is a flat face with the same layers as the side wall:
  - skin on the outside;
  - fat inside the skin;
  - the muscle core.

  It exposes the same surface loss as the side.

**Built-in verification:** with the distal face insulated, the 2-D model must reproduce the 1-D reference's bare-limb surface temperature within 0.02 °C. This is tested, together with grid convergence.

**Cells:**

| Cell | L | End face | Source |
|---|---|---|---|
| **E0** | 0.25 m | flat, same surface loss | Ghoseiri inclusion criterion: the *shortest* limb allowed. Every participant's limb was at least this long |
| ES | 0.13 m | flat | OpenLimbTT (Sunderland et al. 2025, doi:10.1017/dce.2025.10019): median measured residual tibia 130 mm (77–213 mm, n = 33). Soft tissue beyond the tibia is not added, so this is a short-limb bound |
| ER | 0.25 m | surface loss coefficient ×2 on the end face | Proxy for a rounded end: a hemisphere exposes twice the area of a flat disk of the same radius |

The parameters are those of the sourced basis with the calibrated hyperaemia, which has no effect at rest. The steady state is computed in the Ghoseiri room (23 °C, the calibration's study settings).

**Reported for each cell:**
- the skin surface temperature profile along the limb;
- the values at ¼, ½ and ¾ L, with their mean;
- the distal deficit (½ L minus ¾ L);
- the 1-D value;
- the penetration length: the distance from the distal end beyond which the skin differs from the 1-D value by less than 0.1 °C.

## Predictions

These are reasoned in advance. In perfused tissue a disturbance decays over roughly √(k / ωρc_b), about 2 cm here, so the end should be felt over a few centimetres.

- **P1.** In E0 the penetration length is below 6 cm, so less than a quarter of 25 cm.
- **P2.** In E0 the distal deficit is below 0.5 °C (measured 1.1 °C).
- **P3.** In E0 the three-row mean is within 0.3 °C of the 1-D value, so G4 keeps z > 2.
- **P4.** In ES the distal deficit is larger than in E0. Its row lies only 3.25 cm from the end.

## Decision rules

- **D1.** E0 or ER gives a distal deficit of at least 0.55 °C (half the measured value) **and** a three-row mean within one SD (0.83 °C) of 27.7 °C.
  - Then the distal geometry explains G4(b), and the owner decides whether the Ghoseiri observable should be compared with a site-averaged model value.
  - No model default changes.
- **D2.** Otherwise the distal geometry, with the same tissue physics as mid-limb, is ruled out as the cause of G4 and of the measured distal-row cooling. The gap register records that the measured distal cooling then needs distal *physiology*:
  - lower perfusion;
  - more fat;
  - damaged vessels.

  Ghoseiri's discussion names these, and they are untested here. This is consistent with the owner's decision to defer the distal end to Phase 4 data.

**Also reported:** whether the 1-D model is a valid stand-in for a mid-limb sensor. That holds if the ½ L value is within 0.1 °C of the 1-D value in every cell.

## Scope and limits

- **Steady bare limb only.** The worn prosthesis (liner and socket around the end) and transients are not included. The in-socket observables come from sensors at unreported positions (Mathur) or averaged over 16 sites (Klute), so a site-specific comparison is not possible.
- **No taper, no bone, no circumferential variation.** Ghoseiri's anterior–posterior difference (28.4 against about 27.0 °C) is outside an axisymmetric model.

## References

- Ghoseiri, K., Allami, M., Murphy, J. R., Page, P., & Button, D. C. (2021). Investigation of localized skin temperature distribution across the transtibial residual limb. *Canadian Prosthetics & Orthotics Journal*, 4(1). https://doi.org/10.33137/cpoj.v4i1.35070
- Sunderland, F., Sobey, A., Bramley, J., et al. (2025). OpenLimbTT, a transtibial residual limb shape model for prosthetics simulation and design: creating a statistical anatomic model using sparse data. *Data-Centric Engineering*, 6, e39. https://doi.org/10.1017/dce.2025.10019

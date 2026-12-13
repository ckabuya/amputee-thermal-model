# PW1: post-walk heat budget of the Mathur sessions (diagnostic)

**A diagnostic, not a hypothesis test, and not pre-registered.** It decomposes the current model's behaviour and adopts nothing. It follows [O5](O5_walking_convection.md), which ruled out walking convection as the cause of the liner shape misfit and pointed inside the limb.

`scripts/post_walk_budget.py` writes `docs/changes/metrics/pw1_post_walk_budget.json`. It uses the warm-start fit of O4/O5 (perfusion_scale 0.30 at its bound, hyperemia_factor 7.44) and the current defaults. Every source is switched off with the parameters held fixed, without refitting.

## Heat terms, 10 °C, subject 1 (W)

| min | Heat lost to ambient | Perfusion | Metabolic | Arterial temperature |
|---|---|---|---|---|
| 18 (walking) | 6.22 | 9.68 | 2.53 | 36.86 °C |
| 20 (walk ends) | 4.53 | 8.96 | 0.56 | 36.88 °C |
| 22 | 4.65 | 0.87 | 0.56 | 35.16 °C |
| 34 | 4.82 | 1.17 | 0.56 | 35.06 °C |

Subject 2 is the same to within 0.6 W. While walking, the limb is heated mainly by exercise hyperaemia: about 9–13 W of blood at 36.9 °C, against 2.5 W of muscle heat. The muscle warms from 32.2 to 34.0 °C. After the walk, the arterial temperature falls back to 35 °C and the perfusion term drops below 1.2 W, so the heat stored in the muscle drains slowly.

## Post-walk change (20 → 35 min), °C

| Case | Liner sensor 10 °C (S1 / S2) | Skin sensor 10 °C (S1 / S2) | Liner sensor 25 °C (S1 / S2) | Skin sensor 25 °C (S1 / S2) |
|---|---|---|---|---|
| **Measured** | **−1.14 / −1.32** | **−1.54 / −1.84** | **+0.95 / +0.44** | **+1.01 / −0.05** |
| Model | +0.51 / +0.48 | −0.41 / −0.37 | +0.83 / +0.78 | +0.42 / +0.39 |
| No walking convection step (h_walk_scale 1) | −0.23 / −0.31 | −0.46 / −0.44 | +0.63 / +0.55 | +0.40 / +0.36 |
| No hyperaemia (hyperemia_factor 1) | +0.08 / +0.13 | −0.55 / −0.46 | +0.42 / +0.43 | +0.22 / +0.22 |
| No walking muscle heat (q_walk 0) | +0.44 / +0.42 | −0.45 / −0.41 | +0.76 / +0.72 | +0.37 / +0.34 |

## Findings

- **Two processes drive the model's post-walk liner rise at 10 °C.**
  - The **walking convection step**, about 0.75 °C: the socket, cooled by forced convection during the walk, rebounds when it stops. O5 sourced this coefficient, so the step is physical and the real prosthesis had it too.
  - **Heat stored by hyperaemia**, about 0.4 °C.
  - Walking muscle heat contributes less than 0.1 °C.
- **The model cannot cool the limb after the walk.** Even with every walking heat source removed, the post-walk skin change at 10 °C is at most −0.55 °C, against −1.5 to −1.8 °C measured. So the liner shape misfit (O4, O5) and **G2 are the same gap**. The real limb cools strongly after the walk, and that cooling outweighs the convection rebound, which the real prosthesis also had. The model limb does not cool.
- **The perfusion bound works against G2.** Low resting perfusion (0.3, pushed by the bare-limb observation, G4) keeps the hyperaemia heat in the limb after the walk. G4 wants low resting perfusion, and G2 wants the walking heat to leave quickly.
- **The model's arterial inflow is fixed at 35 °C at rest in every room.** Arterial temperature returns from 36.9 to 35 °C after the walk in both chambers. A process that makes the post-walk inflow **colder in the cold room** would produce the measured contrast: strong cooling at 10 °C, none at 25 °C. Countercurrent pre-cooling of arterial blood in a cold-exposed limb is such a process. It is not in the model and has not yet been tested.

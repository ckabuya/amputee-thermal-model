# Parameter ledger

Every parameter of the model, with its default, its role in the model, the
ranges the model uses, and the literature range with its source. This is
roadmap item 1.2. The physics behind each symbol is in
[model_formulation.md](model_formulation.md).

**This file is generated.** Edit [parameters.csv](parameters.csv) and run
`python scripts/build_parameter_ledger.py`. The test
`tests/test_parameter_ledger.py` fails if the CSV and the code disagree (defaults,
population priors, calibration bounds, sensitivity ranges) or if this file is out
of date.

## How to read the ledger

**Role in the model** (a parameter can have several):

- **fixed**: the same value in every simulation;
- **population**: drawn separately for each synthetic subject, mean ± SD,
  truncated to [min, max] (or to ≥ 0 where no bounds are given);
- **population (by condition)**: as above, with priors that depend on the
  condition (table at the end);
- **calibrated**: free in the fits to measured studies, within the bounds given;
  **calibration bound** means the bound exists but the standard fits keep the
  parameter fixed;
- **sensitivity**: varied uniformly over the range in the global sensitivity
  analysis (Morris and Sobol);
- **scenario**: set by the simulated situation.

**Evidence for the default value:**

- **S**: a physical constant, or inside a verified literature range;
- **C**: calibrated to a measured quantity;
- **A**: assumed, or outside the verified range for the tissue it is meant to
  represent (see the note);
- **–**: a scenario setting or switch, not a physical property.

**Literature** gives the mean (low–high) of the source. Ranges from the IT'IS
database are the minimum and maximum of the studies it compiles. Perfusion was
converted from ml/min/kg and metabolic heat from W/kg using the mean tissue
density from the same source. "to source" marks values still without a
verified reference.

## Summary

98 parameters: 39 sourced (S), 2 calibrated (C), 50 assumed (A), 7 scenario settings or switches (–). Some rows carry two letters (for example S/A) and are counted under neither.

## Findings from building the ledger

1. **Base tissue properties are supported.** The conductivity, density and
   specific heat of muscle and skin, and the density and specific heat of blood,
   lie inside the IT'IS ranges. Muscle perfusion and muscle basal heat lie inside
   their ranges too, below the means.
2. **The skin layer mixes two tissues.** The 5 mm layer stands for skin plus
   subcutaneous tissue. Its conductivity (0.42) is a dermis value, while its
   perfusion (4×10⁻⁴ s⁻¹) and basal heat (360 W/m³) fall below the dermis ranges
   and inside the fat ranges. An exploratory run with a fat-weighted conductivity
   (0.24) cooled the Ghoseiri bare limb by only 0.4 °C (30.85 → 30.41 °C against
   27.7 °C measured) and reduced the walking responses. The mismatch is real but
   does not explain gap G4. A separate fat layer (roadmap Phase 2) would remove
   the mixing.
3. **The resting convection coefficient is high.** h₀ = 6 W/(m² K) is about 1.8
   times the whole-body natural convection measured on a manikin in still air
   (3.3–3.4 W/(m² K); radiation is modelled separately). It is a calibrated
   parameter with bounds 3–12, so the fits can move it, but its default needs a
   source specific to a socket surface or should move towards 3.4.
4. **Still to source:** residual-limb geometry, socket and liner density and
   specific heat, liner thickness and vapour escape, core and limb arterial
   temperature, walking metabolism, the moisture constants, the socket
   emissivity and the lesion parameters.

## Geometry

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `length`: Segment length | L | 0.14 | m | population | pop. 0.14 ± 0.015, [0.1, 0.2] | A | – | to source; Residual-limb anthropometry not yet sourced |
| `r_muscle_out`: Muscle core radius | R_m | 0.04 | m | population | pop. 0.04 ± 0.003, [0.03, 0.055] | A | – | to source; Residual-limb anthropometry not yet sourced |
| `skin_thickness`: Skin + subcutaneous layer thickness | t_s | 0.005 | m | population | pop. 0.005 ± 0.001, [0.003, 0.008] | A | – | to source; Combined dermis and subcutaneous fat; split not sourced. With a resolved fat node: lower-leg skin 2.5 mm (Gulati et al. 2022 Table 3 |
| `fat_thickness`: Subcutaneous fat layer thickness (roadmap 2.1; 0 = no fat node) | t_f | 0 | m | scenario | – | S | 0.0137 (0.0051–0.0182) | Sherk et al. 2010, Arch Phys Med Rehabil 91:1077 (Table 2); Bramley et al. 2021, doi:10.1007/s10439-021-02858-0; Opt-in. Literature values are the G4 cases: Sherk muscle share 46.5 % of soft tissue (fat 1863 +- 1397 mm2) inside 2 mm skin at a 45 mm outer radius (Bramley median circumference 290 mm) |
| `socket_thickness`: Socket wall thickness | t_k | 0.004 | m | population | pop. 0.004 ± 0.001, [0.002, 0.007] | A | – | to source |
| `distal_taper_ratio`: Distal/proximal radius ratio | lambda | 1 | - | fixed | – | A | – | Cylinder |

## Tissue and socket materials

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `muscle_k`: Muscle conductivity | k_m | 0.5 | W/(m K) | fixed | – | S | 0.495 (0.4225–0.56) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0 |
| `muscle_rho`: Muscle density | rho_m | 1060 | kg/m3 | fixed | – | S | 1090.4 (1041–1178) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0 |
| `muscle_cp`: Muscle specific heat | c_m | 3600 | J/(kg K) | fixed | – | S | 3421.2 (2624–3799) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0 |
| `skin_k`: Skin conductivity | k_s | 0.42 | W/(m K) | fixed | – | S | 0.372 (0.322–0.498) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Within dermis range; subcutaneous fat is 0.211 (0.18-0.24), and the model layer includes fat. Lowering k_s to 0.24 cools the Ghoseiri bare limb by only 0.4 °C (exploratory, 2026-12-12) |
| `skin_rho`: Skin density | rho_s | 1100 | kg/m3 | fixed | – | S | 1109 (1100–1125) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Fat 911 (812-961) |
| `skin_cp`: Skin specific heat | c_s | 3500 | J/(kg K) | fixed | – | S | 3390.5 (3150–3662) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Fat 2348 (1806-2973) |
| `fat_k`: Fat conductivity | k_f | 0.211 | W/(m K) | fixed | – | S | 0.211 (0.18–0.24) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Used only with fat_thickness > 0 |
| `fat_rho`: Fat density | rho_f | 911 | kg/m3 | fixed | – | S | 911 (812–961) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Used only with fat_thickness > 0 |
| `fat_cp`: Fat specific heat | c_f | 2348 | J/(kg K) | fixed | – | S | 2348 (1806–2973) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Used only with fat_thickness > 0 |
| `blood_rho`: Blood density | rho_b | 1050 | kg/m3 | fixed | – | S | 1049.75 (1025–1060) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0 |
| `blood_cp`: Blood specific heat | c_b | 3600 | J/(kg K) | fixed | – | S | 3617 (3300–3900) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0 |
| `socket_k`: Socket conductivity | k_k | 0.15 | W/(m K) | fixed | – | S | 0.148–0.15 | Klute et al. 2007, doi:10.1080/03093640601042554 |
| `socket_rho`: Socket density | rho_k | 1500 | kg/m3 | fixed | – | A | – | to source |
| `socket_cp`: Socket specific heat | c_k | 1200 | J/(kg K) | fixed | – | A | – | to source |

## Liners and liner-socket contact

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `liner_silicone_standard_k`: Liner conductivity (silicone_standard) | k_l | 0.16 | W/(m K) | fixed; sensitivity | – | S | 0.085–0.266 | Klute et al. 2007, doi:10.1080/03093640601042554; Sensitivity scales every liner k by liner_k_scale |
| `liner_silicone_standard_rho`: Liner density (silicone_standard) | rho_l | 1120 | kg/m3 | fixed | – | A | – | to source |
| `liner_silicone_standard_cp`: Liner specific heat (silicone_standard) | c_l | 1350 | J/(kg K) | fixed | – | A | – | to source |
| `liner_silicone_standard_thickness`: Liner thickness (silicone_standard) | t_l | 0.006 | m | fixed | – | A | – | to source |
| `liner_silicone_standard_escape`: Vapour escape factor (silicone_standard) | phi_l | 0.002 | - | fixed | – | A | – | to source; Order of magnitude |
| `liner_polyurethane_gel_k`: Liner conductivity (polyurethane_gel) | k_l | 0.14 | W/(m K) | fixed; sensitivity | – | S | 0.085–0.266 | Klute et al. 2007, doi:10.1080/03093640601042554; Sensitivity scales every liner k by liner_k_scale |
| `liner_polyurethane_gel_rho`: Liner density (polyurethane_gel) | rho_l | 1080 | kg/m3 | fixed | – | A | – | to source |
| `liner_polyurethane_gel_cp`: Liner specific heat (polyurethane_gel) | c_l | 1450 | J/(kg K) | fixed | – | A | – | to source |
| `liner_polyurethane_gel_thickness`: Liner thickness (polyurethane_gel) | t_l | 0.007 | m | fixed | – | A | – | to source |
| `liner_polyurethane_gel_escape`: Vapour escape factor (polyurethane_gel) | phi_l | 0.002 | - | fixed | – | A | – | to source; Order of magnitude |
| `liner_tpe_cushion_k`: Liner conductivity (tpe_cushion) | k_l | 0.18 | W/(m K) | fixed; sensitivity | – | S | 0.085–0.266 | Klute et al. 2007, doi:10.1080/03093640601042554; Sensitivity scales every liner k by liner_k_scale |
| `liner_tpe_cushion_rho`: Liner density (tpe_cushion) | rho_l | 960 | kg/m3 | fixed | – | A | – | to source |
| `liner_tpe_cushion_cp`: Liner specific heat (tpe_cushion) | c_l | 1600 | J/(kg K) | fixed | – | A | – | to source |
| `liner_tpe_cushion_thickness`: Liner thickness (tpe_cushion) | t_l | 0.008 | m | fixed | – | A | – | to source |
| `liner_tpe_cushion_escape`: Vapour escape factor (tpe_cushion) | phi_l | 0.001 | - | fixed | – | A | – | to source; Order of magnitude |
| `liner_pelite_foam_fabric_k`: Liner conductivity (pelite_foam_fabric) | k_l | 0.085 | W/(m K) | fixed; sensitivity | – | S | 0.085–0.266 | Klute et al. 2007, doi:10.1080/03093640601042554; Sensitivity scales every liner k by liner_k_scale |
| `liner_pelite_foam_fabric_rho`: Liner density (pelite_foam_fabric) | rho_l | 350 | kg/m3 | fixed | – | A | – | to source |
| `liner_pelite_foam_fabric_cp`: Liner specific heat (pelite_foam_fabric) | c_l | 1300 | J/(kg K) | fixed | – | A | – | to source |
| `liner_pelite_foam_fabric_thickness`: Liner thickness (pelite_foam_fabric) | t_l | 0.009 | m | fixed | – | A | – | to source |
| `liner_pelite_foam_fabric_escape`: Vapour escape factor (pelite_foam_fabric) | phi_l | 0.05 | - | fixed | – | A | – | to source; Order of magnitude |
| `liner_seal_factor`: Vapour escape factor used by a single simulation | phi_l | 0.002 | - | fixed | – | A | – | to source; The subject generators replace it with the escape factor of the liner used |
| `liner_k_scale`: Multiplier on all liner conductivities | - | 1 | - | sensitivity | sens. 0.6–1.5 | A | – | Sensitivity-analysis factor only; not a model parameter |
| `interface_gap_resistance`: Liner-socket contact resistance | R''_fit | 0 | m2 K/W | sensitivity | sens. 0–0.01 | A | – | to source |

## Physiology

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `q_basal_muscle_vol`: Basal muscle metabolic heat | q_m^0 | 700 | W/m3 | population; sensitivity | pop. 700 ± 100 (≥ 0); sens. 350–1400 | S | 988 (499–2535) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Converted from W/kg with muscle density 1090.4 kg/m3; default is below the mean |
| `q_walk_muscle_vol`: Walking increment of muscle heat | q_m^w | 2800 | W/m3 | population; calibration bound; sensitivity | pop. 2800 ± 400 (≥ 0); cal. 1000–8000; sens. 1000–8000 | A | – | to source |
| `q_basal_skin_vol`: Basal skin-layer metabolic heat | q_s^0 | 360 | W/m3 | population | pop. 360 ± 50 (≥ 0) | A | 1827 (842–2999) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Below the skin (dermis) range; inside the fat range 461 (280-892). Consistent only with a layer dominated by subcutaneous fat. With a resolved fat node the skin node is dermis: 1827 (IT'IS; also Gulati et al. 2022 Table A1 |
| `perfusion_muscle`: Resting muscle perfusion | omega_m | 0.0005 | 1/s | population | pop. 0.0005 ± 0.0001 (≥ 0) | S | 0.000668 (0.000337–0.00171) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Converted from ml/min/kg with muscle density 1090.4 kg/m3 |
| `perfusion_skin`: Resting skin-layer perfusion | omega_s | 0.0004 | 1/s | population | pop. 0.0004 ± 0.0001 (≥ 0) | A | 0.00197 (0.000906–0.00323) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Below the skin (dermis) range; inside the fat range 4.97e-4 (3.01e-4 to 9.60e-4). IT'IS is a whole-body average; the lower-leg skin layer (dermis + epidermis |
| `perfusion_fat`: Resting fat perfusion | omega_f | 0.000497 | 1/s | fixed | – | S | 0.000497 (0.000301–0.00096) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Used only with fat_thickness > 0; scaled by perfusion_scale; no exercise hyperaemia |
| `q_basal_fat_vol`: Basal fat metabolic heat | q_f | 461 | W/m3 | fixed | – | S | 461 (280–892) | IT'IS Tissue Properties Database V5.0, doi:10.13099/VIP21000-05-0; Used only with fat_thickness > 0 |
| `perfusion_scale`: Whole-limb perfusion scale | sigma_p | 1 | - | population (by condition); calibrated; sensitivity | cal. 0.3–2; sens. 0.3–2 | C | – | Reduced resting flow in diabetes: doi:10.1089/dia.2008.0009; Population bounds 0.1-2.0 (condition priors) |
| `t_core`: Core temperature | T_c | 37 | degC | fixed | – | A | – | to source |
| `t_arterial`: Limb arterial temperature at rest | T_a^0 | 35 | degC | sensitivity | sens. 34–36.5 | A | – | to source |
| `hyperemia_factor`: Muscle flow multiplier at full activity | H | 4 | - | calibrated; sensitivity | cal. 1–8; sens. 1–8 | S | 8 | doi:10.1113/jphysiol.2006.127423; About 8-fold in light knee extension (intact leg); half assumed for slow walking |
| `hyperemia_tau_s`: Hyperemia time constant | tau_h | 20 | s | sensitivity | sens. 10–60 | S | 17.3–27.6 | doi:10.1152/jappl.1998.85.5.1622; Femoral flow response, upright 17.3 s, supine 27.6 s |
| `arterial_flow_exponent`: Flow exponent of arterial temperature | n | 1 | - | calibration bound; sensitivity | cal. 0–2; sens. 0–2 | A | – | Low-NTU counter-current limit |
| `arterial_cold_coeff`: Drop of resting arterial inflow per kelvin of room cooling below the pre-session room (hypothesis A1; 0 = off) | k_a | 0 | degC/K | scenario | – | S | 0.15 (0.08–0.26) | Bazett et al. 1948, J Appl Physiol 1:3-19 (Table I), doi:10.1152/jappl.1948.1.1.3; Warm (22 C) to cold (7.2-13.6 C) rooms: brachial 36.3-37.1 to 33.9-35.8 C, hand-warmed radial 35.5-36.2 to 34.2-34.3 C, taking the socket-insulated limb as the warmed-hand case. Per kelvin of Bazett's own room change, same-subject pairs give 0.09 (D brachial), 0.13 (D hand-warmed radial) and 0.26 (B brachial, room midpoint 9.55 C; 0.22-0.32 over 7.2-11.9 C). A1 used 0.08-0.23 (drop divided by 13 K); corrected in the source audit 2026-12-14 |
| `arterial_cold_tau_s`: Time constant of the cold-room arterial inflow change (hypothesis A1) | tau_a | 1800 | s | scenario | – | S | 1800 (900–2700) | Bazett et al. 1948, J Appl Physiol 1:3-19 (Table I); Radial already low after 20 min in the cold; brachial still falling after 80 min (Exp. 12) |
| `core_rise_walk_c`: Core temperature rise while walking | DeltaT_w | 0.3 | K | calibrated (one fit); sensitivity | cal. 0–1; sens. 0–1 | A | – | Mechanism: doi:10.1113/ep085383; Value not sourced |
| `core_tau_s`: Core rise time constant | tau_c | 900 | s | sensitivity | sens. 300–1800 | A | – | to source |
| `vasomotor_doubling_c`: Skin temperature rise that doubles skin perfusion (H2.2a; used only with skin_vasomotor="local") | D_v | 4.5 | K | fixed | – | S | 4.5 (4.5–10) | doi:10.1109/TBME.1987.325969; Charny et al. 1987 eq. 28; 10 K corresponds to Q10 = 2. Pre-registered range 4.5-10 K |
| `vasomotor_tau_s`: Skin vasomotor time constant (H2.2a) | tau_v | 720 | s | fixed | – | S | 720 (300–1200) | doi:10.1109/TBME.1987.325969; Charny et al. 1987 eq. 29, fitted to forearm vasodilation; use for cooling assumed. Pre-registered range 5-20 min |
| `vasomotor_t_ref_c`: Skin temperature at which the vasomotor multiplier is 1 (H2.2a) | T_ref | 34 | °C | fixed | – | A | 33–35 | to source; Thermoneutral mean-skin set point of Stolwijk-family models (about 34.1 °C). Pre-registered range 33-35 °C |
| `vasomotor_min`: Lower limit of the skin vasomotor multiplier (H2.2a) | v_min | 0.1 | - | fixed | – | A | – | to source; Assumed |
| `vasomotor_max`: Upper limit of the skin vasomotor multiplier (H2.2a) | v_max | 5 | - | fixed | – | A | – | to source; Assumed |
| `interface_friction_w_m2`: Liner-socket friction heat at full activity per skin area (hypothesis 2.4; 0 = off) | q_f | 0 | W/m² | scenario | – | S | 2–55 | doi:10.1007/s11517-017-1758-z; Shear x slip under load x gait frequency: 0.4-7.7 kPa (instrumented gel-liner socket, 2019), 5-7 mm bone-socket displacement under static load (Darter et al. 2016, Tucker et al. 2012; upper bound on liner-socket slip), 0.9 Hz assumed. Sanders et al. 1992 stance-peak shear 5-41 kPa (pre-gel-liner sockets) |
| `skin_exercise_factor`: Skin perfusion at full activity relative to rest (hypothesis 2.2b; 1 = off) | E_s | 1 | - | scenario | – | S | 1.4–3.9 | doi:10.1007/s00421-010-1596-2; Thigh skin CVC 9 to 13 %CVCpeak in the first 3 min of knee-extension exercise without heating (Tew et al. 2010); calf skin reactive hyperaemia 3.9x after a 3-min arterial occlusion as a generous ceiling (Hoffmann et al. 1995, doi:10.1159/000178950). No measurement of calf skin blood flow during walking was found |
| `skin_reflex_gain_per_c`: Reflex skin vasoconstriction gain per °C fall in whole-body mean skin temperature (VC1; 0 = off) | g_r | 0 | 1/K | scenario | – | S | 0.181 (0.125–0.205) | doi:10.1007/s12576-015-0378-3; Yamazaki 2015 protocol 1: reflex CVC slope against mean skin temperature with local skin clamped at 35 °C; calf 18.1 %/°C (normal group), dorsal foot 12.5-20.5 %/°C. Time course from Inoue et al. 1992 (doi:10.1007/BF00602354) digitised from Gulati et al. 2022 Fig. 5C; tested and ruled out in VC1 |
| `skin_reflex_min`: Lower limit of the reflex skin vasoconstriction multiplier (VC1) | r_min | 0.1 | - | fixed | – | A | – | to source; Assumed, as vasomotor_min |

## Surface exchange

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `h_base`: Convective coefficient at rest, exposed skin (and the socket when h_socket_base is empty) | h_0 | 6 | W/(m2 K) | calibrated (one fit); sensitivity | cal. 3–12; sens. 3–12 | A | 3.3 (3.3–3.4) | de Dear et al. 1997, doi:10.1007/s004840050035; Whole-body natural convection 3.4 standing, 3.3 seated (manikin, still air); Churchill-Chu for a vertical 0.14 m surface gives 3.3-4.6. Since O3 it acts on exposed skin only (bare limb, doffed liner); 6 corresponds to about 0.4 m/s with h_c = 10.3 v^0.6, more than still air. Not sourced; Ghoseiri 2021 reports no air speed |
| `h_walk_scale`: Convection multiplier while walking | kappa_h | 2 | - | sensitivity | sens. 1–3 | S | 1.94 (1.69–2.18) | Derived (O5) from Mathur 2016 thesis (belt 0.62 m/s, stance 60 %, shank IMU Fig. 3.7-3.8) with de Dear et al. 1997, doi:10.1007/s004840050035, and Churchill-Bernstein; Socket speed through still air on a treadmill from a rigid-leg lever (0.28-0.60 m/s); forced convection combined with natural 3.4 W/m2K (Churchill-Usagi). The default 2 lies inside the sourced range 1.69-2.18; walking convection is ruled out as the cause of the Mathur liner shape misfit (O5) |
| `h_socket_base`: Socket outer-surface convective coefficient at rest (empty = h_base) | h_0^k | 3.4 | W/(m2 K) | fixed; sensitivity | sens. 3–12 | A | 3.4 (3.3–4.6) | de Dear et al. 1997, doi:10.1007/s004840050035; Still-air value for the socket; Churchill-Chu for a vertical 0.14 m surface gives 3.3-4.6. O2: brings the Mathur 10 C liner sensor RMSE from 3.04 to 1.79 C (warm start) with the bare limb unchanged; chi2/dof +8 %, LOSO +10 %. Default since O3. Klute and Peery report no air speed, so their sockets may not have been in still air |
| `emissivity`: Socket surface emissivity | epsilon | 0.88 | - | fixed | – | S | 0.95 (0.81–0.97) | Davesne 2020 (PhD thesis, Universite de Lille, Fig. 68, 84 and 85); Low et al. 2024, doi:10.3390/molecules29204798; Fluke Process Instruments Modline 4 manual Rev. S 2019, Tables 6.1 and 6.11; Room temperature, thick plastics: PP 0.957 and PA6 0.95-0.96 (Davesne Fig. 84 and 68, integrating sphere); plastics 0.92-0.96 incl. epoxy and acrylic 0.95, PP 0.96 at 8-14 um (Fluke Table 6.1); all plastics 0.97 at 3.4 um (Table 6.11). Lower values: PP ~0.83 at 60-150 C (Davesne Fig. 85) and 0.81 for a 0.5 mm PP film (Low). Default 0.88 is below the room-temperature values (source audit 2026-12-14); O4 bounds it |
| `radiant_offset_c`: Mean radiant (wall) temperature minus air temperature (hypothesis O4) | dT_r | 0 | K | scenario | – | A | – | Opt-in; no study reports wall temperature. O4 bounds +2 and +5 K in the Mathur chamber. The linearised analysis (validation.analysis) assumes 0 |
| `skin_emissivity`: Skin emissivity | epsilon_s | 0.98 | - | fixed | – | S | 0.98 (0.97–0.99) | Steketee 1973, doi:10.1088/0031-9155/18/5/307; 0.98 ± 0.01, independent of wavelength 1-14 µm |

## Moisture

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `sweat_onset_skin_c`: Skin temperature at sweat onset | T_on | 33 | degC | fixed | – | A | – | to source |
| `sweat_temp_span_c`: Span to full sweat drive | DeltaT_sw | 5 | K | fixed | – | A | – | to source |
| `max_sweat_flux_w_m2`: Peak sweat production (latent equivalent) | q_max | 200 | W/m2 | fixed | – | C | 0.97 | Klute et al. 2016, doi:10.1682/jrrd.2015.06.0121; Set to give about 1 g of sweat in the Klute protocol; measured 0.97 ± 0.75 g (lit_value in g) |
| `skin_film_capacity_kg_m2`: Film held before dripping | M_cap | 0.03 | kg/m2 | fixed | – | A | – | to source; Order of magnitude |
| `skin_film_drip_time_s`: Drip time constant | tau_d | 60 | s | fixed | – | A | – | to source |
| `skin_dry_vapour_conductance`: Dry-skin vapour conductance | g_dry | 6.6×10^-10 | kg/(m2 s Pa) | fixed | – | S | – | doi:10.1111/pai.70376; From transepidermal water loss 4-10 g/(m2 h) |
| `skin_wet_vapour_conductance`: Wet-skin vapour conductance | g_wet | 1.77×10^-6 | kg/(m2 s Pa) | fixed | – | S | – | D_v/(R_v T delta) for a 0.1 mm gap; results insensitive to it |
| `lewis_ratio`: Lewis ratio | LR | 0.0165 | K/Pa | fixed | – | S | – | ASHRAE Fundamentals; 16.5 K/kPa |
| `latent_heat`: Latent heat of vaporisation | L_v | 2.43×10^6 | J/kg | fixed | – | S | – | Physical constant (about 30 degC) |
| `stefan_boltzmann`: Stefan-Boltzmann constant | sigma_SB | 5.67×10^-8 | W/(m2 K4) | fixed | – | S | – | CODATA |

## Lesion and scenario

| Parameter | Symbol | Default | Unit | Role | Model range | Evidence | Literature | Source and note |
|---|---|---|---|---|---|---|---|---|
| `localized_fraction`: Angular fraction of lesion sector | alpha | 0.15 | - | population | pop. 0.15 ± 0.03, [0.08, 0.25] | A | – | to source |
| `loc_perfusion_scale`: Lesion skin perfusion scale | sigma_l | 1 | - | population (by condition) | – | A | – | Hotspot differences 0.2-1.5 degC: doi:10.1002/ajh.23571; doi:10.1177/19322968241249970; Condition priors in the table below |
| `k_skin_loc`: Lesion skin conductivity | k_s^l | 0.36 | W/(m K) | population (by condition) | – | A | – | to source; Default 0.36 is used only in single simulations; the cohort uses condition priors |
| `loc_gap_resistance`: Lesion dressing/exudate resistance | R''_gap | 0 | m2 K/W | population (by condition) | – | A | – | 2-3 mm dressing foam at k 0.05-0.1 gives 0.005-0.06 (derived) |
| `loc_moisture_boost`: Lesion exudate multiplier | b_l | 1 | - | population (by condition) | – | A | – | to source |
| `lateral_coupling_scale`: Multiplier on circumferential conductance | - | 1 | - | fixed | – | - | – | 1 = geometric value from the layer cross-section (4.10) |
| `socket_lateral_scale`: Multiplier on the socket's circumferential conductance (LS1) | - | 1 | - | fixed | – | - | – | 1 = geometric value from the layer cross-section; used only with socket_nodes = 2 (opt-in) |
| `hotspot_heat_w`: Fixed extra heat at lesion | Q_hs | 0 | W | fixed | – | - | – | Zero: inflammation acts through perfusion |
| `t_ambient`: Ambient temperature | T_inf | 25 | degC | scenario | – | - | – | Cohort: 10, 20, 25, 30; studies as reported |
| `rh`: Ambient relative humidity | phi | 0.5 | - | scenario | – | - | – | Cohort: 0.35, 0.60, 0.85 |
| `doffing_start_min`: Doffing start | t_1 | 20 | min | scenario | – | - | – | Used only when doffing is active |
| `doffing_duration_min`: Doffing duration | t_2 - t_1 | 5 | min | scenario | – | - | – | – |

## Condition priors

Mean ± SD for each condition, read from `subjects.generator.CONDITION_PARAMS`. Values are truncated to the population bounds of each parameter. In lesion-free conditions the lesion perfusion is also drawn from 1 ± 0.25 within [0.5, 2] (ordinary regional variation).

| Condition | σ_p | σ_ℓ | k_s^ℓ (W/(m K)) | R''_gap (m² K/W) | b_ℓ |
|---|---|---|---|---|---|
| healthy | 1 ± 0.3 | 1 | 0.42 ± 0.02 | 0 | 1 |
| diabetic vascular | 0.5 ± 0.15 | 1 | 0.42 ± 0.02 | 0 | 1 |
| pre ulcer hotspot | 1 ± 0.3 | 3 ± 1 | 0.42 ± 0.02 | 0 | 1 |
| ulcer wound | 0.8 ± 0.24 | 2 ± 0.5 | 0.3 ± 0.03 | 0.03 ± 0.015 | 2 ± 0.5 |
| diabetic pre ulcer | 0.5 ± 0.15 | 3 ± 1 | 0.42 ± 0.02 | 0 | 1 |
| diabetic ulcer | 0.45 ± 0.135 | 2 ± 0.5 | 0.3 ± 0.03 | 0.03 ± 0.015 | 2 ± 0.5 |

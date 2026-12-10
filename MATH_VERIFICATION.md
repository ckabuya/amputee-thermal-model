# Math Verification: Documentation vs. Code

## Summary Table

| # | Equation / Concept | Doc Location | Code Location | Match? | Confidence | Notes |
|---|-------------------|--------------|---------------|--------|------------|-------|
| 1 | **Layer Volumes** (simple cylinder) | `mathematics.md` L47-51 | `solver.py` L158-176 | ❌ | High | Doc: simple cylinder `πr²L`. Code: **frustum formula** `πh/3(R²+Rr+r²)` for taper |
| 2 | **Localized Volumes** (α fraction) | `mathematics.md` L55-59 | `solver.py` L178-181 | ✅ | High | Both use `V_intact = (1-α)V_total`, `V_loc = αV_total` |
| 3 | **Radial Conductance** (cylinder) | `mathematics.md` L68 | `solver.py` L191-192 | ⚠️ | High | Doc: standard cylinder formula. Code: **uses average radii** for frustum |
| 4 | **Muscle→Skin Conductance** | `mathematics.md` L73-74 | `solver.py` L191-192 | ✅ | High | Both: `G = 2πkL/ln(r_s/r_m) × (1-α)` and `×α` |
| 5 | **Skin→Liner Resistance** (intact) | `mathematics.md` L79 | `solver.py` L195 | ✅ | High | Match: `R = ln(r_l/r_s)/(2πkL(1-α))` |
| 6 | **Skin→Liner Resistance** (localized) | `mathematics.md` L80 | `solver.py` L196-198 | ✅ | High | Both include `R_gap` for localized zone |
| 7 | **Liner→Socket Resistance** | `mathematics.md` L89-90 | `solver.py` L203-210 | ✅ | High | Match, code adds `interface_gap_resistance` for poor fit |
| 8 | **Lateral Conductance** (skin) | `mathematics.md` L101-106 | `solver.py` L215-219 | ✅ | High | Match: `A_lat = α(1-α)2πr_sL`, `ℓ_lat = πr_sα`, `k_eff = (k_int+k_loc)/2` |
| 9 | **Lateral Conductance** (liner) | `mathematics.md` L106-107 | `solver.py` L222-226 | ✅ | High | Match: `A_lat = α(1-α)2πr_lL`, `ℓ_lat = πr_lα`, `k_eff = k_liner` |
| 10 | **Outer Surface Area** | `mathematics.md` L112 | `solver.py` L229 | ❌ | High | Doc: `2πr_kL` (cylinder). Code: **frustum lateral area** `π(r_p+r_d)√((r_p-r_d)²+L²)` |
| 11 | **Metabolic Heat** (muscle) | `mathematics.md` L121 | `solver.py` L269-278 | ✅ | High | Match: `q_basal + activity×q_walk` × volume |
| 12 | **Metabolic Heat** (skin) | `mathematics.md` L132-134 | `solver.py` L277 + L421-422 | ✅ | High | Match: `q_basal_skin × V`; localized adds `hotspot_heat_w` |
| 13 | **Pennes Perfusion** (core temp) | `mathematics.md` L141 | `solver.py` L250-266 | ❌ | **Critical** | Doc: `T_core = 37°C`. Code: **uses `t_arterial = 35°C`** for counter-current cooling |
| 14 | **Perfusion Scale** | `mathematics.md` L146-150 | `solver.py` L265 | ✅ | High | Both: `ω_eff = ω × perfusion_scale` (0.5 for diabetic) |
| 15 | **Evaporative Cooling** (simple) | `mathematics.md` L156-161 | `solver.py` L281-300 | ⚠️ | High | Doc: simple formula. Code: **has moisture accumulation state** + same base formula |
| 16 | **Sweat Generation** | `mathematics.md` L161 | `solver.py` L293-295 | ✅ | High | Match: `S_max × max(0, (T-35)/5) × (0.5+0.5A)` |
| 17 | **Humidity Attenuation** | `mathematics.md` L156 | `solver.py` L298 | ✅ | High | Match: `(1-RH) × seal_factor` |
| 18 | **Localized Moisture Boost** | `mathematics.md` L174 | `solver.py` L476, L491 | ✅ | High | Match: `loc_moisture_boost` multiplier |
| 19 | **Ambient Convection** | `mathematics.md` L186-187 | `solver.py` L310 | ✅ | High | Match: `h_base × [1 + A(h_walk_scale-1)]` |
| 20 | **Ambient Radiation** | `mathematics.md` L191-192 | `solver.py` L316-319 | ✅ | High | Match: `εσA[(T_k+273.15)⁴ - (T_∞+273.15)⁴]` |
| 21 | **4-Node ODE System** | `mathematics.md` L202-206 | `solver.py` (not directly) | ⚠️ | Medium | Code primarily implements 6-node; 4-node is fallback when `has_localized=False` |
| 22 | **6-Node ODE: Muscle** | `mathematics.md` L213 | `solver.py` L507-512 | ✅ | High | Match: `Q_muscle + Q_perf_m + G_ms(T_si-T_m) + G_ms_loc(T_sl-T_m)` |
| 23 | **6-Node ODE: Intact Skin** | `mathematics.md` L215 | `solver.py` L514-521 | ✅ | High | Match: all terms present including `G_lat_s(T_sl-T_si)` |
| 24 | **6-Node ODE: Localized Skin** | `mathematics.md` L217 | `solver.py` L523-530 | ✅ | High | Match: all terms present including `G_lat_s(T_si-T_sl)` |
| 25 | **6-Node ODE: Intact Liner** | `mathematics.md` L219 | `solver.py` L532-536 | ✅ | High | Match: `G_sl_int(T_si-T_li) + G_lk_int(T_k-T_li) + G_lat_l(T_ll-T_li)` |
| 26 | **6-Node ODE: Localized Liner** | `mathematics.md` L221 | `solver.py` L538-542 | ✅ | High | Match: `G_sl_loc(T_sl-T_ll) + G_lk_loc(T_k-T_ll) + G_lat_l(T_li-T_ll)` |
| 27 | **6-Node ODE: Socket** | `mathematics.md` L223 | `solver.py` L544 | ✅ | High | Match: `G_lk_int(T_li-T_k) + G_lk_loc(T_ll-T_k) - Q_amb` |
| 28 | **Initial Conditions** | `mathematics.md` L259-261 | `solver.py` L618-621 | ✅ | High | Match: uniform `T_initial = 32.5°C` |
| 29 | **Activity Function** | `mathematics.md` L267-269 | `parameters.py` L181-183 | ✅ | High | Match: linear interpolation of `[0,10,20,35]` min with `[0,0,1,0]` |
| 30 | **Socket Doffing** | `mathematics.md` (not documented) | `solver.py` L360-390 | N/A | High | Code has doffing protocol; **not in documentation** |
| 31 | **Moisture Accumulation** | `mathematics.md` L156 (simple) | `solver.py` L367-492 | ⚠️ | High | Doc: stateless. Code: **stateful film `M_film` with accumulation/evaporation** |
| 32 | **Frustum/Tapered Geometry** | `mathematics.md` (not documented) | `solver.py` L137-155, L229 | N/A | High | Code implements **full frustum**; doc assumes cylinder |
| 33 | **Thermal Capacitance** | `mathematics.md` L18 | `solver.py` L103-126, L334-349 | ✅ | High | Match: `C = ρVc_p`; code computes from volumes |
| 34 | **Lateral Conductance Scale** | `mathematics.md` L108 | `solver.py` L219, L226 | ✅ | High | Match: normalized to `lateral_conductance_s = 0.04` |

---

## Critical Discrepancies (Must Fix in Documentation)

| # | Issue | Documentation Says | Code Does | Recommendation |
|---|-------|-------------------|-----------|----------------|
| 1 | **Perfusion Temperature** | `T_core = 37°C` | `t_arterial = 35°C` | Update doc: explain counter-current cooling rationale |
| 2 | **Geometry** | Simple cylinder volumes/areas | Frustum (tapered) geometry | Update doc: add frustum formulas |
| 3 | **Outer Surface Area** | `A_out = 2πr_kL` | `π(r_p+r_d)√((r_p-r_d)²+L²)` | Update doc |
| 4 | **Moisture Model** | Stateless `(1-RH)` factor | Stateful `M_film` accumulation | Update doc: describe both modes |
| 5 | **Socket Doffing** | Not documented | Implemented | Add to documentation |
| 6 | **4-Node ODE** | Primary presentation | 6-node is primary; 4-node fallback | Reorder doc to lead with 6-node |

---

## Equations That Match Perfectly ✅

The following are **correctly documented** and match code exactly:
- Volumes with α fraction split (L55-59)
- Radial conductance formulas for muscle→skin, skin→liner, liner→socket (L73-94)
- Lateral conductance formulas for skin and liner (L101-107)
- Metabolic heat generation (L121-135)
- Pennes perfusion structure (L141) — *except T_core vs t_arterial*
- Sweat generation function (L161)
- Humidity attenuation (L156)
- Ambient convection & radiation (L186-193)
- Complete 6-node ODE system (L213-224) — *all terms verified*
- Initial conditions (L259-261)
- Activity interpolation (L267-269)
- Thermal capacitance (L18)

---

## Recommended Documentation Updates

1. **mathematics.md** - Update to reflect:
   - Frustum geometry (volumes, areas, conductances with average radii)
   - `t_arterial = 35°C` instead of `T_core = 37°C` with explanation
   - Moisture accumulation state variable `M_film`
   - Socket doffing protocol
   - Lead with 6-node model as primary

2. **model_description.md** - Add note about `t_arterial` and frustum geometry

3. **limitations.md** - Already notes the simplified Pennes perfusion (good)

---

## Verification Method

This comparison was performed by:
1. Reading `docs/mathematics.md` line-by-line
2. Reading `src/amputee_thermal_model/core/solver.py` and `parameters.py` 
3. Checking each equation/constant against code implementation
4. Noting exact matches, approximations, and discrepancies

**Overall Confidence: 85%** — Core physics equations are correct; documentation lags on geometry and moisture statefulness.
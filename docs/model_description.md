# Model Description

## Physical System

The model represents a transtibial (below-knee) residual limb inside a prosthetic socket as a series of concentric cylindrical layers:

1. **Muscle / Deep Soft Tissue** (innermost)
   - Primary metabolic heat source
   - Perfused by blood (Pennes bioheat model)
   - Radius: ~40 mm

2. **Skin / Subcutaneous Tissue**
   - Interface temperature measurement target
   - Perfused, lower metabolic rate
   - Thickness: ~5 mm

3. **Prosthetic Liner**
   - Silicone, polyurethane gel, TPE, or foam/fabric
   - Thermal barrier between skin and socket
   - Thickness: 6–9 mm depending on material

4. **Prosthetic Socket**
   - Carbon fiber composite or thermoplastic
   - Outer boundary exposed to ambient
   - Thickness: ~4 mm

5. **Ambient Environment**
   - Temperature T∞ (10–30°C)
   - Relative humidity RH (0.35–0.85)
   - Convective and radiative heat transfer

## Governing Physics

### Heat Transfer Modes

1. **Conduction** between adjacent cylindrical layers
2. **Perfusion** (blood heat exchange) in muscle and skin (Pennes model)
3. **Metabolic heat generation** in muscle (basal + activity-dependent) and skin
4. **Convection** at outer socket surface to ambient air
5. **Radiation** at outer socket surface to surroundings
6. **Evaporative cooling** at skin surface (humidity-attenuated)
7. **Moisture accumulation** in liner microclimate (state-variable film model)
8. **Socket doffing** (v0.2.0 P1.4: liner and socket detached; skin exposed to room air)

### Concentric Cylinder Conduction

For radial heat conduction between concentric cylinders at radii r_in and r_out:

```
R_cond = ln(r_out / r_in) / (2πkL)
G_cond = 1/R_cond = 2πkL / ln(r_out / r_in)
```

Where:
- k = thermal conductivity (W/m·K)
- L = cylinder length (m)
- G = thermal conductance (W/K)

### Frustum (Tapered) Geometry

For a truncated cone (frustum) with proximal radius R_p and distal radius R_d over length L:

```
V = πL/3 × (R_p² + R_p·R_d + R_d²)
A_out = π(R_p + R_d) × √((R_p - R_d)² + L²)
G_cond = 2πkL / ln(R_d/R_p)  (approximate using mean radii)
```

Default geometry is cylindrical (distal_taper_ratio = 1.0). Set distal_taper_ratio < 1.0 for tapered limbs.

### Thermal Capacitance

For each layer i with volume V_i, density ρ_i, specific heat c_p,i:

```
C_i = ρ_i V_i c_p,i
```

Volume of cylindrical shell:
```
V = π(r_out² - r_in²)L
```

## Model Equations

### Standard 4-Node Model (No Localized Pathology)

State variables: T_m (muscle), T_s (skin), T_l (liner), T_k (socket)

```
C_m dT_m/dt = Q_gen,m + Q_perf,m + G_ms(T_s - T_m)

C_s dT_s/dt = Q_gen,s + Q_perf,s + G_ms(T_m - T_s) + G_sl(T_l - T_s) - Q_evap

C_l dT_l/dt = G_sl(T_s - T_l) + G_lk(T_k - T_l)

C_k dT_k/dt = G_lk(T_l - T_k) - Q_amb
```

Where:
- Q_gen,m = (q_basal_muscle + A(t)·q_walk_muscle) × V_m
- Q_gen,s = q_basal_skin × V_s
- Q_perf,i = ω_i ρ_b c_p,b V_i (T_arterial - T_i)  [Note: T_arterial ≈ 35°C, not T_core=37°C]
- Q_amb = h A_out (T_k - T_∞) + εσA_out(T_k⁴ - T_∞⁴)
- Q_evap = S(T_s, A) × (1-RH) × η_seal × (1 - M_film/M_max)  [with moisture accumulation]

### Moisture Accumulation Model

Sweat film mass per unit area M_film (kg/m²) evolves as:

```
dM_film/dt = S_gen(T_s, A) - S_evap(M_film, RH)
```

Where:
- S_gen = sweat generation rate (kg/m²/s), active when T_s > T_sweat_onset
- S_evap = evaporation rate, limited by humidity and film saturation; the film can dry after sweating stops because evaporation no longer depends on concurrent sweat production
- M_max ≈ 0.5 kg/m² (maximum film before complete saturation)
- Evaporative cooling Q_evap = S_evap × h_fg × A_skin (latent heat times skin area)

When M_film → M_max, evaporative cooling is fully suppressed (liner microclimate saturated).

### Socket Doffing Model

During socket doffing (t ∈ [t_doff_start, t_doff_start + t_doff_duration)), v0.2.0 P1.4:
- The skin–liner contact is removed. Skin loses heat to room air through the outer half of the skin layer by convection and radiation, and its moisture film evaporates freely.
- The detached liner and socket cool in air and are reattached at re-donning.
- The topology is fixed per integration segment.

The v0.1 model, which set liner and socket conductances to 1e10 W/K and applied ×2 area and ×3 h, is available as `doffing_model="legacy"`. It is stiff and runs with LSODA. See [mathematics.md](mathematics.md#socket-doffing-v020-p14).

### Activity Function A(t)

Defines metabolic heat increase during walking:
- Rest: A = 0
- Walk: A = 1
- Standard protocol: 0–10 min rest, 10–20 min walk, 20–35 min rest
- A(t) is a step function (zero-order hold) since v0.2.0; the solver integrates
  piecewise between breakpoints. The v0.1.x linear interpolation is available
  as `interpolation="linear"` for reproducing old results only.

### Localized Pathology Extension (6-Node Model)

Splits skin and liner into intact (int) and localized (loc) zones with fraction α:

```
C_m dT_m/dt = Q_gen,m + Q_perf,m + G_ms_int(T_si - T_m) + G_ms_loc(T_sl - T_m)

C_si dT_si/dt = Q_gen,si + Q_perf,si + G_ms_int(T_m - T_si) + G_sl_int(T_li - T_si) - Q_evap_si + G_lat_s(T_sl - T_si)

C_sl dT_sl/dt = Q_gen,sl + Q_perf,sl + G_ms_loc(T_m - T_sl) + G_sl_loc(T_ll - T_sl) - Q_evap_sl + G_lat_s(T_si - T_sl)

C_li dT_li/dt = G_sl_int(T_si - T_li) + G_lk_int(T_k - T_li) + G_lat_l(T_ll - T_li)

C_ll dT_ll/dt = G_sl_loc(T_sl - T_ll) + G_lk_loc(T_k - T_ll) + G_lat_l(T_li - T_ll)

C_k dT_k/dt = G_lk_int(T_li - T_k) + G_lk_loc(T_ll - T_k) - Q_amb
```

Pathology-specific modifications:
- **Pre-ulcer hotspot**: Extra Q_gen,sl (inflammatory heat), normal G_sl_loc
- **Ulcer/wound**: Gap resistance at G_sl_loc, increased moisture, reduced lateral conduction
- **Diabetic/vascular**: Reduced perfusion_scale globally
- **Comorbid (diabetic + hotspot/ulcer)**: Combined reduced perfusion + localized heat/gap

### Comorbid Conditions

| Condition | Perfusion | Hotspot Heat | Gap Resistance | Moisture Boost | Notes |
|-----------|-----------|--------------|----------------|----------------|-------|
| diabetic_pre_ulcer | 0.5 | 1.0 W | 0 | 1.0 | Diabetic perfusion + inflammatory heat |
| diabetic_ulcer | 0.45 | 0.5 W | 1.5 K/W | 2.0 | Combined severe impairment |

## Parameter Values

### Baseline Thermal Properties

| Layer | k (W/m·K) | ρ (kg/m³) | c_p (J/kg·K) | Source |
|-------|-----------|-----------|--------------|--------|
| Muscle | 0.50 | 1060 | 3600 | IT'IS / Pennes |
| Skin | 0.42 | 1100 | 3500 | Bioheat literature |
| Silicone liner | 0.16 | 1120 | 1350 | Within the 0.085–0.266 W/m·K liner range of Klute et al. 2007 (doi:10.1080/03093640601042554) |
| PU gel liner | 0.14 | 1080 | 1450 | As above |
| TPE liner | 0.18 | 960 | 1600 | Composite data |
| Foam/fabric | 0.085 | 350 | 1300 | Pelite data |
| Socket (CF) | 0.15 | 1500 | 1200 | Composite data |
| Blood | 0.50 | 1050 | 3600 | Standard |

### Physiological Parameters

| Parameter | Value | Range | Notes |
|-----------|-------|-------|-------|
| q_basal_muscle | 700 W/m³ | 500–1000 | Basal metabolism |
| q_walk_muscle | 2800 W/m³ | 2000–4000 | Activity-induced |
| q_basal_skin | 360 W/m³ | 300–500 | Skin metabolism |
| ω_muscle | 0.0005 1/s | 0.0003–0.001 | Perfusion rate |
| ω_skin | 0.0004 1/s | 0.0002–0.0008 | Perfusion rate |
| T_core | 37°C | — | Core blood temperature |
| T_arterial | 35°C | 34–36 | Peripheral arterial temp (counter-current cooled) |
| T_sweat_onset | 35°C | 34.5–35.5 | Sweating threshold |
| Max sweat flux | 200 W/m² | 100–400 | Evaporative capacity |
| M_max | 0.5 kg/m² | 0.3–0.8 | Max sweat film in liner |

### Environmental Parameters

| Parameter | Value | Range |
|-----------|-------|-------|
| h_base | 6 W/m²·K | 5–15 |
| h_walk_scale | 2.0 | 1.5–3.0 |
| ε (emissivity) | 0.88 | 0.85–0.92 |
| η_seal (liner) | 0.05–0.30 | Material-dependent |

### Geometry

Default residual limb segment:
- Length: 140 mm (range 100–200 mm)
- Muscle radius: 40 mm (range 30–55 mm)
- Skin thickness: 5 mm (range 3–8 mm)
- Socket thickness: 4 mm (range 2–7 mm)
- Liner thickness: 6–9 mm (material-dependent)
- Distal taper ratio: 1.0 (range 0.6–1.0, 1.0 = cylinder)

### Numerical Solution

The coupled ODE system is solved using `scipy.integrate.solve_ivp` with:
- Method: RK45 (explicit Runge-Kutta 4/5)
- Default tolerances: rtol=1e-6, atol=1e-8
- Max step: 30 seconds
- Time span: 0–35 minutes (2100 seconds) or extended for doffing protocols
- Output points: 200 (default)

Initial conditions (v0.2.0 P1.3): steady state with the prosthesis on by default; `donning` (bare-limb equilibrium, liner and socket at ambient) and `uniform` (all nodes at `initial_temp`, the v0.1 behaviour with default 32.5 °C) are available. See [mathematics.md](mathematics.md#initial-conditions-v020-p13).
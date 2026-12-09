# Mathematical Formulation

## Notation

### Geometry
- L: Residual limb segment length [m]
- r_m: Outer radius of muscle layer [m]
- r_s: Outer radius of skin layer [m]
- r_l: Outer radius of liner [m]
- r_k: Outer radius of socket [m]
- α: Localized zone fraction (0 < α < 1)

### Thermal Properties
- k_i: Thermal conductivity of layer i [W/m·K]
- ρ_i: Density of layer i [kg/m³]
- c_p,i: Specific heat of layer i [J/kg·K]
- V_i: Volume of layer i [m³]
- C_i = ρ_i V_i c_p,i: Thermal capacitance [J/K]

### State Variables
- T_m: Muscle temperature [°C]
- T_si: Intact skin temperature [°C]
- T_sl: Localized skin temperature [°C]
- T_li: Intact liner temperature [°C]
- T_ll: Localized liner temperature [°C]
- T_k: Socket temperature [°C]
- T_∞: Ambient temperature [°C]
- RH: Relative humidity [0, 1]

### Heat Transfer Coefficients
- G_ij: Conductance between nodes i and j [W/K]
- h: Convective heat transfer coefficient [W/m²·K]
- ε: Surface emissivity [-]
- σ = 5.67×10⁻⁸: Stefan-Boltzmann constant [W/m²·K⁴]

### Physiological
- ω_i: Blood perfusion rate in layer i [1/s]
- ρ_b, c_p,b: Blood density and specific heat
- T_core: Core arterial blood temperature [°C]
- q_gen,i: Volumetric heat generation in layer i [W/m³]
- Q_evap: Evaporative heat loss [W]

## Volume Calculations

### Layer Volumes (Full Cylinder)
```
V_m = π r_m² L
V_s = π (r_s² - r_m²) L
V_l = π (r_l² - r_s²) L
V_k = π (r_k² - r_l²) L
```

### Localized Zone Volumes (Fraction α)
```
V_si = (1-α) V_s          # Intact skin
V_sl = α V_s              # Localized skin
V_li = (1-α) V_l          # Intact liner
V_ll = α V_l              # Localized liner
```

## Conductance Calculations

### Radial Conductances (Cylindrical Geometry)

For conduction between layers at radii r_in and r_out with effective conductivity k_eff:

```
G = 2π k_eff L / ln(r_out / r_in)
```

#### Muscle → Skin (Shared muscle, split skin)
```
G_ms_int = 2π k_m L / ln(r_s / r_m) × (1-α)
G_ms_loc = 2π k_m L / ln(r_s / r_m) × α
```

#### Skin → Liner
```
R_sl_int = ln(r_l / r_s) / (2π k_s_int L (1-α))
R_sl_loc = ln(r_l / r_s) / (2π k_s_loc L α) + R_gap / (α 2π r_s L)

G_sl_int = 1/R_sl_int
G_sl_loc = 1/R_sl_loc
```
Where R_gap is additional interface resistance for ulcer/wound.

#### Liner → Socket
```
R_lk_int = ln(r_k / r_l) / (2π k_l L (1-α))
R_lk_loc = ln(r_k / r_l) / (2π k_l L α)

G_lk_int = 1/R_lk_int
G_lk_loc = 1/R_lk_loc
```

### Lateral Conductances (Intact ↔ Localized)

Approximate lateral conduction across the interface between zones:

```
A_lat = α(1-α) 2π r_s L    # Interface area at skin-liner boundary
ℓ_lat = π r_s α           # Characteristic distance
k_eff_lat = (k_s_int + k_s_loc) / 2

G_lat_s = k_eff_lat A_lat / ℓ_lat × scale_factor
G_lat_l = k_l A_lat / ℓ_lat × scale_factor
```
Where scale_factor normalizes to default lateral_conductance_s = 0.04 W/K.

### Outer Surface Area
```
A_out = 2π r_k L
```

## Heat Source Terms

### Metabolic Heat Generation

Muscle (activity-dependent):
```
Q_gen,m(t) = [q_basal_muscle + A(t) × q_walk_muscle] × V_m
```

Split for localized model:
```
Q_gen,m_int = Q_gen,m × (1-α)
Q_gen,m_loc = Q_gen,m × α
```

Skin (basal only, plus localized pathology):
```
Q_gen,si = q_basal_skin × V_si
Q_gen,sl = q_basal_skin × V_sl + Q_hotspot
```
Where Q_hotspot is extra inflammatory heat for pre-ulcer condition.

### Pennes Perfusion Heat Exchange

For each perfused layer i:
```
Q_perf,i = ω_i ρ_b c_p,b V_i (T_core - T_i)
```

With pathology scaling:
```
ω_i_eff = ω_i × perfusion_scale
```
- perfusion_scale = 1.0 (healthy)
- perfusion_scale ≈ 0.5 (diabetic/vascular)
- perfusion_scale ≈ 0.8 (ulcer/wound)

### Evaporative Cooling

At skin surface (both intact and localized):
```
Q_evap = S(T_skin, A(t)) × max(0, 1-RH) × η_seal × A_skin
```

Sweat generation function:
```
S(T, A) = S_max × max(0, (T - T_sweat_onset)/5) × (0.5 + 0.5A)
```

Where:
- S_max = max_sweat_flux_w_m2 [W/m²]
- T_sweat_onset = sweat_onset_skin_c [°C]
- A(t) = activity level [0, 1]
- η_seal = liner_seal_factor (material-dependent moisture escape)
- RH = relative humidity
- A_skin = skin surface area for each zone

Localized moisture boost for ulcer/wound:
```
η_seal_loc = η_seal × loc_moisture_boost
```

### Ambient Heat Loss (Socket Outer Surface)

Combined convection and radiation:
```
Q_amb = Q_conv + Q_rad
```

Convection:
```
Q_conv = h(t) A_out (T_k - T_∞)
h(t) = h_base × [1 + A(t)(h_walk_scale - 1)]
```

Radiation (temperatures in Kelvin):
```
Q_rad = ε σ A_out [(T_k + 273.15)⁴ - (T_∞ + 273.15)⁴]
```

## Complete ODE System

### 4-Node Model (Standard)

State vector: y = [T_m, T_s, T_l, T_k]ᵀ

```
C_m dy₀/dt = Q_gen,m + Q_perf,m + G_ms(y₁ - y₀)
C_s dy₁/dt = Q_gen,s + Q_perf,s + G_ms(y₀ - y₁) + G_sl(y₂ - y₁) - Q_evap
C_l dy₂/dt = G_sl(y₁ - y₂) + G_lk(y₃ - y₂)
C_k dy₃/dt = G_lk(y₂ - y₃) - Q_amb
```

### 6-Node Model (Localized)

State vector: y = [T_m, T_si, T_sl, T_li, T_ll, T_k]ᵀ

```
C_m dy₀/dt = Q_gen,m + Q_perf,m + G_ms_int(y₁ - y₀) + G_ms_loc(y₂ - y₀)

C_si dy₁/dt = Q_gen,si + Q_perf,si + G_ms_int(y₀ - y₁) + G_sl_int(y₃ - y₁) - Q_evap_si + G_lat_s(y₂ - y₁)

C_sl dy₂/dt = Q_gen,sl + Q_perf,sl + G_ms_loc(y₀ - y₂) + G_sl_loc(y₄ - y₂) - Q_evap_sl + G_lat_s(y₁ - y₂)

C_li dy₃/dt = G_sl_int(y₁ - y₃) + G_lk_int(y₅ - y₃) + G_lat_l(y₄ - y₃)

C_ll dy₄/dt = G_sl_loc(y₂ - y₄) + G_lk_loc(y₅ - y₄) + G_lat_l(y₃ - y₄)

C_k dy₅/dt = G_lk_int(y₃ - y₅) + G_lk_loc(y₄ - y₅) - Q_amb
```

## Numerical Implementation

### Time Integration

Using `scipy.integrate.solve_ivp` with RK45 method:

```python
sol = solve_ivp(
    ode_system,
    t_span=(0, t_final),
    y0=initial_temperatures,
    t_eval=time_points,
    method='RK45',
    rtol=1e-6,
    atol=1e-8,
    max_step=30.0,
)
```

### ODE Function Structure

```python
def ode_system(t, y):
    activity = activity_function(t)
    # Compute all heat rates at current state
    # Return dy/dt
    return dydt
```

### Initial Conditions

All nodes initialized to uniform temperature:
```
y0 = [T_initial] × N_nodes
```
Default: T_initial = 32.5°C (typical resting skin temperature)

### Activity Function

Piecewise linear interpolation of protocol:
```
t_min = [0, 10, 20, 35]     # Protocol time points [min]
A = [0, 0, 1, 0]            # Activity levels
```
Linear interpolation gives A(t) for any t.

## Dimensionless Groups

For analysis, the following dimensionless numbers characterize the system:

### Biot Number (Surface Convection vs Internal Conduction)
```
Bi = h L_c / k
L_c = V/A (characteristic length)
```

### Fourier Number (Transient Conduction)
```
Fo = α t / L_c²
α = k/(ρ c_p) (thermal diffusivity)
```

### Perfusion Number (Perfusion vs Conduction)
```
Pe = ω ρ_b c_p,b L_c² / k
```

These determine the relative importance of different heat transfer mechanisms and guide model simplification.

## Energy Balance Verification

For an isolated system (no sources/sinks, no ambient exchange):
```
d/dt Σ C_i T_i = 0
```
Total internal energy is conserved. Numerically verified to machine precision (~1e-16 relative error).

## Sensitivity Analysis

Key parameters ranked by influence on skin temperature:
1. h_base (convective coefficient) - direct ambient coupling
2. q_walk_muscle_vol (activity heat) - main transient driver
3. perfusion_scale - modulates core heat delivery
4. liner k, thickness - thermal resistance
5. RH, η_seal - evaporative cooling
6. Socket ε, k - secondary ambient coupling
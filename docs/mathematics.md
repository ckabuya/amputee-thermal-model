# Mathematical Formulation

## Notation

### Geometry
- L: Residual limb segment length [m]
- r_m_p: Outer radius of muscle layer at proximal end [m]
- r_s_p: Outer radius of skin layer at proximal end [m]
- r_l_p: Outer radius of liner at proximal end [m]
- r_k_p: Outer radius of socket at proximal end [m]
- taper: Distal-to-proximal radius ratio (0 < taper ≤ 1, 1.0 = cylinder)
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
- M_film_intact: Moisture film mass on intact skin [kg/m²]
- M_film_loc: Moisture film mass on localized skin [kg/m²]

### Heat Transfer Coefficients
- G_ij: Conductance between nodes i and j [W/K]
- h: Convective heat transfer coefficient [W/m²·K]
- ε: Surface emissivity [-]
- σ = 5.67×10⁻⁸: Stefan-Boltzmann constant [W/m²·K⁴]

### Physiological
- ω_i: Blood perfusion rate in layer i [1/s]
- ρ_b, c_p,b: Blood density and specific heat
- T_core: Core arterial blood temperature [°C] (≈ 37°C)
- T_arterial: Peripheral arterial temperature after counter-current cooling [°C] (≈ 35°C)
- q_gen,i: Volumetric heat generation in layer i [W/m³]
- Q_evap: Evaporative heat loss [W]

## Volume Calculations

### Frustum (Tapered) Geometry

The residual limb is modeled as a frustum (truncated cone) tapering from proximal to distal:

```
r_proximal = r_p
r_distal   = r_p × taper
```

Volume of a frustum segment between radii r₁ and r₂ over length L:

```
V = (πL/3) × (r₁² + r₁r₂ + r₂²)
```

#### Layer Volumes (Frustum)

```
V_muscle = (πL/3) × (r_mp² + r_mp·r_md + r_md²)

V_skin_total = (πL/3) × ((r_sp² - r_mp²) + (r_sp·r_sd - r_mp·r_md) + (r_sd² - r_md²))

V_liner_total = (πL/3) × ((r_lp² - r_sp²) + (r_lp·r_ld - r_sp·r_sd) + (r_ld² - r_sd²))

V_socket = (πL/3) × ((r_kp² - r_lp²) + (r_kp·r_kd - r_lp·r_ld) + (r_kd² - r_ld²))
```

Where `r_md = r_mp × taper`, `r_sd = r_sp × taper`, etc.

#### Localized Zone Volumes (Fraction α)

```
V_si = (1-α) V_skin_total      # Intact skin
V_sl = α V_skin_total          # Localized skin
V_li = (1-α) V_liner_total     # Intact liner
V_ll = α V_liner_total         # Localized liner
```

### Cylinder Special Case (taper = 1.0)

When `taper = 1.0`, all radii are constant along length and formulas reduce to cylindrical:

```
V_muscle = π r_m² L
V_skin   = π (r_s² - r_m²) L
V_liner  = π (r_l² - r_s²) L
V_socket = π (r_k² - r_l²) L
```

## Conductance Calculations

### Radial Conductances (Frustum Geometry): half-layer series resistances

*Revised in v0.2.0 (P0.2).* Each node is the mean temperature of its own layer.
The resistance between two adjacent nodes is therefore the outer half of the
inner layer (with **its** conductivity) in series with the inner half of the
outer layer (with **its** conductivity). Mean radii are used for the frustum:
r_m, r_s, r_l, r_k = (proximal + distal) / 2.

Building blocks (full circumference, length L):
```
R_core      = 1 / G_core(x)                  # solid muscle cylinder, mean → surface (P2.3)
R_half(k, a, b) = ln(b/a) / (4π k L)         # half of annulus a..b (node at √(ab))
```
**Muscle core resistance (revised in P2.3).** With Pennes perfusion
β = ω·F·s·ρ_b c_b, the steady excess temperature in a solid cylinder with
uniform generation is A·I₀(m r), m = √(β/k). Equating the surface flux to
G (T_mean − T_surface) gives, with x = m·R:
```
G_core = 2π k_m L · x I₁(x) / (I₀(x) − 2 I₁(x)/x)        → 8π k_m L as x → 0
```
- x ≈ 2.5 at rest and 4.9 while walking (F = 4). G_core is then 1.23× and 1.72× the parabolic value 8π k_m L.
- G_core is re-evaluated in the ODE from the current muscle flow multiplier F (hyperemia), so the muscle → skin conductance rises during walking.
- `muscle_core_model="uniform"` keeps R_core = 1/(8π k_m L), the P0.2 value. That value is the solution for uniform generation **without** perfusion (T_mean − T_surface = q r²/(8k)).
- The 1-D finite-volume reference (P2.3) showed that the uniform value under-predicts the interface walking response by 0.4–0.75 °C.
Placing annular nodes at the log-mean radius √(r_in·r_out) splits the layer
resistance ln(r_out/r_in)/(2πkL) into two equal halves.

A sector of angular fraction f has resistance R_full / f, so the intact zone
uses (1−α) and the localized zone uses α.

#### Muscle → Skin (shared muscle node, split skin)
```
R_ms_int = [R_core + R_half(k_s,     r_m, r_s)] / (1−α)
R_ms_loc = [R_core + R_half(k_s_loc, r_m, r_s)] / α
```

#### Skin → Liner
```
R_sl_int = [R_half(k_s,     r_m, r_s) + R_half(k_l, r_s, r_l)] / (1−α)
R_sl_loc = [R_half(k_s_loc, r_m, r_s) + R_half(k_l, r_s, r_l)] / α + R_gap / (α 2π r_s L)
```
R_gap is the area-specific ulcer/dressing resistance (m²·K/W).

#### Liner → Socket
```
R_lk_int = [R_half(k_l, r_s, r_l) + R_half(k_k, r_l, r_k)] / (1−α) + gap_r / ((1−α) 2π r_l L)
R_lk_loc = [R_half(k_l, r_s, r_l) + R_half(k_k, r_l, r_k)] / α     + gap_r / (α 2π r_l L)
```
gap_r is the area-specific liner–socket fit resistance (m²·K/W).

#### Socket → surface
```
R_socket_out = R_half(k_k, r_l, r_k)
```
in series with surface convection and radiation (see Ambient Heat Loss).

**Check (telescoping identity).** With identical zone properties, the series sum
from the muscle node to the outer socket surface is
`R_core + R_skin + R_liner + R_socket`, each layer once and with its own k.
This is asserted in `tests/test_solver.py::TestLayerConductances`.

**v0.1.x formulas (superseded).** `G_ms = 2πk_m L/ln(r_s/r_m)`,
`R_sl = ln(r_l/r_s)/(2πk_s L)` and `R_lk = ln(r_k/r_l)/(2πk_l L)` applied each
conductivity to the next annulus outward. For the default silicone liner,
the liner resistance came out at 0.34 K/W instead of 0.89 K/W, the socket
conductivity was unused, and `k_skin_loc` changed the liner path.

### Lateral Conductances (Intact ↔ Localized), v0.2.0 P1.2

Circumferential conduction within each layer. The localized sector (angle 2πα)
meets the intact sector at **two** boundaries. Each path runs from the localized
node (mid-arc) to the boundary, an arc of πα·r, then to the intact node, an arc
of π(1−α)·r, through the layer cross-section (thickness t × length L):
```
R_boundary = π r_mid (α / k_loc + (1 − α) / k_int) / (t L)
G_lat      = lateral_coupling_scale × 2 / R_boundary
```
- Skin: t = r_s − r_m, r_mid = (r_m + r_s)/2, k_loc = k_skin_loc, k_int = k_skin.
- Liner: t = r_l − r_s, k_loc = k_int = k_liner.

Default geometry gives G_lat_s ≈ 0.0043 W/K. The v0.1.x formula gave 0.093 W/K:
it used an area α(1−α)·2πrL that ignores layer thickness, and multiplied by
`lateral_conductance_s / 0.04`, which was documented in W/K. That formula is
available as `lateral_model="legacy"`.

**Split socket (LS1, opt-in, `socket_nodes = 2`).** By default both zones share
one socket node, as if the socket conducted perfectly sideways. With two nodes,
each zone has its share of the socket's capacity, outer area and outer half-wall
(1 − α and α), and
```
G_lat_k = lateral_coupling_scale × socket_lateral_scale × 2 / R_boundary
```
with t = r_k − r_l and k_loc = k_int = k_socket. The default remains one node.

**Edge resistance of a sector (LC1, opt-in, `lateral_model = "sector_edge"`).** The
formula above conducts from the middle of one sector to the middle of the other.
Heat really crosses the lesion's edge over a few millimetres. With K = k·t,
U the layer's exchange with its neighbours per area (radial conduction, plus
resting perfusion in the skin and the room for the socket), λ = √(K/U) and w half
the sector's arc, the resistance from a sector's mean temperature to its edge is
```
R     = (λ/K) [coth(w/λ) − λ/w]          (m K/W, per metre of limb)
G_lat = lateral_coupling_scale × 2 L / (R_loc + R_int)
```
in skin, liner and split socket. For weak exchange R → w/(3K), so this is at least
three times the default conductance; for the default geometry it is 15–23 times.
The neighbours are treated as uniform, so it probably overstates the exchange.
Evidence: [hypotheses/LC1_lesion_contrast.md](hypotheses/LC1_lesion_contrast.md).

### Outer Surface Area (Frustum)

Lateral surface area of frustum:
```
A_out = π (r_kp + r_kd) √((r_kp - r_kd)² + L²)
```

For cylinder (taper = 1.0): `A_out = 2π r_k L`

## Heat Source Terms

### Metabolic Heat Generation

Muscle (activity-dependent):
```
Q_gen,m(t) = [q_basal_muscle + A(t) × q_walk_muscle] × V_muscle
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
Where Q_hotspot = `hotspot_heat_w` is a fixed extra heat source. It defaults to 0
since v0.2.0 (P1.2), where inflammation is modelled as local skin hyperemia
(below). A 1 W source over a 15 % lesion is ≈ 170 W/m², about 3× the
whole-body resting metabolic heat flux, and is not bounded by blood temperature.

### Pennes Perfusion Heat Exchange

For each perfused layer i:
```
Q_perf,i = ω_i × perfusion_scale × F_i × ρ_b × c_p,b × V_i × (T_art - T_i)
```

With pathology scaling:
```
ω_i_eff = ω_i × perfusion_scale
```
- perfusion_scale = 1.0 (healthy)
- perfusion_scale ≈ 0.5 (diabetic/vascular)
- perfusion_scale ≈ 0.8 (ulcer/wound)

When T_tissue < T_art, perfusion WARMS the tissue; when T_tissue > T_art it COOLS it.

**Local inflammation (v0.2.0 P1.2).** Localized-zone skin perfusion is
`ω_skin × loc_perfusion_scale`. Inflamed or wound-bed skin is warmed by extra
arterial blood, so it can never exceed T_art. The pre-ulcer prior (3 ± 1)
gives hotspot differences of ≈ 0.2–1.5 °C at 10 °C, smaller in warm rooms.

#### Exercise hyperemia (v0.2.0 P0.5)

Muscle flow is multiplied by F = F_muscle; skin flow is not (F_skin = 1):
```
F = 1 + (H − 1) · clip(a_perf, 0, 1)
da_perf/dt = (activity(t) − a_perf) / τ
```
`a_perf` is an ODE state (the last element of y). It starts at the initial
activity level. Defaults: H = `hyperemia_factor` = 4, τ = `hyperemia_tau_s` = 20 s.

#### Flow-dependent arterial temperature (v0.2.0 P0.5)

Blood cools on its way down the limb by counter-current exchange. Faster flow
leaves less time for pre-cooling:
```
T_art = T_core − (T_core − T_arterial) / F^n
```
- T_arterial = 35 °C is the **resting** value; T_core = 37 °C.
- n = `arterial_flow_exponent` = 1 by default. With n = 0, T_art is fixed at
  T_arterial (v0.1.x behaviour).
- T_art applies to the muscle and both skin zones.

#### Exercise rise of core temperature (v0.2.0 P1.6)

Central blood warms during exercise, so the whole arterial curve shifts:
```
T_art = T_core + δ − (T_core − T_arterial) / F^n
dδ/dt = (ΔT_walk · activity − δ) / τ_core
```
- ΔT_walk = `core_rise_walk_c` = 0.3 °C, τ_core = `core_tau_s` = 900 s (assumptions for slow walking).
- δ is an ODE state (last entry of the state vector). It is driven only by the prescribed activity: the coupling is one-way, because the residual limb is too small to affect core temperature.
- δ starts at its equilibrium for the initial activity (0 at rest), or at 0 for the uniform start.
- `core_model="fixed"` keeps δ = 0 (behaviour before P1.6).
- Steady state: δ = ΔT_walk · activity, also used for the bare-limb balance.

H, τ and n are modelling assumptions. See the sensitivity table in
[changes/v0.2.0_physics_revision.md](changes/v0.2.0_physics_revision.md#p05-exercise-hyperemia-flow-dependent-arterial-temperature-energy-closure-published-protocols).

#### Energy identity

At every instant, for both the 6-node and 4-node models:
```
Σ_i C_i dT_i/dt = Q_metabolic + Q_perfusion − Q_evaporation − Q_ambient
```
`create_ode_system(...).heat_terms(t, y)` returns each term; the test suite
checks the identity to relative 1e-9 and its time integral to 0.2 %.

### Sweat, Microclimate Vapour and Evaporation (v0.2.0 P1.1)

Each skin zone has a liquid film state M_film (kg/m²). The vapour pressure in
the thin skin–liner microclimate is algebraic: it relaxes in δ²/D_v ≈ ms.

**Sweat production** (kg/m²/s):
```
sweat = (max_sweat_flux / L_v) · min(1, max(0, (T_skin − T_onset)/5)) · (0.5 + 0.5·A)
```
L_v = 2.43×10⁶ J/kg; T_onset = 33 °C. Thermoregulatory sweating needs mean skin
above about 33 °C. The ulcer zone multiplies sweat by `loc_moisture_boost`.

**Vapour path** (two conductances in series, driven by the vapour-pressure deficit):
```
skin ──[ g_skin = w_film·g_wet + (1 − w_film)·g_dry ]──> microclimate p_mc ──[ g_x ]──> ambient p_a

w_film = min(1, M_film / M_cap)                   # wetted fraction of skin
g_wet  = D_v / (R_v T δ) = 1.77×10⁻⁶ kg/(m² s Pa) # δ ≈ 0.1 mm contact gap
g_dry  = 6.6×10⁻¹⁰ kg/(m² s Pa)                   # stratum corneum (TEWL ≈ 8 g/m²/h)
g_x    = liner_seal_factor · LR · h_c / L_v       # Lewis relation, LR = 16.5 K/kPa
p_s    = p_sat(T_skin),  p_a = RH · p_sat(T_ambient)

E      = max(0, g_skin·g_x/(g_skin + g_x) · (p_s − p_a))   # net vapour escape (kg/m²/s)
p_mc   = p_s − E / g_skin,  RH_mc = p_mc / p_s
```
p_sat is the Magnus formula (Alduchov & Eskridge 1996).

**Film balance:**
```
dM_film/dt = sweat − E·(g_wet/g_skin) − max(0, M_film − M_cap)/τ_drip
```
M_cap = 0.03 kg/m² and τ_drip = 60 s. The g_wet/g_skin share of E comes from
the film; the rest is diffusion that the body supplies.

**Latent heat.** Vapour that cannot escape condenses at the skin–liner interface,
which is at skin temperature at this resolution, and returns its latent heat
there. The limb therefore loses only the heat carried by escaping vapour:
```
Q_evap = L_v · E · A_skin
```

Consequences:
- Under a sealed gel liner (g_x ≪ g_dry) the microclimate is near saturation
  (RH_mc > 0.9) and ambient RH barely matters.
- Through a vapour-permeable liner, RH matters (RH 0 → 0.9: +0.23 °C peak skin
  at 30 °C with `liner_seal_factor = 0.05`).

`moisture_model="legacy_film"` restores the v0.1.x film model, which used
(1 − RH) in place of the deficit, a 0.5 kg/m² capacity, evaporation that fell
as the film grew, and removed all evaporated latent heat.

### Ambient Heat Loss (Socket Outer Surface)

Convection and radiation are combined into one surface coefficient:
```
h_conv(t) = h_base × [1 + A(t)(h_walk_scale − 1)]
h_rad     = ε σ (T_s² + T_∞²)(T_s + T_∞)        # kelvin; h_rad (T_s − T_∞) = εσ(T_s⁴ − T_∞⁴)
Q_amb     = (T_k − T_∞) / (R_socket_out + 1 / ((h_conv + h_rad) A_out))
```
The outer half of the socket wall (`R_socket_out`) sits in series with the
surface (added in v0.2.0, P0.2). With `R_socket_out = 0`, the formula reduces
exactly to the v0.1.x expression `h A (T_k − T_∞) + εσA(T_k⁴ − T_∞⁴)`. h_rad is
evaluated at the node temperature T_s = T_k + 273.15; for a 4 mm socket the
resulting error in h_rad is below 0.5 %.

### Socket Doffing (v0.2.0 P1.4)

While doffed (t ∈ [t_start, t_start + t_dur), `doffing_model="bare_limb"`), the network changes topology:

```
G_sl,z = 0                                         (no skin-liner contact)
Q_skin_out,z = (T_sz − T_∞) / (R_skin_half,z/f_z [+ R_dressing] + 1/(h_z A_z))
h_z = h_base(1 + a(h_walk_scale − 1)) + 4 ε_skin σ T̄³,   ε_skin = 0.98
Q_liner_in,z = (T_lz − T_∞) / (R_liner_half/f_z + 1/(h_base A_z))     (inner face, convection only)
Q_socket     = ambient_heat_loss(T_k, activity = 0)                      (off the body)
```

- **Skin moisture:** the film evolves under the P1.1 vapour model with `liner_seal_factor = 1`.
- **Energy accounting:** `Q_ambient = Q_socket + Σ_z (Q_skin_out,z + Q_liner_in,z)`, so the energy identity holds in both topologies.
- **Observable while doffed:** the exposed skin surface, `T_surf,z = T_sz − Q_skin_out,z · R_skin_half,z/f_z`.
- **Bare-limb steady state:** the P1.3 bare-limb equilibrium uses the same law, so a long doffing converges to it.
- **Integration:** the window edges are integration breakpoints, and the topology is constant within each segment.

`doffing_model="legacy"` reproduces v0.1: G_sl, G_lk → 1e10 W/K, socket area ×2, h ×3. This merges skin, liner and socket into one node and is stiff (time constants of about 10⁻⁸ s). It is integrated with LSODA; `ThermalParameters.solver_method` selects the `solve_ivp` method.

## Complete ODE System

### 6-Node Model (Localized Pathology) — Primary Model

State vector: y = [T_m, T_si, T_sl, T_li, T_ll, T_k]ᵀ

```
C_m dy₀/dt = Q_gen,m + Q_perf,m + G_ms_int(y₁ - y₀) + G_ms_loc(y₂ - y₀)

C_si dy₁/dt = Q_gen,si + Q_perf,si + G_ms_int(y₀ - y₁) + G_sl_int(y₃ - y₁) - Q_evap_si + G_lat_s(y₂ - y₁)

C_sl dy₂/dt = Q_gen,sl + Q_perf,sl + G_ms_loc(y₀ - y₂) + G_sl_loc(y₄ - y₂) - Q_evap_sl + G_lat_s(y₁ - y₂)

C_li dy₃/dt = G_sl_int(y₁ - y₃) + G_lk_int(y₅ - y₃) + G_lat_l(y₄ - y₃)

C_ll dy₄/dt = G_sl_loc(y₂ - y₄) + G_lk_loc(y₅ - y₄) + G_lat_l(y₃ - y₄)

C_k dy₅/dt = G_lk_int(y₃ - y₅) + G_lk_loc(y₄ - y₅) - Q_amb
```

Plus moisture film state equations (two additional states) and the perfusion activation:
```
dM_film_si/dt = sweat_gen_si - sweat_evap_si
dM_film_sl/dt = sweat_gen_sl - sweat_evap_sl
da_perf/dt    = (activity - a_perf) / τ
```

### 4-Node Model (Standard, No Localized Pathology)

State vector: y = [T_m, T_s, T_l, T_k]ᵀ

```
C_m dy₀/dt = Q_gen,m + Q_perf,m + G_ms(y₁ - y₀)
C_s dy₁/dt = Q_gen,s + Q_perf,s + G_ms(y₀ - y₁) + G_sl(y₂ - y₁) - Q_evap
C_l dy₂/dt = G_sl(y₁ - y₂) + G_lk(y₃ - y₂)
C_k dy₃/dt = G_lk(y₂ - y₃) - Q_amb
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
    # Update moisture film states
    # Return dy/dt
    return dydt
```

### Initial Conditions (v0.2.0 P1.3)

`simulate_subject(initial_state=...)`:

- **`steady_state`** (default): the temperature vector solves
  `C⁻¹·f(t0, [T, 0, 0, a0]) = 0` (`scipy.optimize.root`). This is equilibrium with the
  prosthesis on, at the activity level `a0` at t0, with the moisture film at 0.
- **`donning`**: liner and socket start at ambient. Muscle and skin start at the
  **bare-limb equilibrium**, which solves three heat balances (muscle, intact
  skin, localized skin) with the same metabolism, perfusion and lateral terms
  as the full model. Each skin zone *z* (area fraction f_z) loses heat by:
  ```
  Q_out,z = (T_z − T_amb) / (R_skin_half,z / f_z + 1/(h_z A_z))  +  L_v · E_TEWL,z · A_z
  h_z     = h_base + 4 ε σ T̄³,   T̄ = (T_z + T_amb)/2 [K],   ε = 0.98
  ```
  `E_TEWL` is the P1.1 vapour flux with the liner seal set to 1 (open air).
- **`uniform`**: `y0 = [T_initial] × N_nodes` (v0.1). Passing `initial_temp`
  selects it.

Benchmarks store their own `initial_state`: Klute 2014 uses `donning`, and the
Mathur profiles use `steady_state`. ``compare_to_benchmark`` and
``fit_to_benchmark`` accept an ``initial_temp`` override, which forces a uniform
start. ``initial_condition_rmse_floor_c`` quantifies the RMSE contribution of
an imposed initial temperature, and ``rmse_excluding_initial_c`` omits the
initial point.

### Observation operator: skin–liner interface (v0.2.0 P1.3)

In-socket sensors sit on the skin surface under the liner. Along the series
path skin node → skin surface → liner node, the interface temperature is
```
T_iface = T_skin + w · (T_liner − T_skin)
w_intact = R_skin_half / (R_skin_half + R_liner_half)
w_loc    = (R_skin_half,loc/α) / R_sl,loc         (R_sl,loc includes the gap R_gap/(α·2π r_s L))
```
The sensor sits on the skin side of any ulcer dressing layer. Silicone liner:
w ≈ 0.26. Outputs `T_interface_intact` and `T_interface_loc`. Benchmarks are
compared on `T_interface_intact`.

Moisture films initialized to zero:
```
M_film_si = M_film_sl = 0.0
```

### Activity Function

Since v0.2.0, A(t) is a **zero-order hold** (step function): `A[i]` applies on
`[t_i, t_{i+1})` and the last level holds after the final breakpoint.
```
t_min = [0, 10, 20, 35]     # Protocol breakpoints [min]
A     = [0,  1,  0,  0]     # rest 0-10, walk 10-20, rest 20-35
```
A(t) = A[i] for t_i <= t < t_{i+1}. The time-averaged activity of this protocol
is 10/35, which equals the walking fraction.

Because the heat source jumps at each breakpoint, the solver integrates
piecewise: each segment between breakpoints is a separate `solve_ivp` call with
A held at that segment's level, and the end state seeds the next segment.
This keeps adaptive step-size control valid (no step straddles a discontinuity).

*v0.1.x (legacy, `interpolation="linear"`)*: the arrays were `A = [0, 0, 1, 0]`
with linear interpolation. That turned the 10-min walking bout into a triangular
ramp (A = 0.5 at 15 min, peak 1.0 at 20 min, 0.67 at 25 min), so heat was added
during the nominal recovery period and only half the intended walking work was
done during the bout.

Socket doffing protocol (step semantics):
```
t_min = [0, 10, 15, 25]     # walk → doff → walk
A     = [1,  0,  1,  1]     # walk 0-10, doffed rest 10-15, walk 15-25
```

## Dimensionless Groups (v0.2.0 P1.5)

Computed by `validation.analysis.dimensionless_groups` for the default limb and silicone liner at 23 °C. Lengths are layer thicknesses; the muscle uses its radius. The values are also in every metrics snapshot (`dimensionless`).

```
Fo  = α t_bout / L²                      (t_bout = 600 s walking bout)
Bi  = R_layer / R_downstream             (layer's radial resistance vs. path from its outer face to ambient)
Pf  = ω ρ_b c_b L² / k,   δ = sqrt(k / (ω ρ_b c_b))   (perfusion number, perfusion penetration depth)
```

| Layer | L (mm) | L²/α (s) | Fo (10-min bout) | Bi (layer) | Pf rest / walk | δ rest / walk (mm) |
|---|---|---|---|---|---|---|
| Muscle (radius) | 40 | 12 200 | 0.05 | 0.16 | 6.0 / 24 | 16 / 8 |
| Skin | 5 | 230 | 2.6 | 0.10 | 0.09 | 17 |
| Liner (silicone) | 6 | 340 | 1.8 | 0.37 | — | — |
| Socket | 4 | 190 | 3.1 | 0.31 (surface Bi = 0.30) | — | — |

The conduction network alone has time constants from 86 s to 4.0 h, a stiffness ratio of 169.

What the numbers say about one node per layer:
- **Skin:** Fo > 1 and Bi ≈ 0.1. Its internal profile is quasi-steady within a bout and nearly flat compared with the total drop, so lumping is adequate.
- **Liner:** Fo ≈ 1.8 and Bi ≈ 0.37. The liner is the main insulator, and its internal profile is neither flat nor fully developed during a 10-min bout. P2.3 measured the effect: after the first 10 min the lumped liner adds at most about 0.17 °C of error. Only the donning step (a cold liner on warm skin) gives a large transient error, up to 1.2 °C, which decays within about 10 min.
- **Socket:** Bi ≈ 0.3, similar to the liner, but the socket matters less because the liner limits the heat flow.
- **Muscle:** conduction cannot equilibrate it within a bout (Fo = 0.05). However, Pf ≫ 1 means blood exchange, not conduction, sets the tissue temperature everywhere except a boundary layer of depth δ (8–16 mm) below the skin. P2.3 found that this was **the largest lumping error**. The parabolic mean-to-surface resistance 1/(8πkL) assumes Pf ≪ 1, so it under-estimated the muscle → skin conductance and the walking response. It has been replaced by the exact perfused-cylinder value (see Radial Conductances).

#### Lumping error against the 1-D reference (v0.2.0 P2.3)

`validation.reference_fd` solves the same physics with the radial profile resolved:
- finite volumes, uniform within each layer;
- exact annular resistances between cells;
- the latent heat removed at the skin–liner interface.

It is second-order convergent; refining from 2× to 4× changes the walk response by less than 0.01 °C.

Klute protocol, 3 liners × 3 ambients × 2 start states (`metrics/17_lumping_P2.3.json`):

| Muscle core | Walk-response error | Max interface error after 10 min |
|---|---|---|
| uniform 1/(8πkL) (P0.2) | 0.19–0.75 °C (lumped too low) | 0.24–0.99 °C |
| perfused (P2.3, default) | ≤ 0.03 °C | ≤ 0.17 °C |

## Energy Balance Verification (v0.2.0 P0.5, P1.5)

Internal conduction cancels in the sum over nodes, so
```
Σ_i C_i dT_i/dt = Q_met + Q_perf − Q_evap − Q_amb
```
where `Q_amb` includes the exposed skin and liner faces while doffed (P1.4). `ode_system.heat_terms` returns each term.

Verified by:
- the instantaneous identity, to 1e-9, worn and doffed, 6- and 4-node (pytest);
- the integrated budget with every source on, to 6.6e-4 of throughput (`check_energy_budget`);
- an isolated network from a 15 °C spread: energy drift 1.5e-14, relaxation to the capacity-weighted mean, and agreement with the exact solution (`check_isolated_energy_conservation`);
- the exact linear RC-network solution, to 7e-8 °C (`check_linear_network_analytic`).

See [verification.md](verification.md).

## Sensitivity Analysis

The v0.2.0 global sensitivity analysis (Morris screening, then Sobol indices; 13 factors varied uniformly over the ranges in [parameters.md](parameters.md)) ranks the factors for each measured observable. Total-order Sobol indices S_T, from `docs/changes/metrics/release_v0.2.0/sensitivity.log`:

| Observable | Largest S_T |
|---|---|
| Klute 2014 rest end | perfusion_scale 0.68, t_arterial 0.22, h_base 0.06 |
| Klute 2014 walk change | hyperemia_factor 0.48, arterial_flow_exponent 0.19, t_arterial 0.15 |
| Klute 2014 recovery change | hyperemia_factor 0.43, perfusion_scale 0.21, arterial_flow_exponent 0.19 |
| Peery 2005 rest change (after donning) | liner_k_scale 0.50, perfusion_scale 0.33, h_base 0.11 |
| Peery 2005 walk change | hyperemia_factor 0.72, arterial_flow_exponent 0.14, perfusion_scale 0.13 |
| Ghoseiri 2021 bare limb | perfusion_scale 0.58, h_base 0.26, t_arterial 0.16 |
| Mathur 2016 walk change, 10 °C | hyperemia_factor 0.76, arterial_flow_exponent 0.09, t_arterial 0.08 |
| Mathur 2016 recovery change, 10 °C | perfusion_scale 0.77, hyperemia_factor 0.29, liner_k_scale 0.05 |
| Mathur 2016 walk change, 25 °C | hyperemia_factor 0.57, arterial_flow_exponent 0.21, t_arterial 0.17 |
| Mathur 2016 recovery change, 25 °C | perfusion_scale 0.79, hyperemia_factor 0.26, arterial_flow_exponent 0.05 |

In short:
- resting perfusion (`perfusion_scale`) dominates resting levels, the bare limb and the recovery phases;
- exercise hyperemia (`hyperemia_factor`) dominates the walking responses;
- liner conductivity dominates the response after donning;
- the surface coefficient `h_base` matters only for the bare limb and, weakly, for resting levels.

(v0.1.x ranked `h_base` first and the activity heat second. That ranking was not based on a global analysis and is superseded.)

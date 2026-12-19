# Physical and Mathematical Formulation of a Lumped Thermal Model of the Transtibial Residual Limb–Prosthetic Socket System

*Describes model version 0.2.0. Written 12 December 2026; updated 14 December 2026 for the changes after version 0.3.0. These are the optional subcutaneous fat ring (section 4.6) and the optional physiological and boundary terms (sections 5.4, 5.6–5.8, 7.1 and 8). They also include the separate socket convection coefficient, which is now the default (section 7.1), and the sourced configuration (section 13.6).*

**PDF version:** [model_formulation.pdf](model_formulation.pdf). Regenerate it with `python scripts/build_formulation_pdf.py`.

This document sets out the physical basis of the model and its mathematics, independently of the software. It gives the governing equations, how the model equations are derived from them, the physical assumptions, the initial and boundary conditions, and the definitions of all variables and parameters. Section 13 lists every parameter with its role in the model (fixed, population, calibrated, sensitivity or scenario), the range the model uses, and the evidence for its value. Values marked *assumed* have no literature source yet; sourcing them, with literature ranges, is roadmap item 1.2.

---

## Contents

1. Physical system and scope
2. Nomenclature
3. Governing equations of the continuum
4. From the continuum to the node equations
5. Heat sources: metabolism and blood perfusion
6. Moisture, evaporation and latent heat
7. Boundary conditions
8. Initial conditions
9. Forcing functions
10. The complete system of equations
11. Observation operator: the sensor temperature
12. Conservation and mathematical properties
13. Parameter values
14. Assumptions and their range of validity
15. Verification of the formulation
16. References

Appendix A. The resolved radial reference model
Appendix B. Correspondence with the implementation

---

## 1. Physical system and scope

### 1.1 The system

A transtibial (below-knee) residual limb is inside a prosthetic socket. Moving outwards from the axis there are:

1. **Muscle core**: perfused muscle of the residual limb, which generates metabolic heat. It warms during walking.
2. **Subcutaneous fat** (optional, section 4.6): a perfused annulus of low conductivity between muscle and skin. Without it (the default geometry), the skin layer stands for skin and subcutaneous tissue together.
3. **Skin layer**: skin, or skin together with subcutaneous tissue when no fat layer is modelled. It is perfused, has metabolic heat generation and produces sweat.
4. **Liner**: an elastomer or foam sleeve in direct contact with the skin (for example silicone, polyurethane gel, thermoplastic elastomer, foam). It is the main thermal insulator and is almost impermeable to water vapour.
5. **Socket**: a rigid shell of laminate or thermoplastic.
6. **Ambient air**: room air at temperature $T_\infty$ and relative humidity $\phi$, exchanging heat with the socket surface by convection and radiation.

The heat transfer mechanisms are:

- conduction through tissue, liner and socket;
- metabolic heat generation in tissue;
- heat exchange between tissue and arterial blood (Pennes perfusion);
- sweating, with evaporation of water vapour and condensation in the skin–liner microclimate;
- convection and radiation from the outer surface.

### 1.2 Control volume

The control volume is a residual-limb segment of length $L$ with all layers, from the axis to the outer socket surface. The geometry is axisymmetric: a cylinder or a truncated cone (frustum).

The two end faces are treated as **adiabatic**:

- the proximal face is in contact with the rest of the thigh, at a similar temperature;
- distal end effects are not resolved.

The model is therefore **one-dimensional in the radial direction**, with one exception: the circumferential split of section 1.3.

### 1.3 Localized pathology zone

To represent a local skin lesion (a pre-ulcer hotspot or a wound), the skin and liner layers are each divided into two angular sectors:

- a **localized sector** of angular fraction $\alpha$;
- an **intact sector** of fraction $1-\alpha$.

The muscle core and the socket are not divided. The sectors are coupled by circumferential conduction within each layer.

The lesion differs from intact skin in three ways:

- its perfusion is altered (inflammation or wound-bed hyperemia);
- its skin conductivity is altered;
- it may have extra contact resistance (a dressing or gap) between skin and liner.

### 1.4 What is not modelled

- **Axial (proximal–distal) conduction and regional variation along the limb, including the distal end.** These are outside a 1-D model.
- **Bone (tibia, fibula).** It was bounded rather than modelled. In the resolved reference, a central bone core of 707 mm² (cortical bone or marrow) changes no observable by more than 0.025 °C. The measured residual tibia is 398 mm² (Sherk et al., 2008) ([hypotheses/B1_bone_bound.md](hypotheses/B1_bone_bound.md)). The eccentric, subcutaneous anterior tibia cannot be represented in 1-D.
- **Temperature-dependent control of skin blood flow.** A local vasomotor form exists as an option (section 5.7). It was tested and rejected, and it is off by default.
- **Sweating driven by core temperature.** Sweating here depends on local skin temperature and activity only. A bound ruled it out as an explanation of the data ([hypotheses/H2.3_sweat_evaporation.md](hypotheses/H2.3_sweat_evaporation.md)).
- **The thermal effect of the sensors themselves.**

Mechanical heating by friction is available as an optional interface source (section 5.8), off by default. Section 14 discusses the consequences of each omission. Each Phase 2 item was tested as a pre-registered hypothesis (`docs/hypotheses/`).

---

## 2. Nomenclature

Temperatures are in °C unless marked absolute (K). Subscripts: $m$ muscle, $f$ fat, $s$ skin, $l$ liner, $k$ socket, $b$ blood. Zone superscripts or subscripts: $i$ intact, $\ell$ localized.

### 2.1 Geometry

| Symbol | Meaning | Unit |
|---|---|---|
| $L$ | Segment length | m |
| $R_m$ | Outer radius of the muscle core (proximal) | m |
| $t_f,\ t_s,\ t_l,\ t_k$ | Thickness of fat (0 by default), skin, liner, socket | m |
| $r_f = R_m + t_f$, $r_s = r_f + t_s$, $r_l = r_s + t_l$, $r_k = r_l + t_k$ | Outer radii of fat, skin, liner, socket (proximal) | m |
| $r_{\text{mid}}=(R_m+r_f)/2$ | Radius at which a two-node fat ring is split | m |
| $\lambda$ | Distal-to-proximal radius ratio (taper), $0<\lambda\le 1$ | – |
| $\bar r_j$ | Mean of proximal and distal radius of surface $j$ | m |
| $\alpha$ | Angular fraction of the localized sector | – |
| $V_j$ | Volume of node $j$ | m³ |
| $A_{\text{out}}$ | Outer (lateral) area of the socket | m² |
| $A_s$ | Lateral area of the skin surface; $A_s^i=(1-\alpha)A_s$, $A_s^\ell=\alpha A_s$ | m² |

### 2.2 Material and physiological properties

| Symbol | Meaning | Unit |
|---|---|---|
| $k_j,\ \rho_j,\ c_j$ | Conductivity, density, specific heat of layer $j$ | W m⁻¹ K⁻¹, kg m⁻³, J kg⁻¹ K⁻¹ |
| $k_s^\ell$ | Skin conductivity in the localized zone | W m⁻¹ K⁻¹ |
| $C_j=\rho_j c_j V_j$ | Heat capacity of node $j$ | J K⁻¹ |
| $\rho_b,\ c_b$ | Blood density and specific heat | kg m⁻³, J kg⁻¹ K⁻¹ |
| $\omega_m,\ \omega_f,\ \omega_s$ | Resting volumetric perfusion of muscle, fat and skin (blood volume per tissue volume per time) | s⁻¹ |
| $\sigma_p$ | Whole-limb perfusion scale (1 healthy, <1 vascular disease) | – |
| $\sigma_\ell$ | Perfusion scale of localized skin (>1 inflammation) | – |
| $q_m^{0},\ q_m^{w},\ q_f^{0},\ q_s^{0}$ | Basal muscle, walking muscle increment, basal fat, basal skin metabolic heat | W m⁻³ |
| $E$ | Skin blood-flow multiplier at full activity (1 = off) | – |
| $k_a,\ \tau_a$ | Fall of resting arterial temperature per kelvin of room cooling, and its time constant (0 = off) | K K⁻¹, s |
| $T_{\text{pre}}$ | Pre-session room temperature (optional) | °C |
| $q''_{\text{fr}}$ | Liner–socket friction heat per skin area at full activity (0 = off) | W m⁻² |
| $T_c$ | Resting core (central arterial) temperature | °C |
| $T_a^0$ | Peripheral arterial temperature at resting flow | °C |
| $H$ | Muscle blood-flow multiplier at full activity (hyperemia factor) | – |
| $\tau_h$ | Time constant of the hyperemic response | s |
| $n$ | Exponent of flow dependence of arterial temperature | – |
| $\Delta T_w,\ \tau_c$ | Steady rise of core temperature during walking, and its time constant | K, s |

### 2.3 Surface exchange and moisture

| Symbol | Meaning | Unit |
|---|---|---|
| $T_\infty,\ \phi$ | Ambient temperature and relative humidity | °C, – |
| $h_0$ | Convective coefficient of exposed skin at rest | W m⁻² K⁻¹ |
| $h_{k,0}$ | Convective coefficient of the socket outer surface at rest | W m⁻² K⁻¹ |
| $\Delta T_r$ | Radiant wall temperature above air (0 by default) | K |
| $\kappa_h$ | Multiplier of $h$ at full activity | – |
| $\varepsilon,\ \varepsilon_s$ | Emissivity of socket surface and of skin | – |
| $\sigma_{SB}$ | Stefan–Boltzmann constant, $5.670\times10^{-8}$ | W m⁻² K⁻⁴ |
| $L_v$ | Latent heat of vaporisation, $2.43\times10^{6}$ | J kg⁻¹ |
| $M^z$ | Liquid sweat film on skin zone $z$ (mass per area) | kg m⁻² |
| $M_{\text{cap}}$ | Film the skin holds before it drips | kg m⁻² |
| $\tau_d$ | Time constant of drip removal | s |
| $\dot q_{\max}$ | Peak sweat production, as a latent-heat equivalent | W m⁻² |
| $T_{\text{on}},\ \Delta T_{sw}$ | Skin temperature at sweat onset, span to full drive | °C, K |
| $g_{\text{wet}},\ g_{\text{dry}}$ | Vapour conductance from wet and from dry skin to the microclimate | kg m⁻² s⁻¹ Pa⁻¹ |
| $\varphi_l$ | Vapour escape of liner + socket as a fraction of bare-skin evaporative conductance (seal factor) | – |
| $\mathrm{LR}$ | Lewis ratio, 16.5 K kPa⁻¹ | K Pa⁻¹ |
| $R''_{\text{gap}},\ R''_{\text{fit}}$ | Area-specific contact resistance at the lesion (skin–liner) and at the liner–socket fit | m² K W⁻¹ |

### 2.4 State variables

| Symbol | Meaning |
|---|---|
| $T_m$ | Mean temperature of the muscle core |
| $T_f$ | Temperature of the (outer) fat node, when a fat layer is modelled |
| $T_f'$ | Temperature of the inner fat node of a split fat ring |
| $T_s^i,\ T_s^\ell$ | Mean temperature of intact and localized skin |
| $T_l^i,\ T_l^\ell$ | Mean temperature of intact and localized liner |
| $T_k$ | Mean temperature of the socket |
| $M^i,\ M^\ell$ | Sweat film mass per area on intact and localized skin |
| $a$ | Lagged activity that drives the hyperemic blood flow, $0\le a\le 1$ |
| $\delta$ | Exercise rise of core temperature |

### 2.5 Inputs

| Symbol | Meaning |
|---|---|
| $A(t)$ | Activity level: 0 rest, 1 walking (piecewise constant) |
| $D(t)$ | Doffing indicator: 1 while the prosthesis is off, otherwise 0 |
| $T_\infty,\ \phi$ | Ambient conditions (constant during a session) |

---

## 3. Governing equations of the continuum

### 3.1 Perfused tissue: the Pennes bioheat equation

In the muscle, fat and skin layers, temperature $T(r,t)$ obeys the bioheat equation of Pennes (1948) in axisymmetric cylindrical coordinates:

$$
\rho c\,\frac{\partial T}{\partial t}
= \frac{1}{r}\frac{\partial}{\partial r}\!\left(k\,r\,\frac{\partial T}{\partial r}\right)
+ q_{\text{met}}
+ \beta\,\bigl(T_a - T\bigr),
\qquad
\beta = \omega\,F\,\sigma_p\,\rho_b c_b .
\tag{3.1}
$$

The last term treats blood as entering capillary beds at the arterial temperature $T_a$ and leaving in thermal equilibrium with the tissue. The exchange is therefore proportional to the local perfusion and to $T_a-T$. $F\ge 1$ is the flow multiplier during exercise (section 5.3).

### 3.2 Liner and socket: Fourier conduction

The liner and socket have no heat sources and no blood flow:

$$
\rho c\,\frac{\partial T}{\partial t} = \frac{1}{r}\frac{\partial}{\partial r}\!\left(k\,r\,\frac{\partial T}{\partial r}\right).
\tag{3.2}
$$

### 3.3 Conditions between layers

At each interface between two layers, the heat flux is continuous. Temperature is also continuous, except where a contact resistance exists:

$$
-k_1\,\frac{\partial T}{\partial r}\Big|_{1} = -k_2\,\frac{\partial T}{\partial r}\Big|_{2} = q''_r,
\qquad
T_1 - T_2 = R''\,q''_r ,
\tag{3.3}
$$

The contact resistance $R''$ is:

- zero between muscle, fat and skin;
- zero between skin and liner, except at the lesion, where $R''=R''_{\text{gap}}$;
- $R''=R''_{\text{fit}}$ between liner and socket, which represents a poorly fitting socket (zero by default).

### 3.4 Outer surface

On the outer socket surface $r=r_k$, heat leaves by convection and radiation:

$$
q''_{\text{out}} = h_c(t)\,\bigl(T_{\text{surf}}-T_\infty\bigr) + \varepsilon\,\sigma_{SB}\,\bigl(\hat T_{\text{surf}}^4-\hat T_\infty^4\bigr),
\tag{3.4}
$$

where hats denote absolute temperature (K) and $h_c(t)=h_{k,0}\,[1+A(t)(\kappa_h-1)]$. The convective coefficient rises with walking because limb motion increases the relative air speed.

**The socket and exposed skin have separate coefficients.**
- **Socket.** The socket surface uses $h_{k,0}$, the still-air value of 3.4 W m⁻² K⁻¹ (de Dear et al., 1997).
- **Exposed skin.** Exposed skin (section 7.2) keeps $h_0$.
- **Why.** The measured liner cooling needed less loss at the socket, and the bare limb more ([hypotheses/O2_socket_skin_convection.md](hypotheses/O2_socket_skin_convection.md)). This has been the default since O3.
- **Previous behaviour.** Setting $h_{k,0}=h_0$ restores it.

Radiation exchanges with walls at $T_\infty+\Delta T_r$; $\Delta T_r=0$ by default.

### 3.5 Axis and ends

- At the axis, symmetry requires $\partial T/\partial r = 0$.
- The end faces are adiabatic (section 1.2).

---

## 4. From the continuum to the node equations

### 4.1 Volume averaging

Integrating (3.1) over the volume $V_j$ of a layer (or sector) $j$ and applying the divergence theorem gives an exact balance for the volume-mean temperature $\bar T_j$:

$$
\rho_j c_j V_j\,\frac{d\bar T_j}{dt}
= \sum_{\text{faces}} Q_{\text{face}}
+ q_{\text{met},j} V_j
+ \beta_j V_j\,\bigl(T_a-\bar T_j\bigr).
\tag{4.1}
$$

The perfusion term is exact in the mean because it is linear in $T$ and $\beta_j$ is uniform within the layer. The approximation in a lumped model lies entirely in the **closure**: expressing the face fluxes $Q_{\text{face}}$ in terms of the mean temperatures of neighbouring nodes. One node per layer and sector gives six temperature nodes: $T_m$, $T_s^i$, $T_s^\ell$, $T_l^i$, $T_l^\ell$, $T_k$. An optional fat layer adds one or two nodes (section 4.6).

### 4.2 Closure: half-layer series resistances

The flux closure assumes that within each layer the radial profile is **quasi-steady**. For an annulus with no internal source, the steady profile is logarithmic, and the conduction resistance of the full annulus $r_1\le r\le r_2$ is

$$
R_{\text{ann}}=\frac{\ln(r_2/r_1)}{2\pi k L}.
\tag{4.2}
$$

The node temperature is placed at the log-mean radius $r_*=\sqrt{r_1 r_2}$, which divides (4.2) into two equal halves:

$$
R_{1/2}(k;r_1,r_2)=\frac{\ln(r_2/r_1)}{4\pi k L}.
\tag{4.3}
$$

For a thin layer, the temperature at $r_*$ and the volume-mean temperature differ by a term of order $(t/r)^2$, which is small here (thickness-to-radius ratios 0.1–0.15).

The resistance between two adjacent nodes is therefore the outer half of the inner layer in series with the inner half of the outer layer, **each with its own conductivity**:

$$
R_{j\to j+1}=R_{1/2}(k_j;\cdot)+R''_{j,j+1}/A_{j,j+1}+R_{1/2}(k_{j+1};\cdot),
\tag{4.4}
$$

where the middle term is any contact resistance (3.3) divided by the interface area. When all zones are identical, summing (4.4) from the muscle node to the outer surface counts each layer's resistance exactly once.

### 4.3 The perfused muscle core

The muscle is a solid cylinder with distributed heat generation and perfusion. Inside it, conduction competes with blood exchange, so the logarithmic profile does not apply. Under the same quasi-steady assumption, the excess temperature $\theta=T-T_{\text{eq}}$, with $T_{\text{eq}}=T_a+q_{\text{met}}/\beta$, satisfies

$$
\frac{1}{r}\frac{d}{dr}\!\left(r\frac{d\theta}{dr}\right)-m^2\theta=0,
\qquad m=\sqrt{\beta/k_m}.
\tag{4.5}
$$

The solution regular at the axis is $\theta(r)=B\,I_0(mr)$, where $I_0$ and $I_1$ are modified Bessel functions of the first kind. With $x=mR_m$, the volume mean and the surface value are

$$
\bar\theta=\frac{2}{R_m^2}\int_0^{R_m} B\,I_0(mr)\,r\,dr=\frac{2B\,I_1(x)}{x},
\qquad
\theta(R_m)=B\,I_0(x),
$$

and the heat flow leaving the surface is $Q=-2\pi R_m L\,k_m\,\theta'(R_m)=-2\pi k_m L\,B\,x\,I_1(x)$. Writing $Q=G_{\text{core}}\,(\bar T-T(R_m))$ defines the mean-to-surface conductance

$$
G_{\text{core}}(x)=2\pi k_m L\;\frac{x\,I_1(x)}{I_0(x)-2I_1(x)/x}.
\tag{4.6}
$$

*Limits.*

- **No perfusion ($x\to 0$).** Using $I_0\approx 1+x^2/4$ and $I_1\approx x/2+x^3/16$, (4.6) tends to $8\pi k_m L$. This is the classical result for uniform generation, $\bar T-T(R_m)=q R_m^2/(8k_m)$.
- **High perfusion ($x\gg 1$).** $G_{\text{core}}\approx 2\pi k_m L\,x$. Heat then enters through a boundary layer of thickness $1/m$, the perfusion penetration depth.

$\beta$ contains the flow multiplier $F$, so $G_{\text{core}}$ is re-evaluated as blood flow changes. For the default parameters, $x\approx 2.5$ at rest and $x\approx 4.9$ while walking, which gives $G_{\text{core}}$ 1.23 and 1.72 times the unperfused value. The muscle-to-skin resistance is then $1/G_{\text{core}}$ in series with the inner half of the skin layer.

### 4.4 Angular sectors

Radial paths in different sectors are in parallel, so a sector of angular fraction $f$ has resistance $R/f$, where $R$ is the full-ring value.

- **Muscle to skin:**
$$
G_{ms}^{i}=\frac{1-\alpha}{1/G_{\text{core}}+R_{1/2}(k_s;R_m,r_s)},\qquad
G_{ms}^{\ell}=\frac{\alpha}{1/G_{\text{core}}+R_{1/2}(k_s^\ell;R_m,r_s)} .
\tag{4.7}
$$

- **Skin to liner** (with the lesion contact resistance):
$$
\frac{1}{G_{sl}^{i}}=\frac{R_{1/2}(k_s;R_m,r_s)+R_{1/2}(k_l;r_s,r_l)}{1-\alpha},\qquad
\frac{1}{G_{sl}^{\ell}}=\frac{R_{1/2}(k_s^\ell;R_m,r_s)+R_{1/2}(k_l;r_s,r_l)}{\alpha}+\frac{R''_{\text{gap}}}{\alpha\,2\pi \bar r_s L}.
\tag{4.8}
$$

- **Liner to socket** (with the fit resistance), for $f=1-\alpha$ or $f=\alpha$:
$$
\frac{1}{G_{lk}^{z}}=\frac{R_{1/2}(k_l;r_s,r_l)+R_{1/2}(k_k;r_l,r_k)}{f}+\frac{R''_{\text{fit}}}{f\,2\pi \bar r_l L}.
\tag{4.9}
$$

**Circumferential coupling.** Within the skin and liner layers, heat flows around the circumference between the sectors. The localized sector meets the intact sector at two boundaries. The path from the localized node (mid-arc) to one boundary is an arc of length $\pi\alpha\bar r$, and from that boundary to the intact node an arc of $\pi(1-\alpha)\bar r$. Both run through the layer cross-section $t\,L$. With the two boundaries in parallel:

$$
G_{\text{lat}}=\frac{2\,t\,L}{\pi\,\bar r\,\bigl(\alpha/k^{\ell}+(1-\alpha)/k^{i}\bigr)},
\tag{4.10}
$$

where $\bar r$ is the mid-radius of the layer. For the liner, $k^\ell=k^i=k_l$.

### 4.5 Tapered geometry

For a frustum with proximal radius $r_p$ and distal radius $\lambda r_p$, an annular layer between surfaces $a$ and $b$ has volume

$$
V=\frac{\pi L}{3}\Bigl[(r_{b,p}^2-r_{a,p}^2)+(r_{b,p}r_{b,d}-r_{a,p}r_{a,d})+(r_{b,d}^2-r_{a,d}^2)\Bigr],
\tag{4.11}
$$

and the outer lateral area is $A=\pi(r_p+r_d)\sqrt{(r_p-r_d)^2+L^2}$.

Radial resistances use the mean radii $\bar r=(r_p+r_d)/2$. This treats the frustum as a cylinder of mean radius and is exact for $\lambda=1$. The default geometry is a cylinder ($\lambda=1$). Localized volumes and areas are the fraction $\alpha$ of the layer totals.

### 4.6 The subcutaneous fat ring (optional)

With $t_f>0$, a fat annulus $R_m\le r\le r_f$ lies between muscle and skin. It obeys (3.1) with conductivity $k_f$, metabolic heat $q_f^0$ and resting perfusion $\beta_f=\omega_f\sigma_p\rho_b c_b$. Fat has no exercise hyperaemia, so $\beta_f$ is constant. The muscle then reaches the skin only through the fat: $G_{ms}^z=0$.

**Why the half-annulus closure fails here.** Fat is perfused, and its penetration depth $1/m_f=\sqrt{k_f/\beta_f}$ is about 12.6 mm at $\sigma_p=0.7$. That is comparable to the fat thickness itself (13.5 mm in the sourced configuration). The profile is then far from logarithmic. Closure (4.3) still conserves energy, but its face fluxes are wrong in steady state. Against the resolved reference, it leaves the interface 0.33 °C too cold at 23 °C and 0.69 °C too cold at 10 °C ([hypotheses/V1_fat_lumping_error.md](hypotheses/V1_fat_lumping_error.md)).

**Exact steady-state T-network (default for the fat ring).** In steady state, with uniform $k_f$, $\beta_f$ and $q_f^0$, the excess temperature $\theta=T-T_\infty^f$, where $T_\infty^f=T_a+q_f^0/\beta_f$, satisfies (4.5) with $m_f=\sqrt{\beta_f/k_f}$. On an annulus $r_1\le r\le r_2$ the solution is

$$
\theta(r)=A\,I_0(m_f r)+B\,K_0(m_f r),
\tag{4.12}
$$

where $K_0$ and $K_1$ are modified Bessel functions of the second kind. The heat flows into the annulus through its two faces are linear in the face values $\theta_1,\theta_2$. They form a reciprocal two-port with admittance matrix $\mathbf Y$. With $\mathbf Z=\mathbf Y^{-1}$, a T-network with three positive elements reproduces it exactly:

$$
R_{\text{in}}=Z_{11}-Z_{12},\qquad R_{\text{out}}=Z_{22}-Z_{12},\qquad R_{\text{sh}}=Z_{12}.
\tag{4.13}
$$

The fat node sits at the centre of the T. It connects to the inner face through $R_{\text{in}}$, to the outer face through $R_{\text{out}}$, and to $T_\infty^f$ through $R_{\text{sh}}$.

- The node temperature is the T-network value. It tends to the volume mean as $\beta_f\to 0$, and is otherwise a weighted mean.
- **The rejected alternative.** A network whose node is the volume mean would need a negative muscle–skin bypass conductance. That would break the cooperative structure of section 12.2, so it is not used.
- **Conduction limit.** For $m_f(r_2-r_1)<10^{-4}$, the closed form of the conduction limit is used:
$$
R_{\text{in}}=\phi R_{\text{ann}},\quad R_{\text{out}}=(1-\phi)R_{\text{ann}},\quad \phi=\frac{1}{\ln(r_2/r_1)}\Bigl[\frac{r_2^2\ln(r_2/r_1)}{r_2^2-r_1^2}-\frac12\Bigr].
\tag{4.14}
$$
  That places the node at the volume mean of the logarithmic profile.

The half-annulus closure, $R_{\text{in}}=R_{\text{out}}=R_{1/2}(k_f;r_1,r_2)$ with no shunt correction, remains available as an option. It is the behaviour of the first fat-node implementation.

**Heat terms.** The shunt carries $(T_\infty^f-T_f)/R_{\text{sh}}$. With the shunt factor $f=1/(R_{\text{sh}}\beta_f V_f)\ge 1$, this is split so that the metabolic term keeps its physical value:

$$
Q_{\text{met},f}=q_f^0 V_f,\qquad
Q_{\text{perf},f}=f\,\beta_f V_f\,(T_a-T_f)+(f-1)\,q_f^0 V_f .
\tag{4.15}
$$

In steady state, $Q_{\text{perf},f}$ equals the exact $\int\beta_f(T_a-T)\,dV$ over the annulus. $f=1$ for the half-annulus closure and in the conduction limit.

**One or two fat nodes (default two).**
- **One node.** The whole annulus $[R_m,r_f]$ is one T-network.
- **Two nodes.** The annulus is split at $r_{\text{mid}}$ into an inner sub-ring (node $T_f'$) and an outer sub-ring (node $T_f$), each with its own elements (4.13), shunt factor and volume. The split surface holds no capacity. The two nodes are therefore joined by the series resistance of the facing elements:
$$
G_{ff}=\bigl(R_{\text{out}}^{(\text{inner})}+R_{\text{in}}^{(\text{outer})}\bigr)^{-1},
\tag{4.16}
$$
  and the chained network is still exact in steady state. The second node halves the thickness each capacity spans, which is what the transients need.

**Conductances to the neighbours.** The muscle couples to the inner (or only) fat node, through the core conductance (4.6) in series with the inner element. The outer (or only) node couples to each skin sector, in sectors as in (4.7):

$$
G_{mf}=\Bigl(\frac{1}{G_{\text{core}}}+R_{\text{in}}\Bigr)^{-1},\qquad
G_{fs}^{z}=\frac{f^z}{R_{\text{out}}+R_{1/2}(k_s^z;r_f,r_s)},\quad f^i=1-\alpha,\ f^\ell=\alpha .
\tag{4.17}
$$

The two skin sectors share the fat nodes. That is exact only when the sectors are equal. With a lesion it is an approximation, of about 0.01 °C in steady state for the default lesion.

**Verification.** The comparison is against the resolved reference (Appendix A), on the sourced configuration (section 13.6), over 18 cases (three liners, three rooms, two starts):

| Fat ring | Walking-response error | Error after 10 min | Steady interface error (23 / 10 °C) |
|---|---|---|---|
| Half-annulus, one node | ≤ 0.14 °C | 0.74 °C | 0.33 / 0.69 °C |
| Perfused T-network, one node | ≤ 0.10 °C | 0.19 °C | 0.004 / 0.016 °C |
| **Perfused T-network, two nodes (default)** | **≤ 0.03 °C** | **0.08 °C** | **0.004 / 0.016 °C** |

Details are in [F1](hypotheses/F1_perfused_fat_ring.md) and [S1](hypotheses/S1_split_fat_node.md).

---

## 5. Heat sources: metabolism and blood perfusion

### 5.1 Metabolic heat

$$
Q_{\text{met},m}=\bigl(q_m^0+A(t)\,q_m^w\bigr)V_m,\qquad
Q_{\text{met},s}^{i}=(1-\alpha)\,q_s^0 V_s,\qquad
Q_{\text{met},s}^{\ell}=\alpha\,q_s^0 V_s+Q_{\text{hs}} .
\tag{5.1}
$$

$Q_{\text{hs}}$ is an optional fixed extra heat source at the lesion. It is zero by default: inflammation is represented physiologically through perfusion (section 5.5), so local warming can never exceed arterial temperature.

### 5.2 Perfusion heat exchange

For each perfused node, from (4.1):

$$
Q_{\text{perf},m}=\omega_m F\sigma_p\,\rho_b c_b\,V_m\,(T_a-T_m),\qquad
Q_{\text{perf},s}^{z}=\omega_s\,\sigma_p\,\sigma^{z}\,\rho_b c_b\,V_s^{z}\,(T_a-T_s^{z}),
\tag{5.2}
$$

with $\sigma^i=1$ and $\sigma^\ell=\sigma_\ell$. The fat terms are (4.15).

Two optional multipliers act on skin perfusion, both equal to 1 by default:
- $F_s$, which increases skin blood flow with exercise (section 5.6);
- $v^z$, the local vasomotor response (section 5.7).

With them, $\omega_s$ in (5.2) becomes $\omega_s F_s v^z$.

### 5.3 Exercise hyperemia

Muscle blood flow rises with activity after a first-order lag:

$$
\frac{da}{dt}=\frac{A(t)-a}{\tau_h},\qquad F=1+(H-1)\,\min(\max(a,0),1).
\tag{5.3}
$$

### 5.4 Arterial temperature

Arterial blood is pre-cooled on its way down the limb by counter-current exchange with the adjacent veins. For an exchanger with fixed conductance $UA$, the arterial temperature deficit in the low-NTU limit ($\mathrm{NTU}=UA/\dot m c_b\ll 1$) scales as $1/\dot m$, so it falls as blood flow rises. Generalising to an exponent $n$:

$$
T_a=T_c+\delta-\frac{T_c-T_a^0}{F^{\,n}} .
\tag{5.4}
$$

- $F=1$ gives the resting value $T_a^0$ (plus $\delta$).
- $n=0$ makes $T_a$ independent of flow.

The core temperature rises during walking and settles at a new steady value:

$$
\frac{d\delta}{dt}=\frac{\Delta T_w\,A(t)-\delta}{\tau_c}.
\tag{5.5}
$$

The coupling is one-way: the residual limb is too small to affect core temperature.

**Arterial cooling in a cold room (optional, A1).** Arterial blood reaching the limb cools with time spent in a cold room (Bazett et al., 1948). With $k_a>0$ and a pre-session room $T_{\text{pre}}$, the resting value in (5.4) becomes time-dependent:

$$
T_a^0(t)=T_a^0-k_a\,\bigl(T_{\text{pre}}-T_\infty\bigr)\bigl(1-e^{-t/\tau_a}\bigr).
\tag{5.6}
$$

It is off by default ($k_a=0$). The sourced configuration uses $k_a=0.15$ K K⁻¹ and $\tau_a=1800$ s ([hypotheses/A1_arterial_inflow_cold.md](hypotheses/A1_arterial_inflow_cold.md)).

### 5.5 Local inflammation

The pathology of the localized zone enters through $\sigma_\ell>1$ in (5.2), together with optional changes to $k_s^\ell$ and $R''_{\text{gap}}$.

### 5.6 Exercise skin blood flow (optional)

Skin blood flow may rise with activity, driven by the same lagged activity $a$ as muscle hyperaemia:

$$
F_s=1+(E-1)\,\min(\max(a,0),1).
\tag{5.7}
$$

$E=1$ by default. The sourced range is $E=1.4$–$3.9$ ([hypotheses/H2.2b_exercise_skin_perfusion.md](hypotheses/H2.2b_exercise_skin_perfusion.md)). No measurement of calf skin blood flow during walking was found.

### 5.7 Local skin vasomotor response (optional; tested and rejected)

With the local option, each skin sector carries a vasomotor state $v^z$. It relaxes towards a temperature-dependent equilibrium (Charny et al., 1987):

$$
\frac{dv^z}{dt}=\frac{v_{\text{eq}}(T_s^z)-v^z}{\tau_v},\qquad
v_{\text{eq}}(T)=\min\!\bigl(v_{\max},\max(v_{\min},\,2^{(T-T_{\text{ref}})/D_v})\bigr),
\tag{5.8}
$$

with $D_v=4.5$ K, $\tau_v=720$ s, $T_{\text{ref}}=34$ °C and $[v_{\min},v_{\max}]=[0.1,5]$. The pre-registered test rejected this form ([verification.md](verification.md) §3.1b), and it is off by default.

### 5.8 Liner–socket friction heat (optional)

Shear and slip between liner and socket during gait may dissipate mechanical work at that interface. The model deposits it in the liner node of each sector:

$$
Q_{\text{fr}}^z=q''_{\text{fr}}\,A(t)\,A_s^z,
\tag{5.9}
$$

and it is zero while the prosthesis is off. $q''_{\text{fr}}=0$ by default. The range sized from published shear and slip data is 0–55 W m⁻² ([hypotheses/H2.4_interface_friction.md](hypotheses/H2.4_interface_friction.md)). No measured interface heat flux during gait was found.

---

## 6. Moisture, evaporation and latent heat

### 6.1 Sweat production

Local sweat production per unit skin area on zone $z$ is

$$
\dot m_{sw}^{z}=\frac{\dot q_{\max}}{L_v}\;
\min\!\Bigl(1,\max\!\Bigl(0,\tfrac{T_s^z-T_{\text{on}}}{\Delta T_{sw}}\Bigr)\Bigr)\;
\bigl(0.5+0.5A(t)\bigr)\;b^{z},
\tag{6.1}
$$

where $b^i=1$ and $b^\ell\ge 1$ represents wound exudate.

### 6.2 Vapour transport and the microclimate

The thin space between skin and liner is called the microclimate. Its vapour pressure relaxes in milliseconds (the diffusion time across a 0.1 mm gap), so it is treated as **algebraic** rather than as a state.

Vapour passes through two conductances in series:

- from skin to the microclimate;
- from the microclimate through the liner and socket to ambient air.

Skin covered by a liquid film (wetted fraction $w$) evaporates through the contact gap; dry skin loses vapour only by diffusion through the stratum corneum:

$$
w^z=\min\!\bigl(1,\,M^z/M_{\text{cap}}\bigr),\qquad
g_{\text{skin}}^z=w^z g_{\text{wet}}+(1-w^z)\,g_{\text{dry}},\qquad
g_x=\varphi_l\,\frac{\mathrm{LR}\;h_c(t)}{L_v}.
\tag{6.2}
$$

The escape conductance $g_x$ is a fraction $\varphi_l$ of the evaporative conductance of bare skin, which comes from the convective coefficient by the Lewis relation. The net vapour flux that leaves the system is

$$
E^z=\max\!\Bigl(0,\;\frac{g_{\text{skin}}^z g_x}{g_{\text{skin}}^z+g_x}\,\bigl(p_{\text{sat}}(T_s^z)-\phi\,p_{\text{sat}}(T_\infty)\bigr)\Bigr),
\tag{6.3}
$$

with the saturation pressure in the Magnus form (Alduchov & Eskridge, 1996):

$$
p_{\text{sat}}(T)=610.94\,\exp\!\Bigl(\frac{17.625\,T}{T+243.04}\Bigr)\ \text{Pa}.
\tag{6.4}
$$

Ambient vapour entering a sealed, warmer liner is neglected ($E\ge 0$).

### 6.3 Sweat film balance

The film supplies the wetted share of the escaping vapour, and liquid above the holding capacity drips away:

$$
\frac{dM^z}{dt}=\dot m_{sw}^{z}-E^z\,\frac{w^z g_{\text{wet}}}{g_{\text{skin}}^z}-\frac{\max(0,M^z-M_{\text{cap}})}{\tau_d},
\qquad M^z\ge 0 .
\tag{6.5}
$$

### 6.4 Latent heat accounting

Vapour that cannot escape through the liner condenses at the skin–liner interface. At this resolution the interface is at skin temperature, so the condensing vapour returns its latent heat to the skin. **Only escaping vapour removes heat from the limb:**

$$
Q_{\text{evap}}^z=L_v\,E^z\,A_s^z .
\tag{6.6}
$$

Under a sealed liner ($\varphi_l\ll 1$), the microclimate is therefore nearly saturated and evaporative cooling is small, whatever the ambient humidity.

---

## 7. Boundary conditions

### 7.1 Prosthesis worn ($D=0$)

**Outer surface.** The socket node is separated from its outer surface by the outer half of the socket wall, $R_{k,\text{out}}=R_{1/2}(k_k;r_l,r_k)$. Convection and radiation (3.4) are combined into one surface coefficient. The radiative coefficient is exact:

$$
h_r=\varepsilon\sigma_{SB}\,(\hat T_k^2+\hat T_\infty^2)(\hat T_k+\hat T_\infty),
\qquad
h_r(\hat T_k-\hat T_\infty)=\varepsilon\sigma_{SB}(\hat T_k^4-\hat T_\infty^4).
$$

The heat lost to ambient is then

$$
Q_{\text{amb}}=\frac{T_k-T_{\text{sink}}}{R_{k,\text{out}}+1/\bigl[(h_c+h_r)A_{\text{out}}\bigr]},\qquad
T_{\text{sink}}=\frac{h_c T_\infty+h_r\,(T_\infty+\Delta T_r)}{h_c+h_r},
\tag{7.1}
$$

with $h_r$ evaluated at the wall temperature $T_\infty+\Delta T_r$. With $\Delta T_r=0$, $T_{\text{sink}}=T_\infty$.

$h_r$ is evaluated at the node temperature, not at the slightly cooler surface temperature; for a 4 mm socket the error in $h_r$ is below 0.5 %.

**Interfaces.**

- Skin–liner contact is perfect, except for the lesion resistance (4.8).
- Liner–socket contact includes the fit resistance (4.9).

**Ends.** The end faces are adiabatic.

### 7.2 Prosthesis off ($D=1$): a change of topology

When the prosthesis is taken off (doffing), the network changes topology. The skin–liner conductances are removed ($G_{sl}^z=0$), and four things change.

1. **Exposed skin** exchanges heat with room air through the outer half of the skin layer:
$$
Q_{\text{skin,out}}^z=\frac{T_s^z-T_\infty}{R_{1/2}(k_s^z)/f^z\,[+\,R''_{\text{gap}}/A_s^\ell]+1/(h^z A_s^z)},\qquad
h^z=h_c(t)+4\varepsilon_s\sigma_{SB}\,\hat{\bar T}^{\,3},
\tag{7.2}
$$

   - radiation is linearised about $\hat{\bar T}$, the mean of node and air temperature;
   - $\varepsilon_s=0.98$;
   - the dressing resistance stays on the lesion.
2. **The inner face of the liner** loses heat to still air by convection only, at $h_0$, through the inner half of the liner.
3. **The socket** continues to lose heat by (7.1), at the resting $h_c$, because it is off the body.
4. **Moisture**: the skin is open to the air. The vapour model of section 6 applies with $\varphi_l=1$.

On re-donning, the original topology is restored, with liner and socket at whatever temperatures they reached while off.

---

## 8. Initial conditions

Three initial states are defined, because the measured protocols start in different ways.

1. **Steady state, prosthesis on.** The temperatures solve the full set of node balances with all time derivatives zero, at the initial activity $a_0$:
   - the film masses are held at zero;
   - $a=a_0$;
   - $\delta=\Delta T_w a_0$.

   This represents a limb that has worn the prosthesis long enough to equilibrate.
2. **Donning.**
   - Liner and socket start at ambient temperature.
   - Muscle and skin start at the **bare-limb equilibrium**: the steady solution of the muscle and two skin balances with the skin exposed to room air by (7.2), with diffusive (dry-skin) evaporation only.

   This represents putting a cold prosthesis on a limb that has been uncovered.
3. **Uniform.** Every node starts at a given temperature $T_0$.

For all three: $M^i=M^\ell=0$; $a(0)=a_0=A(0)$; $\delta(0)=\Delta T_w a_0$ in the first two cases and 0 in the uniform case. Fat nodes are included in the steady and bare-limb solutions. Vasomotor states (section 5.7), when present, start at equilibrium with the initial skin.

**Pre-session room (optional).** When $T_{\text{pre}}$ is set, the steady and donning initial states are computed in a room at $T_{\text{pre}}$ instead of $T_\infty$. A donned liner and socket then start at $T_{\text{pre}}$.

This represents a person who arrives from a warmer room. The Mathur sessions started with the liner at 28–30 °C in a 10 °C chamber, so they did not start in equilibrium ([hypotheses/G3_warm_start.md](hypotheses/G3_warm_start.md)). The sourced configuration uses $T_{\text{pre}}=23$ °C for the Mathur sessions. The A1 time origin (5.6) is the start of the session.

---

## 9. Forcing functions

- **Activity** $A(t)$ is piecewise constant, a zero-order hold over a list of breakpoints. A rest–walk–rest protocol is a step up and a step down, not a ramp.
- **Doffing** $D(t)$ is the indicator of a time interval $[t_1,t_2)$.
- **Ambient conditions** $T_\infty$ and $\phi$ are constant within a session.

The right-hand side is discontinuous in time only at the breakpoints. The equations are integrated piecewise between them, so no integration step crosses a discontinuity.

---

## 10. The complete system of equations

### 10.1 Temperatures (six nodes, plus optional fat)

$$
\begin{aligned}
C_m\,\dot T_m &= Q_{\text{met},m}+Q_{\text{perf},m}+G_{ms}^{i}(T_s^i-T_m)+G_{ms}^{\ell}(T_s^\ell-T_m),\\[2pt]
C_s^i\,\dot T_s^i &= Q_{\text{met},s}^{i}+Q_{\text{perf},s}^{i}+G_{ms}^{i}(T_m-T_s^i)+G_{sl}^{i}(T_l^i-T_s^i)+G_{\text{lat},s}(T_s^\ell-T_s^i)-Q_{\text{evap}}^{i}-D\,Q_{\text{skin,out}}^{i},\\[2pt]
C_s^\ell\,\dot T_s^\ell &= Q_{\text{met},s}^{\ell}+Q_{\text{perf},s}^{\ell}+G_{ms}^{\ell}(T_m-T_s^\ell)+G_{sl}^{\ell}(T_l^\ell-T_s^\ell)+G_{\text{lat},s}(T_s^i-T_s^\ell)-Q_{\text{evap}}^{\ell}-D\,Q_{\text{skin,out}}^{\ell},\\[2pt]
C_l^i\,\dot T_l^i &= G_{sl}^{i}(T_s^i-T_l^i)+G_{lk}^{i}(T_k-T_l^i)+G_{\text{lat},l}(T_l^\ell-T_l^i)-D\,Q_{\text{liner,in}}^{i},\\[2pt]
C_l^\ell\,\dot T_l^\ell &= G_{sl}^{\ell}(T_s^\ell-T_l^\ell)+G_{lk}^{\ell}(T_k-T_l^\ell)+G_{\text{lat},l}(T_l^i-T_l^\ell)-D\,Q_{\text{liner,in}}^{\ell},\\[2pt]
C_k\,\dot T_k &= G_{lk}^{i}(T_l^i-T_k)+G_{lk}^{\ell}(T_l^\ell-T_k)-Q_{\text{amb}},
\end{aligned}
\tag{10.1}
$$

with $G_{sl}^z=0$ while $D=1$. $G_{ms}^z$ depends on $F$ through (4.6). With friction on (section 5.8), $Q_{\text{fr}}^z$ is added to the liner equation of sector $z$.

**With a fat layer.** The muscle–skin terms $G_{ms}^z$ are zero, and the fat nodes take their place. For two fat nodes:

$$
\begin{aligned}
C_m\,\dot T_m &= Q_{\text{met},m}+Q_{\text{perf},m}+G_{mf}(T_f'-T_m),\\[2pt]
C_f'\,\dot T_f' &= Q_{\text{met},f}'+Q_{\text{perf},f}'+G_{mf}(T_m-T_f')+G_{ff}(T_f-T_f'),\\[2pt]
C_f\,\dot T_f &= Q_{\text{met},f}+Q_{\text{perf},f}+G_{ff}(T_f'-T_f)+G_{fs}^{i}(T_s^i-T_f)+G_{fs}^{\ell}(T_s^\ell-T_f),
\end{aligned}
\tag{10.3}
$$

and each skin equation gains $G_{fs}^{z}(T_f-T_s^z)$ in place of $G_{ms}^{z}(T_m-T_s^z)$. With one fat node, $T_f'\equiv T_f$ and the $G_{ff}$ terms vanish. The capacities are those of each sub-ring volume, and the heat terms are (4.15) per sub-ring.

### 10.2 Auxiliary states

$$
\dot M^i,\ \dot M^\ell \ \text{from (6.5)},\qquad \dot a \ \text{from (5.3)},\qquad \dot\delta \ \text{from (5.5)}.
\tag{10.2}
$$

The system has ten states in total, plus one or two fat nodes when a fat layer is modelled, and two vasomotor states with the option of section 5.7.

### 10.3 Four-node reduction

Without a lesion ($\sigma_\ell=1$, $k_s^\ell=k_s$, $R''_{\text{gap}}=0$, $b^\ell=1$), the two sectors of each layer are identical and can be merged. This gives four temperature nodes $T_m, T_s, T_l, T_k$ with full-ring conductances.

---

## 11. Observation operator: the sensor temperature

In-socket temperature sensors sit on the skin surface under the liner, so they do not measure a node temperature. Along the series path from the skin node to the liner node, with no heat storage at the interface, flux continuity gives the interface temperature

$$
T_{\text{if}}^{z}=T_s^{z}+w^{z}_{\text{if}}\,(T_l^{z}-T_s^{z}),\qquad
w^{i}_{\text{if}}=\frac{R_{1/2}(k_s)}{R_{1/2}(k_s)+R_{1/2}(k_l)},\qquad
w^{\ell}_{\text{if}}=\frac{R_{1/2}(k_s^\ell)/\alpha}{1/G_{sl}^{\ell}} .
\tag{11.1}
$$

- The lesion sensor sits on the skin side of any dressing.
- For the default silicone liner, $w^i_{\text{if}}\approx 0.26$.
- While the prosthesis is off, the observable is the exposed skin-surface temperature $T_s^z-Q_{\text{skin,out}}^z R_{1/2}(k_s^z)/f^z$.

All comparisons with measured data use $T_{\text{if}}$. Section 6 of the software documentation describes the separate model of sensor error (offset, drift, noise, quantisation, partial lesion coverage).

---

## 12. Conservation and mathematical properties

### 12.1 Energy identity

Each internal conductance appears in (10.1) twice, with opposite signs, so summing all six equations cancels internal conduction:

$$
\sum_j C_j\,\dot T_j=Q_{\text{met}}+Q_{\text{perf}}+Q_{\text{fr}}-Q_{\text{evap}}-Q_{\text{amb}}-D\,\bigl(Q_{\text{skin,out}}+Q_{\text{liner,in}}\bigr).
\tag{12.1}
$$

Stored heat changes only through the sources and the boundary exchanges. The metabolic and perfusion totals include the fat terms (4.15). This identity holds at every instant, in both topologies, and with every option on. Section 15 lists its numerical verification.

### 12.2 Structure of the conduction network

Collect the temperatures in $\mathbf T$ and the capacities in $\mathbf C=\mathrm{diag}(C_j)$. Conduction contributes $\mathbf K\mathbf T$, where $\mathbf K$ is a weighted graph Laplacian with a negative sign:

- it is **symmetric**, by reciprocity $G_{jk}=G_{kj}$;
- it is **negative semi-definite**;
- its rows sum to zero.

Perfusion ($-\beta_j V_j$ on the diagonal; $-f\beta_f V_f$ for a fat node) and ambient exchange add strictly negative diagonal terms. The fat T-network has only positive elements, so the off-diagonal couplings stay non-negative: the network is cooperative. Hence $\mathbf C^{-1}\mathbf K_{\text{tot}}$ is similar to a symmetric negative-definite matrix. Its eigenvalues are real and negative, so the linear part of the model is **asymptotically stable**: from any initial state, temperatures relax without oscillation towards a unique steady state for fixed inputs. For the default parameters, the conduction-only time constants range from 86 s to 4.0 h.

### 12.3 Existence and uniqueness

On each interval between breakpoints, the right-hand side is continuous and piecewise smooth in the state. The nonlinearities are the radiative coefficient, the Bessel conductance, and the min/max limits in (5.3), (5.7), (5.8) and (6.1)–(6.5). The fat T-network is fixed in time, because $\beta_f$ has no exercise term. The A1 term (5.6) is a smooth function of time. The right-hand side is also Lipschitz on bounded sets. Solutions therefore exist and are unique on each interval. The end state of one interval is the initial state of the next.

### 12.4 Physical bounds

- Perfusion drives tissue towards $T_a$, never beyond it, so local inflammation cannot heat skin above arterial temperature.
- The film mass is non-negative.
- Evaporation is non-negative and bounded by the vapour-pressure deficit.

---

## 13. Parameter values

Each parameter is described in two independent ways.

**Role in the model**, meaning what is done with the value. A parameter can have several roles.

- **Fixed**: the same value in every simulation.
- **Population**: drawn separately for each synthetic subject from a normal distribution, mean ± SD, truncated to [min, max] (or to ≥ 0 where no bounds are given).
- **Calibrated**: left free when fitting to measured studies, within physiological bounds. The fits free two or three parameters: $\sigma_p$ and $H$, plus one of $h_0$ or $\Delta T_w$.
- **Sensitivity**: varied uniformly over the stated range in the global sensitivity analysis (Morris and Sobol: 13 factors on the default configuration, 19 on the sourced configuration).
- **Scenario**: set by the simulated situation (room, condition, protocol).

**Evidence for the default value:**

- **S**, sourced from the literature or a physical constant;
- **C**, calibrated to a measured quantity;
- **A**, assumed: a plausible value without a source yet.

The column **Literature / normal range** gives a measured range only where one has been verified; "To source (1.2)" marks values still without one. The full ledger, with every source and the findings from building it, is [parameters.md](parameters.md), generated from [parameters.csv](parameters.csv) and checked against the code by the test suite. IT'IS ranges are the minimum and maximum of the studies the database compiles; perfusion and metabolic heat were converted to the model's units with the mean tissue density. Model ranges come from the software and are not literature ranges. Many are deliberately wide, so that the analysis does not depend on an uncertain default.

### 13.1 Geometry and materials

| Symbol | Default | Unit | Role | Range used in model | Evidence | Literature / normal range |
|--------|-----------|------|---------|---------------|--------|-----------------|
| $L$ | 0.14 | m | Population | 0.14 ± 0.015, [0.10, 0.20] | A | To source (1.2) |
| $R_m$ | 0.040 | m | Population | 0.040 ± 0.003, [0.030, 0.055] | A | To source (1.2) |
| $t_s$ | 0.005 | m | Population | 0.005 ± 0.001, [0.003, 0.008] | A | To source (1.2); skin and subcutaneous tissue together |
| $t_k$ | 0.004 | m | Population | 0.004 ± 0.001, [0.002, 0.007] | A | To source (1.2) |
| $t_f$ | 0 (no fat layer) | m | Scenario | Sourced configuration: 0.0135 | S | Sherk et al. (2010) composition at a 45 mm outer radius (section 13.6) |
| $k_f,\ \rho_f,\ c_f$ | 0.211, 911, 2348 | SI | Fixed | – | S | IT'IS V5.0 fat |
| Fat ring closure | T-network (4.13), two nodes | – | Fixed | Options: half-annulus; one node | – | Verified against the resolved reference (section 4.6) |
| $\lambda$ | 1.0 | – | Fixed | – | A | Cylinder |
| $k_m,\ \rho_m,\ c_m$ | 0.50, 1060, 3600 | SI | Fixed | – | S | 0.495 (0.42–0.56), 1090 (1041–1178), 3421 (2624–3799); IT'IS V5.0 |
| $k_s,\ \rho_s,\ c_s$ | 0.42, 1100, 3500 | SI | Fixed | – | S | Dermis 0.372 (0.32–0.50), 1109 (1100–1125), 3391 (3150–3662); subcutaneous fat $k$ 0.21 (0.18–0.24); IT'IS V5.0 |
| $k_k,\ \rho_k,\ c_k$ | 0.15, 1500, 1200 | SI | Fixed | – | S ($k_k$) | Sockets 0.148–0.150 W m⁻¹ K⁻¹ (Klute et al., 2007) |
| $\rho_b,\ c_b$ | 1050, 3600 | SI | Fixed | – | S | 1050 (1025–1060), 3617 (3300–3900); IT'IS V5.0 |
| Liner type | silicone | – | Population | silicone 0.40, polyurethane gel 0.25, thermoplastic elastomer 0.20, foam with fabric 0.15 (probabilities) | A | – |
| $k_l$ (by liner) | 0.16, 0.14, 0.18, 0.085 | W m⁻¹ K⁻¹ | Fixed per liner; Sensitivity | × 0.6–1.5 for all liners | S (range) | Liners 0.085–0.266 W m⁻¹ K⁻¹ (Klute et al., 2007) |
| $\rho_l,\ c_l$ (by liner) | 1120/1350; 1080/1450; 960/1600; 350/1300 | SI | Fixed per liner | – | A | To source (1.2) |
| $t_l$ (by liner) | 6, 7, 8, 9 | mm | Fixed per liner | – | A | To source (1.2) |
| $\varphi_l$ (by liner) | 0.002, 0.002, 0.001, 0.05 | – | Fixed per liner | – | A | To source (1.2); order of magnitude |
| $R''_{\text{fit}}$ | 0 | m² K W⁻¹ | Sensitivity | 0–0.01 (an air gap of up to about 0.25 mm) | A | To source (1.2) |

### 13.2 Physiology

| Symbol | Default | Unit | Role | Range used in model | Evidence | Literature / normal range |
|--------|-----------|------|---------|---------------|--------|-----------------|
| $q_m^0$ | 700 | W m⁻³ | Population; Sensitivity | 700 ± 100 (≥ 0); sensitivity 350–1400 | S | 988 (499–2535); IT'IS V5.0 |
| $q_m^w$ | 2800 | W m⁻³ | Population; Calibration bound; Sensitivity | 2800 ± 400 (≥ 0); bound 1000–8000 | A | To source (1.2) |
| $q_s^0$ | 360 | W m⁻³ | Population | 360 ± 50 (≥ 0) | A | Dermis 1827 (842–2999), fat 461 (280–892); the default fits fat, not dermis; IT'IS V5.0. With a fat layer the skin node is dermis: 1827 (sourced configuration; also Gulati et al., 2022) |
| $q_f^0$ | 461 | W m⁻³ | Fixed | – | S | 461 (280–892); IT'IS V5.0 fat |
| $\omega_f$ | 4.97×10⁻⁴ | s⁻¹ | Fixed | – | S | 4.97×10⁻⁴ (3.0×10⁻⁴–9.6×10⁻⁴); IT'IS V5.0 fat; no exercise hyperaemia |
| $\omega_m$ | 5.0×10⁻⁴ | s⁻¹ | Population | 5.0 ± 1.0 ×10⁻⁴ (≥ 0) | S | 6.7×10⁻⁴ (3.4×10⁻⁴–1.7×10⁻³); IT'IS V5.0 |
| $\omega_s$ | 4.0×10⁻⁴ | s⁻¹ | Population | 4.0 ± 1.0 ×10⁻⁴ (≥ 0) | A | Dermis 2.0×10⁻³ (9.1×10⁻⁴–3.2×10⁻³), fat 5.0×10⁻⁴ (3.0×10⁻⁴–9.6×10⁻⁴); the default fits fat, not dermis; IT'IS V5.0 |
| $\sigma_p$ | 1.0 | – | Population (by condition, section 13.4); Calibrated; Sensitivity | Calibration and sensitivity 0.3–2.0; population bounds 0.1–2.0 | C | Reduced resting flow in diabetes ([doi:10.1089/dia.2008.0009](https://doi.org/10.1089/dia.2008.0009)); range to source (1.2) |
| $T_c$ | 37.0 | °C | Fixed | – | A | To source (1.2) |
| $T_a^0$ | 35.0 | °C | Sensitivity | 34.0–36.5 | A | To source (1.2) |
| $H$ | 4 | – | Calibrated; Sensitivity | 1–8 | S/A | Leg blood flow rises about 8-fold in light one-leg knee extension ([doi:10.1113/jphysiol.2006.127423](https://doi.org/10.1113/jphysiol.2006.127423)); half of that assumed for slow walking with an atrophic limb |
| $\tau_h$ | 20 | s | Sensitivity | 10–60 | S | Femoral flow response time 17.3 s upright, 27.6 s supine ([doi:10.1152/jappl.1998.85.5.1622](https://doi.org/10.1152/jappl.1998.85.5.1622)) |
| $n$ | 1 | – | Calibration bound; Sensitivity | 0–2 | A | Low-NTU counter-current limit (section 5.4) |
| $\Delta T_w$ | 0.3 | K | Calibrated (one fit); Sensitivity | 0–1 | A | Mechanism supported ([doi:10.1113/ep085383](https://doi.org/10.1113/ep085383)); value to source (1.2) |
| $\tau_c$ | 900 | s | Sensitivity | 300–1800 | A | To source (1.2) |
| $E$ | 1 (off) | – | Scenario | Sourced range 1.4–3.9 | S (range) | Thigh skin during knee extension (Tew et al., 2010); calf reactive hyperaemia 3.9× as a ceiling (Hoffmann et al., 1995); no walking measurement |
| $k_a$ | 0 (off) | K K⁻¹ | Scenario | Sourced configuration 0.15 (0.08–0.26) | S | Bazett et al. (1948), Table I |
| $\tau_a$ | 1800 | s | Scenario | 900–2700 | S | Bazett et al. (1948) |
| $T_{\text{pre}}$ | none | °C | Scenario | Sourced configuration: 23 for the Mathur sessions | A | Neither Mathur source reports the pre-session conditions |
| $q''_{\text{fr}}$ | 0 (off) | W m⁻² | Scenario | 2–55 | S (range) | Shear × slip × gait frequency from published socket data ([doi:10.1007/s11517-017-1758-z](https://doi.org/10.1007/s11517-017-1758-z) and others; [parameters.md](parameters.md)) |

### 13.3 Surface exchange and moisture

| Symbol | Default | Unit | Role | Range used in model | Evidence | Literature / normal range |
|--------|-----------|------|---------|---------------|--------|-----------------|
| $h_0$ | 6.0 | W m⁻² K⁻¹ | Calibrated (one fit); Sensitivity | 3–12 | A | Exposed skin only (bare limb, doffed liner). Whole-body natural convection 3.3–3.4 in still air (de Dear et al., 1997); the default is about 1.8 times higher |
| $h_{k,0}$ | 3.4 | W m⁻² K⁻¹ | Fixed; Sensitivity | 3–12 | A | Socket surface. Still-air value (de Dear et al., 1997); Churchill–Chu for a vertical 0.14 m surface gives 3.3–4.6 |
| $\Delta T_r$ | 0 | K | Scenario | Bounds of +2 and +5 tested (O4) | A | No study reports wall temperature |
| $\kappa_h$ | 2.0 | – | Sensitivity | 1–3 | A | To source (1.2) |
| $\varepsilon$ | 0.88 | – | Fixed | – | A | To source (1.2) |
| $\varepsilon_s$ | 0.98 | – | Fixed | – | S | 0.98 ± 0.01 (Steketee, 1973) |
| $T_{\text{on}},\ \Delta T_{sw}$ | 33.0, 5.0 | °C, K | Fixed | – | A | To source (1.2) |
| $\dot q_{\max}$ | 200 | W m⁻² | Fixed | – | C | Set so that the Klute 2014 protocol gives about 1 g of sweat; measured 0.97 ± 0.75 g ([doi:10.1682/jrrd.2015.06.0121](https://doi.org/10.1682/jrrd.2015.06.0121)) |
| $M_{\text{cap}},\ \tau_d$ | 0.03, 60 | kg m⁻², s | Fixed | – | A | To source (1.2) |
| $g_{\text{dry}}$ | 6.6×10⁻¹⁰ | kg m⁻² s⁻¹ Pa⁻¹ | Fixed | – | S | Transepidermal water loss 4–10 g m⁻² h⁻¹ ([doi:10.1111/pai.70376](https://doi.org/10.1111/pai.70376)) |
| $g_{\text{wet}}$ | 1.77×10⁻⁶ | kg m⁻² s⁻¹ Pa⁻¹ | Fixed | – | S | $D_v/(R_v T\,\delta)$ for a 0.1 mm gap; results are insensitive to it |
| $\mathrm{LR}$ | 16.5 | K kPa⁻¹ | Fixed | – | S | Lewis relation (ASHRAE Fundamentals) |
| $L_v,\ \sigma_{SB}$ | 2.43×10⁶, 5.670×10⁻⁸ | SI | Fixed | – | S | Physical constants |

### 13.4 Scenario and lesion parameters

| Symbol | Default | Unit | Role | Range used in model | Evidence | Literature / normal range |
|--------|-----------|------|---------|---------------|--------|-----------------|
| $T_\infty$ | 25 | °C | Scenario | Synthetic cohort: 10, 20, 25, 30; study rooms as reported | – | – |
| $\phi$ | 0.5 | – | Scenario | Synthetic cohort: 0.35, 0.60, 0.85 | – | – |
| $A(t),\ D(t)$ | – | – | Scenario | Protocol (section 9) | – | – |
| $\alpha$ | 0.15 | – | Population | 0.15 ± 0.03, [0.08, 0.25] | A | To source (1.2) |
| $\sigma_\ell$ | 1 | – | Population (by condition) | See table below; bounds 1–6 with a lesion, 0.5–2 without | A | Clinical hotspot differences of about 0.2–1.5 °C are reproduced by these priors (periwound +0.5 °C, [doi:10.1002/ajh.23571](https://doi.org/10.1002/ajh.23571); 2.2 °C alarm threshold, [doi:10.1177/19322968241249970](https://doi.org/10.1177/19322968241249970)) |
| $k_s^\ell$ | 0.36 | W m⁻¹ K⁻¹ | Population (by condition) | See table below; bounds 0.2–0.6 | A | To source (1.2) |
| $R''_{\text{gap}}$ | 0 | m² K W⁻¹ | Population (by condition) | See table below; bounds 0–0.06 | A | Derived: 2–3 mm dressing foam at $k$ 0.05–0.1 gives 0.005–0.06; to source (1.2) |
| $b^\ell$ | 1 | – | Population (by condition) | See table below; bounds 0.5–4 | A | To source (1.2) |
| $Q_{\text{hs}}$ | 0 | W | Fixed | 0 (inflammation acts through $\sigma_\ell$) | – | – |

**Population priors by condition** (mean ± SD, truncated to the bounds above). In lesion-free subjects, $\sigma_\ell$ is drawn from 1 ± 0.25 within [0.5, 2] to represent ordinary regional variation of skin blood flow, so that healthy and early pre-ulcer skin overlap.

| Condition | $\sigma_p$ | $\sigma_\ell$ | $k_s^\ell$ | $R''_{\text{gap}}$ | $b^\ell$ |
|------------|------------|------------|------------|------------|------------|
| Healthy | 1.0 ± 0.3 | 1 ± 0.25 | 0.42 ± 0.02 | 0 | 1 |
| Diabetic vascular | 0.5 ± 0.15 | 1 ± 0.25 | 0.42 ± 0.02 | 0 | 1 |
| Pre-ulcer hotspot | 1.0 ± 0.3 | 3.0 ± 1.0 | 0.42 ± 0.02 | 0 | 1 |
| Ulcer wound | 0.8 ± 0.24 | 2.0 ± 0.5 | 0.30 ± 0.03 | 0.03 ± 0.015 | 2.0 ± 0.5 |
| Diabetic pre-ulcer | 0.5 ± 0.15 | 3.0 ± 1.0 | 0.42 ± 0.02 | 0 | 1 |
| Diabetic ulcer | 0.45 ± 0.135 | 2.0 ± 0.5 | 0.30 ± 0.03 | 0.03 ± 0.015 | 2.0 ± 0.5 |

The SD of $\sigma_p$ is 30 % of the mean in every condition. This is an assumption: skin blood flow varies widely between people. The default $k_s^\ell$ = 0.36 applies only to single simulations; the synthetic cohort uses the condition priors.

### 13.5 What the sensitivity analysis shows

The global sensitivity analysis varies the 13 factors marked *Sensitivity* over their model ranges. It ranks which of them matter for the measured observables:

- resting perfusion ($\sigma_p$) dominates resting and bare-limb temperatures;
- exercise hyperemia ($H$) dominates the walking responses;
- liner conductivity dominates the donning response.

Assumed values with high sensitivity are therefore the first to source or to measure in roadmap Phases 1 and 3.

The ranking above is for the default configuration. On the sourced configuration of section 13.6, 19 factors were varied, adding fat area, $k_a$, $\tau_a$, $E$ and $q''_{\text{fr}}$ ([SA1](hypotheses/SA1_sourced_sensitivity.md)):

- resting perfusion and the exposed-skin coefficient still dominate the resting and bare-limb temperatures. The bare limb reaches the measured value only with $\sigma_p$ below every source;
- the walking responses are dominated by friction $q''_{\text{fr}}$, exercise skin perfusion $E$ and the arterial inflow temperature, not by hyperaemia $H$, because the fat layer screens the muscle;
- seven factors have total-order indices below 0.05 for every observable (upper 95 % bound) and could be fixed: the hyperaemia time constant, both muscle metabolic rates, the core rise and its time constant, the interface gap resistance and $\tau_a$.

### 13.6 The default and the sourced configuration

The model is run in two configurations.

**The default configuration** is the one calibrated in version 0.2:
- no fat layer;
- the skin layer stands for skin and subcutaneous tissue;
- the optional terms are off.

It fits the measured studies well only with resting perfusion at the lower bound ($\sigma_p\approx 0.3$), below every source.

**The sourced configuration** takes every value that the calibration had freed from a source instead. Only the hyperaemia factor $H$ is left to fit. It is the basis used for the physics results:

| Quantity | Value | Source |
|---|---|---|
| Limb composition at a 45 mm outer radius | Muscle $R_m$ = 28.99 mm, fat $t_f$ = 13.51 mm, skin $t_s$ = 2.5 mm | Sherk et al. (2010) muscle and fat areas; 45 mm from a median circumference of 290 mm ([doi:10.1007/s10439-021-02858-0](https://doi.org/10.1007/s10439-021-02858-0)); skin thickness Gulati et al. (2022), Table 3 |
| Fat ring | T-network, two nodes (section 4.6) | Verified against the resolved reference |
| Skin heat | $q_s^0$ = 1827 W m⁻³ | IT'IS V5.0 dermis; Gulati et al. (2022), Table A1 |
| Perfusion scale | $\sigma_p$ = 0.7 (effective skin perfusion 2.8×10⁻⁴ s⁻¹) | Gulati et al. (2022), Table 3, lower leg: 2.9×10⁻⁴ s⁻¹ |
| Arterial cooling in a cold room | $k_a$ = 0.15 K K⁻¹, $\tau_a$ = 1800 s | Bazett et al. (1948) |
| Mathur start | Steady state in a 23 °C pre-session room | Liner at 28–30 °C at the start of the 10 °C sessions |

**Status against the four studies**, as leave-one-study-out coverage of 10 measurements ([bayesian_calibration.md](bayesian_calibration.md)):
- the default configuration predicts 8 of 10;
- the sourced configuration predicts 7 of 10;
- adding the walking heat terms $E$ = 1.4 and $q''_{\text{fr}}$ = 20 W m⁻² gives 9 of 10. Those values were chosen after seeing the data, so this is not a blind result.

In code, the sourced configuration is the opt-in preset `amputee_thermal_model.core.presets.sourced()`. It sets the geometry and parameters above, with $H$ = 8 (the refit, at its upper bound). The defaults are unchanged, so earlier releases reproduce. The pre-session room is a session setting and is passed separately.

Left free, the sourced perfusion posterior is 0.89 [0.39, 1.70] (with the Peery SDs from the paper's Table 2; 0.87 [0.39, 1.66] with the earlier assumed SDs) and contains the sourced 0.7. The remaining gaps are in [limitations.md](limitations.md) §6. The largest is the bare limb, which the model predicts 2.1 °C too warm.

---

## 14. Assumptions and their range of validity

| # | Assumption | Justification | Valid when | Consequence if violated |
|--|--------------|--------------|-----------|--------------|
| 1 | Radial heat flow only; adiabatic ends | Limb length ≫ layer thickness; proximal tissue at a similar temperature | Mid-limb behaviour; not the distal end | A 2-D reference with a flat distal end (DE1) agrees with 1-D at mid-limb within 0.02 °C for the bare limb; the end cools the skin only within about 4 cm of it. A central bone core is bounded at ≤ 0.025 °C (section 1.4) |
| 2 | Axisymmetry apart from one lesion sector | Socket and liner wrap the limb | Circumferential mean | Site-to-site differences (3.5 °C measured around one limb) not represented |
| 3 | One node per layer (lumping); two for the fat ring | Skin: Fo > 1, Bi ≈ 0.1. Liner and socket: Bi ≈ 0.3–0.4. Muscle: perfusion number ≫ 1, handled exactly by (4.6). Fat: exact T-network (4.13) in steady state | After the first ~10 min of a donning transient | Lumping error measured against the resolved model. Without fat: ≤ 0.03 °C on walking responses, ≤ 0.17 °C after 10 min. Sourced configuration with fat: ≤ 0.03 °C and ≤ 0.08 °C. In both, up to 0.7–1.2 °C in the first 1–2 min after donning, from the step contact between warm skin and a cold liner |
| 4 | Quasi-steady profile inside each layer for the flux closure | Same dimensionless groups | As 3 | As 3 |
| 5 | Pennes perfusion with uniform perfusion per layer | Standard bioheat model; perfusion number ≫ 1 in muscle | Tissue away from large vessels | Directional (vessel) effects missing; partly covered by the arterial-temperature model (5.4) |
| 6 | Perfusion follows activity, not temperature (default) | Simplest physiological driver; the local vasomotor option (section 5.7) was tested and rejected | Thermoneutral rooms | Cold-induced vasoconstriction missing; candidate for gap G2 |
| 7 | Sweating depends on local skin temperature and activity | Local control under a liner | Warm skin | Centrally driven sweating in cold rooms missing; candidate for G2 |
| 8 | Microclimate vapour is quasi-steady; condensation returns latent heat at skin temperature | Millisecond diffusion time across the gap | Thin skin–liner gap | — |
| 9 | Perfect skin–liner contact except at the lesion | Liners are applied by rolling and adhere to skin | Well-fitted liner | Air pockets would add resistance |
| 10 | No mechanical (friction) heating (default) | No measured interface heat during gait; an optional source (section 5.8) is sized from shear and slip data | — | Together with exercise skin blood flow, tested and ruled out as the explanation of gap G1 within sourced ranges ([hypotheses/W1_walking_heat_path.md](hypotheses/W1_walking_heat_path.md)) |
| 11 | Constant material properties | Small temperature range (10–37 °C) | — | Negligible |
| 12 | Sensors do not disturb the temperature field | Thin sensors | — | Local bias of interface readings (G1 candidate) |
| 13 | One-way coupling of core temperature | Residual limb is a small fraction of body mass | Always | — |

---

## 15. Verification of the formulation

Each property below is checked automatically in the test suite. The numbers are in the software's verification document.

- **Energy identity (12.1)**: holds to relative 10⁻⁹ at every instant, worn and off, six and four nodes. The integrated budget closes to 6.6×10⁻⁴ of the heat throughput.
- **Exact solution**: an isolated linear network relaxes to the capacity-weighted mean temperature, and the full linear network agrees with its exact matrix-exponential solution to 7×10⁻⁸ °C.
- **Integrator independence**: explicit (Runge–Kutta 4/5) and implicit (Radau, LSODA) integrators, and tight tolerances, agree to within 10⁻⁵ °C.
- **Lumping error**: compared with the resolved radial model of Appendix A, as summarised in assumption 3 of section 14 and, for the fat ring, in section 4.6.
- **Fat ring**: the T-network (4.13) reproduces the analytic face flows and total perfusion heat of (4.12) to 10⁻⁹ relative. All three elements are positive over fat 1–25 mm and $\sigma_p$ 0.1–3. The conduction limit (4.14) is continuous. Two chained sub-rings reproduce the whole ring to 10⁻⁹. With equal sectors, one and two nodes give the same steady muscle and skin temperatures to 10⁻⁷ °C.
- **Energy identity with every option**: (12.1) holds to 10⁻⁹ with fat (one or two nodes, both closures), exercise skin blood flow, friction and A1 all on.
- **Cooperativity**: with fat on, every off-diagonal temperature coupling of the Jacobian is non-negative.
- **Decay to ambient**: with every source off, each node cools monotonically to ambient from a uniform start, as section 12.2 requires.
- **Long-time limit**: a 24 h integration at constant activity ends within 0.002 °C of the algebraic steady state of section 8.
- **Dimensions**: every source term, rebuilt from the equations of sections 5–7 with SI dimensions attached, is in watts and equals the implementation's value.
- **Physical behaviour**:
  - warmer ambient air gives warmer skin;
  - more ambient humidity reduces evaporation through permeable liners;
  - higher liner resistance slows the transients.

---

## 16. References

- Alduchov, O. A., & Eskridge, R. E. (1996). Improved Magnus form approximation of saturation vapor pressure. *Journal of Applied Meteorology*, 35, 601–609.
- Bazett, H. C., et al. (1948). Temperature changes in blood flowing in arteries and veins in man. *Journal of Applied Physiology*, 1(1), 3–19. https://doi.org/10.1152/jappl.1948.1.1.3
- Charny, C. K., et al. (1987). A whole body thermal model of man during hyperthermia. *IEEE Transactions on Biomedical Engineering*, 34(5), 375–387. https://doi.org/10.1109/TBME.1987.325969
- Ghoseiri, K., Allami, M., Murphy, J. R., Page, P., & Button, D. C. (2021). Investigation of localized skin temperature distribution across the transtibial residual limb. *Canadian Prosthetics & Orthotics Journal*, 4(1). https://doi.org/10.33137/cpoj.v4i1.35070
- de Dear, R. J., Arens, E., Hui, Z., & Oguro, M. (1997). Convective and radiative heat transfer coefficients for individual human body segments. *International Journal of Biometeorology*, 40, 141–156. https://doi.org/10.1007/s004840050035
- Klute, G. K., Huff, E., & Ledoux, W. R. (2014). Does activity affect residual limb skin temperatures? *Clinical Orthopaedics and Related Research*, 472(10), 3062–3067. https://doi.org/10.1007/s11999-014-3741-4
- Klute, G. K., Rowe, G. I., Mamishev, A. V., & Ledoux, W. R. (2007). The thermal conductivity of prosthetic sockets and liners. *Prosthetics and Orthotics International*, 31(3), 292–299. https://doi.org/10.1080/03093640601042554
- Gulati, T., et al. (2022). A 3-D virtual human model for simulating heat and cold stress. *Journal of Applied Physiology*, 133(2), 288–310. https://doi.org/10.1152/japplphysiol.00089.2022
- Hoffmann, U., Uçkay, I., Fischer, M., Wen, S., Franzeck, U. K., & Bollinger, A. (1995). Simultaneous assessment of muscle and skin blood fluxes with the laser-Doppler technique. *International Journal of Microcirculation*, 15, 53–59. https://doi.org/10.1159/000178950
- IT'IS Foundation (2025). Tissue Properties Database V5.0. https://doi.org/10.13099/VIP21000-05-0
- Mathur, N., Glesk, I., & Buis, A. (2016). Skin temperature prediction in lower limb prostheses. *IEEE Journal of Biomedical and Health Informatics*, 20(1), 158–165. https://doi.org/10.1109/JBHI.2014.2368774
- Sherk, V. D., Bemben, M. G., & Bemben, D. A. (2008). BMD and bone geometry in transtibial and transfemoral amputees. *Journal of Bone and Mineral Research*, 23(9), 1449–1457. https://doi.org/10.1359/jbmr.080402
- Sherk et al. (2010). *Archives of Physical Medicine and Rehabilitation*, 91, 1077 (residual-limb muscle and fat areas, Table 2).
- Pennes, H. H. (1948). Analysis of tissue and arterial blood temperatures in the resting human forearm. *Journal of Applied Physiology*, 1(2), 93–122. https://doi.org/10.1152/jappl.1948.1.2.93
- Steketee, J. (1973). Spectral emissivity of skin and pericardium. *Physics in Medicine and Biology*, 18(5), 686–694. https://doi.org/10.1088/0031-9155/18/5/307
- Tew, G. A., Ruddock, A. D., & Saxton, J. M. (2010). Skin blood flow differentially affects near-infrared spectroscopy-derived measures of muscle oxygen saturation and blood volume at rest and during dynamic leg exercise. *European Journal of Applied Physiology*, 110(5), 1083–1089. https://doi.org/10.1007/s00421-010-1596-2
- Sources of individual parameter values are given by DOI in the table in section 13.

---

## Appendix A. The resolved radial reference model

To measure the error of lumping (section 4), the same physics is solved with the radial profile resolved. Equations (3.1)–(3.2) are discretised by finite volumes:

- uniform cells within each layer, with cell centres at the log-mean radius;
- conductances between cells from the exact annular resistance (4.2);
- the central cell uses the solid-cylinder mean-to-surface resistance.

All source terms, the arterial-temperature and hyperemia models, the moisture model and the outer boundary condition are identical to sections 5–7. Two things differ by construction:

- latent heat is removed at the skin–liner interface itself;
- the sensor temperature is the actual temperature at $r=r_s$.

The scheme conserves energy and converges at second order in the cell size; refining the grid from 2× to 4× changes the walking response by less than 0.01 °C. It is the reference behind the lumping-error figures in section 14.

**Optional layers.**
- **Fat.** With $t_f>0$ the reference resolves the fat layer (12 cells at grid scale 1), with the same sources as section 4.6. It has no closure assumption, which is what makes it the test of the fat T-network.
- **Bone.** A central bone core can be added for bounds only, replacing the inner muscle: IT'IS V5.0 cortical bone or yellow marrow, with its own heat and resting perfusion and no hyperaemia. This is not part of the lumped model (section 1.4).
- **Physiology and initial state.** The A1 arterial term, exercise skin blood flow and the pre-session room act as in the lumped model.
- **Friction.** Not represented in the reference.

## Appendix B. Correspondence with the implementation

This appendix is for readers who want to trace an equation into the software; the rest of the document does not depend on it. The implementation is `amputee-thermal-model` version 0.3.0 ([doi:10.5281/zenodo.25129903](https://doi.org/10.5281/zenodo.25129903)); the equations are unchanged since version 0.2.0 ([doi:10.5281/zenodo.25097431](https://doi.org/10.5281/zenodo.25097431)).

| Equation | Implementation (module `core.solver` unless noted) |
|---|---|
| (4.3)–(4.4), (4.7)–(4.10) | `compute_conductances` |
| (4.6) | `muscle_core_resistance` |
| (4.12)–(4.14), (4.16) | `perfused_annulus_network`; split in `compute_conductances`; parameters `fat_ring_model`, `fat_nodes` |
| (4.15) | `fat_heat_terms` |
| (4.17) | `fat_conductances` |
| (5.1) | `metabolic_heat_rate` |
| (5.2) | `perfusion_heat_rate` |
| (5.3) | `muscle_flow_multiplier`; state `a_perf` |
| (5.4)–(5.5) | `arterial_temperature`; state `core_offset` |
| (5.6) | `resting_arterial_temperature` (`arterial_cold_coeff`, `arterial_cold_tau_s`, `pre_ambient_c`) |
| (5.7) | `skin_exercise_multiplier` (`skin_exercise_factor`) |
| (5.8) | `vasomotor_equilibrium` (`skin_vasomotor`) |
| (5.9) | `interface_friction_w_m2` in `create_ode_system` |
| (6.1)–(6.5) | `sweat_generation_rate`, `microclimate_moisture` |
| (7.1) | `ambient_heat_loss`, `socket_convective_coefficient` (`h_socket_base`, `radiant_offset_c`) |
| (7.2) | `exposed_surface_loss` |
| Section 8 | `prosthesis_steady_state`, `bare_limb_steady_state`, `simulate_subject(initial_state=...)` |
| (10.1) | `create_ode_system` |
| (11.1) | `T_interface_intact`, `T_interface_loc` outputs |
| Appendix A | `validation.reference_fd` (bone core: `BoneSpec`, `BONE_TISSUES`) |
| Section 13 | `core.parameters` |

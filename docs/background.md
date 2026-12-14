# Background and glossary

This page is for readers who come to the project from one field and meet the others: engineers and physicists, clinicians and prosthetists, physiologists, sensor and materials scientists, data scientists and students. It has two parts:

1. [How temperature in the residual limb is modelled](#1-how-temperature-in-the-residual-limb-is-modelled): the kinds of model that exist, what each can and cannot do, and where this model sits.
2. [Glossary](#2-glossary): the terms used across the documentation, grouped by field.

The equations themselves are in [model_formulation.md](model_formulation.md), and every parameter value with its source is in [parameters.md](parameters.md). References with DOIs are at the end of this page and in [references.md](references.md).

---

## 1. How temperature in the residual limb is modelled

### 1.1 The problem

**The limb inside a socket is a heat problem.**
- **Heat sources.** Muscle and skin produce heat, more of it during walking. Blood carries heat into the limb from the body core.
- **The usual way out is blocked.** On a bare limb, heat leaves through the skin to the air. In a prosthesis, the skin is covered by a liner and a socket, whose materials conduct heat poorly (Klute et al., 2007).
- **The result.** Skin temperature and sweating rise, users report heat discomfort, and warm, moist skin under pressure and shear is more prone to skin problems.

**A thermal model predicts the temperature at the skin and at the liner from three inputs:**
- the anatomy, for example how much muscle and fat the limb has;
- the materials of liner and socket;
- the person's activity and the room conditions.

### 1.2 The four kinds of model

**Whole-body thermoregulation models** represent the whole body in many segments. They start from the bioheat equation of Pennes (1948), which adds blood perfusion and metabolic heat to ordinary heat conduction. On top of it they model the body's active responses: changes in skin blood flow, sweating and shivering.
- **Example.** A recent model of this kind is anatomically detailed and three-dimensional. It predicts core and mean skin temperature in hot and cold exposures (Gulati et al., 2022).
- **Use here.** Such models are built for the intact body and do not include a residual limb, liner or socket. This project takes tissue and perfusion values from this line of work, not the models themselves.

**Finite-element (FE) models of the limb and socket** divide the limb and prosthesis into many small elements and solve the heat equation in three dimensions.
- **From scans.** Peery et al. (2006) built such a model from CT scans of a transtibial residual limb and socket. At rest it predicted skin temperatures at the interface to within 0.3 °C of measurements on five people.
- **From simplified geometry.** McCorkle and McCullough (2022) used tapered, layered cylinders to compare liners of different conductivity. They found none of the four liners significantly reduced skin temperature after activity.
- **Strengths.** FE models resolve shape: bony areas, the distal end, and differences around the limb.
- **Costs.** They need a detailed geometry, often from a scan of each person, and each run is expensive. That limits how many scenarios, people or parameter combinations can be explored.

**Data-driven (machine-learning) models** learn the relation between measured signals without stating the physics.
- **Example.** Mathur et al. (2016a, 2016b) used Gaussian processes to predict skin temperature inside the socket from the temperature measured between liner and socket. They added the thermal time constants of the materials to make the predictions more general.
- **Strengths.** Such models can be accurate for the situations they were trained on.
- **Limits.** They cannot say why, and they may not hold for new liners, climates or activities.

**Lumped (resistance–capacitance) models** are what this project uses.
- **How they work.** Each layer of the limb and prosthesis is represented by one temperature (a *node*) with a heat capacity. The layers are joined by thermal resistances, like an electrical circuit of resistors and capacitors.
- **The layers here:** muscle core, fat, skin, liner and socket.
- **Strengths.** The model is small enough to run thousands of times; the sensitivity analysis used about 12 000 runs. Every parameter keeps a physical meaning and can be checked against literature.
- **Limits.** One temperature per layer cannot show detail within a layer or along the limb. The distal end and bony areas are outside the scope ([limitations.md](limitations.md)).

### 1.3 Comparison

| | Whole-body thermoregulation | Finite-element limb and socket | Data-driven (e.g. Gaussian process) | Lumped (this model) |
|---|---|---|---|---|
| **What it resolves** | Whole body in segments, active thermoregulation | 3-D temperature field in limb and socket | Relation between measured signals | One temperature per layer, around a cylindrical limb |
| **What it needs** | Body geometry, physiology | Detailed geometry (often a scan), material and tissue properties | Training data from the same set-up | Layer thicknesses, material and tissue properties |
| **Cost per run** | High | High | Low after training | Low |
| **States its physics** | Yes | Yes | No | Yes |
| **Works for new liners, climates, activities** | Yes, within its physics | Yes, within its physics | Not reliably | Yes, within its physics |
| **Main limit** | No residual limb or prosthesis | Few runs; geometry per person | No explanation; limited transfer | No 3-D detail; distal end out of scope |

### 1.4 Why a lumped model, and what it must prove

This project needs a model that can:
- be run for many virtual people and conditions, to generate synthetic datasets for sensor design and machine learning;
- propagate uncertainty in its parameters;
- keep every parameter physically meaningful.

That points to a lumped model. A lumped model carries two risks, and the project tests both:
1. **The lumping itself is an approximation.** The project measures its error against a resolved reference that solves the same physics layer by layer ([verification.md](verification.md)).
2. **A model with few data and many uncertain parameters can be fitted to agree for the wrong reasons.** The project therefore:
   - separates **verification** (are the equations solved correctly?) from **validation** (are they the right equations?) (Oberkampf et al., 2004; Henninger et al., 2010);
   - pre-registers each test before it is run ([hypotheses/](hypotheses/));
   - reports wrong predictions as such.

### 1.5 What the model is and is not for

**It is for:**
- comparing liners, sockets and climates;
- estimating what a temperature sensor would record, and where;
- generating synthetic data, including virtual subjects with a localised inflamed or ulcerated zone under the liner;
- testing analysis pipelines before clinical data are available.

**It is not:**
- a clinical tool;
- a validated predictor of skin temperature over hours of daily wear;
- a predictor of who will develop a skin problem or ulcer.

It simulates what such a zone looks like in temperature. It does not predict its onset.

---

## 2. Glossary

Terms are grouped by field. *Italic* names in brackets are the parameter or option names used in the code.

### 2.1 Heat transfer and physics

- **Heat flow (W) and heat flux (W/m²).** Heat flow is energy per unit time; heat flux is heat flow per unit area.
- **Conduction.** Heat transfer through a material from warm to cold, without the material moving. It is the main path through tissue, liner and socket.
- **Thermal conductivity, k (W/m·K).** How easily a material conducts heat. Liners and sockets have low k, so they insulate.
- **Convection.** Heat transfer between a surface and a moving fluid, here the air around the socket or the bare skin.
  - **Natural (free) convection** is driven by warm air rising.
  - **Forced convection** is driven by air movement, for example from walking.
- **Heat transfer coefficient, h (W/m²·K).** Heat flux per degree of difference between a surface and the air. Still indoor air gives about 3–4.5 W/m²·K for natural convection.
- **Radiation.** Heat exchanged as infrared light between surfaces, depending on their temperatures and emissivity.
- **Emissivity.** How well a surface emits infrared radiation, from 0 to 1. Skin is close to 1.
- **Evaporation and latent heat.** Sweat takes heat from the skin as it evaporates. Under a liner, little sweat can evaporate.
- **Specific heat capacity, c (J/kg·K).** Energy needed to warm 1 kg of a material by 1 K. Density ρ (kg/m³) times c gives the heat stored per volume.
- **Heat capacity, C (J/K).** Energy needed to warm a whole node by 1 K. Its "thermal mass".
- **Thermal resistance, R (K/W), and conductance, G = 1/R (W/K).** The temperature difference needed to drive 1 W through a layer, and its inverse.
- **Time constant, τ.** The time a system takes to cover about 63 % of a change after a sudden step. It equals heat capacity times resistance, τ = R·C. A large thermal mass or a good insulator makes τ long.
- **Steady state.** When temperatures no longer change in time. **Transient**: while they are still changing.
- **Boundary condition.** What is assumed at the edge of the model, for example the room temperature and h at the socket surface.

### 2.2 Bioheat transfer

- **Bioheat equation (Pennes).** The heat-conduction equation with two extra terms for living tissue: metabolic heat, and heat carried by blood (perfusion) (Pennes, 1948).
- **Perfusion, ω (1/s).** The rate of blood flow through tissue per unit volume of tissue. Blood arrives at arterial temperature and leaves at tissue temperature, so perfusion moves heat between the body core and the tissue. In the code, *perfusion_scale* multiplies the resting perfusion of all tissues.
- **Metabolic heat generation (W/m³).** Heat produced by the tissue's own metabolism, higher in muscle during activity.
- **Arterial temperature.** The temperature of blood arriving in the limb, close to core temperature at rest. It can fall when the limb is cold (*arterial_cold_coeff*).
- **Core temperature.** The temperature of the deep body, about 37 °C.
- **Hyperaemia.** Increased blood flow.
  - **Exercise hyperaemia:** the rise in muscle blood flow during activity (*hyperemia_factor*).
  - **Reactive (post-occlusive) hyperaemia:** the brief surge after blood flow has been blocked. It is used here as a generous upper limit for skin blood flow during walking (*skin_exercise_factor*).
- **Vasodilation and vasoconstriction.** Widening and narrowing of blood vessels. Skin vessels widen in heat and narrow in cold to control heat loss.
- **Thermoregulation.** The body's control of its temperature, by changing skin blood flow, sweating and shivering.
- **Penetration length.** In perfused tissue, the distance over which a temperature disturbance fades. When it is comparable to the layer thickness, simple resistance formulas are wrong. That is why the model uses exact Bessel-function formulas for the muscle core and the fat ([model_formulation.md](model_formulation.md)).

### 2.3 Anatomy

- **Residual limb (stump).** The part of the limb that remains after amputation.
- **Transtibial amputation.** Amputation below the knee, through the tibia and fibula. **Transfemoral**: above the knee, through the femur. This model is for transtibial limbs.
- **Tibia and fibula.** The two bones of the lower leg. The tibia is the larger, at the front and inner side.
- **Directions.**
  - **Proximal / distal:** nearer to or further from the body. The distal end is the end of the residual limb.
  - **Anterior / posterior:** front and back.
  - **Medial / lateral:** towards and away from the body's midline.
- **Muscle.** The largest tissue of the residual limb and its main heat source during activity.
- **Subcutaneous fat (adipose tissue).** The fat layer under the skin. Fat conducts heat less than half as well as muscle (about 0.21 against 0.50 W/m·K), so it insulates the muscle from the skin. The residual limb's composition, including fat, was measured by Sherk et al. (2010); the model uses those values.
- **Skin.** Two layers:
  - **Epidermis:** the thin outer layer, without blood vessels.
  - **Dermis:** the thicker inner layer, with blood vessels and sweat glands.

  The model's skin node represents the dermis.
- **Bony prominence.** A place where bone lies close under the skin, for example the front of the tibia. There is little soft tissue to spread pressure, so it is a common site of skin damage. It is not represented in this model.

### 2.4 Physiology and clinical terms

- **Skin blood flow.** Blood flow in the dermis. It controls heat loss and is measured by laser Doppler flowmetry.
- **Inflammation.** The tissue's response to injury or infection: redness, warmth, swelling and pain. The warmth comes mainly from increased local blood flow. The model represents it as local hyperaemia (*loc_perfusion_scale*).
- **Erythema.** Redness of the skin. Redness that persists after the prosthesis is removed is an early warning sign of skin injury.
- **Pressure injury (pressure ulcer).** Damage to skin and underlying tissue from sustained pressure, often with shear.
- **Ulcer / wound.** An open break in the skin that does not heal readily.
- **Exudate.** Fluid that leaks from a wound.
- **Pre-ulcer hotspot.** A local area of raised skin temperature that may come before skin breakdown. In diabetic foot care, a difference of more than 2.2 °C between matching sites on both feet is used as a warning, although such a difference does not always lead to an ulcer (Liew et al., 2024).
- **Diabetes and peripheral arterial disease.** Conditions that reduce blood flow to the limbs and impair healing. They are common causes of amputation. In the model, the *diabetic_vascular* condition lowers perfusion.
- **Model conditions.** The synthetic-subject generator offers six:
  - *healthy*;
  - *diabetic_vascular*;
  - *pre_ulcer_hotspot*;
  - *ulcer_wound*;
  - *diabetic_pre_ulcer*;
  - *diabetic_ulcer*.

  The lesion conditions add a localised zone under the liner with raised local blood flow. For ulcers, the zone also has a dressing or exudate layer, extra moisture and lower skin conductivity ([model_description.md](model_description.md)).
- **Thermal comfort / discomfort.** How warm or cool a person feels. Heat and sweating in the socket are common complaints.

### 2.5 Prosthetics

- **Prosthesis.** The artificial limb: socket, suspension, pylon (the shank tube) and foot.
- **Socket.** The rigid shell that holds the residual limb and transfers load. Usually a laminated or thermoplastic shell, a few millimetres thick.
- **Liner.** The soft sleeve rolled onto the residual limb before it goes into the socket. Common materials:
  - silicone;
  - polyurethane gel;
  - thermoplastic elastomer (TPE);
  - foam such as Pe-lite.

  The liner cushions the limb and often suspends the prosthesis. Its low conductivity is the main barrier to heat loss.
- **Prosthetic sock.** A textile layer worn over the liner to adjust fit. It adds insulation.
- **Donning / doffing.** Putting the prosthesis on and taking it off. In the model, *initial_state="donning"* starts with liner and socket at room temperature; *doffing_model* describes the limb after the prosthesis is removed.
- **Interface.** A boundary between layers:
  - **skin–liner interface:** where skin temperature under the liner is measured;
  - **liner–socket interface:** between liner and socket.
- **Shear and slip.** Forces along the skin surface, and the small movements of liner against socket during walking. Friction there produces heat (*interface_friction_w_m2*).
- **Socket microclimate.** The temperature and humidity inside the socket.
- **Prosthetist.** The clinician who designs, fits and adjusts prostheses.

### 2.6 Modelling and numerical methods

- **Model / simulation.** A model is the set of equations and parameters; a simulation is one run of it for given inputs.
- **Lumped model, node.** See [§1.2](#12-the-four-kinds-of-model). A node is one layer's single temperature.
- **Closure.** The formula that turns a layer's physics into a resistance between nodes. Simple closures ignore perfusion inside the layer; the model uses exact perfused closures.
- **Lumping error.** The difference between the lumped model and a solution that resolves temperature within each layer.
- **Resolved reference.** A second solver of the same physics with many cells per layer (`validation.reference_fd`). It is used only to measure lumping error.
- **Finite-element / finite-difference / finite-volume methods.** Ways of dividing a region into small pieces so that the heat equation can be solved on a computer. Finer pieces give more accurate solutions; checking that results stop changing as they shrink is called **grid refinement**.
- **Ordinary differential equations (ODE).** Equations for how each node's temperature changes in time. **Integrator** (solver): the algorithm that steps them forward in time. A **stiff** system has very different time constants, here from about a minute to several hours, and needs a suitable integrator.
- **Matrix exponential.** The exact solution of a linear system of ODEs, used here to check the integrator.
- **Energy identity (conservation).** The check that heat stored equals heat in minus heat out at every instant, so no heat is created or lost by mistake.
- **Configuration and preset.**
  - The **default configuration** is the code defaults: calibrated, no fat layer, kept for backward compatibility.
  - The **sourced configuration** (`core.presets.sourced()`) takes anatomy, tissue properties and resting perfusion from published values. It is the basis of the current results.
- **Synthetic data, virtual subject, virtual cohort.** Simulated measurements from simulated people, drawn with realistic variation between individuals.
- **Monte Carlo.** Running a model many times with randomly drawn inputs, to see the spread of outputs.

### 2.7 Statistics, calibration and validation

- **Parameter.** A number in the model, such as a conductivity or a perfusion rate.
- **Evidence classes.** Each parameter value in the ledger ([parameters.md](parameters.md)) is one of:
  - **sourced (S):** from verified literature;
  - **calibrated (C):** fitted to a measurement;
  - **assumed (A):** neither.
- **Calibration (model).** Adjusting free parameters until the model agrees with measurements. This is different from sensor calibration ([§2.8](#28-sensors-and-measurement)).
- **Observation.** A measured value used to test or calibrate the model. Here these are summary values from four published studies.
- **z-score.** The difference between model and measurement divided by the measurement's uncertainty. A z-score of 2 means two standard deviations apart.
- **χ² (chi-squared).** The sum of squared z-scores over all observations. **χ²/dof** divides by the degrees of freedom (observations minus fitted parameters); a value near 1 means the misfit matches the measurement uncertainty.
- **Bayesian inference.** Combining prior knowledge with data to get a probability distribution for each parameter:
  - **prior:** what is known before seeing the data;
  - **posterior:** what is known after seeing the data;
  - **credible interval:** the posterior range containing a stated probability, for example 95 %.
- **Predictive interval.** The range in which a new measurement is expected to fall, including both model and measurement uncertainty.
- **Leave-one-study-out (LOSO).** Fit the model without one study, then predict that study's measurements. It tests prediction on data the fit has not seen. **Out-of-sample** means the same thing in general.
- **Overfitting.** Agreeing with the data used for fitting by absorbing noise or missing physics into the parameters, then predicting new data badly.
- **Identifiability.** Whether the data can pin down a parameter. With few observations, several parameters may trade off against each other.
- **Sensitivity analysis.** How much each input parameter affects each output.
  - **Morris screening:** a cheap first pass to find inputs that matter (Morris, 1991).
  - **Sobol indices:** the share of output variance due to each input. The first-order index counts the input alone; the total-order index S_T also counts its interactions (Saltelli et al., 2010).
  - **Fixable:** an input with S_T near zero for every output, which can be held constant.
- **Latin hypercube sampling.** A way of drawing parameter sets that covers each parameter's range evenly.
- **Reach.** The range of an output over all sampled parameter sets. A measurement outside the reach cannot be reproduced within the given ranges.
- **Verification and validation.**
  - **Verification:** are the equations solved correctly?
  - **Validation:** are they the right equations for the real system?

  Both are needed, and they are tested separately (Oberkampf et al., 2004).
- **Pre-registration.** Writing down a test, its predictions and its decision rules, and committing them, before running it. It prevents adjusting the test after seeing the result. Each test is in [hypotheses/](hypotheses/).
- **Post hoc.** Chosen after seeing the data. A post hoc result is reported as such and carries less weight.
- **Tolerance and acceptance criteria.** The agreement a test requires before it passes, fixed in advance in the [validation protocol](validation_protocol.md).

### 2.8 Sensors and measurement

- **Thermocouple / thermistor.** Common temperature sensors:
  - A **thermocouple** uses the voltage between two joined metals.
  - A **thermistor** uses a resistance that changes with temperature.
- **Contact sensor error.** A sensor fixed to the skin changes local heat exchange and reads its own housing as well as the skin. Even on bare skin, single-site readings can differ from a reference by more than ±0.5 °C during exercise (Bach et al., 2026).
- **Sensor response time.** How fast a sensor follows a change. A sensor with a large thermal mass or in a housing responds slowly and smooths fast changes.
- **Sensor calibration.** Comparing a sensor with a reference thermometer to correct its readings. Not to be confused with model calibration.
- **Sampling rate.** How often a sensor is read. Ten-minute sampling cannot resolve changes that happen within minutes.
- **Infrared thermography.** Measuring surface temperature from emitted infrared radiation with a camera, without contact.
- **Laser Doppler flowmetry.** Measuring skin blood flow from the frequency shift of laser light scattered by moving red blood cells.
- **Subepidermal moisture.** A skin capacitance measurement that reflects fluid in the tissue. It is used to detect early pressure injury.

### 2.9 Data science

- **Feature.** A quantity computed from raw data and used as an input to a machine-learning model, for example a temperature difference between two sites.
- **Classifier.** A machine-learning model that assigns a category, for example a condition, to each sample.
- **Gaussian process.** A flexible statistical model that predicts a value with an uncertainty, by learning how strongly nearby inputs are correlated.
- **Domain shift.** When the data a model meets in use differ from the data it was trained on, for example a new climate, a new liner or real rather than synthetic data.

---

## References

Bach, A. J. E., Morris, N. R., Sabapathy, S., Borg, D., Ennever, I., Sharma, P. K., & O'Connor, F. K. (2026). Accuracy of next-generation wireless skin temperature sensors during exercise–heat stress. *Experimental Physiology*, 111(8), 3463–3479. https://doi.org/10.1113/ep093856

Gulati, T., Hatwar, R., Unnikrishnan, G. U., Rubio, J. E., & Reifman, J. (2022). A 3-D virtual human model for simulating heat and cold stress. *Journal of Applied Physiology*, 133(2), 288–310. https://doi.org/10.1152/japplphysiol.00089.2022

Henninger, H. B., Reese, S. P., Anderson, A. E., & Weiss, J. A. (2010). Validation of computational models in biomechanics. *Proceedings of the Institution of Mechanical Engineers, Part H*, 224(7), 801–812. https://doi.org/10.1243/09544119jeim649

Klute, G. K., Rowe, G. I., Mamishev, A. V., & Ledoux, W. R. (2007). The thermal conductivity of prosthetic sockets and liners. *Prosthetics and Orthotics International*, 31(3), 292–299. https://doi.org/10.1080/03093640601042554

Liew, H., Tang, W., Plassmann, P., Machin, G., Simpson, R., Edmonds, M. E., & Petrova, N. L. (2024). Infrared thermography shows that a temperature difference of 2.2 °C (4 °F) or greater between corresponding sites of neuropathic feet does not always lead to a diabetic foot ulcer. *Journal of Diabetes Science and Technology*, 19(6), 1624–1634. https://doi.org/10.1177/19322968241249970

Mathur, N., Glesk, I., & Buis, A. W. P. (2016a). Skin temperature prediction in lower limb prostheses. *IEEE Journal of Biomedical and Health Informatics*, 20(1), 158–165. https://doi.org/10.1109/JBHI.2014.2368774

Mathur, N., Glesk, I., & Buis, A. W. P. (2016b). Thermal time constant: Optimising the skin temperature predictive modelling in lower limb prostheses using Gaussian processes. *Healthcare Technology Letters*, 3(2), 98–104. https://doi.org/10.1049/htl.2015.0023

McCorkle, J. O., & McCullough, M. B. (2022). Development of a finite element–based model for the thermal assessment of transtibial prosthetic liners. *Prosthetics and Orthotics International*, 46(5), 432–436. https://doi.org/10.1097/PXR.0000000000000126

Morris, M. D. (1991). Factorial sampling plans for preliminary computational experiments. *Technometrics*, 33(2), 161–174. https://doi.org/10.2307/1269043

Oberkampf, W. L., Trucano, T. G., & Hirsch, C. (2004). Verification, validation, and predictive capability in computational engineering and physics. *Applied Mechanics Reviews*, 57(5), 345–384. https://doi.org/10.1115/1.1767847

Peery, J. T., Klute, G. K., Blevins, J. J., & Ledoux, W. R. (2006). A three-dimensional finite element model of the transtibial residual limb and prosthetic socket to predict skin temperatures. *IEEE Transactions on Neural Systems and Rehabilitation Engineering*, 14(3), 336–343. https://doi.org/10.1109/TNSRE.2006.881532

Pennes, H. H. (1948). Analysis of tissue and arterial blood temperatures in the resting human forearm. *Journal of Applied Physiology*, 1(2), 93–122. https://doi.org/10.1152/jappl.1948.1.2.93

Saltelli, A., Annoni, P., Azzini, I., Campolongo, F., Ratto, M., & Tarantola, S. (2010). Variance based sensitivity analysis of model output. Design and estimator for the total sensitivity index. *Computer Physics Communications*, 181(2), 259–270. https://doi.org/10.1016/j.cpc.2009.09.018

Sherk, V. D., Bemben, M. G., & Bemben, D. A. (2010). Interlimb muscle and fat comparisons in persons with lower-limb amputation. *Archives of Physical Medicine and Rehabilitation*, 91(7), 1077–1081. https://doi.org/10.1016/j.apmr.2010.04.008

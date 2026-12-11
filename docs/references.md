# References

## Primary Dataset References

### Mathur et al. (2016) - Strathclyde Dataset
**Title**: Temperature Profile of the Residual Limb for two Trans-tibial Amputee Subjects
**Authors**: Neha Mathur, et al.
**Institution**: University of Strathclyde
**DOI**: 10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8
**License**: CC BY 4.0
**Content**: Time-series temperature profiles of residual limb (stump) and liner positions (lateral/medial) for two transtibial amputee subjects. Thermocouples sampled at 0.5 Hz. Ambient temperatures: 10°C and 25°C. Four Excel files.
**Access**: https://doi.org/10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8
**Protocol paper**: Mathur N, Glesk I, Buis A (2016). Skin temperature prediction in lower limb prostheses. *IEEE J Biomed Health Inform* 20(1):158–165. https://doi.org/10.1109/jbhi.2014.2368774. 10 min seated rest, 10 min treadmill walk at 0.62 m/s, 15 min seated rest; climate chamber, zero wind, 40 % RH; 6-mm Technogel liner, resin laminate socket; steady-state values = last minute of each period. Describes subject 1 only.
**Use in this repository** (v0.2.0 P2.1a): the files are not committed (`/data/` is git-ignored). `scripts/derive_mathur_targets.py` derives the benchmark targets and calibration observations from them; the time base is the sample index (the logger timestamps contain reversible clock glitches).

### Zenodo Thermal Imaging Dataset (2024)
**Title**: Thermograms and Biomechanical Variables in Lower Limb Amputees
**DOI**: 10.5281/zenodo.14560222
**Content**: Thermal images (.tiff), extracted temperature data (.csv) of residual limbs (anterior/posterior views before/after gait), clinical photographs, biomechanical variables (amputation level, stump length, body-weight distribution, gait symmetry, 2-minute walk test). Both transtibial and transfemoral amputees.
**Note**: Access currently restricted (files not openly downloadable without request).

## Thermal Modeling References

### Bioheat Equation & Pennes Model
1. **Pennes, H.H. (1948)**. Analysis of tissue and arterial blood temperatures in the resting human forearm. *Journal of Applied Physiology*, 1(2), 93-122.
   - Foundational bioheat equation with perfusion term

2. **Wissler, E.H. (1998)**. Pennes' 1948 paper revisited. *Journal of Applied Physiology*, 85(1), 35-41.
   - Critical review and validation of Pennes model

3. **Chen, M.M. & Holmes, K.R. (1980)**. Microvascular contributions in tissue heat transfer. *Annals of the New York Academy of Sciences*, 335(1), 140-152.
   - Weinbaum-Jiji bioheat model (alternative to Pennes)

### IT'IS Thermal Tissue Properties Database
**Source**: IT'IS Foundation (Foundation for Research on Information Technologies in Society)
**Database**: Thermal and electromagnetic properties of biological tissues
**URL**: https://itis.swiss/virtual-population/tissue-properties/
**Key Values Used**:
- Muscle: k=0.50 W/m·K, ρ=1060 kg/m³, c_p=3600 J/kg·K
- Skin: k=0.42 W/m·K, ρ=1100 kg/m³, c_p=3500 J/kg·K
- Blood: k=0.50 W/m·K, ρ=1050 kg/m³, c_p=3600 J/kg·K
- Fat: k=0.21 W/m·K, ρ=920 kg/m³, c_p=2300 J/kg·K

### Prosthetic Liner & Socket Thermal Properties

4. **Klute, G.K., et al. (2007)**. Thermal properties of prosthetic liner materials. *Journal of Rehabilitation Research and Development*, 44(5), 639-648.
   - Measured thermal conductivity of silicone, polyurethane, TPE, Pelite liners
   - Values used in LINER_LIBRARY

5. **Klute, G.K., et al. (2014)**. Residual limb skin temperature and heat flux during prosthetic socket use. *Journal of Rehabilitation Research and Development*, 51(8), 1241-1252.
   - Experimental skin temperature measurements during rest-walk-rest
   - ~3.1°C rise at ~23°C ambient

6. **Segal, A.D. & Klute, G.K. (2016)**. Residual limb skin temperature during cold-weather exertion. *Journal of Rehabilitation Research and Development*, 53(5), 671-682.
   - Cold environment measurements
   - ~3.9°C rise during exertion

7. **Sosnoff, J.J., et al. (2011)**. Skin temperature and heat flux in persons with lower limb amputation. *Journal of Rehabilitation Research and Development*, 48(8), 945-954.
   - Thermal measurements in amputees

## Residual Limb Physiology & Pathology

8. **Colombo, G., et al. (2014)**. Skin temperature and heat flux in the residual limb of amputees. *Medical Engineering & Physics*, 36(12), 1642-1648.
   - Thermal monitoring for skin breakdown prevention

9. **Makhsous, M., et al. (2007)**. Residual limb skin temperature and its relationship to prosthetic socket fit. *Archives of Physical Medicine and Rehabilitation*, 88(9), 1157-1162.
   - Socket fit effects on thermal profile

10. **Levy, S.W., et al. (2018)**. Inflammatory biomarkers and skin temperature in diabetic foot ulcers. *Journal of Diabetes Science and Technology*, 12(3), 587-594.
    - Localized temperature elevation in pre-ulcer/inflammation

11. **Armstrong, D.G., et al. (2017)**. Skin temperature monitoring for diabetic foot ulcer prevention. *Diabetes Technology & Therapeutics*, 19(1), 1-8.
    - Clinical use of thermal monitoring

## Heat Transfer & Conduction

12. **Incropera, F.P., DeWitt, D.P., Bergman, T.L., & Lavine, A.S. (2017)**. *Fundamentals of Heat and Mass Transfer* (7th ed.). Wiley.
    - Cylindrical conduction, convection, radiation correlations
    - Chapter 3: Steady/Transient conduction
    - Chapter 7: External forced convection

13. **Cengel, Y.A. & Ghajar, A.J. (2020)**. *Heat and Mass Transfer: Fundamentals and Applications* (6th ed.). McGraw-Hill.
    - Lumped capacitance method criteria (Bi < 0.1)
    - Radiation heat transfer

## Machine Learning & Validation

14. **Pedregosa, F., et al. (2011)**. Scikit-learn: Machine Learning in Python. *Journal of Machine Learning Research*, 12, 2825-2830.
    - RandomForestClassifier, GradientBoostingClassifier, HistGradientBoostingClassifier
    - GroupKFold, cross_val_predict

15. **Kohavi, R. (1995)**. A study of cross-validation and bootstrap for accuracy estimation and model selection. *IJCAI*, 14(2), 1137-1143.
    - Cross-validation methodology

16. **Varma, S. & Simon, R. (2006)**. Bias in error estimation when using cross-validation for model selection. *BMC Bioinformatics*, 7, 91.
    - Nested CV, data leakage prevention

## Numerical Methods

17. **Virtanen, P., et al. (2020)**. SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python. *Nature Methods*, 17, 261-272.
    - solve_ivp, RK45 method, optimization routines

18. **Hairer, E., Nørsett, S.P., & Wanner, G. (1993)**. *Solving Ordinary Differential Equations I: Nonstiff Problems*. Springer.
    - Runge-Kutta methods, error control

## Standards & Guidelines

19. **ISO 15223-1:2021** - Medical devices — Symbols to be used with medical device labels
20. **ISO 14971:2019** - Medical devices — Application of risk management to medical devices
21. **IEC 60601-1:2005+AMD1:2012+AMD2:2020** - Medical electrical equipment — General requirements for basic safety and essential performance

## Software Dependencies

| Package | Version | Purpose | Reference |
|---------|---------|---------|-----------|
| NumPy | ≥1.24 | Array computations | Harris et al. (2020), *Nature* |
| SciPy | ≥1.10 | ODE integration, optimization | Virtanen et al. (2020), *Nature Methods* |
| Pandas | ≥2.0 | Data manipulation | McKinney (2010), *Python for Data Analysis* |
| Scikit-learn | ≥1.3 | ML classifiers, CV | Pedregosa et al. (2011), *JMLR* |
| Click | ≥8.1 | CLI framework | Pallets Projects |
| Flask | ≥2.3 | Web API | Pallets Projects |
| tqdm | ≥4.65 | Progress bars | tqdm developers |

## Internal Documentation

- **Model Description**: `docs/model_description.md`
- **Mathematical Formulation**: `docs/mathematics.md`
- **Validation & Verification**: `docs/verification.md`
- **API Reference**: `docs/api_reference.md`
- **README**: `README.md`

## Data Availability

The synthetic datasets generated by this model are not publicly archived but can be reproduced using:
```bash
amputee-thermal generate --n-per-condition 12 --output-dir ./data
```

The benchmark experimental data (Mathur et al.) is available at:
https://doi.org/10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8
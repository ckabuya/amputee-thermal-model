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

## Literature (verified for v0.2.0)

Every entry below was checked against Scite in v0.2.0 (P2.5): the paper exists, and the title, year and DOI match. Books, standards and the IJCAI paper have no DOI and were not checked this way.

### Bioheat transfer
1. Pennes, H. H. (1948). Analysis of tissue and arterial blood temperatures in the resting human forearm. *Journal of Applied Physiology*, 1(2), 93–122. https://doi.org/10.1152/jappl.1948.1.2.93
2. Wissler, E. H. (1998). Pennes' 1948 paper revisited. *Journal of Applied Physiology*, 85(1), 35–41. https://doi.org/10.1152/jappl.1998.85.1.35
3. Chen, M. M., & Holmes, K. R. (1980). Microvascular contributions in tissue heat transfer. *Annals of the New York Academy of Sciences*, 335. https://doi.org/10.1111/j.1749-6632.1980.tb50742.x
4. Blood temperature and perfusion to exercising and non-exercising human limbs (2015). *Experimental Physiology*. https://doi.org/10.1113/ep085383 (core and limb blood temperature during exercise; P1.6)
5. Low, D. A., et al. (2019). Historical reviews of the assessment of human cardiovascular function: interrogation and understanding of the control of skin blood flow. *European Journal of Applied Physiology*. https://doi.org/10.1007/s00421-019-04246-y (site-to-site variability of skin blood flow; P2.4)
6. Skin heat dissipation: the influence of diabetes, skin thickness, and subcutaneous fat thickness (2008). *Diabetes Technology & Therapeutics*. https://doi.org/10.1089/dia.2008.0009 (reduced resting flow in diabetes; P1.2)

### Prosthetic liners, sockets and residual-limb temperature
7. Klute, G. K., Rowe, G. I., Mamishev, A. V., & Ledoux, W. R. (2007). The thermal conductivity of prosthetic sockets and liners. *Prosthetics and Orthotics International*, 31(3), 292–299. https://doi.org/10.1080/03093640601042554. Liners 0.085–0.266 W/m·K and sockets 0.148–0.150 W/m·K; the `LINER_LIBRARY` values lie in this range.
8. Peery, J. T., Ledoux, W. R., & Klute, G. K. (2005). Residual-limb skin temperature in transtibial sockets. *Journal of Rehabilitation Research and Development*, 42(2), 147–154. https://doi.org/10.1682/jrrd.2004.01.0013 (calibration observation)
9. Klute, G. K., Huff, E. A., & Ledoux, W. R. (2014). Does activity affect residual limb skin temperatures? *Clinical Orthopaedics and Related Research*, 472, 3062–3067. https://doi.org/10.1007/s11999-014-3741-4. 60/30/60 min rest-walk-rest at about 23 °C, n = 9: +3.1 °C (95 % CI 2.4–3.8) after 30 min walking (benchmark and calibration).
10. Mathur, N., Glesk, I., & Buis, A. (2016). Skin temperature prediction in lower limb prostheses. *IEEE Journal of Biomedical and Health Informatics*, 20(1), 158–165. https://doi.org/10.1109/jbhi.2014.2368774 (protocol of the Strathclyde dataset above)
11. Ghoseiri, K., Allami, M., Murphy, J. R., Page, P., & Button, D. C. (2021). Investigation of localized skin temperature distribution across the transtibial residual limb. *Canadian Prosthetics & Orthotics Journal*, 4(1). https://doi.org/10.33137/cpoj.v4i1.35070 (bare-limb observation; regional variation)
12. Hayes, J., et al. (2026). Perspectives on the future of skin–prosthetic interactions. *Journal of the Royal Society Interface*. https://doi.org/10.1098/rsif.2025.0549 (skin tribology; gap G1b)

### Pathology and clinical temperature thresholds
13. Vasculopathy, inflammation, and blood flow in leg ulcers of patients with sickle cell anemia (2013). *American Journal of Hematology*. https://doi.org/10.1002/ajh.23571 (periwound warming; P1.2 prior. Note the sickle-cell population.)
14. Infrared thermography shows that a temperature difference of 2.2 °C (4 °F) or greater between corresponding sites of neuropathic feet does not always lead to a diabetic foot ulcer (2024). *Journal of Diabetes Science and Technology*. https://doi.org/10.1177/19322968241249970 (2.2 °C alarm threshold; P1.2)

### Sensors (P2.4)
15. Bach, A. J. E., et al. (2026). Accuracy of next-generation wireless skin temperature sensors during exercise–heat stress. *Experimental Physiology*. https://doi.org/10.1113/ep093856
16. Zach, M., et al. (2026). Advances in implantable temperature sensors using biocompatible and biodegradable materials. *Japanese Journal of Applied Physics*. https://doi.org/10.35848/1347-4065/aeb609 (accuracy requirement of 0.1 °C at 37–39 °C and 0.2 °C outside)

### Statistics, sensitivity analysis and ML
17. Morris, M. D. (1991). Factorial sampling plans for preliminary computational experiments. *Technometrics*, 33(2), 161–174. https://doi.org/10.2307/1269043
18. Jansen, M. J. W. (1999). Analysis of variance designs for model output. *Computer Physics Communications*, 117, 35–43. https://doi.org/10.1016/s0010-4655(98)00154-4
19. Saltelli, A., et al. (2010). Variance based sensitivity analysis of model output. Design and estimator for the total sensitivity index. *Computer Physics Communications*, 181, 259–270. https://doi.org/10.1016/j.cpc.2009.09.018
20. Phipson, B., & Smyth, G. K. (2010). Permutation p-values should never be zero. *Statistical Applications in Genetics and Molecular Biology*, 9(1). https://doi.org/10.2202/1544-6115.1585
21. Varma, S., & Simon, R. (2006). Bias in error estimation when using cross-validation for model selection. *BMC Bioinformatics*, 7, 91. https://doi.org/10.1186/1471-2105-7-91
22. Kohavi, R. (1995). A study of cross-validation and bootstrap for accuracy estimation and model selection. *IJCAI*, 1137–1143. (no DOI; not checked)
23. Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.
24. Virtanen, P., et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. *Nature Methods*, 17, 261–272. https://doi.org/10.1038/s41592-019-0686-2
25. Harris, C. R., et al. (2020). Array programming with NumPy. *Nature*. https://doi.org/10.1038/s41586-020-2649-2

### Tissue properties and heat exchange (parameter ledger, roadmap 1.2)
26. IT'IS Foundation (2025). Tissue Properties Database V5.0. https://doi.org/10.13099/VIP21000-05-0. Mean (min–max) of compiled studies. Muscle: k 0.495 (0.42–0.56) W/m·K, ρ 1090 (1041–1178) kg/m³, c 3421 (2624–3799) J/kg·K, perfusion 36.7 (18.5–94.2) ml/min/kg, heat 0.906 (0.457–2.32) W/kg. Skin: k 0.372 (0.322–0.498), ρ 1109 (1100–1125), c 3391 (3150–3662), perfusion 106 (49–175), heat 1.65 (0.76–2.70). Fat: k 0.211 (0.18–0.24), ρ 911 (812–961), c 2348 (1806–2973), perfusion 32.7 (19.8–63.2), heat 0.507 (0.307–0.980). Blood: ρ 1050 (1025–1060), c 3617 (3300–3900). The model's defaults lie inside these ranges but are not the database means; see [parameters.md](parameters.md). (Earlier versions of this file quoted the model defaults as if they were the database values.)
27. de Dear, R. J., Arens, E. A., Hui, Z., & Oguro, M. (1997). Convective and radiative heat transfer coefficients for individual human body segments. *International Journal of Biometeorology*, 40(3), 141–156. https://doi.org/10.1007/s004840050035. Whole-body natural convection 3.4 (standing) and 3.3 (seated) W/m²·K; radiation 4.5 W/m²·K; forced convection h_c = 10.3 v^0.6.
28. Steketee, J. (1973). Spectral emissivity of skin and pericardium. *Physics in Medicine and Biology*, 18(5), 686–694. https://doi.org/10.1088/0031-9155/18/5/307. Skin emissivity 0.98 ± 0.01, independent of wavelength from 1 to 14 µm.

29. Alvarez, G. E., Zhao, K., Kosiba, W. A., et al. (2006). Relative roles of local and reflex components in cutaneous vasoconstriction during skin cooling in humans. *Journal of Applied Physiology*, 100(6), 2083–2088. https://doi.org/10.1152/japplphysiol.01265.2005 (gap G2, hypothesis d)

30. Liew, H., Tang, W., Plassmann, P., et al. (2024). Infrared thermography shows that a temperature difference of 2.2 °C (4 °F) or greater between corresponding sites of neuropathic feet does not always lead to a diabetic foot ulcer. *Journal of Diabetes Science and Technology*, 19(6), 1624–1634. https://doi.org/10.1177/19322968241249970. Sets the scale of the O1 level tolerance in [validation_protocol.md](validation_protocol.md); 20.3 % of plantar regions in ulcer-free feet exceeded 2.2 °C over 12 months.

31. Tew, G. A., Ruddock, A. D., & Saxton, J. M. (2010). Skin blood flow differentially affects near-infrared spectroscopy-derived measures of muscle oxygen saturation and blood volume at rest and during dynamic leg exercise. *European Journal of Applied Physiology*, 110(5), 1083–1089. https://doi.org/10.1007/s00421-010-1596-2. Thigh skin vascular conductance about 1.4× rest early in knee-extension exercise; lower bound of `skin_exercise_factor` (hypothesis 2.2b).

32. Hoffmann, U., Uçkay, I., Fischer, M., Wen, S., Franzeck, U. K., & Bollinger, A. (1995). Simultaneous assessment of muscle and skin blood fluxes with the laser-Doppler technique. *International Journal of Microcirculation*, 15, 53–59. https://doi.org/10.1159/000178950. Calf skin reactive hyperaemia 3.9 ± 1.9× after a 3-min occlusion; upper bound of `skin_exercise_factor` (hypothesis 2.2b). Not indexed in Scite; checked against the paper and its Crossref record (the DOI carries Karger's 2008 online date).

### Earlier models and modelling practice ([background.md](background.md))
33. Peery, J. T., Klute, G. K., Blevins, J. J., & Ledoux, W. R. (2006). A three-dimensional finite element model of the transtibial residual limb and prosthetic socket to predict skin temperatures. *IEEE Transactions on Neural Systems and Rehabilitation Engineering*, 14(3), 336–343. https://doi.org/10.1109/TNSRE.2006.881532
34. McCorkle, J. O., & McCullough, M. B. (2022). Development of a finite element–based model for the thermal assessment of transtibial prosthetic liners. *Prosthetics and Orthotics International*, 46(5), 432–436. https://doi.org/10.1097/PXR.0000000000000126
35. Mathur, N., Glesk, I., & Buis, A. W. P. (2016). Thermal time constant: Optimising the skin temperature predictive modelling in lower limb prostheses using Gaussian processes. *Healthcare Technology Letters*, 3(2), 98–104. https://doi.org/10.1049/htl.2015.0023
36. Gulati, T., Hatwar, R., Unnikrishnan, G. U., Rubio, J. E., & Reifman, J. (2022). A 3-D virtual human model for simulating heat and cold stress. *Journal of Applied Physiology*, 133(2), 288–310. https://doi.org/10.1152/japplphysiol.00089.2022
37. Oberkampf, W. L., Trucano, T. G., & Hirsch, C. (2004). Verification, validation, and predictive capability in computational engineering and physics. *Applied Mechanics Reviews*, 57(5), 345–384. https://doi.org/10.1115/1.1767847
38. Henninger, H. B., Reese, S. P., Anderson, A. E., & Weiss, J. A. (2010). Validation of computational models in biomechanics. *Proceedings of the Institution of Mechanical Engineers, Part H*, 224(7), 801–812. https://doi.org/10.1243/09544119jeim649
39. Sherk, V. D., Bemben, M. G., & Bemben, D. A. (2010). Interlimb muscle and fat comparisons in persons with lower-limb amputation. *Archives of Physical Medicine and Rehabilitation*, 91(7), 1077–1081. https://doi.org/10.1016/j.apmr.2010.04.008

All seven were checked in Scite on 15 December 2026: each exists, matches its DOI and has no retraction or editorial notice.

### Prosthetic socks and textiles ([SK1](hypotheses/SK1_sock_layer.md))

40. Sanders, J. E., Cagle, J. C., Harrison, D. S., & Karchin, A. (2012). Amputee socks. *Prosthetics and Orthotics International*, 36(1), 77–86. https://doi.org/10.1177/0309364611431290
41. Cagle, J. C., Yu, A. J., Ciol, M. A., & Sanders, J. E. (2014). Amputee socks. *Prosthetics and Orthotics International*, 38(5), 405–412. https://doi.org/10.1177/0309364613506915
42. Cagle, J. C., D'Silva, K. J., Hafner, B. J., Harrison, D. S., & Sanders, J. E. (2016). Amputee socks. *Prosthetics and Orthotics International*, 40(3), 329–335. https://doi.org/10.1177/0309364614568412
43. Vasile, S., Georgievska, M., Copot, C., & De Raeve, A. (2023). Comparative analysis of elastic polyester sportswear fabrics with printed graphene patterns. *Materials*, 16(5), 2028. https://doi.org/10.3390/ma16052028

All four were checked in Scite and Crossref on 17 December 2026: each exists, matches its DOI and has no retraction or editorial notice. Crossref registers the three sock papers under the short title "Amputee socks".

### Reflex skin vasoconstriction in the cold ([VC1](hypotheses/VC1_cold_vasoconstriction.md))

44. Yamazaki, F. (2015). The cutaneous vasoconstrictor response in lower extremities during whole-body and local skin cooling in young women with a cold constitution. *The Journal of Physiological Sciences*, 65(5), 397–405. https://doi.org/10.1007/s12576-015-0378-3. Reflex CVC slope against mean skin temperature with local skin clamped at 35 °C: calf 18.1 %/°C, dorsal foot 12.5–20.5 %/°C; the range of `skin_reflex_gain_per_c`.
45. Inoue, Y., Nakao, M., Araki, T., & Ueda, H. (1992). Thermoregulatory responses of young and older men to cold exposure. *European Journal of Applied Physiology and Occupational Physiology*, 65(6), 492–498. https://doi.org/10.1007/BF00602354. Mean skin temperature of young men in trunks over 60 min at 12 and 17 °C after 28 °C; digitised from the reproduction in Gulati et al. 2022 (entry 36), Fig. 5C and 5E.
46. McGinn, R., Fujii, N., Swift, B., Lamarche, D. T., & Kenny, G. P. (2014). Adenosine receptor inhibition attenuates the suppression of postexercise cutaneous blood flow. *The Journal of Physiology*, 592(12), 2667–2678. https://doi.org/10.1113/jphysiol.2014.274068. Forearm CVC back to baseline within 20 min after exercise.

All three were checked in Scite on 18 December 2026: each exists, matches its DOI and has no retraction or editorial notice.

### Residual-limb anatomy ([DE1](hypotheses/DE1_distal_end_reference.md))

47. Sunderland, F., Sobey, A., Bramley, J., Steer, J., Al-Dirini, R., Metcalf, C., Toderita, D., Bull, A., Ding, Z., Henson, D., the OpenLimb Group, Worsley, P., & Dickinson, A. (2025). OpenLimbTT, a transtibial residual limb shape model for prosthetics simulation and design: creating a statistical anatomic model using sparse data. *Data-Centric Engineering*, 6, e39. https://doi.org/10.1017/dce.2025.10019. Measured residual tibia length, median 130 mm (77–213 mm, n = 33; Appendix Table A1); the short-limb cell of DE1.

Checked in Scite on 18 December 2026: it exists, matches its DOI and has no retraction or editorial notice. Ghoseiri et al. 2021 (entry 11) was read in the original PDF for DE1 (Tables 2 and 3).

### Textbooks (not DOI-checked)
- Incropera, F. P., DeWitt, D. P., Bergman, T. L., & Lavine, A. S. (2017). *Fundamentals of Heat and Mass Transfer* (7th ed.). Wiley.
- Hairer, E., Nørsett, S. P., & Wanner, G. (1993). *Solving Ordinary Differential Equations I: Nonstiff Problems*. Springer.

### Removed in v0.2.0 (could not be verified)

These references appeared in v0.1.x. Scite (2026-12) has no paper matching them. Most likely they combine real author names with titles, journals or pages that do not exist. They are not cited anywhere in v0.2.0.
- "Klute et al. (2007). Thermal properties of prosthetic liner materials. *J Rehabil Res Dev* 44(5):639–648". Replaced by entry 7.
- "Klute et al. (2014). Residual limb skin temperature and heat flux during prosthetic socket use. *J Rehabil Res Dev* 51(8):1241–1252". Replaced by entry 9.
- "Segal & Klute (2016). Residual limb skin temperature during cold-weather exertion. *J Rehabil Res Dev* 53(5)".
- "Sosnoff et al. (2011). Skin temperature and heat flux in persons with lower limb amputation. *J Rehabil Res Dev* 48(8)".
- "Colombo et al. (2014). Skin temperature and heat flux in the residual limb of amputees. *Med Eng Phys* 36(12)".
- "Makhsous et al. (2007). Residual limb skin temperature and its relationship to prosthetic socket fit. *Arch Phys Med Rehabil* 88(9)".
- "Levy et al. (2018). Inflammatory biomarkers and skin temperature in diabetic foot ulcers. *J Diabetes Sci Technol* 12(3)".
- "Armstrong et al. (2017). Skin temperature monitoring for diabetic foot ulcer prevention. *Diabetes Technol Ther* 19(1)".
- The ISO/IEC standards list was removed: the software makes no regulatory claim.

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
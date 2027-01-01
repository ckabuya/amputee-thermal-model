# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/). Detailed reasoning and before/after
evidence for each entry are in [docs/changes/](docs/changes/).

## [Unreleased]

### Added
- LC1, lesion contrast against a resolved limb (roadmap 4.2, #101; pre-registered, `docs/hypotheses/LC1_lesion_contrast.md`): `scripts/lc1_lesion_contrast.py` → `docs/changes/metrics/lc1_lesion_contrast.json`. **Provisional.** Every addition is opt-in, and no default or ablation row changes.
  - **No lumped setting gives the lesion contrast within 20 %** of a resolved round limb for both lesion types (F3). The default understates a pre-ulcer's interface contrast by about 25 % (sourced basis: about half). The defaults stay; the size of the error is in `docs/limitations.md`.
  - **Cause:** the shared muscle node lowers the contrast and the weak sideways exchange raises it. For the pre-ulcer they cancel with the split socket, so correcting one alone makes it worse.
  - **LS1's flat patch is not a valid reference** for lesion contrast (R2): its pre-ulcer contrast is 37 % too small. LS1's size result is marked for re-examination.
  - **Sensor studies:** accuracy changes by at most 0.02 on the default basis (S2), so they are not re-run. On the sourced basis (one seed, descriptive) it falls by 0.044. ST1's contrast part is marked for re-running.
  - All ten predictions hold. One guard missed its limit (2.4 % against 2 %) and was explained before the run.
  - **Sideways exchange from the lesion's edge.** `ThermalParameters(lateral_model="sector_edge")` replaces the conductance between the two regions by the exact mean-to-edge resistance of each sector, without a fitted number. An unknown `lateral_model` now raises; it used to mean the default.
  - **Resolved ring** `validation.lesion_ring`: steady (r, θ) cross-section with a lesion strip, exact solutions to check it, and the lumped model's simplifications (shared tissue, uniform sectors) as separate switches.
  - Tests: `tests/test_sector_edge.py` (10), `tests/test_lesion_ring.py` (26) and `tests/test_lc1_script.py` (23).
- LS1, thin-film sensors between liner and socket (roadmap 4.2, #98; pre-registered, `docs/hypotheses/LS1_liner_socket_film.md`): `scripts/ls1_liner_socket_film.py` → `docs/changes/metrics/ls1_liner_socket_film.json`. **Provisional:** run on the current model and to be re-run unchanged on the frozen baseline (roadmap 4.1). Every addition is opt-in, and no default or ablation row changes.
  - **Position and skin temperature: not decided.** The split socket node gives about 35 % more lesion contrast than the resolved flat patch (P2 failed; LC1 finds that part of this is the patch's error), so the classification and skin-temperature results are descriptive only.
  - **Size (D3, narrow):** no single sensor detects a 20 mm pre-ulcer reliably when placed up to 10 mm off centre. A 2 mm sensor misses the limit closely (0.81 against 0.9); large films do worse.
  - **Film build (D2):** printed silver changes a reading by at most 0.012 °C, so its pattern is free up to a conductivity × thickness of about 8.6 × 10⁻⁴ W/K.
  - Eleven of fifteen predictions hold. The depth guard was amended twice before the run.
  - **Split socket node.** `ThermalParameters(socket_nodes=2)` gives the socket an intact and a localized node, joined by circumferential conduction as in skin and liner (`socket_lateral_scale` scales it). `SimulationResult` gains `T_socket_intact` and `T_socket_localized`; `T_socket` is then their area-weighted mean. With the default (`socket_nodes=1`) simulations are unchanged bit for bit.
  - **Liner-socket channels.** `SensorModel(liner_socket_channels=True)` adds `liner_socket_intact` and `liner_socket_loc`, with the same error model. Their draws come after every existing draw and they are zeroed as their own group, so the existing channels do not change. `FeatureExtractor` takes `skin_source` and `liner_source`. The 1-D reference returns `T_liner_socket`.
  - **Patch with a lesion and a film** `validation.liner_socket_patch`: the ST1 patch with a skin lesion (own conductivity, perfusion and dressing), a film between liner and socket, and an optional air gap on either side of it; films displaced from the lesion; detection probability. The numerics of `validation.sensor_patch` moved to a shared class; its results are unchanged.
  - Tests: `tests/test_split_socket.py` (20), `tests/test_liner_socket_channels.py` (11), `tests/test_liner_socket_patch.py` (41) and `tests/test_ls1_script.py` (38).
- MA1, motion artefacts and dropouts (roadmap 4.2, #92; pre-registered, `docs/hypotheses/MA1_motion_artefacts.md`; `scripts/ma1_motion_artefacts.py` → `docs/changes/metrics/ma1_motion_artefacts.json`). **Provisional:** run on the current model and to be re-run unchanged on the frozen baseline (roadmap 4.1). All artefact sizes are assumed brackets. No default or ablation row changes.
  - **Tolerable (D1):** motion spikes and missing samples; the largest cost is 0.011 in holdout accuracy (zeroed baseline 0.518).
  - **Hardware requirement (D3):** a sensor that stays lifted by a 0.5 mm air film (cost 0.113) and the failure of one interface sensor (0.088). A 0.05 mm film is tolerable.
  - **Robust processing is not recommended:** it leaves both failures above the limit of 0.03 and costs 0.015 on clean data.
  - `hotspot_diff_walk_change` is unreliable in all four groups of artefacts. Eight of eleven predictions confirmed.
  - **New opt-in options.** `SensorModel` gains motion spikes (`spike_probability`, `spike_sd`), lift-off (`lift_resistance`, `lift_persistent`), missing samples (`loss_probability`, `gap_min`) and the failure of one interface sensor (`interface_failure`), all off by default. `observe()` takes `walk_min` and returns missing samples as NaN. The draws come after every existing draw, so every existing setting is unchanged. Dataset metadata now lists the new fields.
  - **Robust processing.** `FeatureExtractor(processing="robust")` computes the seven sensor features with running medians, Theil–Sen slopes and median point values on valid records. The default stays `"standard"`, which fills missing samples by linear interpolation.
  - **Patch model.** `solve_patch()` takes `lift_film`, the air-film thickness of contact K2 (default 0.05 mm, as in ST1).
  - Study script `scripts/ma1_motion_artefacts.py`, with guards. Tests: `tests/test_motion_artefacts.py` (44) and `tests/test_ma1_script.py` (27).
- ST1, the sensor's own thermal effect (roadmap 4.2, #91; pre-registered, `docs/hypotheses/ST1_sensor_thermal_effect.md`; `scripts/st1_sensor_thermal_effect.py` → `docs/changes/metrics/st1_sensor_thermal_effect.json`). **Provisional:** run on the current model and to be re-run unchanged on the frozen baseline (roadmap 4.1). No default or ablation row changes.
  - **Decision D3 for all six sensor types**, at the worst end of the assumed brackets: the sensor biases the lesion contrast by more than 0.03 °C even with identical contact (95th percentile 0.07–0.29 °C). A printed film passes in seven of eight bracket combinations; it fails when 0.3 mm thick, poorly conducting and read on its liner side. Absolute readings are biased by 0.3–1.4 °C.
  - **Zeroing does not remove this error.** With the thickest probe the zeroed holdout accuracy falls from 0.518 to 0.490 (sourced basis, one seed: 0.539 to 0.477); with the printed film it is unchanged (0.520).
  - **Gap G1.** The Klute 2014 probe lowers the measured walking rise by 0.16–0.31 °C, so it widens the gap instead of explaining it.
  - Five of nine predictions confirmed. A smoke run failed the grid guard; the finer grid and the amended guard are recorded in the pre-registration. Script tests: `tests/test_st1_script.py` (9).
  - **Patch model** `validation.sensor_patch`: a small flat patch (muscle, optional fat, skin, liner, socket, room) solved with and without a sensor on the same grid, as a disc or a strip, in the contact cases K0 (conforming), K1 (tented) and K2 (lifted). It returns the effective measurement resistance R_eff, the self-heating per watt S and the lag error through a rest-to-walk step, and bounds the heat conducted along the leads.
  - **New opt-in option.** `SensorModel` gains `flux_resistance_min` and `flux_resistance_max` (m²K/W, default 0 = off). Each interface channel then gains −R·q″(t) before quantisation, with R drawn once per sensor and session. `observe()` takes `flux`, computed by the new `interface_heat_flux()`. The draws come after every existing draw, zeroing included, so every existing setting is unchanged. Dataset metadata now lists the two fields (both 0).
  - Choices the pre-registration leaves open: tape or carrier has the sensor's footprint; self-heating is uniform over the sensor body; the walking step raises muscle heat production only, with resting perfusion. Tests: `tests/test_sensor_thermal_effect.py` (40).
- PL1, sensor placement and observability (roadmap 4.2, #90; pre-registered, `docs/hypotheses/PL1_sensor_placement.md`; `scripts/pl1_sensor_placement.py` → `docs/changes/metrics/pl1_sensor_placement.json`). **Provisional:** run on the current model and to be re-run unchanged on the frozen baseline (roadmap 4.1). No option, default or ablation row changes.
  - **Coverage** (default basis, sensor_only, mean of three sensor seeds; subject + climate holdout). With the localized sensor's overlap fixed: 0.452 (full), 0.433 (75 %), 0.395 (50 %), 0.347 (25 %), 0.322 (none); the realistic U(0.5, 1) of row D gives 0.434. **Decision D2:** the sensor must sit mostly on the lesion (≥ 75 % to stay within 0.03 of full coverage); recommended spacing no larger than the smallest lesion of interest. With the Z1 zeroing the tolerance is wider (secondary, one seed).
  - **Layer.** For pre-ulcers the liner sees about 60 % of the interface contrast. Over a dressed ulcer the liner reads a cool spot of the same size as the warm spot at the interface. Interface sensors are recommended.
  - **Size.** On this model the contrast barely depends on the width of the lesion strip (prediction P6 wrong): lateral conduction is small next to the radial path. Observability is limited by the sensor offset instead: a typical pre-ulcer (≈ 0.40 °C) sits just under the healthy-limb noise floor without zeroing (0.41 °C) and well above it with zeroing (0.12 °C). Six of seven predictions confirmed. Tests: `tests/test_sensor_placement.py` (8).
- Z1, pre-donning zeroing of in-socket sensors (roadmap 4.2, #89; pre-registered, `docs/hypotheses/Z1_predonning_zeroing.md`; `scripts/z1_predonning_zeroing.py` → `docs/changes/metrics/z1_predonning_zeroing.json`). **Provisional:** run on the current model and to be re-run unchanged on the frozen baseline (roadmap 4.1).
  - **New opt-in option.** `SensorModel` gains `zeroing_window_min` (default 0 = off), `zeroing_rate_hz` (0.5) and `zeroing_gradient_sd` (0). Before donning, the four sensors rest at room temperature; each channel is corrected by its mean reading minus the mean of all four (relative zeroing, no reference thermometer). `observe()` takes `t_room`. The zeroing draws come after every existing draw, so every setting without zeroing reproduces bit for bit (tested). Dataset metadata now lists the three fields (all off); spec hashes are unchanged.
  - **Result** (default basis, sensor_only, mean of three sensor seeds). A 2-min zeroing raises the subject + climate holdout accuracy from 0.434 to 0.518, matching sensors with no offset (0.523); the healthy-limb hotspot SD falls from 0.21 to 0.06 °C. A 5-min window adds nothing. With a 0.1 °C sensor-to-sensor spread on the bench the gain is lost (0.443). Using only offset-invariant features is worse than doing nothing (0.352). The sourced basis agrees (0.438 → 0.539).
  - **Decision D1.** All six predictions confirmed. Zeroing is recommended as a measurement procedure; the default sensor model is unchanged. Row E "+ pre-donning zeroing (2 min)" is added to `scripts/ml_holdout_report.py` (and so to the release reproduction). Tests: `tests/test_sensor_zeroing.py` (13).
- `CODE_OF_CONDUCT.md`: the Contributor Covenant 2.1, unchanged except the contact (ckabuya@uj.ac.za), taken from the covenant's official repository. CONTRIBUTING and the README link to it (part of #75).
- JOSS groundwork (roadmap 3.5, #75).
  - **Runtime benchmark** `scripts/runtime_benchmark.py`: median and interquartile range of one 35-min session (`simulate_subject`) on the default and sourced bases, with the processor name and core count but no host name or path. `scripts/reproduce_release.py` now runs it (step `runtime`), so the performance statement in the docs and paper comes from the release run. Tests: `tests/test_runtime_benchmark.py` (3).
  - **Issue templates** (`.github/ISSUE_TEMPLATE/`): bug report, feature request, and a pointer to measurements or sources.
  - **CONTRIBUTING.md**: link pull requests to issues; agree larger changes in an issue first; rule 7, hypotheses are pre-registered; a security section (report by email, not in a public issue; the web server is for localhost).
- Blind prediction pipeline (roadmap 3.3; `validation/blind.py`, `docs/blind_prediction.md`). It applies the validation protocol v1.0 to a new experiment, without knowing anything about the test article: the experiment is described in a JSON file kept with the data, not in the repository.
  - **`amputee-thermal blind freeze`** computes the central prediction and a parameter-sampled envelope, the predicted observables O1–O6 per phase with u_model, and writes a sealed record: model version and commit, protocol version, the description and its SHA-256, every parameter value with its ledger status, the initial state, traces, and a SHA-256 manifest. It refuses a checkout with uncommitted changes and never overwrites a record.
  - **`amputee-thermal blind score`** checks the manifest (any change to the record stops it), reads the measured CSV (time, repeat, sensor, temperature), checks the data requirements of protocol section 5, and gives every observable in every phase a verdict for each repeat and for the mean, with the classification of each disagreement (noise, parameter uncertainty, missing mechanism M1–M3). The report gives counts, no combined score.
  - Definitions fixed before any data: O2 uses one-minute means at the phase ends; O4 references each series to its last minute before the first activity change; O5 is the signed largest deviation from the pre-donning value in the first 10 min; O6 is judged only when the fits converge away from their bounds and the phase lasts three predicted time constants. The sensor calibration uncertainty enters the slope O3 divided by the phase duration, as the O3 tolerance does.
  - `examples/blind_prediction/example_description.json` illustrates the format with a residual limb only. Tests: `tests/test_blind_prediction.py` (21).
- `.gitignore`: the output folders of a web server started in the repository root (`/catalog/`, `/data_*/`).
- Ready-made datasets (roadmap 3.6, step 3, completing 3.6). `data/catalog.py` holds three specs on the sourced basis, each with a stated caveat: condition comparison, liner comparison and cold-room session (the latter names gap G2).
  - **Cached and pinned to the model version.** The web server builds each once into `catalog/<name>-v<version>-<spec hash>/` and reuses it. A new model version or a changed spec is built afresh, and a cached folder is accepted only if its metadata names this version and spec. Builds go to a temporary folder first, so a failed build leaves nothing behind.
  - **Web**: `GET /api/catalog` and `POST /api/catalog/<name>` (completed at once when cached; a second request joins a running build); a "Ready-made datasets" section on the page, with the usual preview and downloads. **CLI**: `amputee-thermal catalog [NAME] [-o DIR]`. The metadata records the catalogue entry, and bundles count their time-series rows.
  - Tests: `tests/test_catalog.py`.
- Web interface for dataset generation (roadmap 3.6, step 2). `amputee-thermal-web` now serves a page at `/` for users who do not program.
  - **Forms** for the physics basis (default or sourced), cohort (size, conditions, seed), limb and socket population means, liners, room, activity and sensor model. The activity timeline is the rest–walk–rest session with editable phase minutes, or one of the two fixed protocols. Limits and status tags (*sourced*, *calibrated*, *assumed*) come from the parameter ledger, which the package now ships (`parameter_ledger.csv`, a copy of `docs/parameters.csv` written by `scripts/build_parameter_ledger.py` and checked by a test).
  - **One dataset spec** (`data/spec.py`) and **one build function** (`data/bundle.build_dataset`) behind the page, `POST /api/generate` and the new `amputee-thermal generate --spec`. A dataset made in the browser equals the CLI and Python ones for the same spec (tested).
  - **Sourced basis for cohorts** (`SubjectGenerationConfig(basis="sourced")`): the preset's composition, skin, dermis heat, hyperaemia and arterial cold response on every subject, with the condition's sampled perfusion scale × 0.7. Opt-in; the default basis is unchanged.
  - **Zip with metadata**: time series, features, `subjects.csv` (every parameter of every subject), `metadata.json` (version, commit, basis and preset with sources, seed, resolved spec, sensor model, DOI, and the statement that the data are synthetic, with the gaps of `limitations.md` §6) and a README. `generate --spec metadata.json` reproduces the dataset.
  - **Preview and progress**: job progress from the generator (`generate(progress=...)`); a time-series plot of interface, skin and liner temperature for any run, with a table view; a feature summary per condition. New endpoints `/api/form`, `/api/jobs/<id>/preview`, `/api/jobs/<id>/summary`; downloads `bundle`, `subjects`, `metadata`.
  - **Guardrails**: at most 2000 runs per dataset, a 120 min session and two running jobs, in addition to the existing caps; localhost only.
  - `DatasetConfig` gains `activity_minutes` and `subject_config`; the time series gain `T_interface_intact_c` and `T_interface_loc_c`.
  - Tests: `tests/test_dataset_spec.py` (30) and `tests/test_web_pages.py` (15).
- Web API tests (roadmap 3.6, step 1): `tests/test_web_api.py` (32 tests) covers every endpoint. It checks input validation and limits, job status and downloads, and that `/api/simulate` with no inputs equals the library defaults. It also checks that a dataset generated through the API equals one generated in Python with the same configuration and seed. Model and data paths are checked to stay inside the file root, and every `curl` body in the README and docs is validated against the live schemas. CI now installs the `web` extra so these tests run there.
- DE1, a 2-D reference with a distal end (gap G4(b); pre-registered, `docs/hypotheses/DE1_distal_end_reference.md`; `scripts/de1_distal_end_reference.py` → `docs/changes/metrics/de1_distal_end_reference.json`).
  - **New verification module** `validation/reference_2d.py`: a steady axisymmetric (r, z) finite-volume model of the bare limb with an adiabatic knee end and a flat distal face. The face has the same layers as the side wall and the same surface loss. Model code is unchanged.
  - **Tests.** `tests/test_reference_2d.py` (7 tests): with the end insulated it reproduces the 1-D reference at mid-limb to 0.002 °C; energy balance; grid convergence; end-area effect. `tests/test_de1_distal_end_reference.py` (2 tests).
  - **Data.** Ghoseiri et al. 2021 row means (Table 3): proximal 28.3, middle 28.0, distal 26.9 °C, against a 12-site mean of 27.7 °C. Read in the original PDF.
  - **Result.** The end cools the skin only within about 4 cm of it. The distal row is 0.02 °C below mid-limb on a 25 cm limb (Ghoseiri's minimum) and 0.16 °C on a 13 cm limb (OpenLimbTT median tibia), against 1.1 °C measured. The three-row mean stays within 0.07 °C of 1-D, so G4 keeps z ≈ 2.5. The 1-D value is valid for a mid-limb sensor (within 0.02 °C).
  - **Decision D2.** Distal geometry is ruled out as the cause of G4 and of the measured distal cooling, which needs distal physiology (deferred to Phase 4 data). All four predictions confirmed. No default change. Gap register G4(b), the formulation's assumption table and the verification notes updated; reference 47 added.
- VC1, reflex skin vasoconstriction over the Mathur session (gap G2(d); pre-registered, `docs/hypotheses/VC1_cold_vasoconstriction.md`; `scripts/vc1_cold_vasoconstriction.py` → `docs/changes/metrics/vc1_cold_vasoconstriction.json`).
  - **New opt-in option.** `skin_reflex_gain_per_c` (default 0 = off) and `skin_reflex_min` (0.1) multiply skin perfusion by max(0.1, 1 − g·ΔT̄sk(t)). It is in both the lumped model and the finite-difference reference, and the diagnostics report `skin_reflex_multiplier`.
  - **Sources.** ΔT̄sk(t) is the whole-body mean skin temperature fall of Inoue et al. 1992 (12 °C after 28 °C), digitised from Gulati et al. 2022 Fig. 5C, then scaled by (pre-session room − room)/16. The 17 °C panel confirms the linear scaling within 5 %. The gain is Yamazaki 2015's reflex CVC slope (calf 0.181/°C, range 0.125–0.205).
  - **Tests.** `tests/test_skin_reflex_vasoconstriction.py` (7 tests) and `tests/test_vc1_cold_vasoconstriction.py` (3 tests). Ledger rows added.
  - **Result.** At the central gain, skin perfusion falls to 0.20 by 35 min at 10 °C, but G2 moves only from −0.89 to −0.95 °C (measured −1.69 °C). The first rest cools further, from −0.91 to −0.96 °C (measured −0.02 °C). No cell reaches |z| ≤ 1 for either.
  - **Post hoc (not pre-registered).** At IT'IS upper skin perfusion the reflex adds 0.03 °C to G2 and moves the shape contrast away from the measurement. The whole-body skin cools fastest early, so the reflex acts mainly in the first rest.
  - **Decision D2.** The sourced reflex is ruled out as the explanation of G2 and the buffered first rest.
  - **Predictions.** P1 falsified; P2, P3 and P4 confirmed. No default change. Gap register G2(d) updated; references 44–46 added.
- SB1, skin buffering in the Mathur 10 °C session (pre-registered, `docs/hypotheses/SB1_skin_buffering.md`; `scripts/sb1_skin_buffering.py` → `docs/changes/metrics/sb1_skin_buffering.json`; `tests/test_sb1_skin_buffering.py`, 4 tests; model code unchanged).
  - **What it tests.** The levers G3b named, at the buffering ends of their sourced ranges, scored on the 10 °C first rest and G2 together. Stronger skin–core coupling: IT'IS upper skin and fat perfusion and conductivity. Weaker skin–liner coupling: subject 1's liner at the lowest measured conductivity, 0.085 W/mK (Klute 2007). Full factorial, plus a joint cell with W1's walking heat path.
  - **Result.** No cell brings the first rest within |z| ≤ 1: the closest is −0.76 °C against −0.02 °C measured. Upper-end perfusion moves G2 to −1.38/−1.48 °C (measured −1.69 °C) but warms the bare limb to 31.97 °C (z 5.15), with χ² 22.97 → 37. A post hoc diagnostic shows that most of that G2 gain comes from A1's arterial cooling, passed on through the stronger perfusion.
  - **Decision D2.** Constant skin coupling is ruled out as the explanation of the buffered first rest together with the post-walk cooling.
  - **Predictions.** P1, P2 and P4 falsified; P3 confirmed. No default change. Gap register G2 updated.
- SK1, socks over the liner in the Klute 2014 session (pre-registered, `docs/hypotheses/SK1_sock_layer.md`; `scripts/sk1_sock_layer.py` → `docs/changes/metrics/sk1_sock_layer.json`; `tests/test_sk1_sock_layer.py`, 5 tests; model code unchanged).
  - **What it tests.** Eight of Klute's nine participants wore socks (Table 1, 1–10 ply). Each participant's sock is a series resistance t/k between liner and socket, through the existing `interface_gap_resistance`, on the Klute study only. The Klute observations are averaged over the nine participants.
  - **Sources.** Thickness under walking stance phase loading: Sanders et al. 2012 (new socks), Cagle et al. 2016 (used socks; central) and Cagle et al. 2014 (stacking). Conductivity: still air at 0.026 (floor), cotton at 0.06 (Incropera Table A.3) and 0.10 W/mK (top of the textile-fibre range; Vasile et al. 2023).
  - **Result.** On the sourced basis the Klute walking rise moves from +1.01 °C to +1.09 °C at the central and +1.21 °C (z −2.08) at the most insulating corner. χ² improves from 22.97 to 22.33 (central). The lumping check against the finite-volume reference agrees within 0.002 °C.
  - **Decision D2.** Socks alone are ruled out as the explanation of G1. Only with every in-model mechanism at its generous end at once does the rise reach |z| ≤ 1 (+2.26 °C): socks, exercise skin perfusion 3.9 and friction 55 W/m², with muscle hyperaemia fitted to none.
  - All four predictions confirmed. No default change. Gap register G1 updated.
- Zenodo DOI for v0.4.0 (10.5281/zenodo.25308924) in `CITATION.cff` (`doi` and `identifiers`) and the README and `docs/index.md` BibTeX.

### Changed
- `docs/index.md`: the Python API example no longer calls the sensor error "v0.2.0 defaults"; it points to the default `SensorModel()` and the limitations.
- README refreshed to the current model (part of #75). The v0.2.0 "At a glance" and "Results" sections and the three version banners are replaced by one status note and current numbers. These come from the v0.4.0 release metrics and, for the calibration table, from the current observation registry: the default and sourced bases side by side (χ² 34.5 at the defaults, 23.2 for the sourced central fit), the Bayesian posterior and leave-one-study-out coverage, and the open gaps with the tests already run.
  - **New section** "Two parameter bases", saying what the sourced basis takes from sources and that muscle hyperemia is fitted.
  - **Updated** features (fat layer, Bayesian calibration, blind prediction, 2-D reference, web page and ready-made datasets), the documentation list, the project structure, and the demo captions, which now quote the v0.4.0 figures.
  - **Example and demo links** now point to the v0.4.0 release outputs.
  - **New metrics file.** `docs/changes/metrics/peery_sd/calibration.json` is `scripts/calibration_report.py` re-run with the Peery SDs from Table 2. The default model values equal those of the v0.4.0 release; χ² at the defaults is 34.1 → 34.5 and the two-parameter fit χ²/dof 3.19 → 3.18.
- Peery et al. 2005 SDs are derived from the paper's Table 2 instead of assumed (#74). The two calibration observations (rise after donning and 15-min rest, +0.8 °C; rise over the 10-min walk, +0.9 °C) used an assumed SD of 0.5 °C because the abstract gives none. The per-subject means in Table 2 give between-subject SDs of 0.40 and 0.57 °C; `validation/calibration.py` now derives them from the table, and `tests/test_calibration.py` checks the derivation. No observation is labelled ASSUMED any more.
  - **Effect** (re-run of the headline scripts; the old SDs reproduce the committed RS1 metrics exactly): sourced central fit χ² 22.97 → 23.25 (χ²/dof 2.55 → 2.58), Peery z −0.71 → −0.89 and +0.19 → +0.17; sourced Bayesian posterior perfusion mean 0.87 → 0.89, leave-one-study-out coverage unchanged (7/10, same misses). No conclusion changes. Details: `docs/bayesian_calibration.md` (Peery SD refresh); metrics `docs/changes/metrics/peery_sd/`.
  - The full text reports neither room temperature nor humidity, so 23 °C and 50 % stay assumed (comment corrected).
- Web API: `/api/generate` takes the dataset spec. Every body it accepted before is still valid; numbers are passed as floats, as the CLI does (the sensor-noise stream is keyed on the printed room values, so `20` and `20.0` draw different noise; this remains so in the Python API, an open issue, because changing it would change existing datasets), and `/api/conditions` lists all six conditions the generator has priors for (the comorbid `diabetic_pre_ulcer` and `diabetic_ulcer` included). JSON responses keep insertion order.
- Web API: `model_path` and `data_dir` for `/api/predict`, `/api/calibrate` and `/api/conformal` must be relative paths inside the server's file root (`AMPUTEE_WEB_FILE_ROOT`, default the start-up directory). Absolute paths and paths that leave the tree are refused with 400. The model files are loaded with joblib (pickle), which can execute code. Dataset jobs write under `AMPUTEE_WEB_OUTPUT_ROOT` (same default) with absolute paths.
- Roadmap status updated to 18 December 2026: the v0.4.0 Zenodo DOI in the archived-releases row, SK1 and SB1 in the open-gaps row, and the physics paper marked as in draft.

### Fixed
- Sensor noise no longer depends on whether a temperature is written as `20` or `20.0` (#83). `session_rng` writes numeric keys as floats before hashing. Float keys hash exactly as before, so every dataset made with float temperatures (the cohort scripts, the web app, dataset specs and the catalogue) is unchanged, and so are all release numbers. Only realistic-sensor datasets built through the Python API with **integer** temperatures or humidities draw different noise than in v0.4.0. Tests: `tests/test_session_rng_keys.py` (4).
- Web API downloads never worked: the job stored a relative path, which Flask's `send_file` resolves against the package folder, so every download of a finished job failed. Paths are now absolute.
- `/api/simulate` rejected `condition` and `subject_id` (the schema did not list them, although the handler read them), so every simulation was "healthy". Both are now accepted and validated. Its defaults are now taken from `Geometry()` and `ThermalParameters()` instead of repeated literals, so they cannot drift from the library.
- README and `docs/index.md` showed a `/api/generate` request with `n_subjects`, which the schema rejects (400). The README also listed endpoints that do not exist (`/api/validate`, `/api/feature-sets`, `/api/health`). The API reference now lists `/api/calibrate` and `/api/conformal` and documents the limits and file roots.
- **Local paths in release manifests.** `scripts/reproduce_release.py` already replaced the repository and home paths in step logs, but not in `manifest.json`, whose step commands carry the output paths. The manifest commands now go through the same replacement (`manifest_command`; test added). The archived `release_v0.3.0/manifest.json` is corrected in place: eight path strings become `<repo>`, and nothing else changes. The v0.4.0 manifest was already corrected by hand at release.

## [0.4.0] - 2026-12-16 (physics-first Phase 2)

Phase 2 of the roadmap: each candidate explanation of the open gaps was pre-registered, then tested, and adopted only by its own rule. New physics is opt-in: the subcutaneous fat node with its exact perfused ring, the split fat node, the sourced preset (`core.presets.sourced()`), arterial cooling, skin vasomotor and exercise-perfusion options, interface friction and the warm start. Bayesian calibration, the SA1 global sensitivity and reach analysis, and the source audit are also new.

One default changed: O3 socket convection (`h_socket_base` = 3.4 W/m²K; `None` restores v0.3.0). So unlike v0.3.0, this release does not reproduce the previous numbers exactly. `scripts/reproduce_release.py` regenerates every number from commit `0be11c0`; all 14 steps exit 0, and 637 tests pass with 8 strict xfails. Outputs in `docs/changes/metrics/release_v0.4.0/`. Headline changes from `release_v0.3.0` (all from O3):
- Two-parameter calibration χ²/dof 3.26 → 3.19; leave-one-study-out Σz² 47.1 → 44.9 (n = 10).
- Klute 2014 30-min walking rise at defaults +2.04 → +2.12 °C (measured +3.1 °C; gap G1 stays open).
- Mathur benchmark RMSE (excluding the initial transient) improves in three of four sessions (subject 1 at 10 °C 1.34 → 1.13; subject 2 at 10 °C 4.88 → 3.65; subject 2 at 25 °C 2.04 → 1.52) and worsens for subject 1 at 25 °C (2.85 → 3.12).
- ML hold-out, realistic sensors with partial lesion overlap (sensor-only, subject-wise CV): 4-class accuracy 0.54 → 0.52 (permutation mean 0.24, p = 0.025).
- Mathur target derivation unchanged.
- The demo figures and `assets/demos/sample_telemetry.json` are regenerated at the new default.

### Added
- **Background and glossary** (`docs/background.md`) for readers coming from different fields.
  - **Part 1** explains the four kinds of thermal model for the limb (whole-body thermoregulation, finite-element limb and socket, data-driven, lumped) with a comparison table. It says why a lumped model is used, what it must prove, and what it is and is not for.
  - **Part 2** is a glossary grouped by field: heat transfer, bioheat, anatomy, physiology and clinical terms, prosthetics, modelling and numerics, statistics and validation, sensors, data science. Code parameter names are given where a term maps to one.
  - **Links.** Linked from `docs/index.md` and the README. The seven references it adds to the literature (Peery 2006, McCorkle & McCullough 2022, Mathur 2016b, Gulati 2022, Oberkampf 2004, Henninger 2010, Sherk 2010) are in `docs/references.md` (entries 33–39), checked in Scite.

### Changed
- `docs/index.md`: the use case "Pre-Ulcer Hotspot & Skin-Integrity Risk Screening" is renamed "Prototyping Skin-Integrity Monitoring (synthetic data)". It now states that the model simulates the temperature signature of a lesion but does not predict who will develop one, and that logic developed on synthetic data must be validated on clinical data.
- SA1: global sensitivity and reach re-run on the sourced basis (pre-registered, `docs/hypotheses/SA1_sourced_sensitivity.md`; `scripts/sa1_sourced_sensitivity.py`; `docs/changes/metrics/sa1_sourced_sensitivity.json` and `_n512.json`). It uses 19 factors on the G4c central configuration: the 14 existing factors with their ranges, plus fat area, A1 k and τ, exercise skin perfusion and friction at their sourced ranges.
  - **Precision (SR2).** At N = 256 two outputs failed the pre-registered precision rule. The rule's single re-run at N = 512 resolved all 10, with the leading factors unchanged.
  - **Reach.**
    - Every measurement is within reach, but not jointly: no setting reaches G1, G2 and G4 together.
    - The bare limb (G4) is reached only with `perfusion_scale` 0.30–0.48, below every source.
    - The Klute walking rise (G1) is reached with sourced perfusion, but only with the walking heat path near the top of its sourced range and a cool arterial inflow. It is never reached without that path (at most 2.79 °C).
    - The 10 °C post-walk cooling (G2), out of reach on the default basis, is reachable on the sourced basis (minimum −3.31 °C).
  - **Ranking.**
    - The walking responses are controlled by friction, exercise skin perfusion and arterial inflow temperature. Muscle hyperaemia is not a leading factor for any output (largest S_T 0.13), because the fat screens the muscle.
    - Seven factors are fixable (S_T upper bound below 0.05 everywhere), among them both muscle metabolic rates.
  - **Predictions.** Q4, Q6 and Q7 confirmed; Q1 and Q2 partly confirmed; Q3 (G2 out of reach) and Q5 (perfusion or hyperaemia leading at least 7 of 10 outputs) not confirmed.
  - **Docs updated (SR4).** `limitations.md` (G1(a), the G2 row and lever, G4(a)), the roadmap's sensitivity row, `verification.md` §3 and `model_formulation.md` §13 (the PDF is regenerated). The P2.2 and P2.3 JSONs stay as the default-basis record. Default parameters are unchanged.
- Batsirai Magunje (iYunivesithi Walter Sisulu, ORCID 0000-0002-0143-1676) joins as co-author.
  - **Where he is added.** `CITATION.cff` (read by Zenodo at the next release), `pyproject.toml`, the synthetic-dataset citation, and the formulation document and its PDF.
  - **Contact email.** Chrispin Kabuya's email in `CITATION.cff` and `pyproject.toml` is now the work address, ckabuya@uj.ac.za.
  - **What is kept.** The v0.3.0 BibTeX entries in the README and `docs/index.md` stay as archived (one author), with a note that releases from v0.4 list both authors.
- Roadmap status updated to 14 December 2026.
  - **"Where we stand".** The sourced configuration is now the model basis. Anatomical layers are done within the 1-D scope, the thermoregulation options are tested, and the acceptance criteria are done (validation protocol v1.0). Calibration coverage is given on both bases, and a row for the open gaps is added.
  - **Phase 2.** Items 2.1–2.5 are complete, ahead of plan; the physics paper (2.6) is next.
  - **New item 3.6, web interface for dataset generation** (before the JOSS submission). It is a browser front end on the existing Flask API: forms, a choice of physics basis, a preview, ready-made datasets, and downloads with metadata (model version, preset, seed, parameters, DOI, synthetic-data statement). A matching hosting risk is added.
- Gap register (`limitations.md` §6): G1, G4 and G5 lead with sourced-basis values, with the default-basis values alongside (G1 +1.01 °C, z −2.30; G4 29.81 °C, z 2.54; G5 χ²/dof 2.55; leave-one-study-out 7 of 10).
- Formulation document brought up to date with everything since v0.3.0 (`docs/model_formulation.md`, PDF regenerated; documentation only, no code change).
  - **New material.** The optional fat layer and its perfused T-network ring, with one or two nodes (section 4.6, eqs. 4.12–4.17, with the verification table). Also: A1 arterial cooling (5.6); exercise skin blood flow (5.7); the local vasomotor response, tested and rejected (5.8); liner–socket friction (5.9); the socket and exposed-skin coefficients; the radiant offset (7.1); the pre-session room; the default and sourced configurations (section 13.6).
  - **Scope (section 1.4).** Bone is bounded (B1). The central-sweating and vasomotor options are recorded as ruled out or rejected, and the distal end is out of scope for the 1-D model.
  - **Records.** Nomenclature, parameter tables, assumptions, verification list, references and appendices updated.
- B1 bone-area source check (`docs/hypotheses/B1_bone_bound.md`, added after the result). From the Sherk et al. 2008 Table 4 page image: residual tibia in below-knee amputees 397.6 ± 40.6 mm² (SE, n = 7), against 567.1 ± 24.5 mm² intact. The fibula was not measured. The bounded core (707 mm²) is larger than the measured tibia, so D1 stands. The "pending check" wording in `limitations.md` and `roadmap.md` is replaced.
- RS1, the sourced-configuration results re-run with the verified fat node (pre-registered, `docs/hypotheses/RS1_sourced_rerun.md`; `docs/changes/metrics/rerun_s1/`; scripts and model code unchanged). The original metrics stay as the record of each item.
  - **Levels.** Interface and skin levels warm by about 0.35–0.4 °C. The Klute rest level is 31.25 °C; the bare limb is 29.81 °C (Ghoseiri z 2.08 → 2.54). Walking and recovery changes move by at most 0.16 °C (G4c central).
  - **Unchanged decisions:** G4b D3 (χ² 22.20); G4c D1, immaterial (narrowly: Δχ² 0.77, largest |Δz| 0.276); H2.3 ruled out (cooling ≤ 0.026 °C at 10 °C).
  - **W1 changes from D1 to D2.** At the generous corner the Klute walking rise is 2.04 °C (z −1.16), and no cell reaches |z| ≤ 1. The walking heat path is ruled out as the explanation of G1 within sourced ranges. G1 moves to the observation and prosthesis side in the gap register (`docs/limitations.md` §6). No default change.
  - **Bayes.** A and B reproduce exactly. C: perfusion 0.87 [0.39, 1.66], 7/10. D: perfusion 0.56 [0.30, 1.02], 9/10, bare limb missed by 0.72 °C.
  - **Predictions.** Q1–Q5, Q7 and Q8 confirmed; Q6 not confirmed.
- Bayesian calibration (2.5) refreshed on current main and extended to the sourced configuration (pre-registered; `docs/bayesian_calibration.md`; `scripts/bayes_calibration.py` → `docs/changes/metrics/bayes_calibration.json`).
  - **Defaults.** The default and warm-start set-ups are unchanged in substance: 8/10 out of sample, missing G4 and G2.
  - **Sourced configuration.** With fat node, dermis and A1 (perfusion free), the perfusion posterior moves into the sourced range: mean 1.14, 95 % [0.47, 1.92]. Its mass at the 0.3 bound falls from 0.24 to 0.001.
  - **With the W1 walking heat path** (E 1.4, friction 20 W/m², chosen after W1), coverage is 9/10. The perfusion posterior is centred at 0.68, against the sourced 0.7. Only the bare limb is missed, by 0.4 °C.
  - **Predictions.** P1 and P5 confirmed; P2, P3 and P4 not confirmed.
  - No default change.
- Convection formulas checked against Incropera et al., *Fundamentals of Heat and Mass Transfer*, 7th ed. Churchill–Chu (Eq. 9.26), Churchill–Bernstein (Eq. 7.54) and the mixed-convection rule (Eq. 9.64, n = 3) match the scripts. Against Table A.4 the air-viscosity fit is 2 % low. With Table A.4 properties, O1 values change by at most 0.04 W/m²K, and the O5 walking multiplier is 1.69–2.16 (n = 3) or 1.63–2.11 (n = 4), both still including the default 2. The vertical-plate correlation is only marginally valid for the socket at small temperature differences (D/L 0.79 against 0.91–0.96 required at 5 K). Conclusions unchanged; noted in the O1 and O5 audit sections.
- Source audit of O1–A1 (2026-12-14). Every external value was re-read against the PDFs (page images for tables and figures), and the DOIs were checked in Scite, with no retractions or notices. Corrections are added as dated "Source audit" sections; pre-registered text is left unchanged. No model code or defaults change.
  - **Emissivity.** At room temperature Davesne gives polypropylene 0.957 (Fig. 84); the cited ~0.83 is at 60–150 °C (Fig. 85). Fluke Table 6.11 is 0.97 for all plastics, and its 8–14 µm Table 6.1 gives 0.92–0.96. Low's 0.81 is a 0.5 mm film. The ledger now records 0.95 (0.81–0.97); the default 0.88 lies below the room-temperature values. The O4 conclusion is unchanged.
  - **A1 (Bazett 1948).** The coldest room is 7.2–11.9 °C. The per-kelvin coefficient should divide by Bazett's own room change: same-subject pairs give 0.09–0.26 °C/K, against 0.08–0.23 used. The central value is unchanged, so the decision stands; the ledger upper end is now 0.26.
  - **O5 (Mathur thesis).** Stance 60 % is the thesis's textbook gait description, not a measurement, and the shank angle reaches +14°. The derivation is unchanged.
  - **Unverified.** The Churchill–Chu, Churchill–Bernstein and Churchill–Usagi forms and the air-property fits in the O1/O5 scripts were written from memory and are flagged as not yet checked against a source.
  - **Confirmed.** de Dear 1997 (3.4/3.3 W/m²K, 10.3 v^0.6), Mathur's zero wind velocity and 0.62 m/s, and Mortensen 2007 (hyperaemia about 8-fold: 0.32 → 2.54 l/min). Klute 2014, Peery 2005 and Ghoseiri 2021 report no air speed.
- O3, socket convection default: `h_socket_base` is now **3.4 W/m²K** (still air, de Dear et al. 1997), adopted after O2; exposed skin keeps `h_base` = 6. `h_socket_base = None` restores the previous behaviour. Recalibrated (equilibrium start): χ²/dof 3.22 → 3.19, LOSO Σz² 46.8 → 44.9. At the uncalibrated defaults the limb runs warmer (resting skin +0.64 °C at 10 °C, +0.25 °C at 25 °C); Mathur benchmark RMSE improves in three of four sessions and worsens for subject 1 at 25 °C (2.85 → 3.12). Two published-protocol tests at uncalibrated defaults now fail and are marked strict xfail (Klute end of rest 32.08 °C against 31.0 ± 1.0; Klute sweat 1.99 g against 0.97 ± 0.75). New sensitivity factor `h_socket_base` (3–12 W/m²K). The two benchmark-fitting examples now fit and sweep `h_socket_base`, because `h_base` no longer acts on the socket of a worn prosthesis. Before/after snapshots: `docs/changes/metrics/o3_socket_default/`; details in `docs/hypotheses/O2_socket_skin_convection.md#adoption-o3-2026-12-13`.
- Title and descriptions say "physics-based" instead of "physics-inspired", in line with the README: `CITATION.cff` title (used by Zenodo from the next release), README and `docs/index.md` BibTeX, `pyproject.toml` description and the package docstring. The `docs/index.md` BibTeX now matches the README (version 0.3.0, DOI). Archived Zenodo records keep their titles, matching their archived files.

### Added
- Sourced preset (`core/presets.py`; `sourced()`, `sourced_geometry()`, `sourced_parameters()`, exported from `amputee_thermal_model.core`). It is opt-in and changes no defaults, so the archived v0.2.0 and v0.3.0 numbers still reproduce (owner decision, 2026-12-14).
  - **What it sets.** The headline basis of G4c central, re-run after S1:
    - Sherk 2010 composition at a 45 mm outer radius (muscle 28.99 mm, fat 13.51 mm);
    - 2.5 mm skin with 1827 W/m³;
    - perfusion 0.7;
    - A1 at k 0.15, τ 1800 s;
    - hyperaemia 8, the calibrated refit.
  - **Provenance.** Every value carries its source (`SOURCED_PROVENANCE`). Session settings (room, pre-session room, liner and socket) stay outside the preset.
  - **Tests.** `tests/test_presets.py`. The preset reproduces the re-run G4c central observables to within 1e-6 °C, and the defaults are pinned.
  - **Docs.** `api_reference.md` (Presets) and `model_formulation.md` §13.6 (the PDF is regenerated).
- B1, a bound on a central bone core (pre-registered, `docs/hypotheses/B1_bone_bound.md`; `scripts/b1_bone_bound.py` → `docs/changes/metrics/b1_bone_bound.json`).
  - **Reference change.** `validation/reference_fd.py` gains an optional bone core (`BoneSpec`, `bone_spec`, `BONE_TISSUES` with IT'IS V5.0 cortical bone and yellow marrow) and `bare_limb_surface_temperature`. Without a bone core the reference is unchanged.
  - **Result.** On the sourced configuration, a 15 mm core (707 mm², chosen to exceed the tibia and fibula) changes no observable by more than 0.025 °C. The bare limb moves by at most 0.021 °C, against a 2.1 °C misfit.
  - **Decision.** P1, P2 and P4 confirmed; P3 confirmed in size but not in direction. D1: a central bone core is dropped from the Phase 2 lumped model, subject to a check of the pQCT bone area in Sherk et al. 2008.
  - **Tests.** 4 new tests in `tests/test_reference_fd.py`, including that a "bone" with muscle properties reproduces the model without bone.
  - Lumped model unchanged; no default change.
- S1, a split fat node (pre-registered, `docs/hypotheses/S1_split_fat_node.md`; `docs/changes/metrics/s1_split_fat_node.json`).
  - **Option.** New `fat_nodes`: 1 or 2. With 2 the fat ring is split at mid-thickness into an inner node (coupled to the muscle) and an outer node (coupled to the skin), each sub-ring modelled with `fat_ring_model`. `SimulationResult.T_fat` is the outer node and `T_fat_inner` the inner one.
  - **Result.** On the sourced configuration with the perfused ring and 2 nodes, the worst walking error is 0.029 °C and the worst error after 10 min 0.084 °C. The steady-state error is unchanged at 0.004–0.016 °C. A donning transient of up to 0.73 °C in the first 1–2 min remains. It is a liner-contact error that also occurs without fat (up to 1.16 °C).
  - **Decision.** P1, P2 and P4 confirmed; P3 not confirmed. D1 by rule: the F1 verification bar is met.
  - **Default change (fat node only).** `fat_ring_model = "perfused"` and `fat_nodes = 2`. The previous `"half_annulus"` and 1 stay opt-in. The default model has no fat, so default results are unchanged.
  - **Sourced-configuration results.** G4b, G4c, W1, the H2.3 recompute and Bayes C and D were produced with the single half-annulus node. They are to be re-run next. To reproduce the committed metrics, set `fat_ring_model = "half_annulus"` and `fat_nodes = 1`.
  - **Tests.** 26 new tests in `tests/test_split_fat_node.py`. `tests/test_fat_node.py` and one test in `tests/test_reference_fd.py` now pin the single half-annulus node they test.
  - **Script.** `scripts/lumping_error_report.py` gains two split sets, `--sets` and `--steady`. The steady option is the V1 steady-state diagnostic.
- F1, an exact perfused-annulus fat ring (pre-registered, `docs/hypotheses/F1_perfused_fat_ring.md`; `docs/changes/metrics/f1_fat_ring.json`).
  - **Option.** New `fat_ring_model`: `"half_annulus"` (default, the V1 behaviour) or `"perfused"`. `"perfused"` is the exact steady-state T-network of a perfused annulus from the modified Bessel solution: inner and outer resistances plus a perfusion shunt. A network whose node is the volume mean was rejected because it needs a negative conductance.
  - **Result.** On the sourced configuration, the error after 10 min falls from 0.74 to 0.19 °C, and the steady-state interface error from 0.69 to 0.016 °C. The worst walking error is 0.102 °C, which misses the pre-registered 0.10 by 0.002 °C.
  - **Decision.** P1 and P3 confirmed; P2 not confirmed; D2 by rule, so the default is unchanged. Adoption is left to the owner.
  - **Tests.** 18 new test cases in `tests/test_fat_node.py`: exactness to 1e-9 against the Bessel solution, the conduction limit, positivity, cooperativity, decay and steady-state limit with fat, and the energy identity for both ring models.
- V1, lumping error of the fat node against a resolved reference (pre-registered, `docs/hypotheses/V1_fat_lumping_error.md`; `docs/changes/metrics/v1_fat_lumping.json`).
  - **Reference changes.** `validation/reference_fd.py` gains an optional fat layer, the A1 arterial inflow and exercise skin perfusion. It now follows the lumped warm-start convention (initial state in the pre-session room). It refuses friction. Without fat its results are unchanged.
  - **Result.** On the sourced configuration, the walking-response error is at most 0.14 °C, but a level offset of up to 0.74 °C remains, with the lumped interface too cold. P1 confirmed; P2 and P3 not confirmed; decision D2.
  - **Cause (diagnostic, not pre-registered).** Perfusion in the fat makes the conduction-only fat resistance inexact; without fat perfusion the error is 0.03 °C or less.
  - **Consequence.** The sourced-configuration results (G4b–W1, Bayes set-ups C and D) carry this bias and should be re-checked after a fix. The proposed fix, an exact perfused-annulus fat conductance, is left to the owner.
  - **Tests.** 8 new tests in `tests/test_reference_fd.py`. The fat guard test in `tests/test_fat_node.py` is updated.
- H2.3, the sweat-evaporation bound recomputed on the fat-node configuration (pre-registered; section "Recompute after 2.1" in `docs/hypotheses/H2.3_sweat_evaporation.md`; `scripts/h23b_bound.py` → `docs/changes/metrics/h23b_bound.json`; model code unchanged).
  - **Response.** With fat resolved, the interface moves 0.043 °C per W/m² removed at the skin, against 0.025 before, so fat loosens the skin from the core.
  - **Size.** At the Mathur liner's escape factor, wet-skin evaporation can cool the 10 °C interface by at most 0.028 °C. That is 3 % of the now-smaller G2 gap (0.83 °C).
  - **Decision.** All three predictions were confirmed, and 2.3 stays ruled out and is closed.
  - **Robustness.** A liner 10× leakier would allow about 0.27 °C. But at every escape factor, sweat cools the 25 °C interface at least as much as the 10 °C one, the opposite of the measured contrast. The liner escape factor remains unsourced.
- W1, the walking heat path on sourced anatomy (pre-registered, `docs/hypotheses/W1_walking_heat_path.md`; `scripts/w1_walking_heat_path.py` → `docs/changes/metrics/w1_walking_heat_path.json`; model code unchanged). The opt-in exercise skin perfusion (H2.2b, E 1–3.9) and liner–socket friction (H2.4, 0–55 W/m²) were re-tested on the G4c configuration: fat node, dermis heat, perfusion 0.7 and A1.
  - **Result.** χ² falls from 22.74 to 11.2–13.9 when either mechanism is on. This is comparable to the earlier fits that needed perfusion at 0.3, below every source. At the generous corner (E 3.9, q 55), the Klute walking rise is 2.25 °C (z −0.93) and χ² is 16.09. The decision is D1: plausible within sources; nothing adopted.
  - **Caveat.** The corner and the best cells push muscle hyperaemia down to 1.0–1.9, against the about 8-fold measured (Mortensen 2007). With hyperaemia at its sourced level, the Klute rise is improved but not closed (z −1.56 at E 1.4, q 20).
  - **Unchanged.** The 25 °C recovery contrast and the bare limb (z 2.08) remain.
  - **Predictions.** P1 and P3 confirmed; P2 and P4 not confirmed.
  - **Tests.** New energy-identity test with the fat node and every walking mechanism on (`tests/test_fat_node.py`).
- G4c, dermis properties for the skin node over resolved fat (pre-registered, `docs/hypotheses/G4c_dermis_skin.md`; `scripts/g4c_dermis_skin.py` → `docs/changes/metrics/g4c_dermis_skin.json`; model code unchanged).
  - **Sources.** IT'IS V5.0 values were checked against the downloaded database, and the ledger's skin, fat and muscle entries all agree. Gulati et al. 2022 Tables 3 and A1 were read from page images. Their lower-leg skin layer is 2.5 mm, with perfusion 2.9e-4 s⁻¹. The model already gives the skin 2.8e-4 s⁻¹ at `perfusion_scale` 0.7. The IT'IS dermis perfusion (1.97e-3 s⁻¹) is a whole-body average, and the G4b note that applied it to the lower leg is corrected.
  - **Result.** With dermis heat at 1827 W/m³ and 2.5 mm skin, χ² goes from 22.17 to 22.74 and every |Δz| is below 0.3, so the correction is immaterial (D1). All four predictions were confirmed.
  - **Upper bound (exploratory).** At the IT'IS skin perfusion, G2 improves (z 0.99) and the 10 °C liner RMSE falls to 0.78 °C, but the bare limb has z 4.41. This shows the sensitivity to skin perfusion; it is not a case for adoption.
  - No default change. The ledger notes now carry the Gulati lower-leg values.
- Subcutaneous fat node (roadmap 2.1, opt-in). New `Geometry.fat_thickness` (default 0, which reproduces the previous model exactly). New `MATERIAL_PROPERTIES["fat"]` (k 0.211, ρ 911, c_p 2348), `perfusion_fat` 4.97e-4 s⁻¹ and `q_basal_fat_vol` 461 W/m³, all from IT'IS V5.0. When the thickness is positive, a fat annulus T_fat sits between the muscle and both skin zones. Fat perfusion has no walking hyperaemia. `SimulationResult.T_fat` reports it, and the bare-limb steady state solves for it. The linearised analysis, the dimensionless groups and the finite-difference reference raise NotImplementedError when fat is present. 15 tests are in `tests/test_fat_node.py`: the energy identity, the thin-fat limit, the T_skin < T_fat < T_muscle ordering, insulation, all three start states, and the guards.
- G4b, the G4 limb-composition comparison with the resolved fat node (pre-registered, `docs/hypotheses/G4b_fat_node.md`; `scripts/g4b_fat_node.py` → `docs/changes/metrics/g4b_fat_node.json`). The evaluation uses Sherk et al. 2010 composition (13.7 mm fat, 2 mm skin), perfusion 0.7 and A1 central. Results:
  - χ² is 22.17, against 50.38 for the lumped G4 and 18.41 for R1 without fat, so the decision is D3.
  - LOSO is 22.2.
  - The Peery donning rise recovers (3.11 → 0.29 °C, measured 0.80), so the G4 donning misfit was a lumping artefact.
  - The bare limb is 29.25 °C (z 1.86).
  - The walking rises stay low (Klute 0.96 °C against 3.1), with hyperaemia at its bound.
  - Of the four predictions, three were wrong (P1, P2 and P4) and one was confirmed (P3).
  - Fat at −1 SD gives χ² 16.37, but the bare limb has z 2.67.

  No default change. The next gap is the walking heat path on sourced anatomy (H2.2b and H2.4 to be re-tested).
- G4, residual-limb composition at sourced perfusion (pre-registered, `docs/hypotheses/G4_limb_composition.md`; `scripts/g4_limb_composition.py` → `docs/changes/metrics/g4_limb_composition.json`; model code unchanged). The outer limb size matches Bramley et al. 2021 (median circumference 290 mm against the model's 283 mm), but the model's muscle core fills 79 % of the cross-section, against Sherk et al. 2010's 46.5 % muscle and the rest fat. H2.1 had kept 2.3 times Sherk's muscle area. With Sherk's composition, perfusion fixed at 0.7 and A1 central, the Ghoseiri bare limb comes to 28.80 °C (z 3.09 → 1.33), so G4 is explained by anatomy. χ² rises from 18.41 to 50.38 and hyperaemia goes to its bound (8). The Peery rest change after donning (z 4.62), the Klute walking rise (0.77 °C against 3.1) and the Mathur walking changes carry the misfit. The evaluation lumps 15.7 mm of skin and fat into one node, which is crude for transients, so the next step is a proper fat node. No default change.
- R1, resting perfusion fixed at sourced values (pre-registered, `docs/hypotheses/R1_sourced_resting_perfusion.md`; `scripts/r1_sourced_perfusion.py` → `docs/changes/metrics/r1_sourced_perfusion.json`; model code unchanged). Gulati et al. 2022 (healthy-adult model inputs from the literature: lower-leg skin 2.9e-4 s⁻¹, muscle 3.4e-4 s⁻¹) puts the resting `perfusion_scale` at about 0.7. Rink et al. 2017 found residual-limb skin perfusion not different from able limbs. The calibrated 0.3 lies below every source. Fixing the scale at 0.7 with A1 central, and refitting only hyperaemia (7.4 → 4.6), gives χ²/dof 2.05 against 1.50, so the decision rule for adoption fails. The Ghoseiri bare limb carries the whole increase (z 1.12 → 3.09). Without it, the other nine observations fit better than the reference (χ² 8.88 against 10.78), G2 improves (|z| 2.61 → 1.92) and the 10 °C liner RMSE falls from 1.79 to 1.03 °C. The 25 °C liner RMSE rises from 0.50 to 0.97 °C. The 0.3 bound is therefore the calibration absorbing the unexplained bare-limb loss (G4), not physiology. No default changes.
- A1, arterial inflow that cools with time in a cold room (pre-registered, `docs/hypotheses/A1_arterial_inflow_cold.md`; `scripts/a1_arterial_inflow_cold.py` → `docs/changes/metrics/a1_arterial_inflow_cold.json`; `tests/test_arterial_inflow_cold.py`, 5 tests). New opt-in `arterial_cold_coeff` (default 0) and `arterial_cold_tau_s`. The resting inflow relaxes from `t_arterial` by k·(pre-session room − session room) with time constant τ. k = 0.08–0.23 °C/K and τ = 15–45 min are sourced from Bazett et al. 1948 (Table I), taking the socket-insulated limb as the warmed-hand case. At the central setting, χ²/dof improves from 1.50 to 1.38 (LOSO unchanged) but G2 improves by only 0.21 in |z| (C1 required 0.5), so it is not adopted. An exploratory check shows the effect is two to three times larger at default perfusion: the resting-perfusion bound that G4 pushes towards mutes it.
- PW1, post-walk heat budget of the Mathur sessions (diagnostic, not pre-registered; `docs/hypotheses/PW1_post_walk_heat_budget.md`; `scripts/post_walk_budget.py` → `docs/changes/metrics/pw1_post_walk_budget.json`; model code unchanged). At 10 °C the model's post-walk liner rise (+0.5 °C, measured −1.1 to −1.3) comes from the sourced walking convection step (about 0.75 °C) and from heat stored by hyperaemia (about 0.4 °C). Even with every walking heat source removed, the model skin cools by at most 0.55 °C after the walk, against 1.5–1.8 °C measured. The liner shape misfit and G2 are therefore the same gap: the real limb cools after the walk and the model limb does not. The model's arterial inflow returns to a fixed 35 °C in every room. Countercurrent pre-cooling of arterial blood in the cold is named as the next, untested candidate.
- O5, walking convection at the socket from measured gait (pre-registered, `docs/hypotheses/O5_walking_convection.md`; `scripts/o5_walking_convection.py` → `docs/changes/metrics/o5_walking_convection.json`; model code unchanged). The derivation uses Mathur's treadmill protocol (0.62 m/s, stance 60 %) and a rigid-leg lever, which puts the socket at 0.28–0.60 m/s through still air. With de Dear and Churchill–Bernstein forced convection combined with natural convection, it gives `h_walk_scale` 1.69–2.18 (central 1.94). The stride length checks against the shank IMU (Mathur thesis, Figures 3.7–3.8). The default 2 lies inside this range, so it stays and is now sourced in the ledger. Walking convection is ruled out as the cause of the liner shape misfit, which points inside the limb: the post-walk tissue heating, the same place as G2.
- O4, bounds on the remaining outer-surface candidates for the Mathur 10 °C liner misfit (pre-registered, `docs/hypotheses/O4_outer_remainders.md`; `scripts/o4_outer_remainders.py` → `docs/changes/metrics/o4_outer_remainders.json`; `tests/test_radiant_offset.py`, 5 tests). New opt-in `radiant_offset_c` (wall temperature minus air temperature, default 0). The socket emissivity is now sourced at 0.81–0.97 for socket plastics, which includes the default 0.88. Over that range it moves the liner RMSE by only 0.4 °C, so it is ruled out as a main cause. Warmer walls (+5 K, assumed) bring the RMSE from 1.79 to 0.74 °C but only lift the level, and they worsen the 25 °C session. A warmer pre-session state does the same and fails. Only less walking convection (`h_walk_scale` 1.0) corrects the shape of the walking and post-walk phases, and it gives the best χ²/dof (1.36 against 1.50). The joint bound was mis-specified: the level-raising candidates overshoot together. Its pre-registered conclusion is not drawn. Nothing is adopted.
- O2, separate socket and skin convection (pre-registered, `docs/hypotheses/O2_socket_skin_convection.md`; `scripts/o2_socket_skin_convection.py` → `docs/changes/metrics/o2_socket_skin_convection.json`; `tests/test_socket_convection.py`, 6 tests). New opt-in `h_socket_base` (default `None` = `h_base`) sets the socket outer-surface convection coefficient; exposed skin keeps `h_base`. With the warm start, `h_socket_base` = 3.4 (de Dear, still air) and skin at 6 brings the 10 °C liner sensor RMSE from 3.04 to 1.79 °C. The bare limb is unchanged (Ghoseiri |z| 1.12). χ²/dof is +8 % and LOSO +10 %, within the pre-registered 10 % limit; the prediction that both would fall was wrong. All four criteria pass, so 3.4 is proposed as the socket default; the default is not changed here.
- O1, sourced still-air convection at the socket (pre-registered, `docs/hypotheses/O1_outer_convection.md`; `scripts/o1_outer_convection.py` → `docs/changes/metrics/o1_outer_convection.json`; model code unchanged). Churchill–Chu for a vertical 0.14 m surface gives 3.3–4.6 W/m²K, which agrees with de Dear (3.3–3.4); the default h_base of 6 is above every value. With the warm start, h_base = 3.4 halves the 10 °C liner sensor misfit (RMSE 3.04 → 1.77 °C) but warms the bare limb by 0.76 °C (Ghoseiri |z| 1.12 → 2.03), and χ²/dof and LOSO worsen by 26–27 %. It is not proposed as default. The prosthesis needs less surface loss and the bare limb more, and one coefficient serves both surfaces.
- Prosthesis time-constant check (pre-registered, `docs/hypotheses/P1_prosthesis_time_constant.md`; `scripts/prosthesis_time_constant.py` → `docs/changes/metrics/p1_prosthesis_time_constant.json`; `tests/test_prosthesis_time_constant.py`, 3 tests; model code unchanged). It recreates the bench test of Mathur's thesis (chapter 4) with the ledger liner and socket properties. The model is within the band for subject 2's Pe-lite + thermoplastic stack (6.0–6.7 against 6.7 min) and too slow for subject 1's Technogel + thermoset stack (7.7–8.4 against 5.4 min). It is never too fast, so the material properties and the lumping are ruled out as the cause of the fast in-vivo cooling at 10 °C. The outer heat loss is the remaining candidate.
- Liner–socket interface temperature: new output `SimulationResult.T_liner_socket_intact` / `_loc` (with `Conductances.liner_socket_weight`), which is what a sensor between liner and socket measures (`tests/test_liner_socket_interface.py`, 2 tests). **Correction:** the G3 and G3b evaluations had compared Mathur's liner thermocouples, which sat between liner and socket, with the liner mid-thickness node. At the sensor location the G3 warm start misses the 10 °C liner by 3.04 °C, not 0.58 °C. Criterion C1 therefore fails, and the statement that the warm start "matches the measured liner" holds only at 25 °C. Fits, χ²/dof, LOSO and both decisions are unchanged; the documents and metrics are corrected and re-run. The model prosthesis cools about twice as fast as measured at 10 °C, which points to the prosthesis-side heat loss.
- Roadmap 2.5, Bayesian calibration: `validation/bayes.py` evaluates the exact posterior of the two calibrated parameters on a grid (uniform prior over the calibration bounds, Gaussian likelihood with the calibration SDs), with posterior predictive intervals per observation and leave-one-study-out on the same grid (`tests/test_bayes.py`, 5 tests; `scripts/bayes_calibration.py` → `docs/changes/metrics/bayes_calibration.json`; write-up `docs/bayesian_calibration.md`). In both the default and the warm-start set-up, 8 of 10 held-out measurements fall inside their 95 % predictive interval. The misses are G4 (bare limb) and G2 (10 °C recovery).
- G3b, warm start together with the fat layer (pre-registered, `docs/hypotheses/G3b_warm_start_with_fat.md`; `scripts/g3b_warm_start_fat.py` → `docs/changes/metrics/g3b_warm_start_fat.json`; model code unchanged). With 10.6 mm of fat the 10 °C early skin response grows (−1.40 °C against −0.93 °C without fat; −0.02 °C measured), the Klute rise falls to 1.30 °C and χ²/dof rises to 4.63. Not adopted. The measured skin buffering needs stronger skin–core or weaker skin–liner coupling.
- Mathur 2016 participants: the dataset record and Mathur's thesis (University of Strathclyde 2016, Table 3.1) describe two participants with different prostheses. Subject 2 wore a 5 mm Pe-lite foam liner and a 4.7 mm thermoplastic socket, not the 6 mm gel liner previously used for both. The benchmarks (`subjects.profiles.MATHUR_PROSTHESIS`) and the calibration now simulate each subject with their own prosthesis and average them. The effect is small (baseline χ²/dof 3.26 → 3.22, LOSO Σz² 47.1 → 46.8), and the G3 decision is unchanged (re-run in `docs/changes/metrics/g3_warm_start.json`).
- Gap G3, warm start of the Mathur sessions (pre-registered, `docs/hypotheses/G3_warm_start.md`): opt-in `pre_ambient_c` (default None, so default results are unchanged) computes the `steady_state` or `donning` start at a warmer pre-session room. `calibration.MATHUR_START` selects the Mathur start; the default is unchanged. Tests: `tests/test_pre_ambient_start.py` (6). The evaluation is `scripts/g3_warm_start.py` → `docs/changes/metrics/g3_warm_start.json`. Warm arrival from 23 °C matches the measured liner (RMSE 0.58 / 0.65 °C at 10 / 25 °C against 4.00 / 1.58), and after recalibration χ²/dof falls from 3.26 to 1.38, LOSO Σz² from 47.1 to 15.6, and the Klute walking rise reaches 3.04 °C. The 10 °C final rest reaches only −0.46 °C (criterion ≤ −0.65), so under the pre-registered rule it is not adopted as default.
- Hypothesis 2.2b, skin perfusion that rises with walking: opt-in parameter `skin_exercise_factor` (default 1, so default results are unchanged). Skin perfusion is multiplied by `1 + (E − 1)·a_perf`, using the same lagged activity as muscle hyperemia, and reported as `skin_exercise_multiplier` (`tests/test_skin_exercise_perfusion.py`, 6 tests). An exploratory bound with the fat layer (`docs/hypotheses/H2.2b_exercise_skin_perfusion.md`, `scripts/h22b_bound.py`, `docs/changes/metrics/h22b_bound.json`) spans 1–8× (sourced range 1.4–3.9×). It closes neither G1 nor G2, even at 8×, and is not adopted.
- Hypothesis 2.4 sources: the pistoning papers behind the 5–7 mm slip (Darter et al. 2016, Tucker et al. 2012) were read in the original. Both report static bone–socket displacement, which is an upper bound on liner–socket slip, so the friction range is conservative and the 2.4 result is unchanged.
- Hypothesis 2.4, liner–socket friction heat: opt-in parameter `interface_friction_w_m2` (default 0, so default results are unchanged). The heat is added to the liner inner nodes in proportion to activity and appears as `Q_friction` in the energy identity and in `check_energy_budget` (`tests/test_interface_friction.py`, 6 tests). An exploratory bound with the fat layer (`docs/hypotheses/H2.4_interface_friction.md`, `scripts/h24_bound.py`, `docs/changes/metrics/h24_bound.json`) sizes the flux at 0–55 W/m² from Cagle et al. 2018, an instrumented-socket study and Sanders et al. 1992. Friction restores part of the walking rise lost to fat (Klute 1.8 °C against 3.1 °C measured) but does not close G1 or G2 and cools the 25 °C recovery. It is not adopted.
- Hypothesis 2.1, subcutaneous fat layer: an exploratory bound computed before implementation (`docs/hypotheses/H2.1_fat_layer.md`, `scripts/h21_bound.py`, `docs/changes/metrics/h21_bound.json`; model code unchanged). Residual-limb composition is from Sherk et al. 2010 (pQCT): fat 1863 mm² against muscle 1621 mm², a 10.6 mm layer when taken as concentric annuli. Fat brings the Ghoseiri bare limb to the measured value (G4) but cuts the walking rises (Klute 1.3 °C against 3.1 °C measured at 10.6 mm), and does not help G2. It is not adopted alone; the next test pairs fat with a walking heat path that bypasses it.
- Hypothesis 2.3, centrally driven sweating, **ruled out by a bound** computed before any implementation (`docs/hypotheses/H2.3_sweat_evaporation.md`, `scripts/h23_bound.py`, `docs/changes/metrics/h23_bound.json`). Latent heat can leave only through the liner's escape path. With fully wet skin and the ledger seal factor, evaporation can cool the interface by at most 0.02 °C, against a gap of about 2 °C. A 100× leakier liner gives at most 1.8 °C, equal at 10 and 25 °C, so it cannot produce the measured contrast. Removing 10 W/m² at the skin moves the interface by only 0.25 °C, which points to the missing fat layer (roadmap 2.1) as the next hypothesis for G2 and G4.
- Hypothesis 2.2a, local skin vasomotor control: an opt-in model option, `ThermalParameters.skin_vasomotor="local"`, off by default, so default results are unchanged. Skin perfusion follows a lagged multiplier toward 2^((T_skin − T_ref)/D) (Charny et al. 1987). The 5 new parameters are in the ledger; tests are in `tests/test_skin_vasomotor.py`, including the energy identity with the new states. `calibrate` and `leave_one_study_out` accept `fixed=` settings. `scripts/h22_evaluation.py` applies the pre-registered rules. Result: **rejected**. The 10 °C final-rest change stays at +0.40 to +0.42 °C over all pre-registered settings (measured −1.54 / −1.84 °C), and leave-one-study-out gets worse. A bound shows that even full skin vasoconstriction moves the steady interface temperature by only about 1.2 °C at 10 °C (`docs/verification.md` §3.1b; G2 in `docs/limitations.md`).
- Pre-registration of hypothesis 2.2, temperature-dependent skin perfusion (`docs/hypotheses/H2.2_skin_vasomotor.md`): local (H2.2a) and reflex (H2.2b) variants, with parameter values and sources, expectations stated in advance, and decision rules under validation protocol v1.0. Written before the implementation.
- Zenodo DOI for v0.3.0 (10.5281/zenodo.25129903) in `CITATION.cff` (`doi` and `identifiers`), the README BibTeX entry, the formulation document and the roadmap.

### Fixed
- **Full reference for the upper bound of `skin_exercise_factor`.** The 3.9× ceiling was cited as "Hoffmann et al. 1995" with no title, journal or DOI, and H2.2b said it was "already in the H2.2 evidence", which it is not. It is now cited in full: Hoffmann, Uçkay, Fischer, Wen, Franzeck & Bollinger (1995), *Int J Microcirc* 15:53–59, doi:10.1159/000178950 (calf skin reactive hyperaemia 3.9 ± 1.9× after a 3-min arterial occlusion, 20 volunteers).
  - **Checked against the paper.** The value is unchanged, so no result changes.
  - **Not in Scite.** The paper is not indexed there; it was checked against the PDF and its Crossref record, whose DOI carries Karger's 2008 online date.
  - **Files.** Added to `docs/references.md` (with Tew et al. 2010, the lower bound, which was also missing) and to the formulation references. The DOI is added in `parameters.csv`/`.md`, H2.2b, W1, `limitations.md` and the `ThermalParameters` comment.
- **Console output restored.** The output was removed by an earlier lint pass (`036c849`, flake8-print), which replaced the print statements with empty loops. No model or ML numbers change.
  - **Library.** `ThermalClassifier.print_results()` and `print_confusion_matrix()` printed nothing; they print again. The two modules are added to the `T201` per-file ignores.
  - **Examples.** These now print their metrics, so the release log contains the numbers (roadmap maintenance item):
    - `train_and_evaluate`, `generate_virtual_cohort` and `benchmark_validation`;
    - demos 02, 03 and 04.
- **Demo 03 caveats from the v0.2.0 release run fixed:**
  - **Robustness panel.** It was a flat placeholder. It now re-extracts the features through the sensor model with a per-session offset SD of 0–1 °C, the largest sensor error source in the P2.4 ablation, with the other sensor terms at their defaults. It then plots the out-of-fold ROC-AUC of the skin-interface and liner arrays.
  - **Feature-importance panel.** Importance was computed on the training rows, where the boosted trees fit all 40 subjects and every importance is exactly 0. It is now permutation importance on the held-out fold of each subject-grouped split. The panel is labelled as the skin-interface array with interface and liner sensors, and each bar is coloured by the channel it is measured from: interface, liner, interface minus liner, or environment.
  - The regenerated figure is `assets/demos/03_early_hotspot_sensor_placement.png`.
- `scripts/reproduce_release.py` replaces the repository and home paths in step logs with `<repo>` and `<home>`, so release logs carry no local paths.

## [0.3.0] - 2026-12-12 (physics-first Phase 1)

Phase 1 of the roadmap: the formulation, parameter provenance, trajectory validation and a validation protocol fixed before new data. The model equations and default parameters are unchanged from v0.2.0. `scripts/reproduce_release.py` reproduces every v0.2.0 result exactly (only run times differ); 462 tests pass with 6 strict xfails. Outputs in `docs/changes/metrics/release_v0.3.0/`.

### Changed
- `docs/physics_vs_ml_generation.md` cleaned up. Removed the paper-pitch sections and the outdated v0.1.0 framing. Extrapolation is now stated as bounded by validation, with the known failure (no cooling after walking at 10 °C) linked. Real-data needs now mention the calibrated and assumed parameters. Classifier-transfer numbers are kept with their source. The hybrid pipeline is marked as not implemented. The links to the formulation and the ledger are new.
- Roadmap revised to put physics first (`docs/roadmap.md`): the goal is a physically justified, experimentally validated and reproducible model, which then serves as the foundation for sensors and ML. The roadmap adds a code-free model formulation document, a parameter ledger with sources, trajectory validation with pre-specified acceptance criteria, a blind-prediction phantom study, and three documentation inconsistencies to fix first.

### Fixed
- Documentation inconsistencies (roadmap item 1.3). `docs/verification.md` §3.1 replaced the v0.1 Mathur table (rounded targets such as a +3 °C walk rise at 10 °C, and RMSE figures from per-profile tuning) with the measured targets from the raw data and the v0.2.0 model values from the release files. §6.2, §6.3 and §8 now match the v0.2.0 cohort check, the population priors and the non-strict permutation xfail. The sensitivity ranking in `docs/mathematics.md` now gives the v0.2.0 Sobol results: resting perfusion and exercise hyperemia dominate, not the surface coefficient. Gap G2 in `docs/limitations.md` lists cold-induced skin vasoconstriction as hypothesis (d), with its evidence (Alvarez et al. 2006), the predicted signature and the measurement that would test it; the first-rest data are mixed and do not yet support it.

### Added
- Validation protocol v1.0 (roadmap item 1.6), `docs/validation_protocol.md`, fixed before any new data are seen. It sets six observables with tolerances: level 1.0 °C, change 0.5 °C, slope 0.5 °C over the phase, shape RMSE 0.5 °C, donning step 0.5 °C, and a time-scale ratio within 1.5. The uncertainty budget combines sensor, site, repeat and model terms, with k = 2. Each comparison gets a pass, fail or inconclusive verdict; no comparison can pass when the uncertainty exceeds the tolerance. Three signatures (outside the reach, confined to one phase, wrong sign) point to a missing mechanism rather than to noise or parameter uncertainty. Data requirements are listed. A retrospective illustration shows that no Mathur level comparison can pass and that the 10 °C recovery gap (G2) is suspected but not established as a missing mechanism. The criteria are frozen in `amputee_thermal_model.validation.acceptance` and checked against the document by `tests/test_validation_protocol.py`.
- Trajectory validation on the Mathur data (roadmap item 1.5): `scripts/mathur_trajectory_report.py` compares the full 35 min skin-liner interface record with the model in each phase (bias, MAE, RMSE, maximum error, shape RMSE after removing the level, slopes, exponential time constants, lateral-medial site spread), writes `docs/changes/metrics/mathur_trajectories.json` and optionally a plot, and runs in `scripts/reproduce_release.py`. Results in `docs/verification.md` §3.1a. Findings recorded, no parameter changed: level error dominates (whole-record RMSE 1.6-5.1 °C, shape RMSE 0.7-1.6 °C, sessions under one climate start 3-4 °C apart); the walking rise is 1.7-2.5 times too slow at 25 °C; the model is flat in the final rest, where the skin cools at 0.11-0.17 °C/min at 10 °C (G2); time constants are not identifiable from 10-15 min phases.
- Verification additions (roadmap item 1.4), `tests/test_verification_additions.py`: (1) with every source off, each node cools monotonically to ambient over 48 h (6 and 4 nodes); (2) a 24 h integration at constant activity ends within 0.002 °C of the algebraic steady state (rest at 20 and 10 °C, walking at 10 °C, 4 nodes); (3) every source term of the energy balance, rebuilt from the formulation equations with SI dimensions attached, is in watts and equals the code's value. Documented in `docs/verification.md` §1.7–1.9 and section 15 of the formulation (PDF rebuilt). No model change.
- Zenodo DOI for v0.2.0 (10.5281/zenodo.25097431; concept DOI 10.5281/zenodo.25097430): DOI badge in the README, `doi` and `identifiers` in `CITATION.cff`, `doi` in the BibTeX entry.
- `CONTRIBUTING.md`: issue reporting, development setup, pre-PR checks, project rules, support and governance. JOSS submission moved to Q3 2027 in the roadmap (JOSS requires six months of public history).
- Parameter ledger (roadmap item 1.2): `docs/parameters.csv` lists all 77 model parameters with default, code location, role, population priors, calibration bounds, sensitivity ranges, evidence status, literature range and source. `docs/parameters.md` is generated from it by `scripts/build_parameter_ledger.py`. `tests/test_parameter_ledger.py` fails if the ledger and the code disagree or if a physical parameter is missing. New verified sources: IT'IS Tissue Properties Database V5.0 (tissue properties, perfusion, metabolic heat), de Dear et al. 1997 (convection) and Steketee 1973 (skin emissivity). Findings are recorded, not acted on: the skin layer combines dermis conductivity with fat-like perfusion and metabolic heat (a fat-weighted conductivity changes the Ghoseiri bare limb by only −0.4 °C, so it does not explain gap G4), and the default h₀ = 6 W/m²·K is about 1.8 times the measured still-air natural convection. Section 13 of the formulation document now shows the sourced ranges.
- `docs/model_formulation.md` and its PDF (roadmap item 1.1): the physical and mathematical formulation of the model without code. It derives the node equations from the Pennes and Fourier equations by volume averaging, derives every conductance (including the perfused muscle core from the modified Bessel solution), and states the sources, moisture model, boundary and initial conditions, observation operator, energy identity and stability. Every parameter is listed with its role in the model (fixed, population, calibrated, sensitivity or scenario), the range the model uses (population priors, calibration bounds, sensitivity ranges), the evidence for its value, and a literature-range column that roadmap item 1.2 will complete. Every assumption is listed with its range of validity. `scripts/build_formulation_pdf.py` rebuilds the PDF (needs pandoc via `pypandoc-binary`, and XeLaTeX).
- `CITATION.cff`: author affiliation (University of Johannesburg and iYunivesithi Walter Sisulu), a citation message that suits Zenodo and GitHub, and plain-language keywords. Zenodo copies these into future release records.

## [0.2.0] - 2026-12-11 (physics revision)

Every number quoted for this release is regenerated by
`scripts/reproduce_release.py` from pinned code (commit `c19f70c`; two examples
re-run at `4f0549d` after example-only fixes). Outputs, logs and the manifest are
in `docs/changes/metrics/release_v0.2.0/` (P2.5).

### Release (P2.5)
- Version 0.2.0 (package, CLI `--version`, web health endpoint, `CITATION.cff`).
- `scripts/reproduce_release.py`: regenerates every quoted number from a clean
  code tree and records commit, versions, exit codes and run times. The release
  outputs are bit-identical to the snapshots made during the revision.
- README rewritten for v0.2.0. Withdrawn v0.1 claims include 92 % accuracy,
  "model 3.2 °C vs 3.1 °C", "RMSE 0.87 °C" and ROC-AUC 0.98. The new tables
  quote the release files, and the README links to the gap register.
- References verified with Scite. Eight unverifiable v0.1 references were
  removed (listed in `docs/references.md`), the two Klute citations were
  corrected, DOIs were added, and the placeholder ORCID was removed.
- Fixed `examples/benchmark_validation.py` (IndexError with more than 4
  benchmarks) and the demo runner timeout. Fixed an isort error that would have
  failed CI.
- Added the author ORCID to `CITATION.cff` and a 12-month roadmap
  (`docs/roadmap.md`). The design-conversation transcript
  `Physics Inspired Model.docx` was removed from git; it is kept locally.
- CI fixes: matplotlib is imported only by the plot functions (new `plot`
  extra); import order corrected. The `cv_beats_permutation` xfail is no
  longer strict, because the check is on its decision boundary: p = 0.050 on
  Python 3.11/3.12 but 0.025 on the CI Python 3.10 build.
  ([details](docs/changes/v0.2.0_physics_revision.md#p25-reproducible-release-numbers-corrected-claims-and-citations-version-020))

### Changed
- **Activity profiles are step functions by default** (P0.1). A rest-walk-rest
  protocol is now a 10-min walking bout instead of a triangular ramp peaking at
  20 min. The solver integrates piecewise between activity breakpoints. Use
  `interpolation="linear"` to reproduce v0.1.x results.
  ([details](docs/changes/v0.2.0_physics_revision.md#p01-step-activity-profile-and-piecewise-integration))

- **Radial conductances use half-layer series resistances** (P0.2). Each
  layer's conductivity now applies to its own annulus (v0.1.x shifted every k
  one layer outward, making the liner ~2.6x too conductive). Adds the muscle
  core resistance 1/(8πkL) and the outer half of the socket wall in series with
  the surface loss. All temperatures change.
  ([details](docs/changes/v0.2.0_physics_revision.md#p02-layer-conductances-from-half-layer-series-resistances))
- **Exercise hyperemia and flow-dependent arterial temperature** (P0.5).
  Muscle perfusion rises up to `hyperemia_factor` (4x) with a first-order lag
  (`hyperemia_tau_s` = 20 s, new ODE state `perfusion_activity`), and arterial
  temperature moves from 35 °C toward core as flow increases
  (`arterial_flow_exponent` = 1). Skin now warms during walking and cools in
  recovery. H and τ come from intact-leg measurements (H scaled down for the
  residual limb) and n = 1 from counter-current exchanger theory; sources are
  in the change record. Set
  `hyperemia_factor=1, arterial_flow_exponent=0` for v0.1.x perfusion.
  ([details](docs/changes/v0.2.0_physics_revision.md#p05-exercise-hyperemia-flow-dependent-arterial-temperature-energy-closure-published-protocols))
- **Benchmarks run their own published protocol** (P0.5). `BenchmarkProfile`
  gained `activity`, `target_times_min` and `provenance`. The Klute 2014
  profile was corrected to the published 60/30/60 min protocol at 23 °C with
  its published targets. The Mathur targets are flagged as approximate.
- **Moisture physics** (P1.1). Vapour-pressure-deficit evaporation through a
  skin → microclimate → ambient conductance path. Only vapour that escapes the
  liner removes latent heat. Wettedness rises with film mass; film capacity is
  0.03 kg/m²; sweating starts at 33 °C skin. Liner escape factors are revised
  (silicone 0.002, was 0.10). New outputs: `microclimate_rh_intact/_loc`,
  `sweat_produced_g`, `vapour_escaped_g`. `moisture_model="legacy_film"`
  restores v0.1.x. 19 of 40 cohort runs now sweat (was 0 or 1).
  ([details](docs/changes/v0.2.0_physics_revision.md#p11-moisture-physics-sweat-microclimate-vapour-net-latent-heat))
- **Physiological pathology priors** (P1.2). Inflammation is modelled as local
  skin hyperemia (`loc_perfusion_scale`), bounded by arterial temperature,
  instead of a 1 W heat source. The ulcer dressing layer is 0.03 m²K/W (was
  1.5, ≈ 39 mm of air). Lateral conduction uses each layer's cross-section
  (0.0043 W/K, was 0.093), with a dimensionless `lateral_coupling_scale`.
  Perfusion inter-individual CV is 30 % for all conditions (healthy SD was
  1.0). Mean hotspot differences are 0.6–0.7 °C (were 3.5–4.5). Legacy:
  `pathology_priors="legacy"`, `lateral_model="legacy"`.
  ([details](docs/changes/v0.2.0_physics_revision.md#p12-physiological-pathology-priors))
- **Physical initial state and the sensor observable** (P1.3). Runs start in
  steady state with the prosthesis on (`initial_state="steady_state"`, the new
  default), from a bare-limb equilibrium with liner and socket at ambient
  (`"donning"`), or uniform (`"uniform"`, v0.1; selected by passing
  `initial_temp`). New outputs `T_interface_intact/_loc` give the skin-liner
  interface temperature that in-socket sensors measure. Benchmarks compare at
  the interface; Klute starts from donning and Mathur from steady state. The
  "skin cools while walking at 10 °C" result was a start-up artefact (now
  +0.73 °C). All benchmark RMSEs get worse (Klute 0.72 → 0.81 °C) because the
  start-up relaxation no longer inflates the walk rise; the walking response is
  too small and the gap is now measured cleanly.
  ([details](docs/changes/v0.2.0_physics_revision.md#p13-initial-state-and-the-sensor-observable))
- **Doffing is a topology change** (P1.4). While doffed:
  - liner and socket detach and cool in room air;
  - the skin is exposed (convection + radiation + free evaporation of the sweat film, the same law as the P1.3 bare-limb state);
  - the topology is held constant per integration segment.

  Doffing protocols now run in 0.06 s; the v0.1 1e10 W/K model hung for more than 120 s with RK45. New: `SimulationResult.doffed`, `ThermalParameters.solver_method` (`solve_ivp` method), and `doffing_model="legacy"` (v0.1, automatically integrated with LSODA). New comparison: the bare-limb skin surface is 30.6 °C against 27.7 ± 0.8 °C measured (Ghoseiri et al. 2021), tracked as a strict xfail.
  ([details](docs/changes/v0.2.0_physics_revision.md#p14-doffing-as-a-topology-change))
- **Non-trivial numerical verification** (P1.5).
  - Validation functions are renamed `test_*` → `check_*`. The old names are deprecated aliases. pytest no longer collects them, and the PytestReturnNotNoneWarning is gone.
  - The isolated energy check starts from a 15 °C spread instead of uniform temperatures, under which it was trivially true. It now checks energy drift (1.5e-14), relaxation to the capacity-weighted mean, and agreement with the exact solution.
  - New checks:
    - `energy_budget`: every source on, with doffing; closes to 6.6e-4 of throughput.
    - `linear_network_analytic`: the model against the exact `expm` solution of an independently assembled RC network, to 7e-8 °C.
  - `solver_convergence` cross-checks against Radau and LSODA, both within 1e-5 °C.
  - New `validation.analysis`: `linear_network`, `analytic_linear_response`, `network_time_constants`, `dimensionless_groups` (Fourier, Biot, perfusion numbers). These flagged the liner (Bi ≈ 0.37) as the main lumping concern; P2.3 showed the muscle core resistance was the real one.
  - `amputee-thermal validate` now runs 11 checks.
  - Corrected `docs/verification.md`, which reported results the old energy check never produced.
  ([details](docs/changes/v0.2.0_physics_revision.md#p15-non-trivial-numerical-verification))
- **Calibration against verified observations, and cross-prediction** (P2.1).
  - New `validation.calibration`: a registry of 6 verified observations (Klute 2014, Peery 2005, Ghoseiri 2021), each with SD, n and DOI.
  - Weighted least squares on z-scores with covariance, correlation, dof and bound flags, plus leave-one-study-out prediction.
  - `fit_to_benchmark` reports dof and warns at dof ≤ 0; the v0.1 3-parameter, 3-point fit has dof = 0.
  - Result: a 2-parameter fit reaches χ²/dof = 1.1 only with resting perfusion at its 0.3× bound and hyperemia at its 8× bound, against evidence that residual-limb exercise vasodilation is blunted. Held-out prediction of Klute is off by rms 1.4 SD.
  - Defaults are unchanged. The gap is attributed to a missing mechanism (exercise rise of core/arterial temperature), not to calibration.
  - Mathur is excluded until its raw data are confirmed (P2.1a).
  ([details](docs/changes/v0.2.0_physics_revision.md#p21-calibration-against-verified-observations-and-cross-prediction))
- **Mathur 2016 targets derived from the raw data** (P2.1a).
  - The v0.1 Mathur targets (10 °C: 28/31/29; 25 °C: 32.5/35.5/33.5 °C) are not supported by the dataset and are replaced by measured values. At 10 °C, subject 1's skin falls from 31.3 to 29.3 °C with no rise during walking.
  - New `scripts/derive_mathur_targets.py` (stdlib xlsx reader). It uses the published protocol (10/10/15 min, 0.62 m/s, 40 % RH; Mathur, Glesk & Buis 2016, doi:10.1109/jbhi.2014.2368774), takes the sample index as time base (the logger timestamps contain reversible clock glitches), averages the last minute of each period, and reports channel defects.
  - Four measured profiles `mathur_{10,25}c_subject{1,2}` (subject 2 new). They use the shared default physiology (the per-profile tuning is removed), 40 % RH and a 6-mm gel liner, and keep the equilibrium start. The measured t0 is not reproduced (strict xfail): the pre-protocol history is undocumented.
  - The calibration registry gains 4 Mathur changes (walk and recovery at 10 and 25 °C). The 2-parameter fit is now inside the bounds but χ²/dof = 4.1: the walking rise is under-predicted (25 °C) and the 1.7 °C post-walk cooling at 10 °C is not reproduced. Defaults are unchanged.
  ([details](docs/changes/v0.2.0_physics_revision.md#p21a-mathur-2016-targets-from-the-raw-data))
- **Exercise rise of core temperature** (P1.6).
  - New ODE state δ (`SimulationResult.core_temperature_offset`): dδ/dt = (`core_rise_walk_c` · activity − δ) / `core_tau_s`. The arterial temperature shifts with it: T_art = T_core + δ − ΔT_rest/F^n.
  - Defaults are 0.3 °C and 15 min. Both are assumptions for slow walking, bounded by González-Alonso et al. 2015 (doi:10.1113/ep085383): central blood temperature rises with limb venous blood temperature, about 0.9 °C per l/min of limb VO2.
  - `core_model="fixed"` restores the earlier behaviour exactly.
  - **Negative result:** the mechanism adds +0.12 °C to Klute's 30-min walk rise (1.38 → 1.50 °C, measured 3.1); even 1 °C adds only +0.41. Calibration χ²/dof goes from 4.07 to 4.06, and a free core rise goes to its 1 °C bound (SE ±13) while the fit worsens to χ²/dof 4.6. The leading candidate from P2.1 is rejected; the missing mechanism is still unidentified.
  ([details](docs/changes/v0.2.0_physics_revision.md#p16-exercise-rise-of-core-temperature))
- **Global sensitivity analysis** (P2.2).
  - New `validation.sensitivity`: Morris screening, Sobol S1/ST with bootstrap intervals (verified on the analytic Ishigami function), and the reach of each output over the factor box. NumPy/SciPy only; SALib is not needed.
  - 13 factors with documented ranges, and the 10 calibration observables as outputs. Report: `scripts/sensitivity_report.py`.
  - Findings:
    - Klute's 30-min walk rise is reachable (up to +3.6 °C) but only with every walking lever at its physiological edge.
    - The walking observables share the same four controlling factors (perfusion, hyperemia, arterial exponent, resting arterial temperature), which explains the unidentifiable fits.
    - Mathur's 10 °C post-walk cooling is outside the reach of the whole box.
    - Four factors are negligible: hyperemia lag, basal muscle heat, core time constant and interface gap.
  - Defaults are unchanged.
  ([details](docs/changes/v0.2.0_physics_revision.md#p22-global-sensitivity-analysis-morris-and-sobol))
- **1-D finite-volume reference and perfused muscle core resistance** (P2.3).
  - New `validation.reference_fd`: a radially resolved finite-volume solution of the same equations (second-order grid convergence, energy closure, agreement with the lumped network and the analytic Bessel solution). Report: `scripts/lumping_error_report.py`.
  - It found a real lumping error. The muscle core resistance 1/(8πkL) ignores perfusion, which made the lumped model under-predict the walking rise by 0.2–0.75 °C.
  - The muscle core now uses the perfused-cylinder (Pennes/Bessel) conductance, recomputed with the perfusion state. `muscle_core_model="uniform"` restores P0.2.
  - Lumped and resolved walking changes now agree within 0.03 °C. Only the first ~10 min after donning differ (up to 1.2 °C at 10 °C).
  - Klute walk rise 1.50 → 1.93 °C (measured 3.1). Calibration χ²/dof 4.06 → 3.26. The strict xfails remain: the rest of the gap is physics or data, not numerics.
  ([details](docs/changes/v0.2.0_physics_revision.md#p23-1-d-finite-volume-reference-and-the-lumping-error))
- **Realistic sensors, overlapping priors and leakage-free holdouts** (P2.4).
  - ML features now come from the skin-liner interface seen through a new `data.sensors.SensorModel`: per-session offset 0.15 °C, drift 0.1 °C/h, white noise 0.05 °C, 0.0625 °C quantisation, partial lesion overlap 0.5–1. `FeatureExtractor(signal="skin", sensor_model=SensorModel.ideal())` restores the previous features exactly.
  - Lesion-free subjects get benign local-perfusion variation (`benign_loc_perfusion_sd=0.25`; 0 restores P1.2).
  - Leakage fixes:
    - `domain_shift_test` now holds out subjects as well as the climate (`exclude_test_subjects=False` for the old behaviour).
    - `calibrate` uses subject-grouped folds.
    - Every fit uses `make_pipeline`, so scaling is always inside the training set.
  - Result (4 classes, 32 subjects):
    - GroupKFold accuracy 0.73 → 0.54.
    - Unseen climate and subjects 0.63 → 0.42.
    - Chance is 0.25; p = 0.025 in every setting.

    Noise-free healthy subjects had a 0.004 °C hotspot difference that real sensors cannot resolve.
  - `cv_beats_permutation` (redesigned, p = 0.050) and `unseen_climate_shift` (now subject-held-out, 0.375) are strict expected failures. CI allows both by name.
  - Report: `scripts/ml_holdout_report.py`.
  - New: [limitations.md §6](docs/limitations.md) registers every open physics/data gap with candidate explanations and the measurements that would decide them.
  ([details](docs/changes/v0.2.0_physics_revision.md#p24-realistic-sensors-overlapping-priors-and-leakage-free-holdouts))
- **`cv_beats_permutation` check uses a permutation p-value** (p < 0.05)
  instead of a fixed 0.4 accuracy margin. Redesigned in P2.4; it fails with
  realistic sensors (p = 0.050) and is a strict expected failure.

### Fixed (P0.3, [details](docs/changes/v0.2.0_physics_revision.md#p03-code-defects))
- Silent label corruption: `simulate_cohort` skipped failures and results were
  paired with specs by position. Failures are now reported
  (`ThermalSimulator.failures`, `on_error=`), results carry `subject_id`, and
  pairing functions raise on mismatch. Use `successful_specs(specs)`.
- `ThermalSimulator(rtol=, atol=, max_step=)` are now passed to the solver.
- `mean_skin()`/`mean_liner()` use the simulated α instead of a hardcoded 0.15.
- `simulate_subject` no longer mutates the caller's `Geometry`.
- `Geometry.r_liner_out` defaults to skin radius + 6 mm (was a fixed 0.046 m,
  i.e. a 1 mm liner). Added `Geometry.with_liner()`.
- Liner heat capacity uses the simulated liner (was hardcoded silicone).
- `Geometry(use_axial_segments=True)` raises instead of being ignored.
- The 4-node model no longer uses localized-zone parameters (`k_skin_loc`,
  `hotspot_heat_w`, ...), which broke energy conservation (found by the P0.5
  energy-identity test).

### CI (P0.4, [details](docs/changes/v0.2.0_physics_revision.md#p04-continuous-integration))
- pytest now runs in CI on Python 3.10–3.12.
- `amputee-thermal validate` exits 1 when a check fails (was always 0);
  `--allow-fail NAME` exempts a pending check explicitly.
- Bandit blocks on high-severity findings; `safety` replaced by `pip-audit`
  (informational).
- `.gitignore` no longer ignores the `src/amputee_thermal_model/data/` package
  (`data/` → `/data/`); lint now covers it, and pre-existing lint errors were
  fixed.

### Added
- `permutation_baseline(..., return_scores=True)` returns the permuted scores.
- `scripts/physics_baseline.py`: physics metrics used to document every change.
- `docs/changes/`: approved plan, change record and metric snapshots.
- `docs/testing.md`: catalogue of tests and what each one guards.

## [0.1.0]
- Initial release.

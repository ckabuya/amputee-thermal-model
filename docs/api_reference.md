# API Reference

## Core Module (`amputee_thermal_model.core`)

### Data Classes

#### `ThermalParameters`
Thermal and physiological parameters for simulation.

```python
@dataclass
class ThermalParameters:
    # Heat generation (W/m³)
    q_basal_muscle_vol: float = 700.0
    q_walk_muscle_vol: float = 2800.0
    q_basal_skin_vol: float = 360.0
    
    # Blood perfusion (1/s)
    perfusion_muscle: float = 0.0005
    perfusion_skin: float = 0.0004
    perfusion_scale: float = 1.0
    t_core: float = 37.0              # Core arterial blood temperature (°C)
    t_arterial: float = 35.0          # Resting peripheral arterial temp after counter-current cooling (°C)
    hyperemia_factor: float = 4.0     # Muscle flow multiplier at full activity (v0.2.0; see parameter evidence)
    hyperemia_tau_s: float = 20.0     # Time constant of the hyperemic response, s (MacDonald 1998: 17–28 s)
    arterial_flow_exponent: float = 1.0  # T_art = T_core - (T_core - t_arterial)/F**n; 0 = fixed (assumption)
    core_model: str = "exercise"      # P1.6: "exercise" (core rises with activity) or "fixed" (pre-P1.6)
    core_rise_walk_c: float = 0.3     # P1.6: steady core rise at activity 1, °C (assumption)
    core_tau_s: float = 900.0         # P1.6: time constant of the core response, s (assumption)
    muscle_core_model: str = "perfused"  # P2.3: exact perfused-cylinder mean-to-surface resistance; "uniform" = 1/(8πkL)
    
    # Localized pathology
    hotspot_heat_w: float = 0.0
    localized_fraction: float = 0.15
    loc_gap_resistance: float = 0.0
    loc_moisture_boost: float = 1.0
    k_skin_loc: float = 0.36
    loc_perfusion_scale: float = 1.0        # local inflammatory hyperemia (P1.2)
    lateral_coupling_scale: float = 1.0     # dimensionless, scales geometric lateral conduction (P1.2)
    lateral_model: str = "layer_cross_section"  # or "sector_edge" (LC1, opt-in), "legacy" (v0.1.x)
    socket_nodes: int = 1                   # 2 = one socket node per zone (LS1, opt-in)
    socket_lateral_scale: float = 1.0       # scales sideways conduction in the split socket
    lateral_conductance_s: float = 0.04     # legacy only
    
    # Interface
    interface_gap_resistance: float = 0.0
    
    # Ambient & moisture
    t_ambient: float = 25.0
    rh: float = 0.50
    h_base: float = 6.0
    h_walk_scale: float = 2.0
    emissivity: float = 0.88
    # Moisture (v0.2.0 P1.1)
    sweat_onset_skin_c: float = 33.0          # local sweating starts above this skin temp (°C)
    max_sweat_flux_w_m2: float = 200.0        # peak sweat, latent-heat equivalent (W/m²)
    liner_seal_factor: float = 0.002          # vapour escape / bare-skin evaporative conductance
    skin_film_capacity_kg_m2: float = 0.03    # liquid the skin holds before dripping
    skin_dry_vapour_conductance: float = 6.6e-10  # stratum corneum (TEWL), kg/(m² s Pa)
    moisture_model: str = "vapour"            # or "legacy_film" (v0.1.x)
    
    # Socket doffing
    doffing_active: bool = False
    doffing_start_min: float = 20.0
    doffing_duration_min: float = 5.0
    doffing_model: str = "bare_limb"          # or "legacy" (v0.1.x 1e10 W/K; stiff) (P1.4)
    
    # Numerical
    solver_method: str = "RK45"               # solve_ivp method; "LSODA"/"BDF"/"Radau" (P1.4)
    rtol: float = 1e-6
    atol: float = 1e-8
    max_step: float = 30.0
```

#### `Geometry`
Geometric parameters for the residual limb model.

```python
@dataclass
class Geometry:
    length: float = 0.14
    r_muscle_out: float = 0.040
    skin_thickness: float = 0.005
    socket_thickness: float = 0.004
    r_liner_out: float | None = None   # None -> r_skin_out + 6 mm (v0.1.x: fixed 0.046 m = 1 mm liner)
    distal_taper_ratio: float = 1.0
    use_axial_segments: bool = False   # reserved; True raises NotImplementedError

    def with_liner(self, liner: LinerSpec) -> "Geometry": ...  # copy with r_liner_out from liner
    @property
    def r_skin_out(self) -> float: ...
    @property
    def r_socket_out(self) -> float: ...
```

#### `LinerSpec`
Prosthetic liner material specification.

```python
@dataclass(frozen=True)
class LinerSpec:
    name: str
    k: float
    rho: float
    cp: float
    thickness_m: float
    moisture_escape_factor: float  # vapour escape / bare-skin evaporative conductance
```

Since v0.2.0 (P1.1), `moisture_escape_factor` is the fraction of bare-skin
evaporative conductance that escapes through liner and socket. The library
values are order-of-magnitude estimates: silicone and polyurethane gel 0.002,
TPE 0.001, pelite foam 0.05. The v0.1.x values (0.10–0.30) had no source.
Under the vapour model, 0.10 would pass about 50× more vapour through a
silicone liner than polymer permeation allows.

#### `ActivityProfile`
Defines activity schedule for simulation.

```python
@dataclass
class ActivityProfile:
    times_min: np.ndarray        # breakpoints [min]
    activities: np.ndarray       # level on [times_min[i], times_min[i+1])
    interpolation: str = "step"  # "step" (default) or "linear" (v0.1.x legacy)

    def activity_at(self, t_sec: float) -> float: ...
    def breakpoints_sec(self, t_start: float, t_end: float) -> list[float]: ...

    @classmethod
    def rest_walk_rest(cls, rest1_min=10, walk_min=10, rest2_min=15, interpolation="step"): ...
    @classmethod
    def continuous_walk(cls, duration_min=30, interpolation="step"): ...
    @classmethod
    def intermittent(cls, n_bouts=3, walk_min=5, rest_min=5, interpolation="step"): ...
    @classmethod
    def socket_doffing(cls, walk_min=10, doff_min=5, post_doff_min=10, interpolation="step"): ...
```

With `"step"`, activity is held constant between breakpoints (a walking bout is
a bout). `"linear"` reproduces v0.1.x results, where the rest-walk-rest arrays
produced a triangular ramp; do not use it for new work.

#### `SimulationResult`
Results from thermal simulation.

```python
@dataclass
class SimulationResult:
    time_sec: np.ndarray
    time_min: np.ndarray
    T_muscle: np.ndarray
    T_skin_intact: np.ndarray
    T_skin_localized: np.ndarray
    T_liner_intact: np.ndarray
    T_liner_localized: np.ndarray
    T_socket: np.ndarray
    M_film_intact: np.ndarray  # kg/m² moisture film on intact skin
    M_film_loc: np.ndarray     # kg/m² moisture film on localized skin
    activity: np.ndarray
    has_localized: bool
    subject_id: str = ""              # provenance (v0.2.0)
    condition: str = ""
    localized_fraction: float = 0.15  # α actually simulated; used by mean_skin/mean_liner
    perfusion_activity: np.ndarray | None = None  # lagged hyperemia state a_perf (v0.2.0)
    core_temperature_offset: np.ndarray | None = None  # exercise rise of core temperature δ, °C (P1.6)
    microclimate_rh_intact: np.ndarray | None = None  # skin-liner RH / saturation (P1.1)
    microclimate_rh_loc: np.ndarray | None = None
    sweat_produced_g: float | None = None   # sweat secreted over the run, both zones (P1.1)
    vapour_escaped_g: float | None = None   # vapour that left through liner/socket (P1.1)
    T_interface_intact: np.ndarray | None = None  # skin-liner interface = sensor reading (P1.3)
    T_interface_loc: np.ndarray | None = None
    initial_state: str = "uniform"          # start actually used (P1.3)
    doffed: np.ndarray | None = None        # True where the prosthesis is off (P1.4)

    def mean_skin(self) -> np.ndarray: ...
    def mean_liner(self) -> np.ndarray: ...
    def hotspot_diff(self) -> np.ndarray: ...
    def skin_liner_grad(self) -> np.ndarray: ...
```

### Functions

#### `simulate_subject()`
Run thermal simulation for a single subject.

```python
def simulate_subject(
    subject_id: str,
    condition: str,
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
    activity: ActivityProfile = DEFAULT_ACTIVITY,
    t_span: Tuple[float, float] = (0, 35*60),
    t_eval: Optional[np.ndarray] = None,
    initial_temp: float | None = None,
    has_localized: bool = True,
    initial_state: str | None = None,   # "steady_state" | "donning" | "uniform" (P1.3)
) -> SimulationResult: ...
```
The caller's `geometry` is not modified; the liner radius is set on a copy.

`initial_state` (v0.2.0 P1.3):
- `None` resolves to `"uniform"` when `initial_temp` is given and to `"steady_state"` otherwise.
- `"steady_state"`: equilibrium with the prosthesis on.
- `"donning"`: bare-limb equilibrium, with liner and socket at ambient.
- `"uniform"`: every node at `initial_temp`, default 32.5 (v0.1).

While doffed (P1.4), `T_interface_*` is the exposed skin-surface temperature.
`create_ode_system(..., doffed_fn=None)` accepts a callable `t -> bool` for the
topology; by default it is the half-open doffing window. `heat_terms` also
returns `T_interface_intact`, `T_interface_loc` and `doffed`.

Helpers: `bare_limb_steady_state(geometry, conductances, params, activity=0.0)` returns `(T_muscle, T_skin_intact, T_skin_loc)`, and `prosthesis_steady_state(...)` returns the steady state with the prosthesis on.

#### `compute_conductances()`
Compute thermal conductances and capacitances.

```python
def compute_conductances(
    geometry: Geometry,
    liner: LinerSpec,
    params: ThermalParameters,
) -> ThermalConductances: ...
```

### Classes

#### `ThermalSimulator`
High-level interface for running simulations.

```python
class ThermalSimulator:
    def __init__(
        self,
        activity: ActivityProfile = DEFAULT_ACTIVITY,
        t_span: Tuple[float, float] = (0, 35*60),
        t_eval: Optional[np.ndarray] = None,
        initial_temp: float | None = None,   # given -> uniform start (v0.1)
        has_localized: bool = True,
        show_progress: bool = True,
        rtol: float | None = None,      # override params.rtol when given
        atol: float | None = None,
        max_step: float | None = None,
        initial_state: str | None = None,   # see simulate_subject (P1.3)
    ): ...

    failures: list[tuple[str, str]]     # (subject_id, error) from the last cohort run

    def simulate(self, spec: SubjectSpec) -> SimulationResult: ...
    def simulate_cohort(self, specs, on_error="warn") -> List[SimulationResult]: ...
    def successful_specs(self, specs) -> List[SubjectSpec]: ...
    def results_to_dataframe(self, results, specs) -> pd.DataFrame: ...
```
`simulate_cohort` skips failing subjects (warning, recorded in `failures`) or
re-raises with `on_error="raise"`. Pair its results with
`successful_specs(specs)`. `results_to_dataframe` and
`FeatureExtractor.extract_batch` raise `ValueError` on a length or subject-id
mismatch instead of silently mislabelling rows.

#### `SubjectSpec`
Complete specification for a virtual subject.

```python
@dataclass
class SubjectSpec:
    subject_id: str
    condition: str
    geometry: Geometry
    liner: LinerSpec
    params: ThermalParameters
```

### Constants

#### `LINER_LIBRARY`
Dictionary of predefined liner materials.

```python
LINER_LIBRARY = {
    "silicone_standard": LinerSpec(...),
    "polyurethane_gel": LinerSpec(...),
    "tpe_cushion": LinerSpec(...),
    "pelite_foam_fabric": LinerSpec(...),
}
```

#### `MATERIAL_PROPERTIES`
Standard tissue/material thermal properties.

```python
MATERIAL_PROPERTIES = {
    "muscle": MaterialProperties(k=0.50, rho=1060, cp=3600),
    "skin": MaterialProperties(k=0.42, rho=1100, cp=3500),
    "socket": MaterialProperties(k=0.15, rho=1500, cp=1200),
    "blood": MaterialProperties(k=0.50, rho=1050, cp=3600),
}
```

#### `DEFAULT_ACTIVITY`
Standard rest-walk-rest protocol (0-10 rest, 10-20 walk, 20-35 rest).

### Presets (`amputee_thermal_model.core.presets`)

The code defaults (`Geometry()`, `ThermalParameters()`) are the calibrated v0.3.0 basis and are unchanged. The **sourced** preset is the headline model basis: every value the calibration had freed is taken from a source, and only the hyperaemia factor is fitted. See [model_formulation.md](model_formulation.md) §13.6.

```python
from amputee_thermal_model.core import sourced, sourced_geometry, sourced_parameters

geometry, params = sourced()                       # headline basis
params = sourced_parameters(t_ambient=10.0)        # overrides win
geometry = sourced_geometry(fat_area_mm2=3260.3)   # Sherk 2010 mean + 1 SD
```

| Function | Returns |
|---|---|
| `sourced_geometry(fat_area_mm2=1862.9, outer_radius_mm=45, skin_thickness_mm=2.5, **overrides)` | `Geometry` with Sherk's muscle-to-fat share inside the skin. The outer radius is fixed, so more fat means a smaller muscle core. |
| `sourced_parameters(**overrides)` | `ThermalParameters` with `perfusion_scale` 0.7, `q_basal_skin_vol` 1827, `arterial_cold_coeff` 0.15, `arterial_cold_tau_s` 1800, `hyperemia_factor` 8 (calibrated) |
| `sourced(**overrides)` | `(sourced_geometry(), sourced_parameters(**overrides))` |

`SOURCED_PROVENANCE` gives the source of each value. The session settings are not part of the preset: `t_ambient`, `rh`, `pre_ambient_c` (23 °C for the Mathur sessions in the sourced results), and the liner and socket in use.

---

## Subjects Module (`amputee_thermal_model.subjects`)

### `VirtualSubjectGenerator`
Generates virtual amputee subjects with realistic variability.

```python
class VirtualSubjectGenerator:
    def __init__(self, config=None, seed=None): ...
    
    def generate_subject(self, subject_id, condition, t_ambient=None, rh=None) -> SubjectSpec: ...
    def generate_cohort(self, n_per_condition=12, conditions=None, t_ambient=None, rh=None) -> List[SubjectSpec]: ...
    def generate_cohort_dataframe(self, subjects) -> pd.DataFrame: ...
```

### `SubjectGenerationConfig`
Configuration for subject generation.

```python
@dataclass
class SubjectGenerationConfig:
    length_mean: float = 0.14
    length_std: float = 0.015
    r_muscle_out_mean: float = 0.040
    # ... other geometry distributions
    liner_weights: Dict[str, float] = {...}
    # ... thermal parameter distributions
    pathology_priors: str = "v0.2"          # or "legacy"
    benign_loc_perfusion_sd: float = 0.25   # v0.2.0 P2.4; 0 = P1.2 priors exactly
```

`benign_loc_perfusion_sd` (v0.2.0 P2.4): lesion-free subjects (healthy, diabetic_vascular) get benign regional variation of local skin perfusion, N(1, sd), truncated to [0.5, 2.0] (`BENIGN_LOC_PERFUSION_BOUNDS`), so the healthy and early pre-ulcer priors overlap. Lesion classes are sampled exactly as in P1.2.

### `CONDITION_PARAMS`
Condition-specific parameter distributions.

```python
CONDITION_PARAMS = {
    "healthy": {...},
    "diabetic_vascular": {...},
    "pre_ulcer_hotspot": {...},
    "ulcer_wound": {...},
    "diabetic_pre_ulcer": {...},
    "diabetic_ulcer": {...},
}
```
Each entry maps a parameter to `(mean, std)`, sampled from a normal truncated to
`PARAM_BOUNDS`. The v0.2.0 priors (P1.2) are:

| Condition | perfusion_scale | loc_perfusion_scale | loc_gap_resistance (m²K/W) | loc_moisture_boost | k_skin_loc |
|---|---|---|---|---|---|
| healthy | 1.0 ± 0.3 | 1 | 0 | 1 | 0.42 ± 0.02 |
| diabetic_vascular | 0.5 ± 0.15 | 1 | 0 | 1 | 0.42 ± 0.02 |
| pre_ulcer_hotspot | 1.0 ± 0.3 | 3 ± 1 | 0 | 1 | 0.42 ± 0.02 |
| ulcer_wound | 0.8 ± 0.24 | 2 ± 0.5 | 0.03 ± 0.015 | 2 ± 0.5 | 0.30 ± 0.03 |
| diabetic_pre_ulcer | 0.5 ± 0.15 | 3 ± 1 | 0 | 1 | 0.42 ± 0.02 |
| diabetic_ulcer | 0.45 ± 0.135 | 2 ± 0.5 | 0.03 ± 0.015 | 2 ± 0.5 | 0.30 ± 0.03 |

`hotspot_heat_w` is 0 for every condition. The v0.1.x priors are available as
`CONDITION_PARAMS_LEGACY`, with `SubjectGenerationConfig(pathology_priors="legacy")`.

### Benchmark Profiles

```python
def get_benchmark(name: str) -> BenchmarkProfile: ...
def list_benchmarks() -> List[str]: ...
```

Available benchmarks:
- `mathur_10c_subject1`, `mathur_25c_subject1`, `mathur_10c_subject2`, `mathur_25c_subject2` (P2.1a): targets measured from the raw Strathclyde files (doi:10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8) by `scripts/derive_mathur_targets.py`; protocol 10 min rest, 10 min walk at 0.62 m/s, 15 min rest, 40 % RH (Mathur, Glesk & Buis 2016, doi:10.1109/jbhi.2014.2368774); targets `skin_rest_start`, `skin_pre_walk`, `skin_walk_end`, `skin_rest_end` at 0, 10, 20, 35 min
- `klute_2014_baseline`: Klute et al. 2014 (doi:10.1007/s11999-014-3741-4); 60 min rest, 30 min walk, 60 min rest at 23 °C

`BenchmarkProfile` fields added in v0.2.0:
- `activity: ActivityProfile`: the study's own protocol (default `rest_walk_rest()`).
- `target_times_min: dict[str, float]`: the time of each target temperature.
- `provenance: str`: where the targets come from, or a warning that they are unverified.
- `duration_min` (property): end of the protocol.
- `initial_state: str` (P1.3): `"uniform"` (default), `"steady_state"` or `"donning"`. Klute 2014 uses `donning` and the Mathur profiles use `steady_state`.

`simulate_benchmark` runs the profile's own protocol and duration.
`extract_key_temperatures(time_min, T_skin, target_times_min=None, activity=None)`
also returns `delta_walk` (first walking bout) and `delta_recovery` (end of that bout to the end of the run).

---

## Data Module (`amputee_thermal_model.data`)

### `DatasetGenerator`
Generates synthetic datasets by simulating cohorts across conditions.

```python
class DatasetGenerator:
    def __init__(self, config=None, seed=None): ...
    
    def generate(
        self,
        n_per_condition=None,
        ambient_temps=None,
        humidities=None,
        conditions=None,
        output_dir=None,
    ) -> Tuple[pd.DataFrame, pd.DataFrame]: ...
    
    def generate_compact_sensor_features(self, ts_df, feat_df) -> pd.DataFrame: ...
    def generate_all_feature_sets(self, feat_df) -> Dict[str, pd.DataFrame]: ...
```

### `DatasetConfig`
Configuration for dataset generation.

```python
@dataclass
class DatasetConfig:
    n_per_condition: int = 12
    conditions: List[str] = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]
    ambient_temps: List[float] = [10, 20, 25, 30]
    humidities: List[float] = [0.35, 0.60, 0.85]
    t_eval_points: int = 200
    activity_profile: str = "rest_walk_rest"
    output_dir: str = "./data"
    save_timeseries: bool = True
    save_features: bool = True
    feature_signal: str = "interface"         # v0.2.0 P2.4; "skin" = before P2.4
    sensor_model: SensorModel | None = None   # None = SensorModel() defaults
```

### `FeatureExtractor`
Extracts run-level features from simulation time-series.

```python
class FeatureExtractor:
    def __init__(
        self,
        walk_start_min=10.0,
        walk_end_min=20.0,
        recovery_end_min=35.0,
        smooth_window=5,
        signal="interface",      # v0.2.0 P2.4: "interface" or "skin"
        sensor_model=None,       # None = SensorModel(); SensorModel.ideal() = exact temperatures
        seed=0,                  # sensor errors are drawn per session from (seed, subject, ambient, RH)
        processing="standard",   # or "robust" (MA1): medians and Theil-Sen slopes on valid records
        skin_source="interface", # or "liner_socket" (LS1): sensors behind the skin_*/hotspot_* features
        liner_source="liner",    # or "liner_socket" (LS1): sensors behind the liner_* features
    ): ...
    
    def extract(self, result: SimulationResult, spec: SubjectSpec) -> RunFeatures: ...
    def extract_batch(self, results, specs) -> pd.DataFrame: ...
```

Since v0.2.0 P2.4, features are computed from measured channels. These are the skin-liner interface thermistors and the liner sensors, seen through the sensor model. The `skin_*` and `hotspot_*` feature names are kept but refer to the interface channels. `FeatureExtractor(signal="skin", sensor_model=SensorModel.ideal())` reproduces the features used before P2.4 exactly.

### `SensorModel` (`data.sensors`, v0.2.0 P2.4)

```python
@dataclass(frozen=True)
class SensorModel:
    white_sd: float = 0.05          # °C per sample
    offset_sd: float = 0.15         # °C per sensor and session
    drift_sd_c_per_h: float = 0.1   # °C/h per sensor and session
    resolution: float = 0.0625      # °C quantisation step
    overlap_min: float = 0.5        # fraction of the lesion seen by the localized sensor
    overlap_max: float = 1.0
    zeroing_window_min: float = 0.0     # pre-donning zeroing, min (0 = off; Z1);
                                        # does not remove the flux error (ST1)
    zeroing_rate_hz: float = 0.5
    zeroing_gradient_sd: float = 0.0    # °C between sensors on the bench
    flux_resistance_min: float = 0.0    # m²K/W, the sensor's own flux error (0, 0 = off; ST1)
    flux_resistance_max: float = 0.0
    # Motion artefacts and dropouts (MA1), all off by default; sizes are assumed
    spike_probability: float = 0.0      # per walking sample and channel
    spike_sd: float = 0.0               # °C
    lift_resistance: float = 0.0        # m²K/W added when fully lifted
    lift_persistent: bool = False       # stay lifted after walking
    loss_probability: float = 0.0       # per sample, all channels together
    gap_min: float = 0.0                # one gap in all channels during walking, min
    interface_failure: bool = False     # one interface sensor stops for good
    liner_socket_channels: bool = False # add liner_socket_intact and liner_socket_loc (LS1)
    @classmethod
    def ideal(cls) -> SensorModel: ...

def observe(result, model, rng=None, signal="interface", t_room=None, flux=None, walk_min=None) -> dict[str, np.ndarray]
# t_room: needed with zeroing; flux: with a flux error or lift-off;
# walk_min (onset, end): with artefacts or dropouts. Missing samples are NaN.
def interface_heat_flux(result, geometry, liner, params) -> dict[str, np.ndarray]   # W/m², skin to liner
# channels: interface_intact, interface_loc, liner_intact, liner_loc
def session_rng(seed, *keys) -> np.random.Generator   # independent of run order
```

The measured value is q(T + b + d·t_h + e), where b is the offset, d the drift, e the white noise and q the quantisation. The localized channels read o·T_loc + (1 − o)·T_intact, with the overlap o ~ U(overlap_min, overlap_max).

With a non-zero flux-resistance range, each interface channel also gains −R·q″(t) inside the quantiser, with R ~ U(min, max) per sensor and session. `FeatureExtractor` computes the flux itself. Values of R come from the patch model:

```python
from amputee_thermal_model.validation.sensor_patch import Sensor, SensorLayer, build_patch, effective_resistance

sensor = Sensor((SensorLayer(thickness=1e-3, k=0.4, rho_c=2e6),), footprint_m2=16e-6, width=4e-3)
r = effective_resistance(build_patch(liner), sensor, contact="K1")   # r.R_eff (m²K/W), r.S (K/W)
# solve_patch(..., contact="K2", lift_film=0.5e-3) sets the air film under a lifted sensor
```

For a film between liner and socket, over a skin lesion (LS1):

```python
from amputee_thermal_model.validation.liner_socket_patch import Lesion, film_contrast, film_resistance, make_film

film = make_film(diameter=0.02, substrate=SensorLayer(75e-6, 0.147, 1.63e6), silver=(5e-6, 50.0))
lesion = Lesion(size=0.03, k_skin=0.42, perfusion_scale=2.0, dressing=0.0)
film_contrast(build_patch(liner, muscle_depth=0.04), film, lesion)["contrast"]        # °C, lesion minus no lesion
film_resistance(build_patch(liner), film, gap=0.5e-3, side="socket")["R_eff"]         # m²K/W
```

The contrast of a lesion needs a deeper patch than a sensor's `R_eff`: from 20 to 30 mm of muscle it can still change by more than 10 %, from 40 to 50 mm by less than 1 %.

For a lesion strip on a resolved round cross-section (LC1):

```python
from amputee_thermal_model.validation.lesion_ring import build_ring, ring_contrast

ring = build_ring(geometry, liner, params, activity=0.0)     # steady state; the lesion is that of params
ring_contrast(ring)["minus_intact"]                          # °C at interface, liner, liner_mid, liner_socket
ring_contrast(ring, tissue="shared", outer="sectors")        # the lumped model's simplifications, one by one
```

### Feature Sets

```python
SENSOR_ONLY_FEATURES = [
    "t_ambient_c", "rh", "delta_total_c", "walk_ramp_c_per_min",
    "rec_slope_c_per_min", "mean_hotspot_diff_c", "hotspot_diff_walk_change",
    "mean_skin_liner_grad_c", "loc_skin_liner_diff_mean"
]

BASIC_SENSOR_FEATURES = [...]
EXTENDED_SENSOR_FEATURES = [...]
ALL_FEATURES = [...]

def get_feature_set(name: str) -> List[str]: ...
```

---

## ML Module (`amputee_thermal_model.ml`)

### `ModelConfig`
Configuration for ML models.

```python
@dataclass
class ModelConfig:
    model_type: str = "rf"  # "rf", "gb", "histgb"
    n_estimators: int = 300
    max_depth: Optional[int] = None
    min_samples_split: int = 5
    min_samples_leaf: int = 2
    max_features: str = "sqrt"
    random_state: int = 42
    n_splits: int = 6
    scale_features: bool = False
```

### `ThermalClassifier`
High-level interface for training and evaluating classifiers.

```python
class ThermalClassifier:
    def __init__(self, model_config: ModelConfig = None): ...
    
    def cross_validate(
        self,
        features_df: pd.DataFrame,
        feature_cols: List[str] = None,
        target_col: str = "condition",
        group_col: str = "subject_id",
        compute_permutation: bool = True,
    ) -> CVResults: ...
    
    def train_full(self, features_df, feature_cols=None): ...
    def predict(self, features_df, feature_cols=None) -> np.ndarray: ...
    def predict_proba(self, features_df, feature_cols=None) -> np.ndarray: ...
    def save(self, path: str): ...
    @classmethod
    def load(cls, path: str) -> "ThermalClassifier": ...
    def print_results(self): ...
    
    # Calibration
    def calibrate(
        self,
        features_df: pd.DataFrame,
        feature_cols: list[str] | None = None,
        method: str = "isotonic",
        cv: int = 3,
    ) -> "ThermalClassifier": ...
    
    # Conformal Prediction
    def compute_conformal_scores(
        self,
        features_df: pd.DataFrame,
        feature_cols: list[str] | None = None,
        calibration_fraction: float = 0.2,
        random_state: int = 42,
    ) -> np.ndarray: ...
    
    def get_conformal_threshold(self, alpha: float = 0.1) -> float: ...
    
    def predict(
        self,
        features_df: pd.DataFrame,
        feature_cols: list[str] | None = None,
        return_proba: bool = False,
        conformal_alpha: float | None = None,
    ) -> np.ndarray | tuple: ...
```

### `HierarchicalClassifier`
Two-stage hierarchical classifier.

```python
class HierarchicalClassifier:
    def __init__(
        self,
        stage1_config: ModelConfig,
        stage2a_config: ModelConfig,
        stage2b_config: ModelConfig,
        feature_cols: List[str],
    ): ...
    
    def fit(self, X, y, groups): ...
    def predict(self, X) -> np.ndarray: ...
    def cross_validate(self, X, y, groups) -> CVResults: ...
    def save(self, path: str): ...
    @classmethod
    def load(
        cls,
        path: str,
        stage1_config: ModelConfig,
        stage2a_config: ModelConfig,
        stage2b_config: ModelConfig,
        feature_cols: List[str],
    ) -> "HierarchicalClassifier": ...
```

### Evaluation Functions

```python
def compare_models(
    features_df,
    feature_cols,
    target_col="condition",
    group_col="subject_id",
    model_types=["rf", "gb", "histgb"],
) -> pd.DataFrame: ...

def domain_shift_test(
    features_df,
    feature_cols,
    target_col="condition",
    group_col="subject_id",
    shift_col="t_ambient_c",
    shift_values=None,
    model_config=None,
    exclude_test_subjects=True,   # v0.2.0 P2.4: subject + regime holdout
) -> pd.DataFrame: ...

def liner_generalization_test(
    features_df,
    feature_cols,
    target_col="condition",
    group_col="subject_id",
    model_config=None,
) -> pd.DataFrame: ...

def evaluate_predictions(y_true, y_pred, class_names=None) -> Dict: ...
```

`domain_shift_test` (v0.2.0 P2.4) holds out the regime **and** the test subjects by default. For each held-out value, subjects are split with GroupKFold. Each fold trains on the other subjects in the other regimes and tests on the fold's subjects in the held-out regime. `exclude_test_subjects=False` restores the regime-only holdout, in which the test subjects' other sessions are in the training set.

Leakage rules (v0.2.0 P2.4):
- Every fit goes through `ml.classifier.make_pipeline(config)`, so scaling is learned inside each training set.
- `ThermalClassifier.train_full` uses the same pipeline as cross-validation.
- `ThermalClassifier.calibrate` calibrates on subject-grouped folds.
- Conformal scores use a subject split.

```python
def print_confusion_matrix(cm, class_names): ...
```

### Plotting Functions

```python
def plot_feature_importances(feature_names, importances, top_n=15, save_path=None): ...
def plot_confusion_matrix_heatmap(cm, class_names, save_path=None, normalize=True): ...
def plot_roc_curves(y_true, y_score, class_names, save_path=None): ...
```

---

## Validation Module (`amputee_thermal_model.validation`)

### Check Functions

Renamed from `test_*` to `check_*` in v0.2.0 P1.5. The old names still resolve, with a `DeprecationWarning`.

```python
def run_all_validations() -> Dict[str, Any]: ...   # 11 checks, see VALIDATION_CHECK_NAMES

def check_solver_convergence() -> ValidationResult: ...           # RK45 vs tight RK45 / Radau / LSODA
def check_isolated_energy_conservation() -> ValidationResult: ... # non-uniform start, exact solution
def check_energy_budget() -> ValidationResult: ...                # all sources on, with doffing (P1.5)
def check_linear_network_analytic() -> ValidationResult: ...      # vs expm solution (P1.5)
def check_ambient_monotonicity() -> ValidationResult: ...
def check_rh_effect_on_evaporation() -> ValidationResult: ...
def check_thermal_resistance_slows_transients() -> ValidationResult: ...
def check_feature_table_integrity() -> ValidationResult: ...
def check_group_cv_beats_permutation() -> ValidationResult: ...
def check_unseen_climate_shift() -> ValidationResult: ...
def check_no_nan_inf_in_timeseries() -> ValidationResult: ...
```

### Calibration (`validation.calibration`, v0.2.0 P2.1)

```python
OBSERVATIONS: tuple[Observation, ...]   # study, key, value, sd, n, source, doi, sd_derivation
STUDY_CONDITIONS: dict                  # per study: t_ambient, rh, assumed fields
PARAMETER_BOUNDS: dict                  # physiological bounds for calibratable parameters
def predict(theta=None, studies=None, observations=OBSERVATIONS) -> list[dict]   # model, residual, z
def calibrate(param_names, train_studies=None, x0=None, bounds=None, observations=OBSERVATIONS)
    -> CalibrationResult   # values, std_error, correlation, at_bound, dof, chi2, reduced_chi2, condition_number
def leave_one_study_out(param_names, studies=None, observations=OBSERVATIONS) -> list[dict]
```

`fit_to_benchmark` additionally returns `n_observations`, `dof` and `at_bound`, and warns when `dof <= 0`. Report: `python scripts/calibration_report.py --json out.json`.

Study models accept `liner_k_scale` (P2.2), which multiplies the liner conductivity.

### Sensitivity Analysis (`validation.sensitivity`, v0.2.0 P2.2)

```python
Factor(name, low, high, source)          # uniform factor; ThermalParameters field or "liner_k_scale"
DEFAULT_FACTORS: tuple[Factor, ...]       # 13 factors with documented ranges
OUTPUTS: tuple[str, ...]                  # "study:key" for every calibration observation
def evaluate(theta: dict, outputs=OUTPUTS) -> np.ndarray
def run_morris(factors=DEFAULT_FACTORS, r=20, seed=0, func=evaluate) -> dict   # mu, mu_star, sigma (per full range)
def run_sobol(factors=DEFAULT_FACTORS, n=256, seed=0, func=evaluate, n_boot=200) -> dict
    # S1 (Saltelli 2010), ST (Jansen 1999), bootstrap 95 % CIs; n (k + 2) runs
def reach(Y, U, factors) -> list[dict]    # min / max of each output over the samples, argmax setting
```

Implemented with NumPy and `scipy.stats.qmc` (no SALib dependency); verified on the Ishigami function. Report: `python scripts/sensitivity_report.py --json out.json`.

### 1-D Reference Model (`validation.reference_fd`, v0.2.0 P2.3)

```python
FDGrid(muscle=16, skin=8, liner=10, socket=6, scale=1)   # cells per layer
def build_model(geometry, liner, params, grid=FDGrid()) -> FDModel     # cylinder only
def simulate_fd(geometry, liner, params, activity, t_span, t_eval,
                initial="steady_state" | "donning", grid=FDGrid()) -> FDResult
    # FDResult: time_min, T_interface, T_muscle/T_skin/T_liner/T_socket (layer means), profiles, r_centres
```

Same physics as `simulate_subject` (4-node, worn prosthesis), with the radial profile resolved. `core.solver.muscle_core_resistance(r, L, params, flow_multiplier)` gives the perfused-cylinder core resistance. Report: `python scripts/lumping_error_report.py --json out.json`.

### Analysis Functions (`validation.analysis`, v0.2.0 P1.5)

```python
def linear_network(conductances, liner, params, has_localized=True, activity=0.0)
    -> tuple[C, K, b]          # C dT/dt = -K T + b, assembled from the conductances
def analytic_linear_response(C, K, b, T0, times) -> np.ndarray   # exact expm solution
def network_time_constants(geometry=None, liner=None, params=None, ...) -> dict
def dimensionless_groups(geometry=None, liner=None, params=None, bout_s=600.0) -> dict
    # per layer: diffusion_time_s, fourier_bout, biot_layer, perfusion_number_*, perfusion_depth_*
```

### Benchmark Functions

```python
def run_benchmark_suite() -> pd.DataFrame: ...
def compare_to_benchmark(benchmark_name, params_override=None, initial_temp=None) -> BenchmarkComparison: ...
def fit_to_benchmark(
    benchmark_name,
    param_names,
    initial_guess,
    bounds,
    initial_temp=None,
) -> Dict[str, Any]: ...

# BenchmarkComparison now includes:
#   initial_temp_c
#   initial_condition_rmse_floor_c
#   rmse_excluding_initial_c
# BenchmarkProfile includes initial_temp_c (default 32.5) and initial_state
# (P1.3). Benchmarks are compared on T_interface_intact; initial_temp=... forces
# a uniform start. For non-uniform starts, initial_temp_c reports the simulated
# interface temperature at t0.
```

---

## CLI Commands

```bash
# Generate dataset
amputee-thermal generate [OPTIONS]

# Train classifier
amputee-thermal train [OPTIONS]

# Make predictions
amputee-thermal predict [OPTIONS]

# Validate domain shift
amputee-thermal validate-shift [OPTIONS]

# Validate liner generalization
amputee-thermal validate-liner [OPTIONS]

# Run all validation tests
amputee-thermal validate [OPTIONS]

# Blind prediction (docs/blind_prediction.md)
amputee-thermal blind freeze DESCRIPTION.json -o RECORD_DIR
amputee-thermal blind score RECORD_DIR MEASURED.csv -o REPORT_DIR

# Ready-made datasets
amputee-thermal catalog [NAME] [-o DIR]

# Start web server
amputee-thermal-web [OPTIONS]

# Quick test
amputee-thermal quick-test [OPTIONS]
```

---

## Web API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dataset generation page (forms, progress, preview, downloads) |
| `/health` | GET | Health check |
| `/api/liners` | GET | List liner materials |
| `/api/conditions` | GET | List pathology conditions |
| `/api/catalog` | GET | Ready-made datasets, with whether this model version has them cached |
| `/api/catalog/<name>` | POST | Open a ready-made dataset: a completed job if cached, else a build job |
| `/api/form` | GET | Spec defaults and limits, ledger status tags, sourced preset, caps |
| `/api/generate` | POST | Generate a dataset from a spec (async) |
| `/api/jobs/<job_id>` | GET | Job status and progress (0–100) |
| `/api/jobs/<job_id>/preview` | GET | Runs of a completed job; `?run=<index>` gives its interface, skin and liner temperatures |
| `/api/jobs/<job_id>/summary` | GET | Mean, SD and count of selected features per condition |
| `/api/simulate` | POST | Run single simulation |
| `/api/predict` | POST | Make prediction |
| `/api/calibrate` | POST | Calibrate a saved classifier's probabilities |
| `/api/conformal` | POST | Compute conformal prediction thresholds |
| `/api/feature_sets` | GET | List feature sets |
| `/api/download/<job_id>/<file_type>` | GET | Download generated files: `bundle` (zip), `timeseries`, `features`, `subjects`, `metadata`, or the `.parquet` forms |

The server listens on 127.0.0.1 only. Inputs are checked against JSON schemas (`data/spec.py`, `web/app.py`). Guardrails: at most 50 subjects per condition, 200 subjects and 2000 runs (subjects × temperatures × humidities) per dataset, a 120 min session, 500 time points, and two running jobs (further requests get 429).

- **Where files go.** Dataset jobs write to `data_<job_id>/` under `AMPUTEE_WEB_OUTPUT_ROOT` (default: the directory the server starts in).
- **Which files can be read.** `model_path` and `data_dir` (for `/api/predict`, `/api/calibrate` and `/api/conformal`) must be relative paths inside `AMPUTEE_WEB_FILE_ROOT` (same default). Absolute paths and paths that leave that tree are refused with 400. Model files are loaded with joblib (pickle), which can execute code, so the server must not load them from an arbitrary location.
- **Same dataset everywhere.** The browser, `POST /api/generate`, `amputee-thermal generate --spec` and `data.bundle.build_dataset` read the same spec through one function, so they give identical data for the same spec (tested in `tests/test_web_pages.py`).
- **Defaults.** `/api/simulate` uses the library defaults (`Geometry()`, `ThermalParameters()`) for any field not sent, so a simulation through the API equals one in Python with the same inputs.

### Dataset spec

A spec is a JSON object; every field is optional. `GET /api/form` returns the defaults, and every bundle stores its resolved spec in `metadata.json`.

| Field | Default | Meaning |
|---|---|---|
| `basis` | `"default"` | `"default"`: calibrated v0.3.0 code defaults. `"sourced"`: the sourced preset (`core.presets`) on every subject: Sherk composition at a 45 mm outer radius, 2.5 mm skin, dermis heat 1827 W/m³, hyperaemia 8, the A1 arterial cold response (inactive without a pre-session room), and the condition's sampled perfusion scale × 0.7. Length and socket thickness are still sampled |
| `n_per_condition`, `conditions`, `seed` | 12, the four standard conditions, 42 | Cohort. `diabetic_pre_ulcer` and `diabetic_ulcer` are also available |
| `ambient_temps`, `humidities` | [10, 20, 25, 30], [0.35, 0.60, 0.85] | Every subject runs in every combination |
| `activity` | `"rest_walk_rest"` | Or `"continuous_walk"`, `"intermittent"` (35 min sessions) |
| `activity_minutes` | null (10, 10, 15) | Rest, walk, rest minutes (each ≤ 60) for `rest_walk_rest`. The feature windows move with the phases; feature names keep their 10/20/35 min labels |
| `t_eval_points` | 200 | Time points per run (50–500) |
| `liners` | null (library mix 40/25/20/15 %) | A subset of the liner library, in equal shares |
| `length_mean_m`, `r_muscle_out_mean_m`, `skin_thickness_mean_m`, `socket_thickness_mean_m` | null (ledger `pop_mean`) | Population means, limited to the ledger's `pop_min`–`pop_max`. The sourced basis fixes the muscle radius and the skin thickness |
| `sensor` | realistic | `{"ideal": true}`, or any of `white_sd`, `offset_sd`, `drift_sd_c_per_h`, `resolution` |
| `export_parquet` | false | Also write Parquet files |

### Ready-made datasets

Three catalogue entries (`data/catalog.py`), each an ordinary spec on the sourced basis with a stated caveat: `condition_comparison` (four conditions, 20 and 25 °C), `liner_comparison` (four liners in equal random shares, 35 and 85 % humidity) and `cold_room_session` (10 °C; the model's post-walk cooling is about half Mathur's measured value, gap G2). The server builds each once into `catalog/<name>-v<version>-<spec hash>/` under `AMPUTEE_WEB_OUTPUT_ROOT` and reuses it; a new model version or a changed spec is built afresh. `amputee-thermal catalog` lists them and `amputee-thermal catalog NAME -o DIR` builds the same data from the command line.

A bundle (`dataset.zip`) holds `timeseries.csv`, `features.csv`, `subjects.csv` (every geometry, liner and thermal parameter of each subject), `metadata.json` (model version and commit, basis and preset with sources, seed, resolved spec, sensor and population models, code defaults, DOI, and the statement that the data are synthetic, from a model with the gaps in [limitations.md](limitations.md) §6) and `README.txt`. To reproduce a bundle:

```bash
amputee-thermal generate --spec metadata.json --output-dir again
```

---

## Example Usage

### Basic Simulation
```python
from amputee_thermal_model import (
    ThermalSimulator, SubjectSpec, Geometry, LINER_LIBRARY, ThermalParameters
)

# Create subject
geometry = Geometry(length=0.14, r_muscle_out=0.040)
liner = LINER_LIBRARY["silicone_standard"]
params = ThermalParameters(t_ambient=25.0, rh=0.5)

spec = SubjectSpec(
    subject_id="TEST_001",
    condition="healthy",
    geometry=geometry,
    liner=liner,
    params=params,
)

# Simulate
sim = ThermalSimulator()
result = sim.simulate(spec)

# Access results
print(f"Skin temp: {result.T_skin_intact[-1]:.1f}°C")
print(f"Hotspot diff: {result.hotspot_diff()[-1]:.2f}°C")
```

### Generate Dataset
```python
from amputee_thermal_model import generate_standard_dataset

ts_df, feat_df = generate_standard_dataset(
    n_per_condition=12,
    output_dir="./data",
    seed=42,
)
```

### Train Classifier
```python
from amputee_thermal_model import ThermalClassifier, ModelConfig, get_feature_set

features_df = pd.read_csv("./data/features_sensor_only.csv")
feature_cols = get_feature_set("sensor_only")

config = ModelConfig(model_type="rf", n_splits=6)
clf = ThermalClassifier(config)
results = clf.cross_validate(features_df, feature_cols)
clf.print_results()

clf.train_full(features_df, feature_cols)
clf.save("./models/my_model")
```

### Web API Usage
```bash
# Start server
amputee-thermal-web

# Generate dataset
curl -X POST http://localhost:5000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"n_per_condition": 12, "ambient_temps": [10,20,25,30]}'

# Check job
curl http://localhost:5000/api/jobs/<job_id>

# Simulate
curl -X POST http://localhost:5000/api/simulate \
  -H "Content-Type: application/json" \
  -d '{"subject_id": "TEST", "condition": "healthy", "t_ambient": 25}'
```
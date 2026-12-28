"""
Dataset generation and feature extraction.

Converts simulation time-series into run-level features for ML,
including basic summary features and trajectory/dynamic features.
"""

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter
from scipy.stats import theilslopes

from ..core.model import SimulationResult
from ..subjects.generator import SubjectSpec
from .sensors import CHANNELS, SensorModel, interface_heat_flux, observe, session_rng


@dataclass
class RunFeatures:
    """Feature set for a single simulation run."""

    # Identifiers
    subject_id: str
    condition: str
    t_ambient_c: float
    rh: float
    liner_type: str

    # Basic summary features (skin)
    skin_t0_c: float  # Initial skin temperature
    skin_pre_walk_10m_c: float  # Skin temp at walk onset (10 min)
    skin_max_c: float  # Peak skin temperature
    skin_end_c: float  # Final skin temperature
    delta_total_c: float  # Net change (end - start)
    post_walk_recovery_c: float  # Change during post-walk rest (20-35 min)

    # Liner-only features (no direct skin sensors)
    liner_t0_c: float  # Initial liner temperature
    liner_pre_walk_10m_c: float  # Liner temp at walk onset (10 min)
    liner_max_c: float  # Peak liner temperature
    liner_end_c: float  # Final liner temperature
    liner_delta_total_c: float  # Net liner change (end - start)
    liner_post_walk_recovery_c: float  # Liner change during recovery
    liner_walk_ramp_c_per_min: float  # Liner temp rise rate during walk
    liner_rec_slope_c_per_min: float  # Liner temp slope during recovery

    # Localized liner features
    liner_loc_t0_c: float  # Initial localized liner temp
    liner_loc_pre_walk_10m_c: float  # Localized liner at walk onset
    liner_loc_max_c: float  # Peak localized liner temp
    liner_loc_end_c: float  # Final localized liner temp
    liner_loc_delta_total_c: float  # Net localized liner change
    mean_liner_loc_diff_c: float  # Mean localized - intact liner diff
    max_liner_loc_diff_c: float  # Max localized - intact liner diff
    liner_loc_diff_10m_c: float  # Localized diff at walk onset
    liner_loc_diff_20m_c: float  # Localized diff at walk end
    liner_loc_diff_35m_c: float  # Localized diff at recovery end
    liner_loc_diff_walk_change: float  # Localized diff change during walk
    liner_loc_diff_rec_change: float  # Localized diff change during recovery

    # Hotspot features (skin)
    max_hotspot_diff_c: float  # Max localized - intact difference
    mean_hotspot_diff_c: float  # Mean localized - intact difference
    hotspot_diff_10m_c: float  # Hotspot diff at walk onset
    hotspot_diff_20m_c: float  # Hotspot diff at walk end
    hotspot_diff_35m_c: float  # Hotspot diff at recovery end
    hotspot_diff_walk_change: float  # Change during walk
    hotspot_diff_rec_change: float  # Change during recovery

    # Dynamic/trajectory features (skin)
    walk_ramp_c_per_min: float  # Skin temp rise rate during walk (10-20 min)
    rec_slope_c_per_min: float  # Skin temp slope during recovery (20-35 min)
    liner_lag_c: float  # Liner temp lag behind skin at walk end

    # Gradient features (skin-liner)
    mean_skin_liner_grad_c: float  # Mean skin-liner gradient (intact)
    skin_liner_grad_10m_c: float  # Gradient at walk onset
    skin_liner_grad_20m_c: float  # Gradient at walk end
    skin_liner_grad_35m_c: float  # Gradient at recovery end
    loc_skin_liner_diff_mean: float  # Localized skin-liner gradient

    # Muscle/socket temps
    muscle_mean_c: float
    socket_mean_c: float
    socket_end_c: float

    # Geometry (for sensor-only models, these may not be available)
    length_m: float
    r_muscle_out_m: float
    localized_fraction: float

    # Hidden params (for oracle models)
    perfusion_scale: float
    hotspot_heat_w: float
    loc_gap_resistance: float
    loc_moisture_boost: float
    loc_perfusion_scale: float = 1.0  # v0.2.0 P1.2: local inflammatory hyperemia


PROCESSINGS = ("standard", "robust")
SKIN_SOURCES = ("interface", "liner_socket")
LINER_SOURCES = ("liner", "liner_socket")
ROBUST_WINDOW = 5  # records, for the running median and the point values (MA1)


def fill_missing(t: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Missing (NaN) samples by linear interpolation in time; the ends are held."""
    valid = np.isfinite(y)
    if valid.all():
        return y
    if not valid.any():
        raise ValueError("a channel has no valid sample")
    return np.interp(t, t[valid], y[valid])


def running_median(y: np.ndarray, window: int = ROBUST_WINDOW) -> np.ndarray:
    """Centred running median over the valid records of each window (odd length).

    The window is cut at the ends. A missing record stays missing.
    """
    valid = np.isfinite(y)
    padded = np.pad(np.asarray(y, float), window // 2, constant_values=np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(padded, window)
    out = np.full(y.shape, np.nan)
    out[valid] = np.nanmedian(windows[valid], axis=1)
    return out


def point_value(y: np.ndarray, idx: int, window: int = ROBUST_WINDOW) -> float:
    """Median of the valid records among the ``window`` ending at ``idx``.

    Near the start the first ``window`` records are used. If none is valid, the
    nearest valid record is.
    """
    last = max(int(idx), window - 1)
    values = y[last - window + 1 : last + 1]
    values = values[np.isfinite(values)]
    if values.size:
        return float(np.median(values))
    valid = np.flatnonzero(np.isfinite(y))
    if not valid.size:
        raise ValueError("a channel has no valid sample")
    return float(y[valid[np.argmin(np.abs(valid - idx))]])


class FeatureExtractor:
    """Extracts run-level features from simulation time-series.

    v0.2.0 P2.4: features are computed from *measured* channels. By default
    these are the skin-liner interface temperatures (where a worn thermistor
    sits) seen through ``SensorModel()`` (offset, drift, white noise,
    quantisation, partial lesion overlap). Feature names keep their v0.1
    ``skin_*`` / ``hotspot_*`` spelling but then refer to the interface
    sensors. ``signal="skin", sensor_model=SensorModel.ideal()`` restores the
    exact skin-node features used before P2.4.

    Missing samples (roadmap 4.2 MA1) are filled in each channel by linear
    interpolation. ``processing="robust"`` computes the seven sensor features of
    ``SENSOR_ONLY_FEATURES`` with medians and Theil-Sen slopes on valid records
    instead; every other feature keeps the standard processing. See
    docs/hypotheses/MA1_motion_artefacts.md.

    ``skin_source`` and ``liner_source`` name the sensor pair that the ``skin_*``
    / ``hotspot_*`` and the ``liner_*`` features are computed from (roadmap 4.2
    LS1). ``"liner_socket"`` needs ``SensorModel(liner_socket_channels=True)``;
    the names of the features do not change. See
    docs/hypotheses/LS1_liner_socket_film.md.
    """

    def __init__(
        self,
        walk_start_min: float = 10.0,
        walk_end_min: float = 20.0,
        recovery_end_min: float = 35.0,
        smooth_window: int = 5,
        signal: str = "interface",
        sensor_model: SensorModel | None = None,
        seed: int = 0,
        processing: str = "standard",
        skin_source: str = "interface",
        liner_source: str = "liner",
    ):
        if signal not in ("interface", "skin"):
            raise ValueError(f"signal must be 'interface' or 'skin', got {signal!r}")
        if processing not in PROCESSINGS:
            raise ValueError(f"processing must be one of {PROCESSINGS}, got {processing!r}")
        if skin_source not in SKIN_SOURCES:
            raise ValueError(f"skin_source must be one of {SKIN_SOURCES}, got {skin_source!r}")
        if liner_source not in LINER_SOURCES:
            raise ValueError(f"liner_source must be one of {LINER_SOURCES}, got {liner_source!r}")
        if "liner_socket" in (skin_source, liner_source):
            if sensor_model is None or not sensor_model.liner_socket_channels:
                raise ValueError("the liner_socket source needs liner_socket_channels=True")
            if processing != "standard":
                raise ValueError("robust processing is not defined for the liner_socket source")
        self.processing = processing
        self.skin_source = skin_source
        self.liner_source = liner_source
        self.walk_start_min = walk_start_min
        self.walk_end_min = walk_end_min
        self.recovery_end_min = recovery_end_min
        self.smooth_window = smooth_window
        self.signal = signal
        self.sensor_model = SensorModel() if sensor_model is None else sensor_model
        self.seed = seed

    def _find_idx(self, time_min: np.ndarray, target_min: float) -> int:
        """Find index closest to target time."""
        return np.argmin(np.abs(time_min - target_min))

    def _smooth(self, signal: np.ndarray) -> np.ndarray:
        """Apply Savitzky-Golay smoothing."""
        if len(signal) < self.smooth_window:
            return signal
        return savgol_filter(signal, self.smooth_window, 2, mode="nearest")

    def _robust_features(self, t: np.ndarray, ch: dict[str, np.ndarray], standard: dict) -> dict:
        """The seven sensor features, robust processing (MA1).

        ``ch`` holds the readings with missing samples as NaN; ``standard`` gives
        the slopes to use when fewer than three records are valid.
        """
        skin, skin_loc = ch["interface_intact"], ch["interface_loc"]
        f = {name: running_median(ch[name]) for name in CHANNELS}

        def mean_difference(a: str, b: str) -> float:
            return float(np.mean(fill_missing(t, f[a] - f[b])))

        def slope(name: str, start: float, end: float) -> float:
            y = f["interface_intact"]
            m = (t >= start) & (t <= end) & np.isfinite(y)
            return float(theilslopes(y[m], t[m])[0]) if m.sum() >= 3 else standard[name]

        at = [self._find_idx(t, x) for x in (self.walk_start_min, self.walk_end_min)]
        i_end = self._find_idx(t, self.recovery_end_min)
        hotspot = skin_loc - skin
        return {
            "delta_total_c": point_value(skin, i_end) - point_value(skin, 0),
            "walk_ramp_c_per_min": slope(
                "walk_ramp_c_per_min", self.walk_start_min, self.walk_end_min
            ),
            "rec_slope_c_per_min": slope(
                "rec_slope_c_per_min", self.walk_end_min, self.recovery_end_min
            ),
            "mean_hotspot_diff_c": mean_difference("interface_loc", "interface_intact"),
            "hotspot_diff_walk_change": point_value(hotspot, at[1]) - point_value(hotspot, at[0]),
            "mean_skin_liner_grad_c": mean_difference("interface_intact", "liner_intact"),
            "loc_skin_liner_diff_mean": mean_difference("interface_loc", "liner_loc"),
        }

    def extract(self, result: SimulationResult, spec: SubjectSpec) -> RunFeatures:
        """Extract all features from a simulation result."""
        t = result.time_min
        rng = session_rng(self.seed, spec.subject_id, spec.params.t_ambient, spec.params.rh)
        flux = None
        if self.sensor_model.needs_flux:
            flux = interface_heat_flux(result, spec.geometry, spec.liner, spec.params)
        ch = observe(
            result,
            self.sensor_model,
            rng,
            self.signal,
            t_room=float(spec.params.t_ambient),
            flux=flux,
            walk_min=(self.walk_start_min, self.walk_end_min),
        )
        # Only the sensor model may lose samples: a NaN from the simulation itself
        # must stay visible in the features.
        filled = ch
        if self.sensor_model.has_artefacts:
            filled = {name: fill_missing(t, ch[name]) for name in CHANNELS}
        T_skin = filled[f"{self.skin_source}_intact"]
        T_skin_loc = filled[f"{self.skin_source}_loc"]
        T_liner = filled[f"{self.liner_source}_intact"]
        T_liner_loc = filled[f"{self.liner_source}_loc"]
        T_muscle = result.T_muscle
        T_socket = result.T_socket

        # Smooth signals for derivative estimation
        T_skin_s = self._smooth(T_skin)
        T_liner_s = self._smooth(T_liner)

        # Time indices
        idx_0 = 0
        idx_10 = self._find_idx(t, self.walk_start_min)
        idx_20 = self._find_idx(t, self.walk_end_min)
        idx_35 = self._find_idx(t, self.recovery_end_min)

        # Basic skin temperatures
        skin_t0 = T_skin[idx_0]
        skin_10 = T_skin[idx_10]
        skin_20 = T_skin[idx_20]
        skin_max = np.max(T_skin)
        skin_end = T_skin[idx_35]
        delta_total = skin_end - skin_t0
        post_walk_rec = skin_end - skin_20 if idx_20 < len(T_skin) else 0.0

        # Liner intact temperatures
        liner_t0 = T_liner[idx_0]
        liner_10 = T_liner[idx_10]
        liner_20 = T_liner[idx_20]
        liner_max = np.max(T_liner)
        liner_end = T_liner[idx_35]
        liner_delta_total = liner_end - liner_t0
        liner_post_walk_rec = liner_end - liner_20 if idx_20 < len(T_liner) else 0.0

        # Liner localized temperatures
        liner_loc_t0 = T_liner_loc[idx_0]
        liner_loc_10 = T_liner_loc[idx_10]
        liner_loc_max = np.max(T_liner_loc)
        liner_loc_end = T_liner_loc[idx_35]
        liner_loc_delta_total = liner_loc_end - liner_loc_t0

        # Liner localized - intact differences
        liner_loc_diff = T_liner_loc - T_liner
        mean_liner_loc_diff = np.mean(liner_loc_diff)
        max_liner_loc_diff = np.max(liner_loc_diff)
        liner_loc_diff_10 = liner_loc_diff[idx_10]
        liner_loc_diff_20 = liner_loc_diff[idx_20]
        liner_loc_diff_35 = liner_loc_diff[idx_35]
        liner_loc_diff_walk_change = liner_loc_diff_20 - liner_loc_diff_10
        liner_loc_diff_rec_change = liner_loc_diff_35 - liner_loc_diff_20

        # Hotspot differences (skin)
        hotspot_diff = T_skin_loc - T_skin
        max_hotspot_diff = np.max(hotspot_diff)
        mean_hotspot_diff = np.mean(hotspot_diff)
        hotspot_10 = hotspot_diff[idx_10]
        hotspot_20 = hotspot_diff[idx_20]
        hotspot_35 = hotspot_diff[idx_35]
        hotspot_walk_change = hotspot_20 - hotspot_10
        hotspot_rec_change = hotspot_35 - hotspot_20

        # Walk ramp rate (linear fit to 10-20 min) - skin
        walk_mask = (t >= self.walk_start_min) & (t <= self.walk_end_min)
        if np.sum(walk_mask) > 2:
            walk_t = t[walk_mask]
            walk_T = T_skin_s[walk_mask]
            walk_ramp = np.polyfit(walk_t, walk_T, 1)[0]  # °C/min
        else:
            walk_ramp = 0.0

        # Liner walk ramp rate
        if np.sum(walk_mask) > 2:
            walk_T_liner = T_liner_s[walk_mask]
            liner_walk_ramp = np.polyfit(walk_t, walk_T_liner, 1)[0]
        else:
            liner_walk_ramp = 0.0

        # Recovery slope (linear fit to 20-35 min) - skin
        rec_mask = (t >= self.walk_end_min) & (t <= self.recovery_end_min)
        if np.sum(rec_mask) > 2:
            rec_t = t[rec_mask]
            rec_T = T_skin_s[rec_mask]
            rec_slope = np.polyfit(rec_t, rec_T, 1)[0]
        else:
            rec_slope = 0.0

        # Liner recovery slope
        if np.sum(rec_mask) > 2:
            rec_T_liner = T_liner_s[rec_mask]
            liner_rec_slope = np.polyfit(rec_t, rec_T_liner, 1)[0]
        else:
            liner_rec_slope = 0.0

        # Liner lag (skin - liner at walk end)
        liner_lag = T_skin[idx_20] - T_liner[idx_20] if idx_20 < len(T_liner) else 0.0

        # Gradients (skin - liner)
        skin_liner_grad = T_skin - T_liner
        loc_skin_liner_grad = T_skin_loc - T_liner_loc
        mean_grad = np.mean(skin_liner_grad)
        grad_10 = skin_liner_grad[idx_10]
        grad_20 = skin_liner_grad[idx_20]
        grad_35 = skin_liner_grad[idx_35]
        loc_grad_mean = np.mean(loc_skin_liner_grad)

        features = RunFeatures(
            subject_id=spec.subject_id,
            condition=spec.condition,
            t_ambient_c=spec.params.t_ambient,
            rh=spec.params.rh,
            liner_type=spec.liner.name,
            skin_t0_c=skin_t0,
            skin_pre_walk_10m_c=skin_10,
            skin_max_c=skin_max,
            skin_end_c=skin_end,
            delta_total_c=delta_total,
            post_walk_recovery_c=post_walk_rec,
            # Liner-only features
            liner_t0_c=liner_t0,
            liner_pre_walk_10m_c=liner_10,
            liner_max_c=liner_max,
            liner_end_c=liner_end,
            liner_delta_total_c=liner_delta_total,
            liner_post_walk_recovery_c=liner_post_walk_rec,
            liner_walk_ramp_c_per_min=liner_walk_ramp,
            liner_rec_slope_c_per_min=liner_rec_slope,
            # Localized liner features
            liner_loc_t0_c=liner_loc_t0,
            liner_loc_pre_walk_10m_c=liner_loc_10,
            liner_loc_max_c=liner_loc_max,
            liner_loc_end_c=liner_loc_end,
            liner_loc_delta_total_c=liner_loc_delta_total,
            mean_liner_loc_diff_c=mean_liner_loc_diff,
            max_liner_loc_diff_c=max_liner_loc_diff,
            liner_loc_diff_10m_c=liner_loc_diff_10,
            liner_loc_diff_20m_c=liner_loc_diff_20,
            liner_loc_diff_35m_c=liner_loc_diff_35,
            liner_loc_diff_walk_change=liner_loc_diff_walk_change,
            liner_loc_diff_rec_change=liner_loc_diff_rec_change,
            # Hotspot features (skin)
            max_hotspot_diff_c=max_hotspot_diff,
            mean_hotspot_diff_c=mean_hotspot_diff,
            hotspot_diff_10m_c=hotspot_10,
            hotspot_diff_20m_c=hotspot_20,
            hotspot_diff_35m_c=hotspot_35,
            hotspot_diff_walk_change=hotspot_walk_change,
            hotspot_diff_rec_change=hotspot_rec_change,
            # Dynamic/trajectory features (skin)
            walk_ramp_c_per_min=walk_ramp,
            rec_slope_c_per_min=rec_slope,
            liner_lag_c=liner_lag,
            # Gradient features (skin-liner)
            mean_skin_liner_grad_c=mean_grad,
            skin_liner_grad_10m_c=grad_10,
            skin_liner_grad_20m_c=grad_20,
            skin_liner_grad_35m_c=grad_35,
            loc_skin_liner_diff_mean=loc_grad_mean,
            # Muscle/socket temps
            muscle_mean_c=np.mean(T_muscle),
            socket_mean_c=np.mean(T_socket),
            socket_end_c=T_socket[idx_35],
            # Geometry
            length_m=spec.geometry.length,
            r_muscle_out_m=spec.geometry.r_muscle_out,
            localized_fraction=spec.params.localized_fraction,
            # Hidden params
            perfusion_scale=spec.params.perfusion_scale,
            hotspot_heat_w=spec.params.hotspot_heat_w,
            loc_gap_resistance=spec.params.loc_gap_resistance,
            loc_moisture_boost=spec.params.loc_moisture_boost,
            loc_perfusion_scale=spec.params.loc_perfusion_scale,
        )
        if self.processing == "robust":
            standard = {"walk_ramp_c_per_min": walk_ramp, "rec_slope_c_per_min": rec_slope}
            features = replace(features, **self._robust_features(t, ch, standard))
        return features

    def extract_batch(
        self,
        results: list[SimulationResult],
        specs: list[SubjectSpec],
    ) -> pd.DataFrame:
        """Extract features for a batch of simulations.

        ``results`` and ``specs`` must be aligned one-to-one; a mismatch raises
        ``ValueError`` rather than silently mislabelling rows.
        """
        if len(results) != len(specs):
            raise ValueError(f"results ({len(results)}) and specs ({len(specs)}) differ in length")
        features = []
        for result, spec in zip(results, specs, strict=True):
            if result.subject_id and result.subject_id != spec.subject_id:
                raise ValueError(
                    f"result for {result.subject_id!r} paired with spec {spec.subject_id!r}"
                )
            features.append(self.extract(result, spec))
        return pd.DataFrame([f.__dict__ for f in features])


# Feature column groups for different model types
SENSOR_ONLY_FEATURES = [
    "t_ambient_c",
    "rh",
    "delta_total_c",
    "walk_ramp_c_per_min",
    "rec_slope_c_per_min",
    "mean_hotspot_diff_c",
    "hotspot_diff_walk_change",
    "mean_skin_liner_grad_c",
    "loc_skin_liner_diff_mean",
]

BASIC_SENSOR_FEATURES = [
    "t_ambient_c",
    "rh",
    "skin_t0_c",
    "skin_pre_walk_10m_c",
    "skin_max_c",
    "skin_end_c",
    "delta_total_c",
    "post_walk_recovery_c",
    "max_hotspot_diff_c",
    "mean_skin_liner_grad_c",
]

EXTENDED_SENSOR_FEATURES = BASIC_SENSOR_FEATURES + [
    "walk_ramp_c_per_min",
    "rec_slope_c_per_min",
    "mean_hotspot_diff_c",
    "hotspot_diff_walk_change",
    "hotspot_diff_rec_change",
    "skin_liner_grad_10m_c",
    "skin_liner_grad_20m_c",
    "skin_liner_grad_35m_c",
    "hotspot_diff_10m_c",
    "hotspot_diff_20m_c",
    "hotspot_diff_35m_c",
    "loc_skin_liner_diff_mean",
    "liner_lag_c",
]

ALL_FEATURES = EXTENDED_SENSOR_FEATURES + [
    "length_m",
    "r_muscle_out_m",
    "localized_fraction",
    "perfusion_scale",
    "hotspot_heat_w",
    "loc_gap_resistance",
    "loc_moisture_boost",
    "loc_perfusion_scale",
]

HIDDEN_PARAMS = [
    "perfusion_scale",
    "hotspot_heat_w",
    "loc_gap_resistance",
    "loc_moisture_boost",
    "loc_perfusion_scale",
]


# Liner-only feature set (no direct skin sensors — for smart-socket hardware)
LINER_ONLY_FEATURES = [
    "t_ambient_c",
    "rh",
    "liner_delta_total_c",
    "liner_walk_ramp_c_per_min",
    "liner_rec_slope_c_per_min",
    "mean_liner_loc_diff_c",
    "liner_loc_diff_walk_change",
    "liner_loc_t0_c",
    "liner_loc_pre_walk_10m_c",
    "liner_loc_max_c",
    "liner_loc_end_c",
]


def get_feature_set(name: str) -> list[str]:
    """Get predefined feature set by name."""
    sets = {
        "sensor_only": SENSOR_ONLY_FEATURES,
        "liner_only": LINER_ONLY_FEATURES,
        "basic_sensor": BASIC_SENSOR_FEATURES,
        "extended_sensor": EXTENDED_SENSOR_FEATURES,
        "all": ALL_FEATURES,
    }
    if name not in sets:
        raise ValueError(f"Unknown feature set: {name}. Available: {list(sets.keys())}")
    return sets[name]

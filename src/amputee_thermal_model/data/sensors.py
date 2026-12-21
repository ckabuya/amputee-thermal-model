"""
Sensor observation model (v0.2.0 P2.4).

Turns the simulated temperatures into what a worn thermistor array would
record, so that the ML benchmark cannot exploit information a real sensor does
not have.

Channels
--------
- ``interface_intact`` / ``interface_loc``: thermistors between the skin and
  the liner. They read the skin-liner interface temperature (the solver's
  ``T_interface_*``, which includes the contact gap and the latent heat sink),
  not the skin node.
- ``liner_intact`` / ``liner_loc``: sensors embedded in the liner (the liner
  node temperature), for liner-only hardware.

Error model per channel, per session
------------------------------------
measured(t) = q( T(t) + b + d * t_h + e(t) )

- ``b ~ N(0, offset_sd)``: calibration offset of the thermistor.
- ``d ~ N(0, drift_sd_c_per_h)``: linear drift over the session (t_h in hours).
- ``e ~ N(0, white_sd)``: white noise for each sample.
- ``q``: quantisation to ``resolution`` (e.g. 0.0625 °C for a 12-bit digital
  sensor).

Partial lesion overlap: the localized sensor does not sit exactly on the
lesion. It reads ``o * T_loc + (1 - o) * T_intact`` with ``o ~ U(overlap_min,
overlap_max)``, drawn once per session.

``SensorModel.ideal()`` (no error, full overlap) reproduces exact simulated
temperatures.

Pre-donning zeroing (opt-in, roadmap 4.2 Z1)
--------------------------------------------
With ``zeroing_window_min > 0`` the four sensors first rest together at room
temperature for that many minutes, sampled at ``zeroing_rate_hz``:
``r_i = q(T_room + g_i + b_i + e)``, with ``g_i ~ N(0, zeroing_gradient_sd)``
the departure of sensor i from a common temperature. Each session channel is
then corrected by ``mean(r_i) - mean_j mean(r_j)`` (relative zeroing, no
reference thermometer). The common offset remains; it cancels in features that
are differences or slopes. The zeroing draws come after every other draw of
the session, so the settings without zeroing are unchanged.

The defaults are ASSUMED values for wearable thermistor arrays. The ranges and
their reasoning are in docs/changes/v0.2.0_physics_revision.md#p24.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np

CHANNELS = ("interface_intact", "interface_loc", "liner_intact", "liner_loc")


@dataclass(frozen=True)
class SensorModel:
    """Error model applied to every sensor channel."""

    white_sd: float = 0.05  # °C, per sample
    offset_sd: float = 0.15  # °C, per sensor and session
    drift_sd_c_per_h: float = 0.1  # °C/h, per sensor and session
    resolution: float = 0.0625  # °C, quantisation step (0 = none)
    overlap_min: float = 0.5  # fraction of the lesion seen by the localized sensor
    overlap_max: float = 1.0
    zeroing_window_min: float = 0.0  # pre-donning zeroing window (0 = off)
    zeroing_rate_hz: float = 0.5  # sample rate during the zeroing window
    zeroing_gradient_sd: float = 0.0  # °C, sensor-to-sensor departure on the bench

    def __post_init__(self):
        for name in (
            "white_sd",
            "offset_sd",
            "drift_sd_c_per_h",
            "resolution",
            "zeroing_window_min",
            "zeroing_gradient_sd",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0")
        if not 0.0 <= self.overlap_min <= self.overlap_max <= 1.0:
            raise ValueError("need 0 <= overlap_min <= overlap_max <= 1")
        if self.zeroing_rate_hz <= 0:
            raise ValueError("zeroing_rate_hz must be > 0")
        if self.zeroing_window_min > 0 and self.zeroing_samples < 1:
            raise ValueError("zeroing window too short for one sample")

    @property
    def zeroing_samples(self) -> int:
        """Number of samples in the zeroing window."""
        return int(round(self.zeroing_window_min * 60.0 * self.zeroing_rate_hz))

    @classmethod
    def ideal(cls) -> SensorModel:
        """Perfect sensors exactly on the lesion (behaviour before P2.4)."""
        return cls(0.0, 0.0, 0.0, 0.0, 1.0, 1.0)

    @property
    def is_ideal(self) -> bool:
        return self == SensorModel.ideal()


def _key(k) -> str:
    """Text of one key; numbers are written as floats, so 20 and 20.0 agree (#83)."""
    if isinstance(k, (bool, np.bool_)):
        return str(k)
    if isinstance(k, (int, float, np.integer, np.floating)):
        return str(float(k))
    return str(k)


def session_rng(seed: int, *keys) -> np.random.Generator:
    """Reproducible generator for one session, independent of run order.

    Numeric keys are written as floats before hashing, so ``20`` and ``20.0``
    give the same generator. Float keys hash as before, so every dataset made
    with float temperatures (the cohort, the web app and dataset specs) is
    unchanged; only integer keys draw differently from v0.4.0 (#83).
    """
    tag = zlib.crc32("|".join(_key(k) for k in keys).encode())
    return np.random.default_rng([int(seed), tag])


def _source_arrays(result, signal: str) -> dict[str, np.ndarray]:
    if signal == "interface":
        if result.T_interface_intact is None or result.T_interface_loc is None:
            raise ValueError("result has no interface temperatures")
        a, b = result.T_interface_intact, result.T_interface_loc
    elif signal == "skin":
        a, b = result.T_skin_intact, result.T_skin_localized
    else:
        raise ValueError(f"signal must be 'interface' or 'skin', got {signal!r}")
    return {
        "interface_intact": np.asarray(a, float),
        "interface_loc": np.asarray(b, float),
        "liner_intact": np.asarray(result.T_liner_intact, float),
        "liner_loc": np.asarray(result.T_liner_localized, float),
    }


def observe(
    result,
    model: SensorModel,
    rng: np.random.Generator | None = None,
    signal: str = "interface",
    t_room: float | None = None,
) -> dict[str, np.ndarray]:
    """Return the measured channels for one simulated session.

    ``signal="skin"`` reads the skin node instead of the interface (the
    behaviour before P2.4) for the two skin-side channels. ``t_room`` (°C) is
    the bench temperature of the pre-donning zeroing window; it is required
    only when the model zeroes.
    """
    true = _source_arrays(result, signal)
    if model.is_ideal:
        return {k: v.copy() for k, v in true.items()}
    if rng is None:
        raise ValueError("a random generator is needed for a non-ideal sensor model")

    overlap = rng.uniform(model.overlap_min, model.overlap_max)
    true["interface_loc"] = (
        overlap * true["interface_loc"] + (1 - overlap) * true["interface_intact"]
    )
    true["liner_loc"] = overlap * true["liner_loc"] + (1 - overlap) * true["liner_intact"]

    t_h = (np.asarray(result.time_min, float) - float(result.time_min[0])) / 60.0
    out = {}
    offsets = {}
    for name in CHANNELS:
        b = rng.normal(0.0, model.offset_sd)
        offsets[name] = b
        y = (
            true[name]
            + b
            + rng.normal(0.0, model.drift_sd_c_per_h) * t_h
            + rng.normal(0.0, model.white_sd, size=t_h.shape)
        )
        out[name] = _quantise(y, model.resolution)
    out["_overlap"] = np.array(overlap)
    if model.zeroing_window_min > 0:
        if t_room is None:
            raise ValueError("t_room is needed for pre-donning zeroing")
        b_hat = zeroing_estimates(offsets, model, rng, float(t_room))
        for name in CHANNELS:
            out[name] = out[name] - b_hat[name]
        out["_zeroing_estimate"] = np.array([b_hat[n] for n in CHANNELS])
    return out


def _quantise(y, resolution: float):
    if resolution > 0:
        return np.round(np.asarray(y) / resolution) * resolution
    return y


def zeroing_estimates(
    offsets: dict[str, float],
    model: SensorModel,
    rng: np.random.Generator,
    t_room: float,
) -> dict[str, float]:
    """Relative offset estimates from a pre-donning zeroing window.

    Returns ``mean(r_i) - mean_j mean(r_j)`` for each channel, where ``r_i`` are
    the window readings of sensor i (see the module docstring).
    """
    n = model.zeroing_samples
    means = {}
    for name in CHANNELS:
        g = rng.normal(0.0, model.zeroing_gradient_sd)
        r = t_room + g + offsets[name] + rng.normal(0.0, model.white_sd, size=n)
        means[name] = float(np.mean(_quantise(r, model.resolution)))
    common = float(np.mean(list(means.values())))
    return {name: means[name] - common for name in CHANNELS}

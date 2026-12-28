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
- ``liner_socket_intact`` / ``liner_socket_loc`` (opt-in, below): sensors
  between the liner and the socket (the solver's ``T_liner_socket_*``).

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

Flux error (opt-in, roadmap 4.2 ST1)
------------------------------------
A sensor at the skin-liner interface has its own thermal resistance, so it
misreads in proportion to the heat flux through it. With a non-zero range
``flux_resistance_min``..``flux_resistance_max`` (m²K/W), each interface channel
gains ``-R_i * q''_i(t)`` before quantisation. ``R_i ~ U(min, max)`` is drawn
once per sensor and session, and ``q''`` is the skin-to-liner heat flux
(``interface_heat_flux``; the localized sensor sees the overlap-weighted mix).
The flux is zero on an isothermal bench, so zeroing cannot remove this error.
The draws come after every other draw, zeroing included. Values of R come from
``validation.sensor_patch``; see docs/hypotheses/ST1_sensor_thermal_effect.md.

Motion artefacts and dropouts (opt-in, roadmap 4.2 MA1)
-------------------------------------------------------
Walking samples are those after the one nearest walk onset, up to and including
the one nearest walk end. Four kinds of error, all off by default:

- *Spikes*: each walking sample of each channel is hit with
  ``spike_probability``; a hit adds ``N(0, spike_sd)``.
- *Lift-off*: an interface sensor is off the skin for a fraction
  ``d_i ~ U(0, 1)`` of the time, which adds ``-lift_resistance * d_i * q''_i(t)``
  while walking, or until the session ends with ``lift_persistent``.
- *Missing samples*: every sample is lost with ``loss_probability``, for all
  channels together; and all channels are lost for ``gap_min`` minutes, starting
  at a random time that keeps the gap within walking.
- *Failure* (``interface_failure``): one interface sensor, chosen at random,
  gives no data from a time drawn between walk onset and the session end.

Spikes and lift-off are added before quantisation; missing samples are NaN. The
draws come after every other draw. If any artefact is on, the draws of all four
kinds are made, so settings that differ only in their artefacts share the same
noise. All sizes are ASSUMED; see docs/hypotheses/MA1_motion_artefacts.md.

Liner-socket channels (opt-in, roadmap 4.2 LS1)
-----------------------------------------------
``liner_socket_channels=True`` adds the two liner-socket channels, with the same
error model and the same lesion overlap. Their draws come after every other draw,
and they are zeroed as a group of their own, so the four channels above do not
change. Not combined with motion artefacts, whose effect here is not defined.
See docs/hypotheses/LS1_liner_socket_film.md.

The defaults are ASSUMED values for wearable thermistor arrays. The ranges and
their reasoning are in docs/changes/v0.2.0_physics_revision.md#p24.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np

from ..core.solver import compute_conductances

CHANNELS = ("interface_intact", "interface_loc", "liner_intact", "liner_loc")
LINER_SOCKET_CHANNELS = ("liner_socket_intact", "liner_socket_loc")
FLUX_CHANNELS = ("interface_intact", "interface_loc")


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
    flux_resistance_min: float = 0.0  # m²K/W, range of the sensor's own flux error
    flux_resistance_max: float = 0.0  # (both 0 = off; may be negative)
    spike_probability: float = 0.0  # per walking sample and channel (0 = off)
    spike_sd: float = 0.0  # °C, size of a motion spike
    lift_resistance: float = 0.0  # m²K/W added when fully lifted (0 = off)
    lift_persistent: bool = False  # stay lifted after walking
    loss_probability: float = 0.0  # per sample, all channels together (0 = off)
    gap_min: float = 0.0  # one gap in all channels during walking (0 = off)
    interface_failure: bool = False  # one interface sensor stops for good
    liner_socket_channels: bool = False  # add the two liner-socket channels (LS1)

    def __post_init__(self):
        for name in (
            "white_sd",
            "offset_sd",
            "drift_sd_c_per_h",
            "resolution",
            "zeroing_window_min",
            "zeroing_gradient_sd",
            "spike_sd",
            "lift_resistance",
            "gap_min",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be >= 0")
        if not 0.0 <= self.overlap_min <= self.overlap_max <= 1.0:
            raise ValueError("need 0 <= overlap_min <= overlap_max <= 1")
        if self.zeroing_rate_hz <= 0:
            raise ValueError("zeroing_rate_hz must be > 0")
        if self.zeroing_window_min > 0 and self.zeroing_samples < 1:
            raise ValueError("zeroing window too short for one sample")
        lo, hi = self.flux_resistance_min, self.flux_resistance_max
        if not (np.isfinite(lo) and np.isfinite(hi) and lo <= hi):
            raise ValueError("need finite flux_resistance_min <= flux_resistance_max")
        if not np.isfinite([self.spike_sd, self.lift_resistance, self.gap_min]).all():
            raise ValueError("artefact sizes must be finite")
        if not 0.0 <= self.spike_probability <= 1.0:
            raise ValueError("need 0 <= spike_probability <= 1")
        if (self.spike_probability > 0) != (self.spike_sd > 0):
            raise ValueError("spike_probability and spike_sd must be set together")
        if not 0.0 <= self.loss_probability < 1.0:
            raise ValueError("need 0 <= loss_probability < 1")
        if self.liner_socket_channels and self.has_artefacts:
            raise ValueError("motion artefacts are not defined for the liner-socket channels")

    @property
    def has_flux_error(self) -> bool:
        """Whether the sensor's own thermal effect is on (ST1)."""
        return self.flux_resistance_min != 0.0 or self.flux_resistance_max != 0.0

    @property
    def has_artefacts(self) -> bool:
        """Whether any motion artefact or dropout is on (MA1)."""
        return (
            self.spike_probability > 0
            or self.lift_resistance > 0
            or self.loss_probability > 0
            or self.gap_min > 0
            or self.interface_failure
        )

    @property
    def needs_flux(self) -> bool:
        """Whether ``observe`` needs the interface heat flux."""
        return self.has_flux_error or self.lift_resistance > 0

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


def _source_arrays(result, signal: str, liner_socket: bool = False) -> dict[str, np.ndarray]:
    if signal == "interface":
        if result.T_interface_intact is None or result.T_interface_loc is None:
            raise ValueError("result has no interface temperatures")
        a, b = result.T_interface_intact, result.T_interface_loc
    elif signal == "skin":
        a, b = result.T_skin_intact, result.T_skin_localized
    else:
        raise ValueError(f"signal must be 'interface' or 'skin', got {signal!r}")
    out = {
        "interface_intact": np.asarray(a, float),
        "interface_loc": np.asarray(b, float),
        "liner_intact": np.asarray(result.T_liner_intact, float),
        "liner_loc": np.asarray(result.T_liner_localized, float),
    }
    if liner_socket:
        if result.T_liner_socket_intact is None or result.T_liner_socket_loc is None:
            raise ValueError("result has no liner-socket temperatures")
        out["liner_socket_intact"] = np.asarray(result.T_liner_socket_intact, float)
        out["liner_socket_loc"] = np.asarray(result.T_liner_socket_loc, float)
    return out


def interface_heat_flux(result, geometry, liner, params) -> dict[str, np.ndarray]:
    """Skin-to-liner heat flux (W/m² of skin, positive outward) at both sites.

    The interface-to-liner temperature difference over the network resistance
    between them: the inner half of the liner, plus the ulcer dressing at the
    localized site. Pass the geometry, liner and parameters of the simulation.
    """
    if result.T_interface_intact is None or result.T_interface_loc is None:
        raise ValueError("result has no interface temperatures")
    doffed = getattr(result, "doffed", None)
    if doffed is not None and np.any(doffed):
        raise ValueError("the interface heat flux is not defined while the socket is doffed")
    c = compute_conductances(geometry.with_liner(liner), liner, params)
    alpha = min(max(params.localized_fraction, 1e-12), 1 - 1e-12)
    area = c.A_skin_intact + c.A_skin_loc
    r_intact = c.R_liner_in_intact * (1 - alpha) * area
    # Without a localized zone both sites are the same, and there is no dressing.
    dressing = c.R_dressing_loc if result.has_localized else 0.0
    r_loc = (c.R_liner_in_loc + dressing) * alpha * area
    return {
        "interface_intact": (np.asarray(result.T_interface_intact) - result.T_liner_intact)
        / r_intact,
        "interface_loc": (np.asarray(result.T_interface_loc) - result.T_liner_localized) / r_loc,
    }


def observe(
    result,
    model: SensorModel,
    rng: np.random.Generator | None = None,
    signal: str = "interface",
    t_room: float | None = None,
    flux: dict[str, np.ndarray] | None = None,
    walk_min: tuple[float, float] | None = None,
) -> dict[str, np.ndarray]:
    """Return the measured channels for one simulated session.

    ``signal="skin"`` reads the skin node instead of the interface (the
    behaviour before P2.4) for the two skin-side channels. ``t_room`` (°C) is
    the bench temperature of the pre-donning zeroing window; it is required
    only when the model zeroes. ``flux`` (from ``interface_heat_flux``) is
    required only when the model has a flux error or lift-off. ``walk_min``
    (walk onset and end, minutes) is required only when the model has motion
    artefacts or dropouts; missing samples are then returned as NaN.
    """
    true = _source_arrays(result, signal, model.liner_socket_channels)
    if model.is_ideal:
        return {k: v.copy() for k, v in true.items()}
    if rng is None:
        raise ValueError("a random generator is needed for a non-ideal sensor model")
    if model.needs_flux:
        if flux is None:
            raise ValueError("flux is needed for the sensor's flux error and for lift-off")
        if signal != "interface":
            raise ValueError("flux error and lift-off apply to interface sensors only")
    if model.has_artefacts and walk_min is None:
        raise ValueError("walk_min is needed for motion artefacts and dropouts")

    overlap = rng.uniform(model.overlap_min, model.overlap_max)
    true["interface_loc"] = (
        overlap * true["interface_loc"] + (1 - overlap) * true["interface_intact"]
    )
    true["liner_loc"] = overlap * true["liner_loc"] + (1 - overlap) * true["liner_intact"]
    if model.liner_socket_channels:
        true["liner_socket_loc"] = (
            overlap * true["liner_socket_loc"] + (1 - overlap) * true["liner_socket_intact"]
        )

    t_h = (np.asarray(result.time_min, float) - float(result.time_min[0])) / 60.0
    analogue = {}
    offsets = {}

    def read(names):
        for name in names:
            b = rng.normal(0.0, model.offset_sd)
            offsets[name] = b
            analogue[name] = (
                true[name]
                + b
                + rng.normal(0.0, model.drift_sd_c_per_h) * t_h
                + rng.normal(0.0, model.white_sd, size=t_h.shape)
            )

    read(CHANNELS)
    b_hat = None
    if model.zeroing_window_min > 0:
        if t_room is None:
            raise ValueError("t_room is needed for pre-donning zeroing")
        b_hat = zeroing_estimates(offsets, model, rng, float(t_room))
    # The flux draws come last, so every setting without them is unchanged; the
    # error is part of the sensor's temperature, so it is added before quantising.
    q_seen = None
    if model.needs_flux:
        q_intact = np.asarray(flux["interface_intact"], float)
        q_loc = overlap * np.asarray(flux["interface_loc"], float) + (1 - overlap) * q_intact
        q_seen = dict(zip(FLUX_CHANNELS, (q_intact, q_loc), strict=True))
    r_flux = None
    if model.has_flux_error:
        r_flux = rng.uniform(model.flux_resistance_min, model.flux_resistance_max, size=2)
        for name, r in zip(FLUX_CHANNELS, r_flux, strict=True):
            analogue[name] = analogue[name] - r * q_seen[name]
    # Artefacts come after the flux draws, for the same reason.
    artefacts = None
    if model.has_artefacts:
        artefacts = _artefacts(np.asarray(result.time_min, float), model, rng, walk_min, q_seen)
        for name, error in artefacts["error"].items():
            analogue[name] = analogue[name] + error
    # The liner-socket draws come last of all (LS1).
    if model.liner_socket_channels:
        read(LINER_SOCKET_CHANNELS)
        if b_hat is not None:
            b_hat |= zeroing_estimates(offsets, model, rng, float(t_room), LINER_SOCKET_CHANNELS)

    out = {name: _quantise(y, model.resolution) for name, y in analogue.items()}
    out["_overlap"] = np.array(overlap)
    if b_hat is not None:
        for name, estimate in b_hat.items():
            out[name] = out[name] - estimate
        out["_zeroing_estimate"] = np.array([b_hat[n] for n in CHANNELS])
    if r_flux is not None:
        out["_flux_resistance"] = r_flux
    if artefacts is not None:
        for name, lost in artefacts["lost"].items():
            out[name] = np.where(lost, np.nan, out[name])
        out["_lift_fraction"] = artefacts["lift_fraction"]
    return out


def _artefacts(t, model: SensorModel, rng: np.random.Generator, walk_min, q_seen) -> dict:
    """Errors to add before quantisation, and lost samples, of every channel (MA1).

    Every draw is made whatever is switched on, in this order: spike hits, spike
    sizes, lifted fractions, lost samples, gap start, failed sensor, failure time.
    """
    n, m = t.size, len(CHANNELS)
    hit = rng.random((m, n))
    size = rng.standard_normal((m, n))
    lifted = rng.random(len(FLUX_CHANNELS))
    loss = rng.random(n)
    u_gap = rng.random()
    failed = FLUX_CHANNELS[int(rng.integers(len(FLUX_CHANNELS)))]
    u_fail = rng.random()

    start, end = (float(x) for x in walk_min)
    if not (start < end and model.gap_min <= end - start):
        raise ValueError("walk_min must be increasing and long enough for the gap")
    k = np.arange(n)
    after_onset = k > np.argmin(np.abs(t - start))
    walking = after_onset & (k <= np.argmin(np.abs(t - end)))

    error = {
        name: np.where(walking & (hit[i] < model.spike_probability), model.spike_sd * size[i], 0.0)
        for i, name in enumerate(CHANNELS)
    }
    if model.lift_resistance > 0:
        during = after_onset if model.lift_persistent else walking
        for d, name in zip(lifted, FLUX_CHANNELS, strict=True):
            error[name] = error[name] - np.where(
                during, model.lift_resistance * d * q_seen[name], 0.0
            )

    packet = loss < model.loss_probability
    if model.gap_min > 0:
        t0 = start + u_gap * (end - start - model.gap_min)
        packet = packet | ((t >= t0) & (t < t0 + model.gap_min))
    lost = dict.fromkeys(CHANNELS, packet)
    if model.interface_failure:
        lost[failed] = packet | (t >= start + u_fail * (t[-1] - start))
    return {"error": error, "lost": lost, "lift_fraction": lifted}


def _quantise(y, resolution: float):
    if resolution > 0:
        return np.round(np.asarray(y) / resolution) * resolution
    return y


def zeroing_estimates(
    offsets: dict[str, float],
    model: SensorModel,
    rng: np.random.Generator,
    t_room: float,
    channels: tuple[str, ...] = CHANNELS,
) -> dict[str, float]:
    """Relative offset estimates from a pre-donning zeroing window.

    ``channels`` are the sensors zeroed together as one group.

    Returns ``mean(r_i) - mean_j mean(r_j)`` for each channel, where ``r_i`` are
    the window readings of sensor i (see the module docstring).
    """
    n = model.zeroing_samples
    means = {}
    for name in channels:
        g = rng.normal(0.0, model.zeroing_gradient_sd)
        r = t_room + g + offsets[name] + rng.normal(0.0, model.white_sd, size=n)
        means[name] = float(np.mean(_quantise(r, model.resolution)))
    common = float(np.mean(list(means.values())))
    return {name: means[name] - common for name in channels}

"""Dataset specification shared by the web interface, the CLI and Python (roadmap 3.6).

A *spec* is a small JSON object that says what to generate. The web API
(``POST /api/generate``), the CLI (``amputee-thermal generate --spec``) and
:func:`amputee_thermal_model.data.bundle.build_dataset` all read the same spec,
through :func:`config_from_spec`, so a dataset made in the browser is the
dataset the CLI or Python makes from the same spec. Every bundle stores its
resolved spec in ``metadata.json``; passing that file back reproduces it.

Limits on the limb and socket population means are the ledger's population
bounds (``docs/parameters.csv``, columns ``pop_min`` and ``pop_max``).
"""

from __future__ import annotations

import copy

from jsonschema import ValidationError, validate

from ..core.parameters import LINER_LIBRARY
from ..ledger import population_range
from ..subjects.generator import BASES, CONDITION_PARAMS, SubjectGenerationConfig
from .generator import DatasetConfig
from .sensors import SensorModel

ACTIVITIES = ("rest_walk_rest", "continuous_walk", "intermittent")
CONDITIONS = list(CONDITION_PARAMS)
STANDARD_CONDITIONS = ["healthy", "diabetic_vascular", "pre_ulcer_hotspot", "ulcer_wound"]

# Population means the spec can move, keyed by spec field -> (ledger id,
# SubjectGenerationConfig field). The standard deviations stay at the ledger's.
POPULATION_MEANS = {
    "length_mean_m": ("length", "length_mean"),
    "r_muscle_out_mean_m": ("r_muscle_out", "r_muscle_out_mean"),
    "skin_thickness_mean_m": ("skin_thickness", "skin_thickness_mean"),
    "socket_thickness_mean_m": ("socket_thickness", "socket_thickness_mean"),
}
# Fixed by the sourced preset (Sherk composition, Gulati skin), so a spec on
# the sourced basis may not set them.
SOURCED_FIXED = ("r_muscle_out_mean_m", "skin_thickness_mean_m")

MAX_PHASE_MIN = 60.0
SENSOR_FIELDS = ("white_sd", "offset_sd", "drift_sd_c_per_h", "resolution")


def _population_schema() -> dict:
    out = {}
    for key, (ledger_id, _) in POPULATION_MEANS.items():
        lo, hi = population_range(ledger_id)
        out[key] = {"type": ["number", "null"], "minimum": lo, "maximum": hi}
    return out


SPEC_SCHEMA = {
    "type": "object",
    "properties": {
        "basis": {"type": "string", "enum": list(BASES)},
        "n_per_condition": {"type": "integer", "minimum": 1},
        "conditions": {
            "type": "array",
            "items": {"type": "string", "enum": CONDITIONS},
            "minItems": 1,
            "uniqueItems": True,
        },
        "ambient_temps": {
            "type": "array",
            "items": {"type": "number", "minimum": -20, "maximum": 50},
            "minItems": 1,
            "maxItems": 10,
        },
        "humidities": {
            "type": "array",
            "items": {"type": "number", "minimum": 0, "maximum": 1},
            "minItems": 1,
            "maxItems": 10,
        },
        "activity": {"type": "string", "enum": list(ACTIVITIES)},
        "activity_minutes": {
            "type": ["array", "null"],
            "items": {"type": "number", "exclusiveMinimum": 0, "maximum": MAX_PHASE_MIN},
            "minItems": 3,
            "maxItems": 3,
        },
        "t_eval_points": {"type": "integer", "minimum": 50, "maximum": 500},
        "seed": {"type": "integer", "minimum": 0, "maximum": 2**32 - 1},
        "liners": {
            "type": ["array", "null"],
            "items": {"type": "string", "enum": list(LINER_LIBRARY)},
            "minItems": 1,
            "uniqueItems": True,
        },
        **_population_schema(),
        "sensor": {
            "type": "object",
            "properties": {
                "ideal": {"type": "boolean"},
                "white_sd": {"type": "number", "minimum": 0, "maximum": 1},
                "offset_sd": {"type": "number", "minimum": 0, "maximum": 2},
                "drift_sd_c_per_h": {"type": "number", "minimum": 0, "maximum": 2},
                "resolution": {"type": "number", "minimum": 0, "maximum": 0.5},
            },
            "additionalProperties": False,
        },
        "export_parquet": {"type": "boolean"},
    },
    "additionalProperties": False,
}

_SENSOR_DEFAULTS = SensorModel()
SPEC_DEFAULTS: dict = {
    "basis": "default",
    "n_per_condition": 12,
    "conditions": STANDARD_CONDITIONS,
    "ambient_temps": [10.0, 20.0, 25.0, 30.0],
    "humidities": [0.35, 0.60, 0.85],
    "activity": "rest_walk_rest",
    "activity_minutes": None,
    "t_eval_points": 200,
    "seed": 42,
    "liners": None,
    **dict.fromkeys(POPULATION_MEANS),
    "sensor": {"ideal": False, **{k: getattr(_SENSOR_DEFAULTS, k) for k in SENSOR_FIELDS}},
    "export_parquet": False,
}


class SpecError(ValueError):
    """A spec that the schema or the cross-field rules reject."""


def resolve_spec(spec: dict | None) -> dict:
    """Validate ``spec`` and return it with every default filled in."""
    spec = {} if spec is None else spec
    try:
        validate(instance=spec, schema=SPEC_SCHEMA)
    except ValidationError as e:
        raise SpecError(e.message) from e
    out = copy.deepcopy(SPEC_DEFAULTS)
    for key, value in spec.items():
        if key == "sensor":
            out["sensor"].update(value)
        else:
            out[key] = copy.deepcopy(value)
    if out["activity_minutes"] is not None and out["activity"] != "rest_walk_rest":
        raise SpecError("activity_minutes applies only to activity 'rest_walk_rest'")
    if out["basis"] == "sourced":
        fixed = [k for k in SOURCED_FIXED if out[k] is not None]
        if fixed:
            raise SpecError(f"the sourced basis fixes {', '.join(fixed)}; leave them unset")
    if out["sensor"]["ideal"]:
        out["sensor"].update({k: getattr(SensorModel.ideal(), k) for k in SENSOR_FIELDS})
    return out


def sensor_from_spec(sensor: dict) -> SensorModel:
    """The ``SensorModel`` a resolved spec describes."""
    if sensor["ideal"]:
        return SensorModel.ideal()
    return SensorModel(**{k: float(sensor[k]) for k in SENSOR_FIELDS})


def subject_config_from_spec(spec: dict) -> SubjectGenerationConfig:
    """The ``SubjectGenerationConfig`` a resolved spec describes."""
    kwargs: dict = {"basis": spec["basis"]}
    for key, (_, field_name) in POPULATION_MEANS.items():
        if spec[key] is not None:
            kwargs[field_name] = float(spec[key])
    if spec["liners"] is not None:
        share = 1.0 / len(spec["liners"])
        kwargs["liner_weights"] = dict.fromkeys(spec["liners"], share)
    return SubjectGenerationConfig(**kwargs)


def config_from_spec(spec: dict | None, output_dir: str = "./data") -> tuple[DatasetConfig, int]:
    """``(DatasetConfig, seed)`` for a spec; the spec is resolved first."""
    spec = resolve_spec(spec)
    minutes = spec["activity_minutes"]
    config = DatasetConfig(
        n_per_condition=spec["n_per_condition"],
        conditions=list(spec["conditions"]),
        ambient_temps=[float(t) for t in spec["ambient_temps"]],
        humidities=[float(h) for h in spec["humidities"]],
        t_eval_points=spec["t_eval_points"],
        activity_profile=spec["activity"],
        activity_minutes=None if minutes is None else tuple(minutes),
        feature_signal="interface",
        sensor_model=sensor_from_spec(spec["sensor"]),
        subject_config=subject_config_from_spec(spec),
        output_dir=output_dir,
        save_timeseries=False,
        save_features=False,
    )
    return config, spec["seed"]


def session_minutes(spec: dict) -> float:
    """Simulated session length of a resolved spec, in minutes."""
    if spec["activity_minutes"] is not None:
        return float(sum(spec["activity_minutes"]))
    return 35.0


def n_runs(spec: dict) -> int:
    """Simulated runs (subjects x rooms x humidities) of a resolved spec."""
    subjects = spec["n_per_condition"] * len(spec["conditions"])
    return subjects * len(spec["ambient_temps"]) * len(spec["humidities"])


__all__ = [
    "ACTIVITIES",
    "CONDITIONS",
    "POPULATION_MEANS",
    "SOURCED_FIXED",
    "SPEC_DEFAULTS",
    "SPEC_SCHEMA",
    "SpecError",
    "config_from_spec",
    "n_runs",
    "resolve_spec",
    "sensor_from_spec",
    "session_minutes",
    "subject_config_from_spec",
]

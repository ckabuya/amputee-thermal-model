"""Dataset spec, physics basis and bundle (roadmap 3.6 step 2).

The web interface, the CLI and Python build datasets through one spec
(data/spec.py) and one function (data/bundle.build_dataset). These tests pin
that the spec maps to the documented configuration, that its limits are the
parameter ledger's, that the sourced basis puts the preset on every subject,
and that a bundle carries what is needed to identify and reproduce it.
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from dataclasses import fields
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner

from amputee_thermal_model.cli.main import cli
from amputee_thermal_model.core.parameters import ThermalParameters
from amputee_thermal_model.core.presets import SOURCED_PARAMETERS, sourced_geometry
from amputee_thermal_model.data.bundle import (
    BUNDLE_FILES,
    CONCEPT_DOI,
    build_dataset,
    spec_from_file,
)
from amputee_thermal_model.data.generator import DatasetConfig, DatasetGenerator
from amputee_thermal_model.data.sensors import SensorModel
from amputee_thermal_model.data.spec import (
    POPULATION_MEANS,
    SPEC_SCHEMA,
    SpecError,
    config_from_spec,
    resolve_spec,
)
from amputee_thermal_model.ledger import read_ledger, status_tag
from amputee_thermal_model.subjects.generator import (
    SubjectGenerationConfig,
    VirtualSubjectGenerator,
)

ROOT = Path(__file__).resolve().parents[1]

TINY = {
    "n_per_condition": 1,
    "conditions": ["healthy", "pre_ulcer_hotspot"],
    "ambient_temps": [20],
    "humidities": [0.5],
    "t_eval_points": 50,
    "seed": 3,
}


def _frames_equal(a: pd.DataFrame, b: pd.DataFrame):
    pd.testing.assert_frame_equal(
        a.reset_index(drop=True), b.reset_index(drop=True), check_dtype=False, atol=1e-9
    )


# --- ledger ----------------------------------------------------------------------


def test_packaged_ledger_is_the_docs_ledger():
    docs = (ROOT / "docs" / "parameters.csv").read_text(encoding="utf-8")
    pkg = (ROOT / "src" / "amputee_thermal_model" / "parameter_ledger.csv").read_text(
        encoding="utf-8"
    )
    assert pkg.replace("\r\n", "\n") == docs.replace(
        "\r\n", "\n"
    ), "run python scripts/build_parameter_ledger.py"
    rows = list(csv.DictReader(io.StringIO(docs)))
    assert read_ledger().keys() == {r["id"] for r in rows}


def test_status_tags_follow_the_evidence_column():
    expected = {"S": "sourced", "C": "calibrated", "A": "assumed", "-": "input"}
    for pid, row in read_ledger().items():
        assert status_tag(pid) == expected[row["evidence"]]


@pytest.mark.parametrize("key", list(POPULATION_MEANS))
def test_population_limits_and_defaults_are_the_ledgers(key):
    ledger_id, field_name = POPULATION_MEANS[key]
    row = read_ledger()[ledger_id]
    prop = SPEC_SCHEMA["properties"][key]
    assert prop["minimum"] == float(row["pop_min"])
    assert prop["maximum"] == float(row["pop_max"])
    # The generator's population is the ledger's, so a spec left at its
    # defaults gives the same cohort as the generator defaults.
    cfg = SubjectGenerationConfig()
    stem = field_name.removesuffix("_mean")
    assert getattr(cfg, f"{stem}_mean") == float(row["pop_mean"])
    assert getattr(cfg, f"{stem}_std") == float(row["pop_sd"])
    assert getattr(cfg, f"{stem}_min") == float(row["pop_min"])
    assert getattr(cfg, f"{stem}_max") == float(row["pop_max"])


# --- spec ------------------------------------------------------------------------


def test_empty_spec_is_the_documented_default():
    config, seed = config_from_spec({})
    ref = DatasetConfig()
    assert seed == 42
    for name in ("n_per_condition", "conditions", "ambient_temps", "humidities",
                 "t_eval_points", "activity_profile", "activity_minutes", "feature_signal"):  # fmt: skip
        assert getattr(config, name) == getattr(ref, name), name
    assert config.sensor_model == SensorModel()
    assert config.subject_config == SubjectGenerationConfig()


@pytest.mark.parametrize(
    "spec, message",
    [
        ({"basis": "sourced", "skin_thickness_mean_m": 0.004}, "sourced basis fixes"),
        ({"basis": "sourced", "r_muscle_out_mean_m": 0.04}, "sourced basis fixes"),
        ({"activity": "continuous_walk", "activity_minutes": [5, 5, 5]}, "rest_walk_rest"),
        ({"length_mean_m": 0.25}, "maximum"),
        ({"socket_thickness_mean_m": 0.001}, "minimum"),
        ({"activity_minutes": [10, 0, 10]}, "minimum"),
        ({"activity_minutes": [10, 61, 10]}, "maximum"),
        ({"liners": ["silicone_standard", "silicone_standard"]}, "unique"),
        ({"liners": ["no_such_liner"]}, "is not one of"),
        ({"sensor": {"white_sd": -1}}, "minimum"),
        ({"basis": "tuned"}, "is not one of"),
        ({"unknown": 1}, "Additional properties"),
    ],
)
def test_invalid_specs_are_rejected(spec, message):
    with pytest.raises(SpecError, match=message):
        resolve_spec(spec)


def test_spec_maps_to_the_generator_settings():
    spec = {
        "basis": "sourced",
        "liners": ["tpe_cushion", "pelite_foam_fabric"],
        "length_mean_m": 0.18,
        "socket_thickness_mean_m": 0.005,
        "activity_minutes": [5, 15, 20],
        "sensor": {"white_sd": 0.1, "offset_sd": 0.0, "drift_sd_c_per_h": 0.0, "resolution": 0.0},
    }
    config, _ = config_from_spec(spec)
    sc = config.subject_config
    assert sc.basis == "sourced"
    assert sc.liner_weights == {"tpe_cushion": 0.5, "pelite_foam_fabric": 0.5}
    assert sc.length_mean == 0.18 and sc.socket_thickness_mean == 0.005
    assert config.activity_minutes == (5.0, 15.0, 20.0)
    assert config.sensor_model == SensorModel(0.1, 0.0, 0.0, 0.0)
    assert config_from_spec({"sensor": {"ideal": True}})[0].sensor_model.is_ideal


# --- physics basis ---------------------------------------------------------------


def test_sourced_basis_puts_the_preset_on_every_subject():
    conditions = ["healthy", "diabetic_vascular", "ulcer_wound"]
    default = VirtualSubjectGenerator(seed=11).generate_cohort(4, conditions)
    sourced = VirtualSubjectGenerator(
        SubjectGenerationConfig(basis="sourced"), seed=11
    ).generate_cohort(4, conditions)
    ref = sourced_geometry()
    for d, s in zip(default, sourced, strict=True):
        # Same random draws: length, socket, liner and the condition priors match.
        assert s.geometry.length == d.geometry.length
        assert s.geometry.socket_thickness == d.geometry.socket_thickness
        assert s.liner.name == d.liner.name
        # Composition and skin from the preset.
        assert s.geometry.r_muscle_out == pytest.approx(ref.r_muscle_out)
        assert s.geometry.fat_thickness == pytest.approx(ref.fat_thickness)
        assert s.geometry.skin_thickness == pytest.approx(0.0025)
        assert s.geometry.r_liner_out == pytest.approx(s.geometry.r_skin_out + s.liner.thickness_m)
        # Preset values; the sampled perfusion scale is scaled, not replaced.
        assert s.params.perfusion_scale == pytest.approx(0.7 * d.params.perfusion_scale)
        for name, value in SOURCED_PARAMETERS.items():
            if name != "perfusion_scale":
                assert getattr(s.params, name) == value
        # Values the default basis does not sample keep the code defaults there.
        for name in ("hyperemia_factor", "arterial_cold_coeff", "arterial_cold_tau_s"):
            assert getattr(d.params, name) == getattr(ThermalParameters(), name)


def test_unknown_basis_is_rejected():
    with pytest.raises(ValueError, match="basis"):
        SubjectGenerationConfig(basis="tuned")


# --- generator options -----------------------------------------------------------


def test_activity_minutes_set_the_session_and_the_feature_windows(tmp_path):
    config, seed = config_from_spec({**TINY, "activity_minutes": [5, 10, 25]}, str(tmp_path))
    gen = DatasetGenerator(config, seed=seed)
    ts, _ = gen.generate()
    assert ts["time_min"].max() == pytest.approx(40.0)
    walking = ts.loc[ts["activity"] > 0, "time_min"]
    assert walking.min() >= 5.0 - 1e-9 and walking.max() < 15.0
    fx = gen.feature_extractor
    assert (fx.walk_start_min, fx.walk_end_min, fx.recovery_end_min) == (5.0, 15.0, 40.0)


def test_standard_phases_equal_the_default_session(tmp_path):
    a = build_dataset(TINY, tmp_path / "a")
    b = build_dataset({**TINY, "activity_minutes": [10, 10, 15]}, tmp_path / "b")
    _frames_equal(a["features"], b["features"])
    _frames_equal(a["timeseries"], b["timeseries"])


def test_progress_is_reported_for_every_run(tmp_path):
    calls = []
    config, seed = config_from_spec({**TINY, "ambient_temps": [10, 30]}, str(tmp_path))
    DatasetGenerator(config, seed=seed).generate(progress=lambda d, t: calls.append((d, t)))
    assert calls == [(i, 4) for i in range(1, 5)]


def test_timeseries_has_the_interface_temperature(tmp_path):
    ts = build_dataset(TINY, tmp_path)["timeseries"]
    assert {"T_interface_intact_c", "T_interface_loc_c"} <= set(ts.columns)
    assert np.isfinite(ts["T_interface_intact_c"]).all()
    # The interface lies between skin and liner.
    lo = np.minimum(ts["T_skin_intact_c"], ts["T_liner_intact_c"]) - 1e-9
    hi = np.maximum(ts["T_skin_intact_c"], ts["T_liner_intact_c"]) + 1e-9
    assert ((ts["T_interface_intact_c"] >= lo) & (ts["T_interface_intact_c"] <= hi)).all()


# --- bundle ----------------------------------------------------------------------


def test_bundle_contents_and_metadata(tmp_path):
    spec = {**TINY, "basis": "sourced"}
    built = build_dataset(spec, tmp_path / "out")
    zpath = built["paths"]["bundle"]
    with zipfile.ZipFile(zpath) as zf:
        assert sorted(zf.namelist()) == sorted(BUNDLE_FILES)
        meta = json.loads(zf.read("metadata.json"))
        readme = zf.read("README.txt").decode("utf-8")

    from amputee_thermal_model import __version__

    assert meta["synthetic"] is True
    assert "synthetic" in meta["statement"] and "limitations.md" in meta["statement"]
    assert meta["model"]["version"] == __version__
    assert meta["model"]["doi_concept"] == CONCEPT_DOI
    assert set(meta["model"]) >= {"commit", "dirty"}
    assert meta["basis"] == "sourced" and meta["seed"] == 3
    assert meta["preset"]["values"] == SOURCED_PARAMETERS
    assert meta["spec"] == resolve_spec(spec)
    assert meta["sensor_model"] == {
        f.name: getattr(SensorModel(), f.name) for f in fields(SensorModel)
    }
    assert meta["counts"] == {"subjects": 2, "runs": 2, "timeseries_rows": 100}
    assert "synthetic" in readme
    # No local paths in what is shared.
    text = json.dumps(meta)
    assert str(tmp_path) not in text and "Users" not in text and "output_dir" not in text

    subj = built["subjects"]
    assert len(subj) == 2
    for f in fields(ThermalParameters):
        if f.name not in ("t_ambient", "rh"):
            assert f"params.{f.name}" in subj.columns
    assert (subj["params.q_basal_skin_vol"] == SOURCED_PARAMETERS["q_basal_skin_vol"]).all()


def test_metadata_reproduces_the_dataset(tmp_path):
    first = build_dataset({**TINY, "basis": "sourced", "liners": ["tpe_cushion"]}, tmp_path / "a")
    again = build_dataset(spec_from_file(first["paths"]["metadata"]), tmp_path / "b")
    _frames_equal(first["features"], again["features"])
    _frames_equal(first["timeseries"], again["timeseries"])
    _frames_equal(first["subjects"], again["subjects"])


def test_cli_spec_gives_the_same_dataset(tmp_path):
    spec = {**TINY, "basis": "sourced", "activity_minutes": [5, 10, 20]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "cli"
    r = CliRunner().invoke(cli, ["generate", "--spec", str(spec_path), "--output-dir", str(out)])
    assert r.exit_code == 0, r.output
    py = build_dataset(spec, tmp_path / "py")
    _frames_equal(pd.read_csv(out / "features.csv"), py["features"])
    _frames_equal(pd.read_csv(out / "timeseries.csv"), py["timeseries"])


def test_cli_spec_refuses_other_generation_options(tmp_path):
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(TINY), encoding="utf-8")
    r = CliRunner().invoke(cli, ["generate", "--spec", str(spec_path), "--seed", "1"])
    assert r.exit_code != 0
    assert "cannot be combined" in r.output
    spec_path.write_text(json.dumps({"basis": "tuned"}), encoding="utf-8")
    r = CliRunner().invoke(cli, ["generate", "--spec", str(spec_path), "-o", str(tmp_path / "x")])
    assert r.exit_code != 0
    assert "invalid spec" in r.output


def test_quick_test_still_calls_generate(tmp_path):
    # quick-test calls the generate callback directly; the --spec option must
    # not break it (CI smoke step).
    r = CliRunner().invoke(
        cli, ["quick-test", "--n-per-condition", "2", "--output-dir", str(tmp_path / "qt")]
    )
    assert r.exit_code == 0, r.output
    assert (tmp_path / "qt" / "features.csv").exists()

"""
Command-line interface for the amputee thermal model.

Provides commands for dataset generation, model training, validation,
and inference.
"""

import json
import sys
from pathlib import Path

import click
import pandas as pd

from .. import __version__
from ..data.features import get_feature_set
from ..data.generator import DatasetConfig, DatasetGenerator
from ..data.spec import SpecError
from ..ml.classifier import ModelConfig, ThermalClassifier, compare_models
from ..ml.evaluation import domain_shift_test, liner_generalization_test
from ..validation.tests import VALIDATION_CHECK_NAMES, run_all_validations


@click.group()
@click.version_option(version=__version__)
def cli():
    """Amputee Thermal Model - Physics-based residual limb temperature simulation."""
    pass


@cli.command()
@click.option("--n-per-condition", "-n", default=12, help="Number of subjects per condition")
@click.option("--output-dir", "-o", default="./data", help="Output directory")
@click.option(
    "--ambient-temps", default="10,20,25,30", help="Comma-separated ambient temperatures (°C)"
)
@click.option(
    "--humidities", default="0.35,0.60,0.85", help="Comma-separated relative humidity values"
)
@click.option(
    "--conditions",
    default="healthy,diabetic_vascular,pre_ulcer_hotspot,ulcer_wound",
    help="Comma-separated conditions",
)
@click.option(
    "--activity",
    default="rest_walk_rest",
    type=click.Choice(["rest_walk_rest", "continuous_walk", "intermittent"]),
    help="Activity profile",
)
@click.option("--t-eval-points", default=200, help="Number of time evaluation points")
@click.option("--seed", default=42, help="Random seed")
@click.option("--no-timeseries", is_flag=True, help="Don't save time-series CSV")
@click.option("--no-features", is_flag=True, help="Don't save features CSV")
@click.option(
    "--spec",
    "spec_path",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Dataset spec (JSON), or a bundle's metadata.json; writes the same bundle "
    "as the web interface. Only --output-dir may be given with it.",
)
@click.pass_context
def generate(
    ctx: click.Context,
    n_per_condition: int,
    output_dir: str,
    ambient_temps: str,
    humidities: str,
    conditions: str,
    activity: str,
    t_eval_points: int,
    seed: int,
    no_timeseries: bool,
    no_features: bool,
    spec_path: str | None = None,
):
    """Generate synthetic dataset."""
    if spec_path is not None:
        others = [
            name
            for name in ctx.params
            if name not in ("spec_path", "output_dir")
            and ctx.get_parameter_source(name) != click.core.ParameterSource.DEFAULT
        ]
        if others:
            raise click.UsageError(f"--spec cannot be combined with: {', '.join(others)}")
        from ..data.bundle import build_dataset, spec_from_file

        try:
            built = build_dataset(spec_from_file(spec_path), output_dir)
        except SpecError as e:
            raise click.UsageError(f"invalid spec: {e}") from e
        click.echo("\nDataset generation complete!")
        click.echo(f"  Subjects: {built['metadata']['counts']['subjects']}")
        click.echo(f"  Runs: {built['metadata']['counts']['runs']}")
        click.echo(f"  Bundle: {built['paths']['bundle']}")
        return

    config = DatasetConfig(
        n_per_condition=n_per_condition,
        ambient_temps=[float(x) for x in ambient_temps.split(",")],
        humidities=[float(x) for x in humidities.split(",")],
        conditions=conditions.split(","),
        activity_profile=activity,
        t_eval_points=t_eval_points,
        output_dir=output_dir,
        save_timeseries=not no_timeseries,
        save_features=not no_features,
    )

    gen = DatasetGenerator(config=config, seed=seed)
    ts_df, feat_df = gen.generate()

    # Also generate compact sensor features
    compact_df = gen.generate_compact_sensor_features(ts_df, feat_df)
    compact_path = Path(output_dir) / "compact_sensor_features.csv"
    compact_df.to_csv(compact_path, index=False)
    click.echo(f"Saved compact sensor features to {compact_path}")

    # Generate all feature sets
    all_sets = gen.generate_all_feature_sets(feat_df)
    for name, df in all_sets.items():
        path = Path(output_dir) / f"features_{name}.csv"
        df.to_csv(path, index=False)
        click.echo(f"Saved {name} features to {path}")

    click.echo("\nDataset generation complete!")
    click.echo(f"  Subjects: {len(feat_df['subject_id'].unique())}")
    click.echo(f"  Runs: {len(feat_df)}")
    click.echo(f"  Time-series rows: {len(ts_df)}")


@cli.command()
@click.option("--data-dir", "-d", default="./data", help="Data directory")
@click.option(
    "--feature-set",
    "-f",
    default="sensor_only",
    type=click.Choice(["sensor_only", "basic_sensor", "extended_sensor", "all"]),
    help="Feature set to use",
)
@click.option(
    "--model", "-m", default="rf", type=click.Choice(["rf", "gb", "histgb"]), help="Model type"
)
@click.option("--n-splits", default=6, help="GroupKFold splits")
@click.option("--output", "-o", default="./models", help="Output model directory")
@click.option("--compare", is_flag=True, help="Compare all model types")
def train(
    data_dir: str,
    feature_set: str,
    model: str,
    n_splits: int,
    output: str,
    compare: bool,
):
    """Train classifier on generated dataset."""
    # Load features
    feat_path = Path(data_dir) / f"features_{feature_set}.csv"
    if not feat_path.exists():
        # Try default features.csv
        feat_path = Path(data_dir) / "features.csv"
    if not feat_path.exists():
        click.echo(f"Error: Features file not found at {feat_path}", err=True)
        return

    features_df = pd.read_csv(feat_path)
    click.echo(f"Loaded {len(features_df)} runs from {feat_path}")

    # Get feature columns
    feature_cols = get_feature_set(feature_set)
    feature_cols = [c for c in feature_cols if c in features_df.columns]
    click.echo(f"Using {len(feature_cols)} features: {feature_cols}")

    if compare:
        click.echo("\nComparing models...")
        results = compare_models(features_df, feature_cols)
        click.echo(results.to_string(index=False))
        return

    # Train single model
    config = ModelConfig(model_type=model, n_splits=n_splits)
    clf = ThermalClassifier(config)
    results = clf.cross_validate(features_df, feature_cols)
    clf.print_results()

    # Train on full data and save
    clf.train_full(features_df, feature_cols)
    clf.save(output)
    click.echo(f"\nModel saved to {output}")


@cli.command()
@click.option("--model-dir", "-m", default="./models", help="Model directory")
@click.option("--data-dir", "-d", default="./data", help="Data directory")
@click.option("--feature-set", "-f", default="sensor_only", help="Feature set used for training")
@click.option("--output", "-o", default="./predictions.csv", help="Output predictions file")
def predict(
    model_dir: str,
    data_dir: str,
    feature_set: str,
    output: str,
):
    """Make predictions on dataset using trained model."""
    clf = ThermalClassifier.load(model_dir)

    feat_path = Path(data_dir) / f"features_{feature_set}.csv"
    if not feat_path.exists():
        feat_path = Path(data_dir) / "features.csv"

    features_df = pd.read_csv(feat_path)
    feature_cols = clf.feature_cols

    predictions = clf.predict(features_df, feature_cols)
    features_df["prediction"] = predictions
    features_df.to_csv(output, index=False)

    click.echo(f"Predictions saved to {output}")
    click.echo(f"Class distribution: {pd.Series(predictions).value_counts().to_dict()}")


@cli.command()
@click.option("--data-dir", "-d", default="./data", help="Data directory")
@click.option("--feature-set", "-f", default="sensor_only", help="Feature set to use")
@click.option("--shift-col", default="t_ambient_c", help="Column to test domain shift on")
@click.option(
    "--model", "-m", default="rf", type=click.Choice(["rf", "gb", "histgb"]), help="Model type"
)
def validate_shift(
    data_dir: str,
    feature_set: str,
    shift_col: str,
    model: str,
):
    """Test domain shift generalization (e.g., unseen ambient temperature)."""
    feat_path = Path(data_dir) / f"features_{feature_set}.csv"
    if not feat_path.exists():
        feat_path = Path(data_dir) / "features.csv"

    features_df = pd.read_csv(feat_path)
    feature_cols = get_feature_set(feature_set)
    feature_cols = [c for c in feature_cols if c in features_df.columns]

    config = ModelConfig(model_type=model)
    results = domain_shift_test(features_df, feature_cols, shift_col=shift_col, model_config=config)

    click.echo(f"\nDomain Shift Test (hold-out {shift_col}):")
    click.echo(results.to_string(index=False))


@cli.command()
@click.option("--data-dir", "-d", default="./data", help="Data directory")
@click.option("--feature-set", "-f", default="sensor_only", help="Feature set to use")
@click.option(
    "--model", "-m", default="rf", type=click.Choice(["rf", "gb", "histgb"]), help="Model type"
)
def validate_liner(
    data_dir: str,
    feature_set: str,
    model: str,
):
    """Test liner generalization (hold-one-liner-out)."""
    feat_path = Path(data_dir) / f"features_{feature_set}.csv"
    if not feat_path.exists():
        feat_path = Path(data_dir) / "features.csv"

    features_df = pd.read_csv(feat_path)
    feature_cols = get_feature_set(feature_set)
    feature_cols = [c for c in feature_cols if c in features_df.columns]

    config = ModelConfig(model_type=model)
    results = liner_generalization_test(features_df, feature_cols, model_config=config)

    click.echo("\nLiner Generalization Test (hold-one-liner-out):")
    click.echo(results.to_string(index=False))


@cli.command()
@click.option("--output", "-o", default="./validation_results.json", help="Output file for results")
@click.option(
    "--allow-fail",
    multiple=True,
    help="Name of a check whose failure does not fail the command (repeatable). "
    "Use only for checks tracked as pending in docs/testing.md.",
)
def validate(output: str, allow_fail: tuple[str, ...]):
    """Run all validation tests. Exits with status 1 if any check fails.

    v0.1.x always exited 0, so CI could not detect a failed check.
    """
    unknown = set(allow_fail) - set(VALIDATION_CHECK_NAMES)
    if unknown:
        raise click.BadParameter(
            f"unknown check(s): {sorted(unknown)}; valid: {list(VALIDATION_CHECK_NAMES)}",
            param_hint="--allow-fail",
        )

    click.echo("Running validation tests...")
    results = run_all_validations()

    # Save results
    with open(output, "w") as f:
        json.dump(results, f, indent=2, default=str)

    click.echo(f"\nValidation complete. Results saved to {output}")

    # Print summary
    blocking = []
    for test_name, result in results.items():
        passed = result.get("passed", False)
        if passed:
            status = "PASS"
        elif test_name in allow_fail:
            status = "FAIL (allowed: pending)"
        else:
            status = "FAIL"
            blocking.append(test_name)
        click.echo(f"  {test_name}: {status}")
        if "details" in result:
            for k, v in result["details"].items():
                click.echo(f"    {k}: {v}")

    if blocking:
        click.echo(f"\n{len(blocking)} blocking check(s) failed: {', '.join(blocking)}", err=True)
        sys.exit(1)


@cli.command()
@click.option("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1 for security)")
@click.option("--port", default=5000, help="Port to bind")
@click.option("--debug", is_flag=True, help="Debug mode")
def serve(host: str, port: int, debug: bool):
    """Start web API server."""
    from ..web.app import create_app

    app = create_app()
    click.echo(f"Starting server on {host}:{port}")
    app.run(host=host, port=port, debug=debug)


@cli.command()
@click.option("--n-per-condition", default=3, help="Subjects per condition (for quick test)")
@click.option("--output-dir", default="./test_data", help="Output directory")
def quick_test(n_per_condition: int, output_dir: str):
    """Quick test run with minimal dataset."""
    click.echo("Running quick test...")
    generate.callback(
        n_per_condition=n_per_condition,
        output_dir=output_dir,
        ambient_temps="10,25",
        humidities="0.5",
        conditions="healthy,pre_ulcer_hotspot",
        activity="rest_walk_rest",
        t_eval_points=50,
        seed=42,
        no_timeseries=False,
        no_features=False,
    )
    train.callback(
        data_dir=output_dir,
        feature_set="sensor_only",
        model="rf",
        n_splits=3,
        output=f"{output_dir}/model",
        compare=False,
    )
    click.echo("Quick test complete!")


@cli.command("catalog")
@click.argument("name", required=False)
@click.option("--output-dir", "-o", default=None, help="Output directory (default: ./<name>)")
def catalog_cmd(name: str | None, output_dir: str | None):
    """List the ready-made datasets, or build NAME (same data as the web page)."""
    from ..data import catalog
    from ..data.bundle import build_dataset

    if name is None:
        for key in catalog.CATALOG:
            item = catalog.entry(key)
            click.echo(f"{key}: {item['title']} ({item['subjects']} subjects, {item['runs']} runs)")
            click.echo(f"  {item['description']}")
            click.echo(f"  Caveat: {item['caveat']}")
        return
    if name not in catalog.CATALOG:
        raise click.UsageError(f"unknown dataset {name!r}; run 'amputee-thermal catalog'")
    item = catalog.entry(name)
    built = build_dataset(
        item["spec"],
        output_dir or f"./{name}",
        catalog_entry={k: item[k] for k in ("name", "title", "caveat")},
    )
    click.echo(f"Built {item['title']}: {built['paths']['bundle']}")


@cli.group()
def blind():
    """Blind prediction (roadmap 3.3): freeze a prediction, then score data."""


@blind.command("freeze")
@click.argument("description", type=click.Path(exists=True, dir_okay=False))
@click.option("--output-dir", "-o", required=True, help="Empty directory for the sealed record")
@click.option(
    "--allow-dirty",
    is_flag=True,
    help="Freeze although the checkout has uncommitted changes (recorded in the record)",
)
def blind_freeze(description: str, output_dir: str, allow_dirty: bool):
    """Compute and seal the prediction for an experiment DESCRIPTION (JSON)."""
    from ..validation.blind import BlindError, freeze

    try:
        record = freeze(json.loads(Path(description).read_text(encoding="utf-8")), output_dir,
                        allow_dirty=allow_dirty)  # fmt: skip
    except BlindError as e:
        raise click.UsageError(str(e)) from e
    click.echo(f"Frozen: {output_dir} (model {record['model']['version']}, "
               f"commit {record['model'].get('commit') or 'unknown'})")  # fmt: skip
    click.echo("Archive this record (commit and tag, or Zenodo) before opening the data.")


@blind.command("score")
@click.argument("record_dir", type=click.Path(exists=True, file_okay=False))
@click.argument("measured", type=click.Path(exists=True, dir_okay=False))
@click.option("--output-dir", "-o", required=True, help="Directory for report.json and report.md")
def blind_score(record_dir: str, measured: str, output_dir: str):
    """Score MEASURED data (CSV) against a frozen RECORD_DIR."""
    from ..validation.blind import BlindError, score

    try:
        report = score(record_dir, measured, output_dir)
    except BlindError as e:
        raise click.UsageError(str(e)) from e
    c = report["counts"]
    click.echo(f"Pass {c['pass']}, fail {c['fail']}, inconclusive {c['inconclusive']}, "
               f"not judged {c['not judged']}. Report: {output_dir}")  # fmt: skip


if __name__ == "__main__":
    cli()

"""Runtime benchmark script (JOSS preparation, #75): structure and no local paths."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "runtime_benchmark", ROOT / "scripts" / "runtime_benchmark.py"
)
rb = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rb)


def test_time_case_reports_median_inside_iqr():
    geometry, params = rb.cases()["sourced"]
    r = rb.time_case(geometry, params, repeats=3)
    assert r["repeats"] == 3
    lo, hi = r["iqr_ms"]
    assert 0 < lo <= r["median_ms"] <= hi
    assert r["sessions_per_minute_at_median"] > 0


def test_json_has_both_cases_and_no_local_paths(tmp_path, monkeypatch):
    out = tmp_path / "runtime.json"
    monkeypatch.setattr(sys, "argv", ["runtime_benchmark.py", "--repeats", "1", "--json", str(out)])
    rb.main()
    text = out.read_text(encoding="utf-8")
    data = json.loads(text)
    assert set(data["cases"]) == {"default", "sourced"}
    assert "Users" not in text and str(Path.home()) not in text


def test_reproduce_release_runs_the_benchmark():
    text = (ROOT / "scripts" / "reproduce_release.py").read_text(encoding="utf-8")
    assert "scripts/runtime_benchmark.py" in text

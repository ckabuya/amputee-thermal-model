"""v0.2.0 P2.1a: derivation of the Mathur 2016 targets from the raw files."""

import importlib.util
import zipfile
from pathlib import Path

import numpy as np
import pytest

from amputee_thermal_model import get_benchmark
from amputee_thermal_model.validation.calibration import OBSERVATIONS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mathur_2016"
_spec = importlib.util.spec_from_file_location(
    "derive_mathur_targets", ROOT / "scripts" / "derive_mathur_targets.py"
)
dm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dm)


def _write_xlsx(path, header, rows):
    """Minimal workbook: shared-string header, numeric rows, one extra sheet."""
    strings = "".join(f"<si><t>{h}</t></si>" for h in header)
    cols = "ABCDEF"

    def row_xml(i, cells):
        return f'<row r="{i}">' + "".join(cells) + "</row>"

    head = row_xml(1, [f'<c r="{cols[j]}1" t="s"><v>{j}</v></c>' for j in range(len(header))])
    body = "".join(
        row_xml(
            i + 2, [f'<c r="{cols[j]}{i + 2}"><v>{float(v)!r}</v></c>' for j, v in enumerate(r)]
        )
        for i, r in enumerate(rows)
    )
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>{strings}</sst>")
        z.writestr(
            "xl/workbook.xml",
            f'<workbook {ns}><sheets><sheet name="raw"/><sheet name="fit"/></sheets></workbook>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f"<worksheet {ns}><sheetData>{head}{body}</sheetData></worksheet>",
        )
        z.writestr("xl/worksheets/sheet2.xml", f"<worksheet {ns}><sheetData/></worksheet>")


def _synthetic_session(path, glitch_at=100):
    """35 min at 0.5 Hz: skin 30 °C, +1 °C ramp during the walk, liner 2 °C lower.

    The timestamp jumps forward by 600 s at ``glitch_at`` and back five samples
    later, as in the real logger files."""
    n = 1050
    t_min = np.arange(n) * 2 / 60
    skin = 30.0 + np.clip(t_min - 10.0, 0.0, 10.0) / 10.0
    stamps = 41700.0 + np.arange(n) * 2 / 86400
    stamps[glitch_at : glitch_at + 5] += 600 / 86400
    rows = [
        (0.0, float(stamps[i]), skin[i] + 0.2, skin[i] - 0.2, skin[i] - 2, skin[i] - 2)
        for i in range(n)
    ]
    _write_xlsx(
        path,
        ["degC", "Date Time", "Lateral Skin", "Medial Skin", "Lateral Liner", "Medial Liner"],
        rows,
    )


def test_derivation_uses_sample_index_and_last_minute_windows(tmp_path):
    f = tmp_path / "s.xlsx"
    _synthetic_session(f)
    out = dm.summarize(f)
    assert out["n_samples"] == 1050
    # The forward jump and its reversal are both reported; neither shifts time.
    assert [j[0] for j in out["timestamp_jumps"]] == [99, 104]
    tg = out["targets"]
    assert tg["skin_rest_start"] == pytest.approx(30.0)
    assert tg["skin_pre_walk"] == pytest.approx(30.0)
    # Last minute of the walk (19-20 min): ramp mean 30.95 °C
    assert tg["skin_walk_end"] == pytest.approx(30.95, abs=0.01)
    assert tg["skin_rest_end"] == pytest.approx(31.0)
    assert out["liner"]["liner_rest_end"] == pytest.approx(29.0)
    assert out["lateral_minus_medial_skin"]["skin_rest_end"] == pytest.approx(0.4)
    assert out["walk_change_c"] == pytest.approx(0.95, abs=0.01)
    assert "defect" not in out


def test_identical_skin_channels_are_reported(tmp_path):
    f = tmp_path / "d.xlsx"
    n = 1050
    rows = [(0.0, 41700.0 + i * 2 / 86400, 33.0, 33.0, 30.0, 30.0) for i in range(n)]
    _write_xlsx(
        f,
        ["degC", "Date Time", "Medial Skin", "Lateral Skin", "Medial Liner", "Lateral Liner"],
        rows,
    )
    out = dm.summarize(f)
    assert "identical" in out["defect"]


@pytest.mark.skipif(
    not DATA.is_dir(), reason="raw Strathclyde files not downloaded (data/ is git-ignored)"
)
def test_profiles_match_raw_files():
    """The hard-coded targets are reproducible from the raw dataset."""
    result = dm.derive(DATA)
    for (subj, amb), _ in dm.SESSIONS.items():
        derived = result["sessions"][f"s{subj}_{amb}c"]["targets"]
        profile = get_benchmark(f"mathur_{amb}c_subject{subj}").target_temperatures
        assert profile == pytest.approx(derived, abs=0.005)
    obs = {o.key: o for o in OBSERVATIONS if o.study == "mathur_2016"}
    for key, pooled in result["pooled"].items():
        o = obs[key]
        assert o.value == pytest.approx(pooled["mean"], abs=0.005)
        assert o.sd == pytest.approx(max(0.5, pooled["sd_two_subjects"]), abs=0.005)

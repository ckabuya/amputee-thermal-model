"""Derive Mathur et al. (2016) benchmark targets from the raw Strathclyde files.

v0.2.0 P2.1a. The four workbooks of the Strathclyde dataset
(doi:10.15129/bbc73922-30c3-4890-8f97-c324ec1d33e8, CC BY 4.0) are not part
of this repository (``/data/`` is git-ignored). Download them into
``data/mathur_2016/`` and run::

    python scripts/derive_mathur_targets.py [data/mathur_2016] [--json out.json]

The numbers printed here are the ones hard-coded in
``subjects/profiles.py`` and ``validation/calibration.py``.

Protocol (Mathur, Glesk & Buis 2016, IEEE JBHI, doi:10.1109/jbhi.2014.2368774,
Section II): thermocouples taped to the lateral and medial residual-limb skin
and to the corresponding liner positions; prosthesis donned; 10 min seated
rest, 10 min treadmill walk at 0.62 m/s, 15 min seated rest; 0.5 Hz sampling;
climate chamber, zero wind, 40 % RH; "three steady-state periods were defined
as the last minute of each period".

Data handling decisions (documented in docs/changes/v0.2.0_physics_revision.md
#p21a):

* Only the first sheet of each workbook holds measurements. The other sheets
  are the authors' model fits and are ignored.
* **Time base = sample index x 2 s.** The logger timestamps contain jumps that
  are reversed a few samples later (e.g. +659 s then -656 s), i.e. clock
  glitches, not recording gaps. The sample count matches the 35-min protocol
  (1047-1067 samples) for three sessions; one (25 °C, subject 1) continues to
  47.7 min and only its first 35 min are used.
* Targets are the mean over the lateral and medial skin thermocouples, over the
  last minute of each protocol period (the paper's own definition) and over
  the first 30 s for the start value.
* Channel defects are reported, not repaired: in 25deg_subject2 the medial
  and lateral skin channels are identical from minute ~9 onward.

Only the Python standard library and NumPy are used (no openpyxl).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
SAMPLE_S = 2.0  # 0.5 Hz
# (start, end) of the read-out windows in minutes, protocol 10 / 10 / 15 min.
WINDOWS_MIN = {
    "skin_rest_start": (0.0, 0.5),
    "skin_pre_walk": (9.0, 10.0),
    "skin_walk_end": (19.0, 20.0),
    "skin_rest_end": (34.0, 35.0),
}
SESSIONS = {
    # (subject, ambient °C): file name
    (1, 10): "10deg_subject_1.xlsx",
    (1, 25): "25deg_subject1.xlsx",
    (2, 10): "10deg_subject2.xlsx",
    (2, 25): "25deg_subject2.xlsx",
}


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_first_sheet(path: Path) -> list[dict[int, object]]:
    """Rows of the first worksheet as {column index: value}."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = []
    for r in root.iter(f"{{{_NS['m']}}}row"):
        row: dict[int, object] = {}
        for c in r.findall("m:c", _NS):
            v = c.find("m:v", _NS)
            if v is None:
                continue
            if c.get("t") == "s":
                row[_col(c.get("r"))] = shared[int(v.text)]
            elif c.get("t") in ("str", "inlineStr", "b"):
                row[_col(c.get("r"))] = v.text
            else:
                row[_col(c.get("r"))] = float(v.text)
        rows.append(row)
    return rows


def load_session(path: Path) -> dict:
    rows = read_first_sheet(path)
    header = {i: str(h) for i, h in rows[0].items()}
    data = [r for r in rows[1:] if isinstance(r.get(1), float)]
    channels = {
        name: np.array([r.get(i, np.nan) for r in data], float)
        for i, name in header.items()
        if i >= 2
    }
    stamps = np.array([r[1] for r in data]) * 86400.0
    jumps = np.diff(stamps)
    glitches = [
        (int(i), round(float(jumps[i]))) for i in np.where(np.abs(jumps - SAMPLE_S) > 1.0)[0]
    ]
    return {
        "time_min": np.arange(len(data)) * SAMPLE_S / 60.0,
        "channels": channels,
        "timestamp_jumps": glitches,
    }


def summarize(path: Path) -> dict:
    s = load_session(path)
    t = s["time_min"]
    ch = s["channels"]
    skin = {k: v for k, v in ch.items() if "Skin" in k}
    liner = {k: v for k, v in ch.items() if "Liner" in k}
    skin_mean = np.mean(list(skin.values()), axis=0)
    liner_mean = np.mean(list(liner.values()), axis=0)
    out = {
        "file": path.name,
        "n_samples": len(t),
        "duration_min": round(float(t[-1]), 2),
        "timestamp_jumps": s["timestamp_jumps"],
        "targets": {},
        "liner": {},
        "lateral_minus_medial_skin": {},
    }
    lat = next(v for k, v in skin.items() if "Lateral" in k)
    med = next(v for k, v in skin.items() if "Medial" in k)
    for key, (lo, hi) in WINDOWS_MIN.items():
        m = (t >= lo) & (t < hi)
        out["targets"][key] = round(float(skin_mean[m].mean()), 2)
        out["liner"][key.replace("skin", "liner")] = round(float(liner_mean[m].mean()), 2)
        out["lateral_minus_medial_skin"][key] = round(float((lat - med)[m].mean()), 2)
    identical = np.abs(lat - med) < 1e-9
    if identical.mean() > 0.5:
        first = float(t[np.argmax(identical & np.r_[identical[1:], True])])
        out["defect"] = (
            f"lateral and medial skin channels identical on {identical.mean():.0%} of samples "
            f"(from ~{first:.0f} min)"
        )
    tg = out["targets"]
    out["walk_change_c"] = round(tg["skin_walk_end"] - tg["skin_pre_walk"], 2)
    out["recovery_change_c"] = round(tg["skin_rest_end"] - tg["skin_walk_end"], 2)
    out["rest_change_c"] = round(tg["skin_pre_walk"] - tg["skin_rest_start"], 2)
    return out


def derive(folder: Path) -> dict:
    sessions = {}
    for (subj, amb), fname in SESSIONS.items():
        sessions[f"s{subj}_{amb}c"] = summarize(folder / fname)
    pooled = {}
    for amb in (10, 25):
        a, b = sessions[f"s1_{amb}c"], sessions[f"s2_{amb}c"]
        for q in ("walk_change_c", "recovery_change_c"):
            vals = np.array([a[q], b[q]])
            pooled[f"{q[:-2]}_{amb}c"] = {
                "mean": round(float(vals.mean()), 2),
                # SD of two values; floored at 0.5 °C in the calibration registry.
                "sd_two_subjects": round(float(vals.std(ddof=1)), 2),
                "values": vals.tolist(),
            }
    return {"sessions": sessions, "pooled": pooled}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?", default="data/mathur_2016")
    ap.add_argument("--json", help="write the derivation to this file")
    args = ap.parse_args(argv)
    folder = Path(args.folder)
    if not folder.is_dir():
        print(f"{folder} not found: download the dataset (see module docstring)", file=sys.stderr)
        return 1
    result = derive(folder)
    for name, s in result["sessions"].items():
        tg = s["targets"]
        print(
            f"{name}: start {tg['skin_rest_start']:.2f}  pre-walk {tg['skin_pre_walk']:.2f}  "
            f"walk-end {tg['skin_walk_end']:.2f}  end {tg['skin_rest_end']:.2f}  "
            f"(walk {s['walk_change_c']:+.2f}, recovery {s['recovery_change_c']:+.2f}; "
            f"liner start {s['liner']['liner_rest_start']:.2f})"
            + (f"  DEFECT: {s['defect']}" if "defect" in s else "")
        )
    for k, v in result["pooled"].items():
        print(f"pooled {k}: {v['mean']:+.2f} (SD of 2 = {v['sd_two_subjects']:.2f}) {v['values']}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Render docs/parameters.md from docs/parameters.csv (roadmap item 1.2).

docs/parameters.csv is the parameter ledger: one row per model parameter with
its default, where it lives in the code, its role in the model, the ranges the
model uses, and the literature range with its source. This script renders the
readable ledger from it. The condition priors table is read from the code
(``subjects.generator.CONDITION_PARAMS``), so it cannot drift.

tests/test_parameter_ledger.py fails if the CSV disagrees with the code or if
docs/parameters.md is out of date.

Usage:
    python scripts/build_parameter_ledger.py
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "docs" / "parameters.csv"
PACKAGE_COPY = ROOT / "src" / "amputee_thermal_model" / "parameter_ledger.csv"
MD_PATH = ROOT / "docs" / "parameters.md"

GROUP_TITLES = {
    "geometry": "Geometry",
    "materials": "Tissue and socket materials",
    "liners": "Liners and liner-socket contact",
    "physiology": "Physiology",
    "surface": "Surface exchange",
    "moisture": "Moisture",
    "lesion and scenario": "Lesion and scenario",
}

CONDITION_COLUMNS = [
    ("perfusion_scale", "σ_p"),
    ("loc_perfusion_scale", "σ_ℓ"),
    ("k_skin_loc", "k_s^ℓ (W/(m K))"),
    ("loc_gap_resistance", "R''_gap (m² K/W)"),
    ("loc_moisture_boost", "b_ℓ"),
]

HEADER = """# Parameter ledger

Every parameter of the model, with its default, its role in the model, the
ranges the model uses, and the literature range with its source. This is
roadmap item 1.2. The physics behind each symbol is in
[model_formulation.md](model_formulation.md).

**This file is generated.** Edit [parameters.csv](parameters.csv) and run
`python scripts/build_parameter_ledger.py`. The test
`tests/test_parameter_ledger.py` fails if the CSV and the code disagree (defaults,
population priors, calibration bounds, sensitivity ranges) or if this file is out
of date.

## How to read the ledger

**Role in the model** (a parameter can have several):

- **fixed**: the same value in every simulation;
- **population**: drawn separately for each synthetic subject, mean ± SD,
  truncated to [min, max] (or to ≥ 0 where no bounds are given);
- **population (by condition)**: as above, with priors that depend on the
  condition (table at the end);
- **calibrated**: free in the fits to measured studies, within the bounds given;
  **calibration bound** means the bound exists but the standard fits keep the
  parameter fixed;
- **sensitivity**: varied uniformly over the range in the global sensitivity
  analysis (Morris and Sobol);
- **scenario**: set by the simulated situation.

**Evidence for the default value:**

- **S**: a physical constant, or inside a verified literature range;
- **C**: calibrated to a measured quantity;
- **A**: assumed, or outside the verified range for the tissue it is meant to
  represent (see the note);
- **–**: a scenario setting or switch, not a physical property.

**Literature** gives the mean (low–high) of the source. Ranges from the IT'IS
database are the minimum and maximum of the studies it compiles. Perfusion was
converted from ml/min/kg and metabolic heat from W/kg using the mean tissue
density from the same source. "to source" marks values still without a
verified reference.
"""

FINDINGS = """## Findings from building the ledger

1. **Base tissue properties are supported.** The conductivity, density and
   specific heat of muscle and skin, and the density and specific heat of blood,
   lie inside the IT'IS ranges. Muscle perfusion and muscle basal heat lie inside
   their ranges too, below the means.
2. **The skin layer mixes two tissues.** The 5 mm layer stands for skin plus
   subcutaneous tissue. Its conductivity (0.42) is a dermis value, while its
   perfusion (4×10⁻⁴ s⁻¹) and basal heat (360 W/m³) fall below the dermis ranges
   and inside the fat ranges. An exploratory run with a fat-weighted conductivity
   (0.24) cooled the Ghoseiri bare limb by only 0.4 °C (30.85 → 30.41 °C against
   27.7 °C measured) and reduced the walking responses. The mismatch is real but
   does not explain gap G4. A separate fat layer (roadmap Phase 2) would remove
   the mixing.
3. **The resting convection coefficient is high.** h₀ = 6 W/(m² K) is about 1.8
   times the whole-body natural convection measured on a manikin in still air
   (3.3–3.4 W/(m² K); radiation is modelled separately). It is a calibrated
   parameter with bounds 3–12, so the fits can move it, but its default needs a
   source specific to a socket surface or should move towards 3.4.
4. **Still to source:** residual-limb geometry, socket and liner density and
   specific heat, liner thickness and vapour escape, core and limb arterial
   temperature, walking metabolism, the moisture constants, the socket
   emissivity and the lesion parameters.
"""


def _fmt(v: str) -> str:
    if v == "":
        return ""
    x = float(v)
    if x == 0:
        return "0"
    if abs(x) < 1e-3 or abs(x) >= 1e5:
        mant, exp = f"{x:.3g}".split("e") if "e" in f"{x:.3g}" else (f"{x:.3g}", None)
        if exp is None:
            return mant
        return f"{mant}×10^{int(exp)}"
    return f"{x:g}"


def _model_range(r: dict) -> str:
    parts = []
    if r["pop_mean"]:
        s = f"{_fmt(r['pop_mean'])} ± {_fmt(r['pop_sd'])}"
        if r["pop_min"]:
            s += f", [{_fmt(r['pop_min'])}, {_fmt(r['pop_max'])}]"
        else:
            s += " (≥ 0)"
        parts.append("pop. " + s)
    if r["cal_low"]:
        parts.append(f"cal. {_fmt(r['cal_low'])}–{_fmt(r['cal_high'])}")
    if r["sens_low"]:
        parts.append(f"sens. {_fmt(r['sens_low'])}–{_fmt(r['sens_high'])}")
    return "; ".join(parts) or "–"


def _literature(r: dict) -> str:
    v, lo, hi = r["lit_value"], r["lit_low"], r["lit_high"]
    if not (v or lo):
        return "–"
    rng = f"{_fmt(lo)}–{_fmt(hi)}" if lo else ""
    if v and rng:
        return f"{_fmt(v)} ({rng})"
    return _fmt(v) if v else rng


def _cell(s: str) -> str:
    return s.replace("|", "\\|")


def read_rows(path: Path = CSV_PATH) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def render(rows: list[dict]) -> str:
    from amputee_thermal_model.subjects.generator import CONDITION_PARAMS

    out = [HEADER]
    counts = Counter(r["evidence"] for r in rows)
    out.append("## Summary\n")
    out.append(
        f"{len(rows)} parameters: {counts.get('S', 0)} sourced (S), "
        f"{counts.get('C', 0)} calibrated (C), {counts.get('A', 0)} assumed (A), "
        f"{counts.get('-', 0)} scenario settings or switches (–). Some rows carry two "
        "letters (for example S/A) and are counted under neither.\n"
    )
    out.append(FINDINGS)
    for group, title in GROUP_TITLES.items():
        grows = [r for r in rows if r["group"] == group]
        if not grows:
            continue
        out.append(f"## {title}\n")
        out.append(
            "| Parameter | Symbol | Default | Unit | Role | Model range | Evidence "
            "| Literature | Source and note |"
        )
        out.append("|---|---|---|---|---|---|---|---|---|")
        for r in grows:
            src = r["source"]
            note = r["note"]
            sn = "; ".join(x for x in (src, note) if x) or "–"
            out.append(
                "| "
                + " | ".join(
                    _cell(x)
                    for x in (
                        f"`{r['id']}`: {r['description']}",
                        r["symbol"],
                        _fmt(r["default"]),
                        r["unit"],
                        r["role"],
                        _model_range(r),
                        r["evidence"],
                        _literature(r),
                        sn,
                    )
                )
                + " |"
            )
        out.append("")
    out.append("## Condition priors\n")
    out.append(
        "Mean ± SD for each condition, read from `subjects.generator.CONDITION_PARAMS`. "
        "Values are truncated to the population bounds of each parameter. In lesion-free "
        "conditions the lesion perfusion is also drawn from 1 ± 0.25 within [0.5, 2] "
        "(ordinary regional variation).\n"
    )
    out.append("| Condition | " + " | ".join(t for _, t in CONDITION_COLUMNS) + " |")
    out.append("|---|" + "---|" * len(CONDITION_COLUMNS))
    for cond, pri in CONDITION_PARAMS.items():
        cells = []
        for key, _ in CONDITION_COLUMNS:
            m, sd = pri[key]
            cells.append(f"{m:g} ± {sd:g}" if sd else f"{m:g}")
        out.append(f"| {cond.replace('_', ' ')} | " + " | ".join(cells) + " |")
    out.append("")
    return "\n".join(out)


def main() -> int:
    MD_PATH.write_text(render(read_rows()), encoding="utf-8", newline="\n")
    print(f"wrote {MD_PATH.relative_to(ROOT)}")
    # The package ships a copy, so an installed web interface can show the
    # status tags and limits (roadmap 3.6).
    text = CSV_PATH.read_text(encoding="utf-8")
    PACKAGE_COPY.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {PACKAGE_COPY.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Build docs/model_formulation.pdf from docs/model_formulation.md.

Requires pandoc (``pip install pypandoc-binary`` provides it) and a XeLaTeX
installation (TeX Live or MiKTeX). The markdown file is the source of truth;
the PDF is regenerated from it and committed alongside it.

Usage:
    python scripts/build_formulation_pdf.py
"""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "model_formulation.md"
OUT = ROOT / "docs" / "model_formulation.pdf"


def prepare(text: str) -> tuple[str, str, str]:
    """Strip parts that only make sense on GitHub; return (title, subtitle, body)."""
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip()
    body = "\n".join(lines[1:])
    # The italic version line becomes the subtitle; the PDF link line is dropped.
    m = re.search(r"^\*(Describes model version[^*]*)\*\s*$", body, flags=re.M)
    subtitle = m.group(1) if m else ""
    body = re.sub(r"^\*Describes model version[^*]*\*\s*$", "", body, flags=re.M)
    body = re.sub(r"^\*\*PDF version:\*\*.*$", "", body, flags=re.M)
    # The hand-written contents list is replaced by LaTeX's table of contents.
    body = re.sub(r"^## Contents\n.*?^---\s*$", "", body, flags=re.M | re.S)
    # Horizontal rules between sections are visual noise on paper.
    body = re.sub(r"^---\s*$", "", body, flags=re.M)
    # Sections are numbered in their headings already.
    return title, subtitle, body


def main() -> int:
    try:
        import pypandoc
    except ImportError:
        print("pandoc not found: pip install pypandoc-binary", file=sys.stderr)
        return 1

    title, subtitle, body = prepare(SRC.read_text(encoding="utf-8"))
    header = (
        r"\usepackage{float}\floatplacement{table}{H}"
        "\n"
        r"\usepackage{xurl}"
        "\n"
        r"\renewcommand{\arraystretch}{1.2}"
    )
    with tempfile.TemporaryDirectory() as tmp:
        hfile = Path(tmp) / "header.tex"
        hfile.write_text(header, encoding="utf-8")
        pypandoc.convert_text(
            body,
            "pdf",
            format="markdown+tex_math_dollars+autolink_bare_uris-yaml_metadata_block",
            outputfile=str(OUT),
            extra_args=[
                "--pdf-engine=xelatex",
                "--toc",
                "--toc-depth=2",
                f"--include-in-header={hfile}",
                f"--metadata=title:{title}",
                f"--metadata=subtitle:{subtitle}",
                "--metadata=author:Chrispin Kabuya and Batsirai Magunje",
                "-V",
                "geometry:margin=2.2cm",
                "-V",
                "mainfont=Cambria",
                "-V",
                "mathfont=Cambria Math",
                "-V",
                "fontsize=10pt",
                "-V",
                "colorlinks=true",
                "-V",
                "linkcolor=blue",
                "-V",
                "urlcolor=blue",
            ],
        )
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

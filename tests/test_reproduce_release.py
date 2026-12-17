"""Release logs carry no local paths (scripts/reproduce_release.py)."""

import sys
from pathlib import Path, PureWindowsPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from reproduce_release import manifest_command, scrub_paths  # noqa: E402


def test_scrub_paths_both_slash_styles():
    root = (
        Path(PureWindowsPath(r"C:\Users\someone\proj"))
        if sys.platform == "win32"
        else Path("/home/someone/proj")
    )
    home = root.parent
    text = f"{root}\\src\\a.py and {root.as_posix()}/b.py and {home}/x"
    out = scrub_paths(text, root, home)
    assert "someone" not in out
    assert out.count("<repo>") == 2 and "<home>" in out


def test_manifest_command_has_no_local_paths():
    root = (
        Path(PureWindowsPath(r"C:\Users\someone\proj"))
        if sys.platform == "win32"
        else Path("/home/someone/proj")
    )
    out_json = str(root / "docs" / "changes" / "metrics" / "release_v9" / "x.json")
    cmd = [sys.executable, "scripts/x.py", "--json", out_json]
    rec = manifest_command(cmd, root, root.parent)
    assert rec[0] == Path(sys.executable).name
    assert rec[1] == "scripts/x.py"
    assert "someone" not in " ".join(rec)
    assert rec[3].startswith("<repo>")

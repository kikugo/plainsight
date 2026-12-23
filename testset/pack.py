"""Puts the test set into one zip that works on its own. Run: python -m testset.pack   (writes dist/)"""
from __future__ import annotations

import zipfile
from pathlib import Path

from testset.score import VERSION

HERE = Path(__file__).parent


def pack(folder: Path = HERE.parent / "dist") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    name = f"plainsight-testset-{VERSION}"
    files = [HERE / n for n in ("README.md", "LICENSE", "manifest.json", "score.py") if (HERE / n).exists()] + sorted((HERE / "eml").glob("*.eml"))
    out = folder / f"{name}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for file in files:
            # A fixed date, so the same content always gives the same zip.
            info = zipfile.ZipInfo(f"{name}/{file.relative_to(HERE).as_posix()}", (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, file.read_bytes())
    return out


if __name__ == "__main__":
    made = pack()
    print(made, f"{made.stat().st_size // 1024} KB")

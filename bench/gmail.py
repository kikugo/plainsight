"""Runs PlainSight on the six emails that were shown in real Gmail, and compares marker by marker.

Run: python -m bench.gmail   (writes results/gmail-mode.json)
"""
from __future__ import annotations

import json
from pathlib import Path

from plainsight import Reader

ROOT = Path(__file__).parent.parent


def main() -> None:
    real = json.loads((ROOT / "results/gmail.json").read_text())["cases"]
    where = {c["case"]: c for c in json.loads((ROOT / "testset/gmail/expected.json").read_text())}
    rows = {c["case"]: {**{k: c[k] for k in ("id", "group", "how", "gmail_shows")}, "returned": {}} for c in real}
    with Reader() as reader:
        for n in range(1, 7):
            html = (ROOT / f"testset/gmail/{n}.html").read_text()
            for app in ("gmail", "browser", "unknown"):
                text = "".join(reader.read_html(html, mail_app=app).text.split())
                for case, w in where.items():
                    if w["email"] == n:
                        rows[case]["returned"][app] = w["marker"] in text
    (ROOT / "results/gmail-mode.json").write_text(json.dumps(list(rows.values()), indent=1, ensure_ascii=False) + "\n")
    for app in ("gmail", "browser", "unknown"):
        extra = [r["id"] for r in rows.values() if r["returned"][app] and not r["gmail_shows"]]
        lost = [r["id"] for r in rows.values() if r["gmail_shows"] and not r["returned"][app]]
        print(app, "| returned though Gmail hides it:", len(extra), extra, "| left out though Gmail shows it:", len(lost), lost if app == "gmail" else "")


if __name__ == "__main__":
    main()

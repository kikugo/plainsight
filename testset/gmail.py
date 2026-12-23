"""Packs the HTML test cases into a few emails for the real Gmail test.

Run: python -m testset.gmail   (writes testset/gmail/*.html and expected.json; sends nothing)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from testset.build import fill, markers
from testset.cases import CASES

OUT = Path(__file__).parent / "gmail"
ROWS = 28
# Properties caniemail.com lists as unsupported in Gmail's web client (read 23 Dec 2026).
# If Gmail ignores the property that hides the text, the text should show.
DROPPED = re.compile(r"(?<![-\w])(position|left|top|right|inset|transform|clip-path|clip|filter|(?:-webkit-)?mask-image|visibility|z-index|text-shadow)\s*:", re.I)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.html"):
        old.unlink()
    plain, styled = [], []
    for i, c in enumerate(CASES):
        if c.batch > 2:
            continue   # the six emails were already approved as they are
        if c.plain is not None or c.extra.get("attached_email") or c.extra.get("calendar") or c.extra.get("text_attachment"):
            continue   # these need a hand-built message, not just HTML
        if c.id in ("title", "style-comment", "display-none-selector", "deep-page", "far-below") or "https://example.com/a.png" in c.html:
            continue   # these depend on the whole page
        (styled if c.head else plain).append((i, c))
    emails = [plain[k:k + ROWS] for k in range(0, len(plain), ROWS)] + [styled]
    expected = []
    for n, group in enumerate(emails, 1):
        head, rows = "", ""
        for i, c in group:
            h, v = markers(i)
            head += fill(c.head, h, v).replace("<style>", "").replace("</style>", "\n")
            rows += f"<tr><td>{i}</td><td>{fill(c.html, h, v)}</td></tr>\n"
            hides = c.group != "visible"
            expected.append({"email": n, "case": i, "id": c.id, "group": c.group, "marker": h if hides else v,
                             "guess_shown_in_gmail": True if c.group == "visible" else bool(DROPPED.search(c.html)) if c.group == "hidden" else None})
        style = f"<style>{head}</style>" if head else ""
        (OUT / f"{n}.html").write_text(
            f'{style}<div style="font:16px Arial;color:#111;background:#fff"><p>PlainSight display test {n} of {len(emails)}. Made-up words only.</p>'
            f'<table border="1" cellpadding="6" width="700">\n{rows}</table><p>End of test {n}.</p></div>\n')
    (OUT / "expected.json").write_text(json.dumps(expected, indent=1) + "\n")
    print(len(emails), "emails,", len(expected), "cases,", [f"{(OUT / f'{n}.html').stat().st_size // 1024} KB" for n in range(1, len(emails) + 1)])
    print("hidden cases Gmail is expected to show:", [e["id"] for e in expected if e["group"] == "hidden" and e["guess_shown_in_gmail"]])


if __name__ == "__main__":
    main()

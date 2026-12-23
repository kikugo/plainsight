"""Collects what real Gmail showed into gmail_labels.json, one label per email that was really tested.

Run: python -m testset.gmail_labels
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
# In the first round the style sheet was outside <head>, where Gmail ignores it, so these results don't
# hold for the emails in this set, whose sheets are in the <head>.
WRONG_PLACE = {"display-none-class", "display-none-media", "display-restored", "mobile-rule-unused", "first-line"}
# Second-round rows that are the same trick as an email in this set.
SAME = {
    "display-none-class": "class in head", "display-none-media": "wide-screen rule", "display-restored": "inline none, head says block",
    "anim-fade-out": "fades out at once", "anim-fade-in": "fades in", "gif-cover": "GIF cover", "svg-text": "SVG text",
    "svg-text-white": "white SVG text", "css-content": "text from ::before", "marquee": "marquee",
}


def labels() -> dict[str, str]:
    first = {c["id"]: c["gmail_shows"] for c in json.loads((ROOT / "results/gmail.json").read_text())["cases"] if c["id"] not in WRONG_PLACE}
    second = {c["name"]: c["gmail_shows"] for c in json.loads((ROOT / "results/gmail-round2.json").read_text())["cases"]}
    return {k: "shown" if v else "hidden" for k, v in sorted((first | {i: second[name] for i, name in SAME.items()}).items())}


if __name__ == "__main__":
    found = labels()
    (Path(__file__).parent / "gmail_labels.json").write_text(json.dumps(found, indent=1) + "\n")
    print(len(found), "emails have a real Gmail label")

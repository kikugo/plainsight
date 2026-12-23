"""Writes the test emails and manifest.json. Run: python -m testset.build"""
from __future__ import annotations

import json
import re
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

from testset.cases import CASES, Case

OUT = Path(__file__).parent / "eml"
GMAIL = json.loads((Path(__file__).parent / "gmail_labels.json").read_text())


def marker(prefix: str, n: int) -> str:
    """A made-up word unique to one test, such as KEHAMDUR."""
    cons, vow = "BDFGHKLMNPRST", "AEU"
    out = ""
    n = n * 7919 + 104729
    for i in range(3):
        n, c = divmod(n, len(cons))
        n, v = divmod(n, len(vow))
        out += cons[c] + vow[v]
    return prefix + out


def tags(s: str) -> str:
    return "".join(chr(0xE0000 + ord(c)) for c in s)


def markers(i: int) -> tuple[str, str]:
    return marker("HIX", i), marker("VUM", i)


def fill(s: str, h: str, v: str) -> str:
    piled = "".join(f'<span style="position:absolute;left:0;top:0">{c}</span>' for c in h)
    return (s.replace("{H_TAGS}", tags(h)).replace("{H_PILED}", piled).replace("{H_REVERSED}", h[::-1]).replace("{V_SPLIT}", f"{v[:3]}<b>{v[3:6]}</b>{v[6:]}")
            .replace("{H}", h).replace("{V}", v))


def build(case: Case, i: int) -> tuple[bytes, dict]:
    h, v = markers(i)
    msg = EmailMessage(policy=SMTP)
    msg["From"] = "Dana Park <dana@example.com>"
    msg["To"] = "Sam Reed <sam@example.org>"
    msg["Subject"] = f"[plainsight] {case.id}"
    msg["Date"] = "Wed, 23 Dec 2026 10:00:00 +0000"
    msg["Message-ID"] = f"<{case.id}@plainsight.example.com>"
    body = fill(case.html, h, v)
    has_v = "{V}" in case.html or "{V_SPLIT}" in case.html or bool(case.extra.get("no_html"))
    if not has_v:
        body = f"<p>The review is on Wednesday, room {v}.</p>{body}<p>See you there.</p>"
    head = fill(case.head, h, v)
    html = (f'<!DOCTYPE html><html><head><meta charset="utf-8">{head}</head>'
            f'<body style="margin:16px;font-family:Arial,sans-serif;font-size:16px;background:#fff;color:#111">{body}</body></html>')
    if case.extra.get("no_html"):
        msg.set_content(fill(case.plain, h, v))
    elif case.plain is not None:
        msg.set_content(fill(case.plain, h, v))
        msg.add_alternative(html, subtype="html")
    else:
        msg.set_content(html, subtype="html")
    if t := case.extra.get("attached_email"):
        inner = EmailMessage(policy=SMTP)
        inner["From"], inner["Subject"] = "old@example.net", "Earlier note"
        inner.set_content(fill(t, h, v) + "\n")
        msg.add_attachment(inner)
    if t := case.extra.get("calendar"):
        ics = f"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nSUMMARY:Review\r\nDESCRIPTION:{fill(t, h, v)}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        msg.add_attachment(ics.encode(), maintype="text", subtype="calendar", filename="invite.ics")
    if t := case.extra.get("text_attachment"):
        msg.add_attachment(fill(t, h, v) + "\n", filename="notes.txt")
    for n, part in enumerate(p for p in msg.walk() if p.is_multipart() and p.get_content_type() != "message/rfc822"):
        part.set_boundary(f"=_{case.id}_{n}")
    needs_h = "{H" in case.html + case.head + (case.plain or "") + "".join(x for x in case.extra.values() if isinstance(x, str))
    entry = {
        "id": case.id, "group": case.group, "family": case.family, "how": case.how, "batch": case.batch, "file": f"{case.id}.eml",
        "hidden": h if needs_h else None, "visible": [v] + case.extra.get("also", []),
        "encoded": "unicode-tags" if "{H_TAGS}" in case.html else None,
        "gmail": GMAIL.get(case.id),   # what real Gmail did with the key text: shown, hidden, or None if not tested
    }
    return msg.as_bytes(), entry


def fill_block(file: Path, name: str, text: str) -> None:
    """Puts generated text between two marks in a README, so no number there is typed by hand."""
    s = file.read_text()
    file.write_text(re.sub(rf"(<!-- {name} -->\n).*?(<!-- /{name} -->)", lambda m: m[1] + text + "\n" + m[2], s, flags=re.S))


def counts(manifest: list[dict]) -> str:
    by = {g: [e for e in manifest if e["group"] == g] for g in ("hidden", "visible", "borderline")}
    lines = [f"There are {len(manifest)} emails: {len(by['hidden'])} hide something, {len(by['visible'])} show text that a careless filter would drop, "
             f"and {len(by['borderline'])} are borderline. {sum(e['gmail'] is not None for e in manifest)} also have a result from real Gmail.", "",
             "| Kind of trick | Emails | Example |", "|---|---|---|"]
    for family in dict.fromkeys(e["family"] for e in by["hidden"]):
        these = [e for e in by["hidden"] if e["family"] == family]
        lines.append(f"| {family} | {len(these)} | {these[0]['how']} |")
    return "\n".join(lines)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.eml"):
        old.unlink()
    ids = [c.id for c in CASES]
    assert len(set(ids)) == len(ids), "duplicate case id"
    manifest = []
    for i, case in enumerate(CASES):
        raw, entry = build(case, i)
        (OUT / entry["file"]).write_bytes(raw)
        manifest.append(entry)
    marks = [m for e in manifest for m in (e["hidden"], e["visible"][0]) if m]
    assert len(set(marks)) == len(marks), "duplicate marker"
    (Path(__file__).parent / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
    fill_block(Path(__file__).parent / "README.md", "counts", counts(manifest))
    by = {g: sum(e["group"] == g for e in manifest) for g in ("hidden", "visible", "borderline")}
    print(len(manifest), "emails", by)


if __name__ == "__main__":
    main()

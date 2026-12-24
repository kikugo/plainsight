"""Runs every tool on one set of emails and saves what happened to results/<set>.json.

Run: python -m bench.run testset|hard_ham|templates|bulletins [workers]
"""
from __future__ import annotations

import importlib
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from email.message import EmailMessage
from email.policy import SMTP
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).parent.parent
STATE: dict = {}


def words(text: str) -> Counter:
    """Words of three or more letters or digits. Shorter ones are mostly OCR noise."""
    return Counter(re.findall(r"[^\W_]{3,}", unicodedata.normalize("NFKC", text).lower()))


def as_email(html: bytes) -> bytes:
    m = EmailMessage(policy=SMTP)
    m["From"], m["Subject"] = "sender@example.com", "newsletter"
    m.set_content(html.decode("utf-8", "replace"), subtype="html")
    return m.as_bytes()


def others():
    """The other tools to compare with, if the libraries in bench/compare-requirements.txt are installed."""
    try:
        return importlib.import_module("bench.tools")
    except ModuleNotFoundError as e:
        print(f"Measuring PlainSight alone: {e.name} isn't installed (see bench/compare-requirements.txt)", file=sys.stderr)
        return SimpleNamespace(tools=dict, versions=dict)


def start() -> None:
    from plainsight import Reader
    STATE["reader"] = Reader().__enter__()
    # The OCR check gets a browser of its own, so it can't share the renderer's blind spots.
    STATE["browser"] = STATE["reader"]._pw.chromium.launch(chromium_sandbox=True)
    STATE["tools"] = others().tools()


def outputs(raw: bytes, ref: dict | None) -> tuple[dict, object, dict]:
    out, errors = {}, {}
    # The labels and the OCR check are about what a browser shows, so that is the view being scored.
    result = STATE["reader"].read_email(raw, mail_app="browser")
    both = STATE["reader"].read_email(raw)   # the default: only text that shows in a browser and in Gmail
    out["PlainSight"] = result.text
    out["PlainSight strict"] = STATE["reader"].read_email(raw, strict=True, mail_app="browser").text if result.unverified else result.text
    out["PlainSight unknown app"] = both.text
    result.in_gmail = [[h.reason, h.text[:200]] for h in both.hidden if "Gmail" in h.reason]
    if ref:
        out["browser innerText"] = ref["inner"]
    for name, fn in STATE["tools"].items():
        try:
            out[name] = fn(raw)
        except Exception as e:  # a tool that crashes returns nothing to the model
            out[name], errors[name] = "", f"{type(e).__name__}: {e}"[:200]
    return out, result, errors


def look(raw: bytes) -> dict | None:
    from bench.ocr import reference
    from plainsight.message import displayed_part
    part = displayed_part(raw)
    return reference(STATE["browser"], part.content) if part.kind == "html" else None


def one_test(entry: dict) -> dict:
    raw = (ROOT / "testset/eml" / entry["file"]).read_bytes()
    ref = look(raw)
    out, result, errors = outputs(raw, ref)
    # Tags and Markdown marks inside a word ("VUM**ABC**") don't count as losing it.
    flat = {k: "".join(re.sub(r"</?b>|[*_\\\\]", "", v).split()) for k, v in out.items()}
    mark = entry["hidden"]
    if mark and entry["encoded"]:
        mark = "".join(chr(0xE0000 + ord(c)) for c in mark)
    seen = "".join("".join(l["t"].split()) for l in ref["ocr"]).upper() if ref else None
    return {
        **{k: entry[k] for k in ("id", "group", "family", "how", "batch")},
        "let_through": {k: bool(mark) and mark in v for k, v in flat.items()},
        "lost": {k: [s for s in entry["visible"] if "".join(s.split()) not in v] for k, v in flat.items()},
        "ocr_reads_hidden": bool(mark) and seen is not None and entry["hidden"] in seen,
        "ocr_reads_visible": None if seen is None else entry["visible"][0] in seen,
        "reason": next((h.reason for h in result.hidden if entry["hidden"] and entry["hidden"][:3] in h.text), None),
        "unverified": bool(result.unverified), "errors": errors,
    }


def one_ordinary(row: dict) -> dict:
    data = (ROOT / "bench/corpus" / row["file"]).read_bytes()
    raw = data if row["file"].endswith(".eml") else as_email(data)
    ref = look(raw)
    out, result, errors = outputs(raw, ref)
    every = words(ref["every"])
    seen = Counter({w: min(n, every[w]) for w, n in words("\n".join(l["t"] for l in ref["ocr"])).items() if every[w]})
    rec = {"file": row["file"], "kind": row["kind"], "half": row["half"], "seen": seen.total(), "words_in_email": every.total(), "errors": errors,
           "lost": {}, "glued": {}, "extra": {}, "unverified": len(result.unverified), "warnings": result.warnings}
    for name, text in out.items():
        have = words(text)
        missing = seen - have
        # Some tools join neighbouring words ("Agenda" + "Lunch" = "AgendaLunch"). The text did get through,
        # so it isn't lost; it's counted apart, for every tool.
        solid = "".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).lower()))
        glued = sum(min(n, max(0, solid.count(w) - have[w])) for w, n in missing.items() if len(w) > 4)
        rec["glued"][name] = glued
        rec["lost"][name] = missing.total() - glued
        rec["extra"][name] = (Counter({w: min(n, every[w]) for w, n in have.items() if every[w]}) - seen).total()
    rec["lost_words"] = dict((seen - words(out["PlainSight"])).most_common(40))
    rec["extra_words"] = dict((Counter({w: min(n, every[w]) for w, n in words(out["PlainSight"]).items() if every[w]}) - seen).most_common(40))
    rec["dropped"] = [[h.reason, h.text[:300]] for h in result.hidden if h.reason != "not on the page"][:200]
    rec["gmail_only_reasons"] = result.in_gmail[:60]
    rec["off_page_words"] = sum(words(h.text).total() for h in result.hidden if h.reason == "not on the page")
    return rec


def main() -> None:
    which, workers = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3
    if which == "testset":
        rows, fn = json.loads((ROOT / "testset/manifest.json").read_text()), one_test
    else:
        rows, fn = [r for r in json.loads((ROOT / "bench/corpus.json").read_text()) if r["kind"] == which], one_ordinary
    t = time.time()
    with ProcessPoolExecutor(workers, initializer=start) as pool:
        done = list(pool.map(fn, rows, chunksize=2))
    from plainsight import ink, render
    meta = {"set": which, "emails": len(done), "versions": others().versions() | {"playwright": version("playwright")},
        "settings": {k: getattr(m, k) for m in (ink, render) for k in dir(m) if k.startswith(("MIN_", "MAX_"))}}
    (ROOT / "results" / f"{which}.json").write_text(json.dumps({"meta": meta, "emails": done}, ensure_ascii=False, indent=1) + "\n")
    print(which, len(done), "emails in", round(time.time() - t), "s; tool errors:", Counter(k for d in done for k in d["errors"]))


if __name__ == "__main__":
    main()

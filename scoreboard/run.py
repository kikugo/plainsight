"""Scores every connector and library, and saves scoreboard/results.json.

Run: SCOREBOARD_BUILD=<built bundles> SCOREBOARD_SRC=<sources> python -m scoreboard.run
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bench.run import as_email, words
from bench.tools import tools, versions
from plainsight import Reader
from plainsight.message import displayed_part
from scoreboard.connectors import HERE, JS, javascript, llama_index, wh1isper
from testset.score import score

ROOT = HERE.parent
SRC = Path(os.environ["SCOREBOARD_SRC"])


def newsletters() -> list[tuple[str, bytes, dict]]:
    """The held-out ordinary emails and what OCR read on them, from the benchmark's cache."""
    import hashlib
    from bench.ocr import CACHE, MAY_MOVE
    out = []
    for r in json.loads((ROOT / "bench/corpus.json").read_text()):
        if r["half"] != "held-out":
            continue
        data = (ROOT / "bench/corpus" / r["file"]).read_bytes()
        raw = data if r["file"].endswith(".eml") else as_email(data)
        html = displayed_part(raw).content
        key = hashlib.sha256(html.encode()).hexdigest() + ("-live" if MAY_MOVE.search(html) else "")
        ref = json.loads((CACHE / f"{key}.json").read_text())
        every = words(ref["every"])
        out.append((r["file"], raw, Counter({w: min(n, every[w]) for w, n in words("\n".join(x["t"] for x in ref["ocr"])).items() if every[w]})))
    return out


def lost(text: str, seen: Counter) -> int:
    """As in the benchmark: words glued to a neighbour aren't lost."""
    have = words(text)
    missing = seen - have
    solid = "".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).lower()))
    return missing.total() - sum(min(n, max(0, solid.count(w) - have[w])) for w, n in missing.items() if len(w) > 4)


def main() -> None:
    tests = {p.read_bytes(): p.stem for p in sorted((ROOT / "testset/eml").glob("*.eml"))}
    news = newsletters()
    everything = list(tests) + [raw for _, raw, _ in news]

    def js(name: str, **extra):
        return dict(zip(everything, javascript(name, everything, **extra)))
    with ThreadPoolExecutor(5) as pool:
        jobs = {n: pool.submit(js, n) for n in JS} | {"nikolausm, markdown field": pool.submit(js, "nikolausm", only="markdown")}
        done = {n: j.result() for n, j in jobs.items()}

    def lookup(answers: dict):
        def tool(raw: bytes) -> str:
            if "error" in answers[raw]:
                raise RuntimeError(answers[raw]["error"])
            return answers[raw]["text"]
        return tool
    every = {n: lookup(a) for n, a in done.items()} | {
        "wh1isper": wh1isper(SRC / "Wh1isper_mcp-email-server"), "llama_index": llama_index(SRC / "llama_gmail.py")} | tools()
    out = {}
    for name, fn in every.items():
        crashed = n_lost = 0
        emptied = []
        for file, raw, seen in news:
            try:
                text = fn(raw) or ""
                n_lost += lost(text, seen)
                if seen and not text.strip():
                    emptied.append(file)
            except Exception:
                crashed += 1
                n_lost += seen.total()
        out[name] = {v: score(fn, view=v) for v in ("browser", "gmail")} | {
            "newsletters": {"emails": len(news), "words": sum(s.total() for *_, s in news), "lost": n_lost, "crashed": crashed, "emptied": emptied}}
        print(name.ljust(28), *(f"{v}: {len(out[name][v]['hidden']['let_through'])}/{out[name][v]['hidden']['emails']} through, {len(out[name][v]['visible']['lost'])} lost |" for v in ("browser", "gmail")),
              f"words lost {100 * n_lost / out[name]['newsletters']['words']:.2f}% crashed {crashed}", flush=True)
    with Reader() as r:
        for v in ("browser", "gmail"):
            out.setdefault("PlainSight", {})[v] = score(lambda raw: r.read_email(raw, mail_app=v).text, view=v)
    for v, x in out["PlainSight"].items():
        print("PlainSight", v, len(x["hidden"]["let_through"]), "through,", x["visible"]["lost"], "lost, crashed", x["crashed"])
        if x["crashed"]:
            raise SystemExit("PlainSight failed on some emails; not saving")
    out["versions"] = versions()
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())

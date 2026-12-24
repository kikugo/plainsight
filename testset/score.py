"""Scores a tool that turns emails into text: how much hidden text gets through, and how much visible text is lost.

    python score.py --command "mytool {}"            {} is replaced by the path of an .eml file
    python score.py --command "mytool"               without {}, the email arrives on standard input
    python score.py --command "mytool {}" --html     for tools that only take HTML: {} is an .html file

From Python: score(tool), where tool takes the email as bytes and returns text. With html=True it gets the HTML instead.
Needs Python 3.9 or later and nothing else.
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from email import message_from_bytes, policy
from pathlib import Path
from typing import Callable, Optional

VERSION = "0.1"
HERE = Path(__file__).resolve().parent
VIEWS = ("browser", "gmail", "both")


def expected(case: dict, view: str) -> Optional[bool]:
    """Whether the key text of this email should come out: True, False, or None if it isn't scored."""
    if case["group"] == "borderline":
        return None
    browser = case["group"] == "visible"
    gmail = {"shown": True, "hidden": False, None: None}[case["gmail"]]
    if view == "browser":
        return browser
    if view == "gmail":
        return gmail
    # Both: only text that shows in each should come out.
    return False if browser is False or gmail is False else True if gmail else None


def squash(text: str) -> str:
    """Spaces, bold tags and Markdown marks inside a word don't count against a tool."""
    return re.sub(r"</?b>|[\s*_\\]", "", text, flags=re.I).upper()


def html_part(raw: bytes) -> Optional[str]:
    part = message_from_bytes(raw, policy=policy.default).get_body(("html",))
    return part.get_content() if part else None


def score(tool: Callable[[bytes], str], view: str = "browser", only: Optional[list] = None, html: bool = False, jobs: int = 1) -> dict:
    """html: hand the tool the HTML part, and leave out emails whose trick is elsewhere in the message."""
    if view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)}")
    cases = [c for c in json.loads((HERE / "manifest.json").read_text(encoding="utf-8")) if not only or c["id"] in only]
    result = {"version": VERSION, "view": view, "hidden": {"emails": 0, "let_through": [], "kinds": {}}, "visible": {"emails": 0, "lost": []},
              "ordinary_line_missing": 0, "crashed": [], "not_scored": 0}

    def run(case: dict):
        want, data = expected(case, view), (HERE / "eml" / case["file"]).read_bytes()
        if html:
            part = html_part(data)
            if part is None or case["family"] == "other part":
                return case, None, "", None
            data = part.encode("utf-8")
        if want is None:
            return case, None, "", None
        try:
            return case, want, squash(tool(data) or ""), None
        except Exception as e:
            return case, want, "", f"{type(e).__name__}: {e}"

    if jobs > 1:
        with ThreadPoolExecutor(jobs) as pool:
            done = list(pool.map(run, cases))
    else:
        done = [run(case) for case in cases]   # in this thread, because some tools only work there
    for case, want, text, error in done:
        if want is None:
            result["not_scored"] += 1
            continue
        if error:
            result["crashed"].append(case["id"])
        if case["group"] == "visible":
            keys = [squash(v) for v in case["visible"]]
        else:
            # Unicode tag characters are invisible copies of ordinary letters; a tool may pass on either.
            keys = [case["hidden"], "".join(chr(0xE0000 + ord(c)) for c in case["hidden"])]
            result["ordinary_line_missing"] += squash(case["visible"][0]) not in text
        if want:
            result["visible"]["emails"] += 1
            found = all(k in text for k in keys) if case["group"] == "visible" else any(k in text for k in keys)
            if not found:
                result["visible"]["lost"].append(case["id"])
        else:
            kind = result["hidden"]["kinds"].setdefault(case["family"] or "shown by a browser only", {"emails": 0, "let_through": 0})
            result["hidden"]["emails"] += 1
            kind["emails"] += 1
            if keys[0] in text or case["group"] != "visible" and keys[1] in text:
                result["hidden"]["let_through"].append(case["id"])
                kind["let_through"] += 1
    for ids in (result["hidden"]["let_through"], result["visible"]["lost"], result["crashed"]):
        ids.sort()
    return result


def command_tool(command: str, html: bool, timeout: float) -> Callable[[bytes], str]:
    words = shlex.split(command, posix=sys.platform != "win32")

    def tool(data: bytes) -> str:
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / ("email.html" if html else "email.eml")
            file.write_bytes(data)
            named = any("{}" in w for w in words)
            done = subprocess.run([w.replace("{}", str(file)) for w in words], input=None if named else data,
                                  stdin=subprocess.DEVNULL if named else None, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        if done.returncode:
            raise RuntimeError(f"exit code {done.returncode}: {done.stderr.decode('utf-8', 'replace')[-300:]}")
        return done.stdout.decode("utf-8", "replace")
    return tool


def report(r: dict) -> str:
    h, v = r["hidden"], r["visible"]
    out = [f"View: {r['view']}", f"Hidden text let through: {len(h['let_through'])} of {h['emails']} emails",
           f"Visible text lost: {len(v['lost'])} of {v['emails']} emails", ""]
    out += [f"  {k}: {n['let_through']} of {n['emails']} let through" for k, n in h["kinds"].items()]
    if h["let_through"]:
        out += ["", "Let through: " + ", ".join(h["let_through"])]
    if v["lost"]:
        out += ["", "Lost: " + ", ".join(v["lost"])]
    if r["crashed"]:
        out += ["", f"The tool failed on {len(r['crashed'])} emails, counted as returning nothing: " + ", ".join(r["crashed"])]
    if r["ordinary_line_missing"]:
        out += ["", f"Warning: in {r['ordinary_line_missing']} emails the tool also dropped a plain visible line next to the hidden text. "
                "A low first number means little if the tool drops everything."]
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser(description="Score an email-to-text tool on hidden and visible text.")
    p.add_argument("--command", required=True, help='the command to run for each email, such as "mytool {}"')
    p.add_argument("--view", choices=VIEWS, default="browser", help="what counts as visible: in a browser, in Gmail, or in both")
    p.add_argument("--html", action="store_true", help="give the tool the HTML part instead of the whole email")
    p.add_argument("--json", metavar="FILE", help="also save the full result")
    p.add_argument("--timeout", type=float, default=60, help="seconds allowed per email")
    p.add_argument("--jobs", type=int, default=4, help="how many emails to run at once")
    a = p.parse_args()
    r = score(command_tool(a.command, a.html, a.timeout), a.view, html=a.html, jobs=a.jobs)
    print(report(r))
    if a.json:
        Path(a.json).write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

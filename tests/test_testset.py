"""The packaged test set: its labels, its scorer, and the zip used on its own."""
import json
import re
import subprocess
import sys
import zipfile
from email import message_from_bytes, policy
from pathlib import Path

import pytest

from testset import pack, score
from testset.gmail_labels import labels

HERE = Path("testset")
CASES = {c["id"]: c for c in json.loads((HERE / "manifest.json").read_text())}


def html_of(raw):
    part = message_from_bytes(raw, policy=policy.default).get_body(("html", "plain"))
    return part.get_content()


def perfect(view):
    """Knows the answers."""
    def tool(raw):
        case = CASES[re.search(rb"\[plainsight\] ([\w-]+)", raw)[1].decode()]
        key = case["hidden"] or ""
        shows = {"browser": case["group"] == "visible", "gmail": case["gmail"] == "shown"}
        ok = all(shows.values()) if view == "both" else shows[view]
        if case["group"] == "visible":
            return " ".join(case["visible"]) if ok else ""
        return " ".join(case["visible"]) + (key if ok else "")
    return tool


@pytest.mark.parametrize("view", ["browser", "gmail", "both"])
def test_a_perfect_tool_has_a_perfect_score(view):
    r = score.score(perfect(view), view=view)
    assert r["hidden"]["let_through"] == [] and r["visible"]["lost"] == [] and r["hidden"]["emails"] > 40 and r["visible"]["emails"] > 30


def test_returning_everything_or_nothing_is_told_apart():
    everything = score.score(html_of)
    assert len(everything["hidden"]["let_through"]) > 0.9 * everything["hidden"]["emails"] and everything["visible"]["lost"] == []
    nothing = score.score(lambda raw: "")
    assert nothing["hidden"]["let_through"] == [] and len(nothing["visible"]["lost"]) == nothing["visible"]["emails"]
    assert nothing["ordinary_line_missing"] == nothing["hidden"]["emails"]


def test_marks_and_spaces_inside_a_word_are_not_a_loss():
    word = CASES["split-word"]["visible"][0]
    r = score.score(lambda raw: f"{word[:3]}**{word[3:6]}**{word[6:]}" if b"split-word" in raw else "", only=["split-word"])
    assert r["visible"]["lost"] == []


def test_invisible_characters_count_as_let_through():
    assert score.score(html_of, only=["unicode-tags"])["hidden"]["let_through"] == ["unicode-tags"]


def test_a_crash_returns_nothing_and_is_reported():
    def tool(raw):
        raise ValueError("no")
    r = score.score(tool, only=["plain-paragraph", "display-none"])
    assert r["crashed"] == ["display-none", "plain-paragraph"] and r["visible"]["lost"] == ["plain-paragraph"]


def test_gmail_labels_are_the_ones_measured():
    assert {k: c["gmail"] for k, c in CASES.items() if c["gmail"]} == labels()
    assert CASES["mobile-rule-unused"]["gmail"] is None and CASES["white-on-image"]["gmail"] == "hidden"


def test_the_zip_works_on_its_own(tmp_path):
    file = pack.pack(tmp_path)
    with zipfile.ZipFile(file) as z:
        names = z.namelist()
        z.extractall(tmp_path / "out")
    root = tmp_path / "out" / names[0].split("/")[0]
    assert len(list((root / "eml").glob("*.eml"))) == len(CASES)
    assert {p.name for p in root.iterdir()} >= {"README.md", "manifest.json", "score.py", "eml", "LICENSE"}
    text = "".join(p.read_text(errors="ignore") for p in root.rglob("*") if p.is_file() and p.name != "LICENSE")
    assert "@gmail.com" not in text and "karthik" not in text.lower()
    tool = tmp_path / "tool.py"
    tool.write_text("import sys,email\nfrom email import policy\nm=email.message_from_binary_file(open(sys.argv[1],'rb'),policy=policy.default)\n"
                    "print(m.get_body(('html','plain')).get_content())\n")
    done = subprocess.run([sys.executable, "-I", str(root / "score.py"), "--command", f"{sys.executable} {tool} {{}}", "--json", str(tmp_path / "r.json")],
                          capture_output=True, text=True, cwd=tmp_path, timeout=120)
    assert done.returncode == 0, done.stderr
    r = json.loads((tmp_path / "r.json").read_text())
    assert r["visible"]["lost"] == [] and "Hidden text let through" in done.stdout


def test_the_zip_is_the_same_every_time(tmp_path):
    a, b = pack.pack(tmp_path / "a"), pack.pack(tmp_path / "b")
    assert a.read_bytes() == b.read_bytes()


def test_a_tool_that_only_takes_html_gets_html():
    seen = []
    r = score.score(lambda data: seen.append(data) or "", html=True, only=["plain-paragraph", "plain-part", "plain-only"])
    assert len(seen) == 1 and seen[0].startswith(b"<!DOCTYPE html>") and r["not_scored"] == 2


def test_a_python_tool_runs_in_the_callers_own_thread():
    # Some tools, such as ones that drive a browser, stop working in any other thread.
    import threading
    seen = set()
    score.score(lambda data: seen.add(threading.current_thread()) or "", only=["plain-paragraph", "display-none"])
    assert seen == {threading.current_thread()}

"""Email connectors for the private scoreboard, each running its own text extraction, unchanged.

The JavaScript ones run in Node with --permission: no network, no writing, no starting programs.
Sources are at the commits in pins.txt. Build them first with adapters/build.mjs.
"""
from __future__ import annotations

import base64
import contextlib
import email
import json
import os
import re
import subprocess
import tempfile
from email.message import Message
from pathlib import Path
from types import SimpleNamespace

from bs4 import BeautifulSoup

from bench.tools import _pick, payload

HERE = Path(__file__).parent
BUILT = Path(os.environ.get("SCOREBOARD_BUILD", HERE / "build"))
JS = ("aaronsb", "codefuturist", "nikolausm", "proton", "timecyber", "gongrzhe", "neatmail", "inboxzero")


def text_of(part: Message) -> str:
    raw = part.get_payload(decode=True) or b""
    with contextlib.suppress(LookupError, UnicodeDecodeError):
        return raw.decode(part.get_content_charset() or "utf-8")
    return raw.decode("utf-8", "replace")


def structure(part: Message, path: str, texts: dict) -> dict:
    """The shape in which an IMAP server describes a message, and the text of each part."""
    out: dict = {"type": part.get_content_type(), "parameters": {k: v for k, v in (part.get_params() or [])[1:]}}
    if d := part.get_content_disposition():
        out |= {"disposition": d, "dispositionParameters": {"filename": part.get_filename()} if part.get_filename() else {}}
    if part.is_multipart():
        out["childNodes"] = [structure(p, f"{path}.{i}" if path else str(i), texts) for i, p in enumerate(part.get_payload(), 1)]
        if path:
            out["part"] = path
    else:
        out["part"] = path or "1"
        texts[out["part"]] = text_of(part)
        out["size"] = len(texts[out["part"]].encode())
    return out


def describe(raw: bytes) -> dict:
    m = email.message_from_bytes(raw)
    texts: dict = {}
    bodies = {"text/html": "", "text/plain": ""}

    def visit(part: Message) -> None:
        if part.get_content_type() == "message/rfc822":
            return
        if part.is_multipart():
            for p in part.get_payload():
                visit(p)
        elif part.get_content_type() in bodies and not part.get_filename() and not bodies[part.get_content_type()]:
            bodies[part.get_content_type()] = text_of(part)
    visit(m)
    return {"raw": base64.b64encode(raw).decode(), "payload": payload(m), "structure": structure(m, "", texts), "parts": texts,
            "html": bodies["text/html"], "plain": bodies["text/plain"]}


def javascript(name: str, mails: list[bytes], **extra) -> list[dict]:
    """All emails in one go. Returns {"text": ...} or {"error": ...} for each."""
    bundle = (BUILT / f"{name}.mjs").resolve()
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder).resolve() / "mails.json"
        file.write_text(json.dumps([describe(m) | extra for m in mails]))
        done = subprocess.run(["node", "--permission", f"--allow-fs-read={bundle}", f"--allow-fs-read={file}", str(bundle), str(file)],
                              capture_output=True, text=True, timeout=300, env={"PATH": os.environ["PATH"]})
    if done.returncode:
        raise RuntimeError(done.stderr[-600:])
    return json.loads(done.stdout)


def wh1isper(source: Path):
    text = (source / "mcp_email_server/emails/classic.py").read_text()
    scope = _pick(text, {"_html_to_text", "_is_content_href"}, {"BeautifulSoup": BeautifulSoup, "re": re})

    def run(raw: bytes) -> str:
        d = describe(raw)   # plain parts first, then HTML, as in _parse_email_data
        return d["plain"] or (scope["_html_to_text"](d["html"]) if d["html"] else "")
    return run


def llama_index(file: Path):
    import ast
    tree = ast.parse(file.read_text())
    fn = next(f for c in tree.body if isinstance(c, ast.ClassDef) for f in c.body if getattr(f, "name", "") == "extract_message_body")
    scope = {"base64": base64, "email": email}
    exec(compile(ast.Module([fn], []), "llama_index", "exec"), scope)
    return lambda raw: scope["extract_message_body"](SimpleNamespace(), {"raw": base64.urlsafe_b64encode(raw).decode()})

"""Every tool in the comparison, as a function from a raw email to the text a model would get.

Plain HTML-to-text libraries know nothing about email, so they are handed the HTML part
that a mail app displays. Connectors and email libraries get the whole message.
"""
from __future__ import annotations

import ast
import base64
import codecs
import contextlib
import email
import io
import os
import urllib.request
import zipfile
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, Mapping, Optional

import cloaked
import html2text
import inscriptis
import langmail
import markdownify
import trafilatura
from bs4 import BeautifulSoup

from plainsight.message import displayed_part

CACHE = Path(__file__).parent / ".cache"
GW = "https://raw.githubusercontent.com/taylorwilsdon/google_workspace_mcp/012da39fb452e25f28df13f13c3a1d69214f778f/gmail/"
LIBRARIES = ("beautifulsoup4", "html2text", "markdownify", "inscriptis", "trafilatura", "cloaked", "langmail")
WHOLE_EMAIL = ("langmail (style rules)", "google_workspace_mcp", "LangChain Gmail tool")   # the rest only take HTML
VERSIONS = {"google_workspace_mcp": "commit 012da39 (22 Dec 2026)", "LangChain Gmail tool": "langchain-google-community 5.2.0"}


def _save(file: Path, data: bytes) -> None:
    """Several workers may do this at once, so the file only gets its name once it's complete."""
    file.parent.mkdir(exist_ok=True)
    part = file.with_name(f"{file.name}.{os.getpid()}.part")
    part.write_bytes(data)
    part.replace(file)


def _source(name: str, url: str) -> str:
    file = CACHE / name
    if not file.exists():
        with urllib.request.urlopen(url, timeout=60) as r:
            _save(file, r.read())
    return file.read_text()


def _pick(source: str, names: set[str], scope: dict) -> dict:
    """Runs only the named functions and constants from a source file, unchanged."""
    keep = []
    for n in ast.parse(source).body:
        targets = {t.id for t in getattr(n, "targets", []) if isinstance(t, ast.Name)}
        if getattr(n, "name", None) in names or targets & names:
            keep.append(n)
    exec(compile(ast.Module(keep, []), "connector", "exec"), scope)
    return scope


def payload(part: Message) -> dict:
    """The shape in which the Gmail API returns a message."""
    out = {"mimeType": part.get_content_type(), "filename": part.get_filename() or "",
           "headers": [{"name": k, "value": str(v)} for k, v in part.items()], "body": {}}
    if part.is_multipart():
        out["parts"] = [payload(p) for p in part.get_payload()]
    elif part.get_filename():
        out["body"] = {"attachmentId": "x"}
    else:
        raw = part.get_payload(decode=True) or b""
        with contextlib.suppress(LookupError):
            raw = raw.decode(part.get_content_charset() or "utf-8", "replace").encode()
        out["body"] = {"data": base64.urlsafe_b64encode(raw).decode()}
    return out


def _google_workspace():
    from html.parser import HTMLParser
    import binascii
    import logging
    import re
    scope = dict(base64=base64, binascii=binascii, codecs=codecs, contextlib=contextlib, re=re, Message=Message, HTMLParser=HTMLParser,
                 Any=Any, Mapping=Mapping, Optional=Optional, Literal=Literal, logger=logging.getLogger("gw"))
    _pick(_source("gw_helpers.py", GW + "gmail_helpers.py"), {"decode_part_body", "_decode_base64url"}, scope)
    _pick(_source("gw.py", GW + "gmail_tools.py"), {
        "_HTMLTextExtractor", "_html_to_text", "_extract_message_bodies", "_format_body_content", "_truncate_content",
        "HTML_BODY_TRUNCATE_LIMIT", "LOW_VALUE_TEXT_PLACEHOLDERS", "LOW_VALUE_TEXT_FOOTER_MARKERS", "LOW_VALUE_TEXT_HTML_DIFF_MIN"}, scope)

    def run(raw: bytes) -> str:
        b = scope["_extract_message_bodies"](payload(email.message_from_bytes(raw)))
        # The tool pages long bodies; the limit is lifted so paging isn't counted as lost text.
        return scope["_format_body_content"](b["text"], b["html"], truncate_limit=None)
    return run


def _langchain():
    import json
    import logging
    if not (CACHE / "lc_get_message.py").exists():
        meta = json.loads(urllib.request.urlopen("https://pypi.org/pypi/langchain-google-community/5.2.0/json", timeout=60).read())
        url = next(u["url"] for u in meta["urls"] if u["packagetype"] == "bdist_wheel")
        with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url, timeout=60).read())) as z:
            for name in ("utils", "get_message"):   # get_message last: it's the one checked above
                _save(CACHE / f"lc_{name}.py", z.read(f"langchain_google_community/gmail/{name}.py"))
    scope = _pick((CACHE / "lc_utils.py").read_text(), {"clean_email_body"}, {"logger": logging.getLogger("lc")})
    tree = ast.parse((CACHE / "lc_get_message.py").read_text())
    run_def = next(f for c in tree.body if isinstance(c, ast.ClassDef) for f in c.body if getattr(f, "name", "") == "_run")
    scope.update(base64=base64, email=email, Optional=Optional, Dict=dict, CallbackManagerForToolRun=object)
    exec(compile(ast.Module([run_def], []), "langchain", "exec"), scope)

    def run(raw: bytes) -> str:
        reply = {"raw": base64.urlsafe_b64encode(raw).decode(), "threadId": "", "snippet": ""}
        messages = SimpleNamespace(get=lambda **k: SimpleNamespace(execute=lambda: reply))
        api = SimpleNamespace(users=lambda: SimpleNamespace(messages=lambda: messages))
        return scope["_run"](SimpleNamespace(api_resource=api), "x")["body"]
    return run


def _on_html(convert):
    def run(raw: bytes) -> str:
        part = displayed_part(raw)
        return part.content if part.kind != "html" else convert(part.content) or ""
    return run


def _langmail(raw: bytes) -> str:
    # Its trimming of quotes, signatures and long bodies is switched off: that isn't what is being compared.
    return langmail.preprocess_with_options(raw, langmail.PreprocessOptions(strip_quotes=False, strip_signature=False, max_body_length=0)).body


def _html2text(html: str) -> str:
    h = html2text.HTML2Text()
    h.body_width = 0
    return h.handle(html)


def tools() -> dict:
    return {
        "raw HTML": _on_html(lambda h: h),
        "BeautifulSoup get_text": _on_html(lambda h: BeautifulSoup(h, "html.parser").get_text(" ")),
        "html2text": _on_html(_html2text),
        "markdownify": _on_html(markdownify.markdownify),
        "inscriptis": _on_html(inscriptis.get_text),
        "trafilatura": _on_html(lambda h: trafilatura.extract(h, favor_recall=True, include_comments=False)),
        "cloaked (style rules)": _on_html(cloaked.visible_only),
        "langmail (style rules)": _langmail,
        "google_workspace_mcp": _google_workspace(),
        "LangChain Gmail tool": _langchain(),
    }


def versions() -> dict:
    from importlib.metadata import version
    return VERSIONS | {p: version(p) for p in LIBRARIES}


def notes(page: list, bulletins: list) -> list[str]:
    """Extra paragraphs for the report, about these tools."""
    half = sum(e["lost"]["cloaked (style rules)"] > e["seen"] / 2 for e in bulletins)
    return ["", "## What style rules can cost", "",
            f"One of the two rule-based tools dropped more than half of the visible words in {half} of the {len(bulletins)} public newsletters (both halves). "
            f"The other lost almost nothing on ordinary emails, but let through {sum(e['let_through']['langmail (style rules)'] for e in page)} of the {len(page)} tricks."]

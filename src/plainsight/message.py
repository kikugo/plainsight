"""Finds the part of an email that a mail app shows as the body."""
from __future__ import annotations

import base64
import html
from dataclasses import dataclass
from email import message_from_bytes, policy
from email.message import Message


@dataclass
class Part:
    kind: str  # "html", "plain" or "none"
    content: str


# Browsers and mail apps read these labels as Windows-1252, which adds curly quotes, dashes and bullets.
WINDOWS = {"iso-8859-1", "iso8859-1", "latin-1", "latin1", "us-ascii", "ascii"}


def _decode(part: Message) -> str:
    raw = part.get_payload(decode=True) or b""
    label = part.get_content_charset() or "utf-8"
    for charset in ("utf-8", "cp1252") if label in WINDOWS else (label, "utf-8"):
        try:
            return raw.decode(charset)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("cp1252", errors="replace")


def _shown(part: Message) -> list[tuple[str, str]]:
    """The displayed (kind, content) pieces under this part, in order."""
    ctype = part.get_content_type()
    if part.get_content_disposition() == "attachment" or ctype == "message/rfc822":
        return []
    if ctype in ("text/html", "text/plain") and not part.is_multipart():
        # A named text part without a disposition is a file, not body text.
        if part.get_filename():
            return []
        return [("html" if ctype == "text/html" else "plain", _decode(part))]
    if not part.is_multipart():
        return []
    children = [c for c in (_shown(p) for p in part.get_payload()) if c]
    if ctype == "multipart/alternative" and children:
        with_html = [c for c in children if any(kind == "html" for kind, _ in c)]
        return (with_html or children)[-1]
    if ctype == "multipart/related" and children:
        return children[0]
    return [piece for c in children for piece in c]


def displayed_part(raw: bytes, label: str = "") -> Part:
    """label goes into the address of every attached picture, to tell them from pictures the sender wrote into the HTML."""
    msg = message_from_bytes(raw, policy=policy.compat32)
    pieces = [(k, c) for k, c in _shown(msg) if c.strip()]
    if not pieces:
        return Part("none", "")
    if all(k == "plain" for k, _ in pieces):
        return Part("plain", "\n".join(c for _, c in pieces))
    body = "\n".join(
        c if k == "html" else f'<div style="white-space:pre-wrap">{html.escape(c)}</div>' for k, c in pieces)
    for part in msg.walk():
        cid = (part.get("Content-ID") or "").strip().strip("<>")
        if cid and part.get_content_maintype() == "image" and f"cid:{cid}" in body:
            data = base64.b64encode(part.get_payload(decode=True) or b"").decode()
            body = body.replace(f"cid:{cid}", f"data:{part.get_content_type()}{label and f';ps={label}'};base64,{data}")
    return Part("html", body)

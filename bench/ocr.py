"""The independent check: what can be read off a plain screenshot.

This file doesn't use PlainSight's renderer. It takes an ordinary screenshot of the
email with the network off and reads it with Apple's Vision OCR.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import time
from pathlib import Path

import numpy as np
from ocrmac import ocrmac
from PIL import Image

CACHE = Path(__file__).parent / ".cache" / "ocr"
STEP, OVERLAP, SCALE = 1500, 120, 2   # picture pixels
MAX_CSS_HEIGHT = 40_000


def lines(img: Image.Image, languages=None) -> list[dict]:
    """Every line of text in the picture, with its position."""
    out = []
    for top in range(0, img.height, STEP):
        tile = img.crop((0, max(0, top - OVERLAP), img.width, min(img.height, top + STEP + OVERLAP)))
        if np.asarray(tile.convert("L")).std() < 0.5:
            continue
        for text, conf, (x, y, w, h) in ocrmac.OCR(tile, recognition_level="accurate", language_preference=languages).recognize():
            y0 = max(0, top - OVERLAP) + (1 - y - h) * tile.height
            middle = y0 + h * tile.height / 2
            if top <= middle < top + STEP:   # each line belongs to exactly one tile
                out.append({"t": text, "c": round(conf, 2), "box": [round(x * tile.width), round(y0), round(w * tile.width), round(h * tile.height)]})
    return out


# Anything that might move is looked at live, after this many seconds of real time.
# An earlier version switched animations off here, and so had the same blind spot as the renderer.
MAY_MOVE = re.compile(r"animation|keyframes|transition|starting-style|marquee|data:image|<animate|<set\b", re.I)
WAIT = 5


def careful_lines(img: Image.Image, text: str) -> list[dict]:
    """OCR sometimes returns nothing at all when the computer is busy. That must not pass for "no text"."""
    for _ in range(4):
        found = lines(img)
        if found or len(text.split()) < 20:
            return found
        time.sleep(1)
    raise RuntimeError("OCR read nothing from an email that has text")


def reference(browser, html: str) -> dict:
    """The words OCR reads, all words in the page, and the browser's own innerText."""
    moves = bool(MAY_MOVE.search(html))
    key = hashlib.sha256(html.encode()).hexdigest() + ("-live" if moves else "")
    file = CACHE / f"{key}.json"
    if file.exists():
        return json.loads(file.read_text())
    ctx = browser.new_context(java_script_enabled=False, offline=True, viewport={"width": 1000, "height": 800}, device_scale_factor=SCALE)
    try:
        ctx.route("**/*", lambda r: r.abort())
        page = ctx.new_page()
        page.set_content(html, wait_until="load")
        if moves:
            page.wait_for_timeout(WAIT * 1000)
        inner = page.evaluate("document.body ? document.body.innerText : ''")
        every = page.evaluate("""() => { const c = document.body ? document.body.cloneNode(true) : null; if (!c) return '';
            c.querySelectorAll('script,style,title').forEach(e => e.remove());
            const w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT), out = []; let n; while (n = w.nextNode()) out.push(n.data); return out.join('\\u0001'); }""")
        width, height = page.evaluate("[document.documentElement.scrollWidth, Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0)]")
        width, height = min(max(width, 1000), 1600), min(height, MAX_CSS_HEIGHT)
        shots = []
        for top in range(0, height, 3000):
            png = page.screenshot(full_page=True, animations="allow", clip={"x": 0, "y": top, "width": width, "height": min(3000, height - top)})
            shots.append(Image.open(io.BytesIO(png)).convert("RGB"))
        whole = Image.new("RGB", (shots[0].width, sum(s.height for s in shots)))
        y = 0
        for s in shots:
            whole.paste(s, (0, y))
            y += s.height
    finally:
        ctx.close()
    data = {"ocr": careful_lines(whole, inner), "every": every, "inner": inner, "size": [width, height]}
    CACHE.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, ensure_ascii=False))
    return data

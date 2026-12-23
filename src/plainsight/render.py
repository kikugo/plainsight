"""Opens an email in a locked-down browser and works out which words were painted."""
from __future__ import annotations

import base64
import io
import re
import os
import secrets
import signal
import threading
import time
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import Browser, Page, Route, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from plainsight import ink
from plainsight.message import displayed_part

VIEW = (1000, 800)        # a desktop reading pane
MAX_WIDTH = 1600          # wider than this needs sideways scrolling
MAX_HEIGHT = 40_000
SCALE = 2
TILE = 3000
MAX_ROUNDS = 10           # rounds of switching off words that overlap
MIN_PX = 5                # smaller letters than this can't be read
MIN_SPREAD = 0.4          # letters packed tighter than this share of normal can't be read
TIMEOUT_MS = 15_000
STALL = 10                # seconds without progress before the browser is killed and started again
TRIES = 3

# Text can come and go. The page is judged at random moments in this span of seconds, and text
# counts as seen if it can be read at half of them or more. Random, because with fixed moments a
# sender could show the text only then.
SPAN = (2, 30)
MOMENTS = 6
SWEEPS = 2                # times to scroll through a page that reacts to scrolling
MAX_STOPS = 60            # places to stop on the way down
NOISE = 12                # the browser draws a few dots slightly differently each time; out of 255

URL = "http://email.invalid/"
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data: http: https:; sandbox"
# Stands in for every remote picture. Mid-grey, so neither white nor black text vanishes on it.
# Small, so a picture whose size the email doesn't give can't push text around.
GREY = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><rect width="24" height="24" fill="#808080"/></svg>'
SEPARATORS = ("", " ", "\t", "\n")

APPS = ("unknown", "gmail", "browser")
GMAIL_CUTS_AT = 102_000   # characters of HTML after which Gmail may cut a message off; not an official figure


def _script(name: str) -> str:
    here = Path(__file__).parent
    return (here / name).read_text().replace("/*NUMBER*/", (here / "number.js").read_text())


_COLLECT, _AS_GMAIL = _script("collect.js"), _script("gmail.js")
_SWITCH = """([name, off, deep]) => {
  const {nodes, els, words} = window.__ps;
  if (!window.__psSheet) document.adoptedStyleSheets = [...document.adoptedStyleSheets, window.__psSheet = new CSSStyleSheet()];
  window.__psSheet.replaceSync(`::highlight(${name}){color:transparent!important;-webkit-text-fill-color:transparent!important;-webkit-text-stroke-color:transparent!important;text-decoration-color:transparent!important}`);
  (window.__psAnims || []).forEach(a => a.cancel());
  window.__psAnims = [];
  const h = new Highlight(), done = new Set();
  const hold = (el, frame, pseudoElement) => {
    if (done.has(el) && !pseudoElement) return;
    done.add(el);
    const a = el.animate([frame, frame], {duration: 1e9, fill: 'both', pseudoElement});
    a.pause();
    window.__psAnims.push(a);
  };
  for (const i of off) {
    const w = words[i];
    if (w.field) {
      const {el} = els[w.el];
      hold(el, {color: 'transparent', textShadow: 'none'});
      if (el.placeholder && !el.value) hold(el, {color: 'transparent'}, '::placeholder');
      continue;
    }
    if (els[w.el].svg) {
      hold(els[w.el].el, {fill: 'transparent', stroke: 'transparent'});
      continue;
    }
    const r = new StaticRange({startContainer: nodes[w.node], startOffset: w.start, endContainer: nodes[w.node], endOffset: w.end});
    h.add(r);
    if (deep) {
      const {el, clip} = els[w.el];
      if (clip) hold(clip, {backgroundImage: 'none', backgroundColor: 'transparent', textShadow: 'none'});
      hold(el, {textShadow: 'none'});
    }
  }
  CSS.highlights.clear();
  CSS.highlights.set(name, h);
}"""


# Puts the page back as the sender made it.
_RESET = """() => {
  if (window.__psSheet) window.__psSheet.replaceSync('');
  for (const list of [window.__psAnims, window.__psBack]) (list || []).forEach(a => a.cancel());
  window.__psAnims = window.__psBack = [];
  CSS.highlights.clear();
}"""

# With scripts off, a page can only move through CSS animation, an embedded picture, or one of these tags.
# Tag names can't be disguised in HTML, so looking for them in the source is safe.
_MOVING_TAGS = re.compile(r"<(svg|marquee|template|iframe|object|embed|video|audio|progress|math)", re.I)

# The page's size, and whether anything in it depends on where the reader has scrolled to.
_LAYOUT = """() => {
  document.querySelectorAll('marquee').forEach(m => m.stop());
  const root = document.documentElement;
  const rules = [...document.styleSheets].map(s => { try { return [...s.cssRules].map(r => r.cssText).join(); } catch { return ''; } }).join()
    + [...document.querySelectorAll('[style]')].map(e => e.style.cssText).join();
  return {
    width: root.scrollWidth, height: Math.max(root.scrollHeight, document.body ? document.body.scrollHeight : 0),
    scrolls: document.getAnimations().some(a => a.timeline && !(a.timeline instanceof DocumentTimeline))
      || /scroll-state|animation-trigger|scroll-timeline|view-timeline|animation-timeline/.test(rules),
  };
}"""

# Shows the email's own background colours, or solid black, where a remote picture would be.
_BACKING = """colour => {
  (window.__psBack || []).forEach(a => a.cancel());
  window.__psBack = window.__ps.backed.map(el => {
    const f = colour ? {backgroundImage: 'none', backgroundColor: colour} : {backgroundImage: 'none'};
    const a = el.animate([f, f], {duration: 1e9, fill: 'both'}); a.pause(); return a;
  });
}"""


@dataclass
class Hidden:
    text: str
    reason: str


@dataclass
class Changing:
    text: str
    share: float  # how often it could be read, from 0 to 1


@dataclass
class Result:
    text: str
    source: str                                      # "html", "plain" or "none"
    hidden: list[Hidden] = field(default_factory=list)
    unverified: list[str] = field(default_factory=list)  # readable, but on a remote picture that wasn't fetched
    changing: list[Changing] = field(default_factory=list)  # comes and goes; in the text if share is half or more
    warnings: list[str] = field(default_factory=list)


KEEP_IF_ATTACHED = {"\u200c", "\u200d", "\ufe0e", "\ufe0f"}


def strip_invisible(text: str) -> str:
    """Removes characters that never paint anything, such as Unicode tags."""
    out = [c for c in text if c in KEEP_IF_ATTACHED or not (
        unicodedata.category(c) in ("Cf", "Cn", "Co") or c in "\u034f\u115f\u1160\u17b4\u17b5\u3164\uffa0"
        or 0xE0100 <= ord(c) <= 0xE01EF or 0xFE00 <= ord(c) <= 0xFE0D)]
    return "" if all(c in KEEP_IF_ATTACHED for c in out) else "".join(out)


def same_picture(a: list[bytes], b: list[bytes]) -> bool:
    """Whether two pictures of the page match, apart from drawing noise too faint to read."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x != y:
            p, q = (np.asarray(Image.open(io.BytesIO(v)).convert("RGB")).astype(np.int16) for v in (x, y))
            if p.shape != q.shape or np.abs(p - q).max() > NOISE:
                return False
    return True


@dataclass
class View:
    """The verdicts on one way of showing the email."""
    words: list[dict]
    reasons: list[str | None]
    shares: list[float]
    warnings: list[str]


class Watchdog:
    """Kills the browser if it stops making progress.

    Chromium sometimes never finishes a picture of a page that was changed while its clock was stopped.
    """

    def __init__(self) -> None:
        self.pid = 0
        self.killed = False
        self._last: float | None = None   # when something last happened; None while nothing is being read
        threading.Thread(target=self._watch, daemon=True).start()

    def beat(self) -> None:
        self._last = time.monotonic()

    def rest(self) -> None:
        self._last = None

    def _watch(self) -> None:
        while self.pid is not None:
            last = self._last
            if last is not None and time.monotonic() - last > STALL:
                self.killed, self._last = True, None
                try:
                    os.kill(self.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(0.2)


class Clock:
    """Moves the page's own clock forward and stops it there, so nothing moves while pictures are taken."""

    def __init__(self, page: Page, beat=lambda: None) -> None:
        self.beat = beat
        self.cdp = page.context.new_cdp_session(page)
        self.now = 0.0
        self._stopped = False
        self.has_picture = False   # the browser reports every embedded picture it loads, however it was written
        self.cdp.on("Network.requestWillBeSent", self._note)
        self.cdp.send("Network.enable")
        self.cdp.on("Emulation.virtualTimeBudgetExpired", lambda _: setattr(self, "_stopped", True))

    def _note(self, event: dict) -> None:
        self.has_picture |= event["request"]["url"][:5].lower() == "data:"

    def to(self, seconds: float) -> None:
        self.beat()
        self._stopped = False
        self.cdp.send("Emulation.setVirtualTimePolicy", {"policy": "advance", "budget": max(1, round((seconds - self.now) * 1000))})
        give_up = time.monotonic() + TIMEOUT_MS / 1000
        while not self._stopped:
            if time.monotonic() > give_up:
                raise TimeoutError("the page's clock didn't stop")
            self.cdp.send("Runtime.evaluate", {"expression": "1"})
        self.now = max(self.now, seconds)

    def picture(self, top: int, width: int, height: int, scale: float) -> bytes:
        """One part of the page, with scale dots per CSS pixel."""
        self.beat()
        clip = {"x": 0, "y": top, "width": width, "height": height, "scale": scale}
        return base64.b64decode(self.cdp.send("Page.captureScreenshot", {
            "format": "png", "clip": clip, "captureBeyondViewport": True, "optimizeForSpeed": True})["data"])

    def glance(self, width: int, height: int, scale: float) -> list[bytes]:
        """A quick picture of the whole page, in strips."""
        return [self.picture(top, width, min(8000, height - top), scale) for top in range(0, height, 8000)]


class Reader:
    """Keeps one browser open. Use it as a context manager."""

    def __enter__(self) -> "Reader":
        self._pw = sync_playwright().start()
        self._watchdog = Watchdog()
        self._launch()
        return self

    def _launch(self) -> None:
        self._browser: Browser = self._pw.chromium.launch(
            chromium_sandbox=True,
            proxy={"server": "http://127.0.0.1:9", "bypass": "<-loopback>"},
            args=["--host-resolver-rules=MAP * ~NOTFOUND", "--force-color-profile=srgb",
                  "--disable-threaded-animation",   # fades would otherwise ignore the stopped clock
                  "--disable-background-networking"])
        session = self._browser.new_browser_cdp_session()
        processes = session.send("SystemInfo.getProcessInfo")["processInfo"]
        self._watchdog.pid = next(p["id"] for p in processes if p["type"] == "browser")
        session.detach()

    def __exit__(self, *exc) -> None:
        self._watchdog.pid = None
        self._browser.close()
        self._pw.stop()

    def read_email(self, raw: bytes, strict: bool = False, moments: list[float] | None = None, mail_app: str = "unknown") -> Result:
        """strict leaves out text that can't be vouched for: on a remote picture, or not always on screen.

        moments: the seconds after opening at which to look. Random ones are picked if it isn't given.
        mail_app: "gmail", "browser", or "unknown", which keeps only text that shows in both.
        """
        label = secrets.token_hex(8)
        part = displayed_part(raw, label)
        if part.kind == "html":
            return self._read_views(part.content, label, strict, moments, mail_app)
        lines = [" ".join(w for w in map(strip_invisible, ln.split(" ")) if w) for ln in part.content.splitlines()]
        return Result("\n".join(lines).strip(), part.kind)

    def read_html(self, html: str, strict: bool = False, moments: list[float] | None = None, mail_app: str = "unknown") -> Result:
        return self._read_views(html, secrets.token_hex(8), strict, moments, mail_app)

    def _read_views(self, html: str, label: str, strict: bool, moments: list[float] | None, mail_app: str) -> Result:
        if mail_app not in APPS:
            raise ValueError(f"mail_app must be one of {', '.join(APPS)}")
        moments = moments or self._moments()
        views = [] if mail_app == "gmail" else [self._view(html, moments)]
        if mail_app != "browser":
            nonce = "ps" + secrets.token_hex(8)
            views += [self._view(page, moments, nonce) for page in self._as_gmail(html, nonce, label)]
            if len(html) > GMAIL_CUTS_AT:
                views[0].warnings.append("Gmail may cut this message off; the end shows only after a click")
        return self._assemble(*self._agree(views, strict, "" if mail_app == "gmail" else "hidden in Gmail: "))

    def _view(self, html: str, moments: list[float], nonce: str = "") -> View:
        # A page that can't move gets one look and one later check. If that check fails, it's read again in full.
        for full in (False, True):
            view = self._steps(html, lambda page, clock: self._read(page, clock, html, moments, full, nonce))
            if view:
                return view
        raise RuntimeError("unreachable: a full read always returns a view")

    def _steps(self, html: str, work):
        """Does some work on the open email. If the browser stalls, it's replaced and the work starts over."""
        for _ in range(TRIES):
            self._watchdog.killed = False
            self._watchdog.beat()
            try:
                with self._page(html) as (page, clock):
                    return work(page, clock)
            except (PlaywrightError, TimeoutError):
                if not self._watchdog.killed:
                    raise
                self._launch()
            finally:
                self._watchdog.rest()
        raise TimeoutError(f"the browser stalled on this email {TRIES} times")

    def _as_gmail(self, html: str, nonce: str, label: str) -> list[str]:
        source = html.replace("\r\n", "\n").replace("\r", "\n")
        return self._steps(html, lambda page, clock: page.evaluate(_AS_GMAIL, [nonce, source, label]))

    @contextmanager
    def _page(self, html: str):
        context = self._browser.new_context(
            java_script_enabled=False, offline=True, service_workers="block", accept_downloads=False,
            viewport={"width": VIEW[0], "height": VIEW[1]}, device_scale_factor=SCALE, color_scheme="light")
        try:
            context.set_default_timeout(TIMEOUT_MS)
            context.route("**/*", lambda route: self._answer(route, html))
            page = context.new_page()
            clock = self._clock = Clock(page, self._watchdog.beat)
            page.goto(URL, wait_until="load")
            yield page, clock
        finally:
            if not self._watchdog.killed:
                context.close()

    @staticmethod
    def _answer(route: Route, html: str) -> None:
        """Every request the email makes ends here. Nothing leaves the machine."""
        request = route.request
        if request.url == URL and request.is_navigation_request() and request.frame.parent_frame is None:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html,
                          headers={"Content-Security-Policy": CSP})
        elif request.resource_type == "image":
            route.fulfill(status=200, content_type="image/svg+xml", body=GREY)
        else:
            route.abort()

    @staticmethod
    def _can_move(page: Page, clock: Clock, html: str) -> bool:
        return clock.has_picture or bool(_MOVING_TAGS.search(html)) or page.evaluate("document.getAnimations().length > 0")

    @staticmethod
    def _moments() -> list[float]:
        """One random moment from each equal slice of the span."""
        start, step = SPAN[0], (SPAN[1] - SPAN[0]) / MOMENTS
        return [start + step * (i + secrets.randbelow(10_000) / 10_000) for i in range(MOMENTS)]

    def _read(self, page: Page, clock: Clock, html: str, moments: list[float], full: bool, nonce: str) -> View | None:
        """full: look at every moment. Otherwise returns None if a page moves that shouldn't be able to."""
        still = False
        states: list[tuple[tuple[int, int], list[bytes], list[str | None]]] = []   # size, picture, verdicts
        views: list[list[str | None]] = []
        words: list[dict] = []
        layout = page.evaluate(_LAYOUT)
        if layout["scrolls"]:
            # Scrolling with the clock stopped hangs Chromium, so these pages are swept in real time instead.
            for _ in range(SWEEPS):
                words, view = self._sweep(page, clock, layout, nonce)
                views.append(view)
            moments = []
        if moments and not full:
            self._set_size(layout)
            clock.glance(*self._size, 0.05)   # the browser reports some pictures only when it first draws the page
            if not self._can_move(page, clock, html):
                # Judged in ordinary time: Chromium sometimes hangs if a page is changed while its clock is stopped.
                still, moments = True, [0.0, secrets.choice(moments[1:] or moments)]
        for moment in moments:
            if moment:
                clock.to(max(moment, clock.now))
            layout = page.evaluate(_LAYOUT)
            self._set_size(layout)
            clock.glance(*self._size, 0.05)   # the first picture after a jump can still show the old frame
            now = clock.glance(*self._size, 1)
            verdicts = next((v for size, picture, v in states if size == self._size and same_picture(picture, now)), None)
            if verdicts is None:
                if still and moment:
                    return None
                words, verdicts = self._look(page, nonce)
                if not same_picture(now, clock.glance(*self._size, 1)):
                    self._distrust_moving(page, words, verdicts)
                states.append((self._size, now, verdicts))
            views.append(verdicts)
        warnings = [f"page is {layout['height']}px tall; only the first {MAX_HEIGHT}px were read"] if layout["height"] > MAX_HEIGHT else []
        return View(words, *self._combine(words, views), warnings)

    def _set_size(self, layout: dict) -> None:
        self._size = (min(max(layout["width"], VIEW[0]), MAX_WIDTH), max(1, min(layout["height"], MAX_HEIGHT)))

    def _look(self, page: Page, nonce: str, near: tuple[float, float] | None = None) -> tuple[list[dict], list[str | None]]:
        """Judges every word at this moment, or only those whose middle is between two heights."""
        words = page.evaluate(_COLLECT, nonce)
        reasons: list[str | None] = [self._before_ink(w) for w in words]
        if near:
            for i, w in enumerate(words):
                if w["rects"] and not near[0] <= (w["rects"][0][1] + w["rects"][-1][3]) / 2 < near[1]:
                    reasons[i] = "elsewhere"
        todo = [i for i, r in enumerate(reasons) if r is None]
        on = self._picture(page, words, todo)
        self._check(page, words, todo, on, reasons, deep=False)
        # Letters drawn only by a shadow or by a clipped background need those switched off too.
        again = [i for i in todo if reasons[i] and words[i]["special"]]
        if again:
            self._check(page, words, again, on, reasons, deep=True)
        # Letters that vanish on the grey stand-in may still show on the real picture, so other colours get a try.
        for colour in ("", "#000"):
            again = [i for i in todo if words[i]["unverified"] and reasons[i] in ("no ink", "too faint", "mostly cut off")]
            if again:
                page.evaluate(_RESET)
                page.evaluate(_BACKING, colour)
                self._check(page, words, again, self._picture(page, words, again), reasons, deep=False)
        page.evaluate(_RESET)
        return words, reasons

    def _sweep(self, page: Page, clock: Clock, layout: dict, nonce: str) -> tuple[list[dict], list[str | None]]:
        """Scrolls down as a reader would, and judges each word while it's near the middle of the screen."""
        self._set_size(layout)
        words, view = [], []
        last = max(0, self._size[1] - VIEW[1])
        stops = [*range(0, last, VIEW[1] // 2), last][:MAX_STOPS]
        for n, top in enumerate(stops):
            page.evaluate("top => scrollTo(0, top)", top)
            clock.glance(*self._size, 0.05)   # the page only reacts to the scroll once it's drawn again
            near = (-1e9 if n == 0 else top + VIEW[1] / 4, 1e9 if top == last else top + VIEW[1] * 3 / 4)
            words, reasons = self._look(page, nonce, near)
            view = view or ["too far down to check"] * len(words)
            for i, why in enumerate(reasons):
                if why != "elsewhere":
                    view[i] = why
        page.evaluate("scrollTo(0, 0)")
        return words, view

    def _distrust_moving(self, page: Page, words: list[dict], reasons: list[str | None]) -> None:
        """The page changed while it was being judged. Words at the spots that changed can't be trusted."""
        seen = [i for i, r in enumerate(reasons) if r is None]
        a, b = self._picture(page, words, seen), self._picture(page, words, seen)
        for i in seen:
            for r in words[i]["rects"]:
                t = int(min(max(r[1], 0), self._size[1] - 1)) // TILE
                x0, x1 = (int(np.clip(round(v * SCALE), 0, self._size[0] * SCALE)) for v in (r[0], r[2]))
                before, after = self._rows(a, t, r)[:, x0:x1], self._rows(b, t, r)[:, x0:x1]
                if before.size and np.abs(before.astype(np.int16) - after).max() > NOISE:
                    reasons[i] = "won't hold still"

    @staticmethod
    def _combine(words: list[dict], views: list[list[str | None]]) -> tuple[list[str | None], list[float]]:
        """One verdict per word from all the moments, and how often each word could be read."""
        reasons, shares = [], []
        for i in range(len(words)):
            each = [v[i] for v in views]
            share = each.count(None) / len(each)
            reasons.append(None if share >= 0.5 else "on screen less than half the time" if share else each[-1])
            shares.append(share)
        return reasons, shares

    @staticmethod
    def _agree(views: list[View], strict: bool, prefix: str) -> tuple[list[dict], list[str | None], list[float], list[str], list[str]]:
        """Keeps a word only if it can be read in every view. The first view sets the order of the text."""
        first, others = views[0], [{w["key"]: (why, share, w.get("unverified")) for w, why, share in zip(v.words, v.reasons, v.shares) if w["key"]}
                                   for v in views[1:]]
        reasons, shares = [], []
        for w, why, share in zip(first.words, first.reasons, first.shares):
            for view in others:
                other, other_share, unverified = view.get(w["key"], ("removed by Gmail", 0.0, False))
                if why is None and other:
                    why = prefix + other
                share = min(share, other_share) if other_share else share
                w["unverified"] = bool(w.get("unverified") or unverified)
            if strict and why is None and w["unverified"]:
                why = "on a picture that wasn't fetched"
            elif strict and why is None and share < 1:
                why = "comes and goes"
            reasons.append(why)
            shares.append(share)
        known = {w["key"] for w in first.words}
        only = [w["text"] for w, why in zip(views[1].words, views[1].reasons) if why is None and w["key"] not in known] if others else []
        return first.words, reasons, shares, [x for v in views for x in v.warnings], only

    @staticmethod
    def _before_ink(w: dict) -> str | None:
        if not strip_invisible(w["text"]):
            return "invisible characters"
        if not w["rects"]:
            return "not on the page"
        if w.get("strip"):
            return w["strip"]
        if w["masked"]:
            return "shown as dots"
        if w["px"] < MIN_PX or min(max(r[2] - r[0], r[3] - r[1]) for r in w["rects"]) < 1:
            return "too small"
        if w.get("spread", 1) < MIN_SPREAD:
            return "letters on top of each other"
        return None

    def _picture(self, page: Page, words: list[dict], need: list[int]) -> dict[int, np.ndarray]:
        """The page as tiles, only where there are words to look at."""
        width, height = self._size
        tiles = {t for i in need for r in words[i]["rects"]
                 for t in range(max(0, int(r[1])) // TILE, max(0, int(min(r[3], height - 1))) // TILE + 1) if r[1] < height}
        out = {}
        for t in tiles:
            top = t * TILE
            png = self._clock.picture(top, width, min(TILE, height - top), SCALE)
            out[t] = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))
        return out

    def _check(self, page, words, todo, on, reasons, deep) -> None:
        rounds, left = self._rounds(words, todo)
        for i in left:
            reasons[i] = "buried under other text"
        for group in rounds:
            page.evaluate(_SWITCH, ["ps" + secrets.token_hex(8), group, deep])
            off = self._picture(page, words, group)
            for i in group:
                reasons[i] = self._judge(words[i], on, off)

    def _judge(self, w: dict, on, off) -> str | None:
        """A word that wraps has several boxes; it counts if half its length can be read."""
        good = total = 0.0
        why = "no ink"
        length = sum(r[2] - r[0] for r in w["rects"]) or 1
        for r in w["rects"]:
            share = (r[2] - r[0]) / length
            total += share
            verdict = "no ink"
            top = max(r[1], 0)
            t = int(min(top, self._size[1] - 1)) // TILE
            if t in on and t in off:
                x0, x1 = (int(np.clip(round(v * SCALE), 0, self._size[0] * SCALE)) for v in (r[0], r[2]))
                a, b = self._rows(on, t, r), self._rows(off, t, r)
                verdict = ink.judge(a[:, x0:x1], b[:, x0:x1], w["text"], w["natural"] * share, SCALE,
                                    ((r[2] - r[0]) * SCALE, (r[3] - r[1]) * SCALE), w["sideways"], w.get("field", False))
            if verdict is None:
                good += share
            else:
                why = verdict
        return None if good >= total / 2 and good else why

    def _rows(self, tiles, t: int, r) -> np.ndarray:
        """The rows of one box, joined across the edge between two tiles."""
        top, bottom = (int(np.clip(round(v * SCALE), 0, self._size[1] * SCALE)) for v in (r[1], r[3]))
        step = TILE * SCALE
        pieces = [tiles[k][max(top - k * step, 0):bottom - k * step] for k in range(t, max(bottom - 1, top) // step + 1) if k in tiles]
        return np.concatenate(pieces) if pieces else np.zeros((0, 1, 3), np.uint8)

    @staticmethod
    def _rounds(words: list[dict], todo: list[int]) -> tuple[list[list[int]], list[int]]:
        """Groups words so that no two in a group overlap. Returns the groups and what didn't fit."""
        cell = 40
        grid: dict[tuple[int, int], list[int]] = {}
        colour: dict[int, int] = {}
        left = []
        for i in todo:
            taken, cells = set(), set()
            for x0, y0, x1, y1 in words[i]["rects"]:
                x0, y0, x1, y1 = max(x0, -cell), max(y0, -cell), min(x1, MAX_WIDTH + cell), min(y1, MAX_HEIGHT + cell)
                cells |= {(cx, cy) for cx in range(int(x0) // cell, int(x1) // cell + 1) for cy in range(int(y0) // cell, int(y1) // cell + 1)}
            for c in cells:
                for j in grid.get(c, ()):
                    if any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3] for a in words[i]["rects"] for b in words[j]["rects"]):
                        taken.add(colour[j])
            k = next((k for k in range(MAX_ROUNDS) if k not in taken), None)
            if k is None:
                left.append(i)
                continue
            colour[i] = k
            for c in cells:
                grid.setdefault(c, []).append(i)
        rounds: list[list[int]] = [[] for _ in range(max(colour.values(), default=-1) + 1)]
        for i, k in colour.items():
            rounds[k].append(i)
        return rounds, left

    @staticmethod
    def _assemble(words: list[dict], reasons: list[str | None], shares: list[float], warnings: list[str], only: list[str]) -> Result:
        text, gap = [], 0
        hidden: list[Hidden] = []
        unverified: list[str] = []
        changing: list[Changing] = []
        before, share_before = None, 1.0
        for w, why, share in zip(words, reasons, shares):
            t = strip_invisible(w["text"])
            if why != "not on the page":
                gap = max(gap, w["sep"])
            space = SEPARATORS[w["sep"]] and " "
            if 0 < share < 1:
                if share == share_before:
                    changing[-1].text += space + t
                else:
                    changing.append(Changing(t, share))
            share_before = share
            if why is None:
                t = {"uppercase": t.upper(), "lowercase": t.lower()}.get(w["transform"], t)
                text.append((SEPARATORS[gap] if text else "") + t)
                gap = 0
                if w["unverified"]:
                    unverified.append(t)
            elif why == "invisible characters":
                decoded = "".join(chr(ord(c) - 0xE0000) for c in w["text"] if 0xE0020 <= ord(c) < 0xE007F)
                if decoded:
                    hidden.append(Hidden(decoded, why))
            elif hidden and before == why:
                hidden[-1].text += space + t
            else:
                hidden.append(Hidden(t, why))
            before = why
        if only:
            hidden.append(Hidden(" ".join(only), "only shown in Gmail"))
        return Result("".join(text), "html", hidden, unverified, changing, warnings)

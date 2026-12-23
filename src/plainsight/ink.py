"""Decides whether one word can be read, from two pictures of the same spot.

`on` is the page as painted. `off` is the same page with that word's letters
made transparent. Whatever differs is the word's ink.
"""
from __future__ import annotations

import numpy as np

MIN_CONTRAST = 1.25   # WCAG contrast between a pixel of ink and what is behind it
MIN_COLOUR = 0.15     # or this much difference in hue (OKLab), for red on green and the like
MIN_COVER = 0.4       # share of the word's natural length that must carry ink (real text: median 0.92, lowest 0.53)
MIN_HEIGHT = 0.2      # share of the line's height that must carry ink
MIN_EDGE = 0.12       # sharpest step between neighbouring pixels, as a share of the full contrast
MAX_CLUTTER = 0.5     # edges behind the word, as a share of the word's own edges

_LINEAR = np.where(np.arange(256) / 255 <= 0.04045, np.arange(256) / 255 / 12.92,
                   ((np.arange(256) / 255 + 0.055) / 1.055) ** 2.4).astype(np.float32)
_LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
_LMS = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                 [0.0883024619, 0.2817188376, 0.6299787005]], np.float32)
_AB = np.array([[1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]], np.float32)


def contrast(on: np.ndarray, off: np.ndarray) -> np.ndarray:
    """log of the WCAG contrast ratio, per pixel."""
    a, b = _LINEAR[on] @ _LUMA, _LINEAR[off] @ _LUMA
    return np.abs(np.log((a + 0.05) / (b + 0.05)))


def colour_gap(on: np.ndarray, off: np.ndarray) -> np.ndarray:
    a, b = (np.cbrt(_LINEAR[x] @ _LMS.T) @ _AB.T for x in (on, off))
    return np.hypot(*np.moveaxis(a - b, -1, 0))


def judge(on: np.ndarray, off: np.ndarray, word: str, natural: float, scale: float = 2.0,
          size: tuple[float, float] | None = None, sideways: bool = False, field: bool = False) -> str | None:
    """None if the word can be read, otherwise the reason it can't.

    natural: the word's normal length in CSS pixels. size: its full (width, height)
    in picture pixels when the crop was cut short by the edge of the page. field: the
    crop is a whole form field, so the letters may fill only a little of its height.
    """
    if on.size == 0 or np.abs(on.astype(np.int16) - off).max() <= 3:
        return "no ink"
    level = contrast(on, off)
    strong = level >= np.log(MIN_CONTRAST)
    if not strong.any():
        strong = colour_gap(on, off) >= MIN_COLOUR
    if strong.sum() < 2:
        return "too faint"
    letters = sum(c.isalnum() for c in word)
    if not letters:
        return None
    width, height = size or (on.shape[1], on.shape[0])
    along, across = strong.any(0).sum(), strong.any(1).sum()
    if sideways:
        along, across, width, height = across, along, height, width
    need = MIN_COVER if letters > 2 else MIN_COVER / 2.5
    if along < need * min(width, natural * scale) or across < (4 if field else MIN_HEIGHT * height):
        faint = level.max() < np.log(MIN_CONTRAST) * 1.5
        return "too faint" if faint else "mostly cut off"
    steps = [np.abs(np.diff(level, axis=i)).max() for i in (0, 1) if level.shape[i] > 1]
    if level.max() > np.log(MIN_CONTRAST) and max(steps, default=1) < MIN_EDGE * level.max():
        return "blurred"
    # What lies behind must be calmer than the letters. Otherwise it's text on text, or camouflage.
    # Only the spot under the letters counts, so a button's border doesn't.
    axis, edge = (0 if sideways else 1), np.log(MIN_CONTRAST)
    rows, cols = (np.flatnonzero(strong.any(i)) for i in (1, 0))
    spot = np.s_[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    off, level = off[spot], level[spot]
    behind = (contrast(off.take(range(1, off.shape[axis]), axis), off.take(range(off.shape[axis] - 1), axis)) >= edge).sum()
    if behind > MAX_CLUTTER * max(1, (np.abs(np.diff(level, axis=axis)) >= edge).sum()):
        return "printed over something else"
    return None

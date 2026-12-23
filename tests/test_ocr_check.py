"""The OCR check must never skip an email quietly."""
import sys

import pytest

if sys.platform != "darwin":
    pytest.skip("Apple's Vision is only on macOS", allow_module_level=True)

from bench import ocr


def test_an_empty_reading_is_tried_again(monkeypatch):
    answers = iter([[], [{"t": "Hello there everyone"}]])
    monkeypatch.setattr(ocr, "lines", lambda img: next(answers))
    assert ocr.careful_lines(None, " ".join(["word"] * 30)) == [{"t": "Hello there everyone"}]


def test_a_reading_that_stays_empty_is_an_error(monkeypatch):
    monkeypatch.setattr(ocr, "lines", lambda img: [])
    with pytest.raises(RuntimeError):
        ocr.careful_lines(None, " ".join(["word"] * 30))


def test_a_page_with_almost_no_text_may_be_empty(monkeypatch):
    monkeypatch.setattr(ocr, "lines", lambda img: [])
    assert ocr.careful_lines(None, "hi") == []

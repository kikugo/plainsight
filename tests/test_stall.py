"""A browser that stops answering must not freeze the caller."""
import os
import signal
import time

import pytest

from plainsight import render


@pytest.fixture
def quick(reader, monkeypatch):
    monkeypatch.setattr(render, "STALL", 1.5)
    return reader


def freeze(reader, monkeypatch, times):
    """Stops the browser dead just before it takes a picture."""
    left, real = [times], render.Clock.glance

    def glance(self, *a):
        if left[0]:
            left[0] -= 1
            os.kill(reader._watchdog.pid, signal.SIGSTOP)
        return real(self, *a)
    monkeypatch.setattr(render.Clock, "glance", glance)


def test_a_frozen_browser_is_replaced_and_the_email_is_read(quick, monkeypatch):
    freeze(quick, monkeypatch, 1)
    start = time.monotonic()
    assert quick.read_html("<p>Hello</p>").text == "Hello"
    assert time.monotonic() - start < 15
    assert quick.read_html("<p>Again</p>").text == "Again"


def test_an_email_that_always_freezes_the_browser_is_an_error(quick, monkeypatch):
    freeze(quick, monkeypatch, 99)
    with pytest.raises(TimeoutError):
        quick.read_html("<p>Hello</p>")
    monkeypatch.undo()   # back to normal, and the same reader still works
    assert quick.read_html("<p>Hello</p>").text == "Hello"

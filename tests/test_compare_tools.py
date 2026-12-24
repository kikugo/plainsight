"""Several workers start at once, so a downloaded file must never be seen half written."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("cloaked", reason="needs bench/compare-requirements.txt")
from bench import tools


@pytest.fixture
def watched(monkeypatch, tmp_path):
    """Notes which files existed under their final name while they were still being written."""
    early = []
    write = Path.write_bytes

    def slow(self, data):
        write(self, data[:1])
        early.extend(p.name for p in tmp_path.iterdir() if p.suffix == ".py")
        return write(self, data)
    monkeypatch.setattr(tools, "CACHE", tmp_path)
    monkeypatch.setattr(Path, "write_bytes", slow)
    return early


def test_a_source_file_appears_only_when_complete(watched, monkeypatch):
    monkeypatch.setattr(tools.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"x = 1"))
    assert tools._source("one.py", "https://example.com") == "x = 1"
    assert watched == []


def test_langchain_files_appear_only_when_complete(watched, monkeypatch, tmp_path):
    wheel = io.BytesIO()
    with zipfile.ZipFile(wheel, "w") as z:
        z.writestr("langchain_google_community/gmail/utils.py", "def clean_email_body(x): return x")
        z.writestr("langchain_google_community/gmail/get_message.py", "class A:\n    def _run(self, message_id): return {}")
    answers = [b'{"urls": [{"packagetype": "bdist_wheel", "url": "https://example.com"}]}', wheel.getvalue()]
    monkeypatch.setattr(tools.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(answers.pop(0)))
    tools._langchain()
    # get_message is the file that says "already downloaded", so it has to come last.
    assert "lc_get_message.py" not in watched
    assert (tmp_path / "lc_utils.py").exists()

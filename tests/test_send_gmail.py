"""The Gmail test only means something if the HTML arrives exactly as written."""
from email import message_from_bytes
from pathlib import Path

import pytest

from testset import send_gmail


class FakeServer:
    sent: list = []

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def login(self, user, password):
        self.user = user

    def sendmail(self, sender, to, raw):
        FakeServer.sent.append((sender, to, raw))
        return {}


def test_six_emails_go_only_to_the_sender_and_unchanged(monkeypatch, capsys):
    FakeServer.sent = []
    monkeypatch.setattr(send_gmail.smtplib, "SMTP_SSL", FakeServer)
    monkeypatch.setattr(send_gmail.getpass, "getpass", lambda *_: "abcd efgh")
    send_gmail.main(["me@example.com"])
    files = sorted(Path("testset/gmail").glob("*.html"))
    assert len(files) == len(FakeServer.sent) == 6
    for file, (sender, to, raw) in zip(files, FakeServer.sent):
        msg = message_from_bytes(raw)
        assert sender == msg["To"] == msg["From"] == "me@example.com" and to == ["me@example.com"]
        assert not msg.is_multipart() and msg.get_content_type() == "text/html"
        # Mail always uses Windows line endings; everything else must be identical.
        assert msg.get_payload(decode=True).decode().replace("\r\n", "\n") == file.read_text()
    assert "abcd" not in capsys.readouterr().out


def test_an_address_is_required():
    with pytest.raises(SystemExit):
        send_gmail.main(["not-an-address"])


def test_the_second_round_is_one_email(monkeypatch):
    FakeServer.sent = []
    monkeypatch.setattr(send_gmail.smtplib, "SMTP_SSL", FakeServer)
    monkeypatch.setattr(send_gmail.getpass, "getpass", lambda *_: "x")
    send_gmail.main(["me@example.com", "gmail2"])
    assert len(FakeServer.sent) == 1 and message_from_bytes(FakeServer.sent[0][2])["Subject"] == "PlainSight second test 1"

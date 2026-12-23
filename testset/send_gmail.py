"""Sends the packed test emails from a Gmail address to itself, with the HTML unchanged.

Run: python -m testset.send_gmail you@gmail.com        (the six emails in testset/gmail)
     python -m testset.send_gmail you@gmail.com gmail2 (the second round, one email)
It asks for a Google app password, uses it once and doesn't store it.
"""
from __future__ import annotations

import getpass
import smtplib
import sys
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import formatdate, make_msgid
from pathlib import Path

ROUNDS = ("gmail", "gmail2")


def build(file: Path, address: str) -> bytes:
    msg = EmailMessage(policy=SMTP)
    msg["From"] = msg["To"] = address
    msg["Subject"] = f"PlainSight {'exact' if file.parent.name == 'gmail' else 'second'} test {file.stem}"
    msg["Date"], msg["Message-ID"] = formatdate(localtime=True), make_msgid(domain="plainsight.example.com")
    msg.set_content(file.read_text(), subtype="html", cte="base64")
    return msg.as_bytes()


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if not args or len(args) > 2 or "@" not in args[0] or args[1:] and args[1] not in ROUNDS:
        raise SystemExit("usage: python -m testset.send_gmail you@gmail.com [gmail2]")
    address, files = args[0], sorted((Path(__file__).parent / (args[1] if args[1:] else "gmail")).glob("*.html"))
    print(f"This sends {len(files)} test email{'s' * (len(files) > 1)} from {address} to {address}, and to nobody else.")
    password = getpass.getpass("Google app password (not shown, not saved): ").replace(" ", "")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(address, password)
        for file in files:
            server.sendmail(address, [address], build(file, address))
            print("sent", file.stem)


if __name__ == "__main__":
    main()

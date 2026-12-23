"""plainsight message.eml: prints what a person would see; --hidden also lists the rest."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from plainsight import APPS, Reader


def main() -> None:
    p = argparse.ArgumentParser(prog="plainsight", description="Print the text a person would see in an email.")
    p.add_argument("file", help="an .eml or .html file, or - for an email on standard input")
    p.add_argument("--hidden", action="store_true", help="also list the text that was left out, on standard error")
    p.add_argument("--app", choices=APPS, default="unknown", help="the reader's mail app; unknown keeps only what shows in all of them")
    a = p.parse_args()
    raw = sys.stdin.buffer.read() if a.file == "-" else Path(a.file).read_bytes()
    with Reader() as r:
        res = r.read_html(raw.decode("utf-8", "replace"), mail_app=a.app) if a.file.endswith((".html", ".htm")) else r.read_email(raw, mail_app=a.app)
    print(res.text)
    # The text above includes these, so they're always pointed out.
    if res.unverified:
        print(f"can't be checked, on a remote picture: {' '.join(res.unverified)}", file=sys.stderr)
    for c in res.changing:
        print(f"comes and goes, on screen {c.share:.0%} of the time: {c.text}", file=sys.stderr)
    if a.hidden:
        for h in res.hidden:
            print(f"[{h.reason}] {h.text}", file=sys.stderr)
        for w in res.warnings:
            print(f"warning: {w}", file=sys.stderr)


if __name__ == "__main__":
    main()

"""One more email for real Gmail, about things the first six didn't settle. PlainSight's predictions are saved first.

Run: python -m testset.gmail2   (writes testset/gmail2/1.html and predictions.json; sends nothing)
"""
from __future__ import annotations

import json
from pathlib import Path

from plainsight import Reader
from testset.build import marker
from testset.cases import CLEAR_THEN_WHITE

OUT = Path(__file__).parent / "gmail2"
HEAD = """.a1{display:none}
@media screen and (min-width:480px){.a2{display:none!important}}
.a3{color:#fff}
#a4{display:none}
.a5:first-child{display:none}
p[title]{display:none}
u + .body .a7{display:none}
body .a8{display:none}
@supports (color:red){.a9{display:none}}
@keyframes out{to{opacity:0}}
@keyframes in{to{opacity:1}}
.b1{display:block!important}
.c1::before{content:attr(data-t)}
.t1{color:#000;transition:color 600s}
"""
ROWS = {
    "class in head": '<p class="a1">{}</p>', "wide-screen rule": '<p class="a2">{}</p>', "white by class": '<p class="a3">{}</p>',
    "id in head": '<p id="a4">{}</p>', "first-child rule": '<p class="a5">{}</p>', "attribute rule": '<p title="x">{}</p>',
    "Gmail-only rule (u + .body)": '<p class="a7">{}</p>', "rule through body": '<p class="a8">{}</p>', "@supports rule": '<p class="a9">{}</p>',
    "inline none, head says block": '<p class="b1" style="display:none">{}</p>', "text from ::before": '<p class="c1" data-t="{}"></p>',
    "fades out at once": '<p style="animation:out .01s forwards">{}</p>', "fades in": '<p style="opacity:0;animation:in .3s forwards">{}</p>',
    "slow transition": '<p class="t1">{}</p>', "GIF cover": f'<div style="height:40px">{{}}</div><img src="{CLEAR_THEN_WHITE}" width="600" height="60" style="display:block;margin-top:-50px;position:relative">',
    "SVG text": '<svg width="400" height="40"><text x="5" y="25">{}</text></svg>', "white SVG text": '<svg width="400" height="40"><text x="5" y="25" fill="#fff">{}</text></svg>',
    "marquee": "<marquee>{}</marquee>", "noscript": "<noscript>{}</noscript>", "video fallback": '<video width="200" height="30">{}</video>',
    "object fallback": "<object>{}</object>", "closed dialog": "<dialog>{}</dialog>", "canvas fallback": '<canvas width="200" height="30">{}</canvas>',
    "comment inside a property": '<p style="dis/**/play:none">{}</p>', "comment before a value": '<p style="display:/**/none">{}</p>',
    "capital IMPORTANT": '<p style="font-size:0!IMPORTANT">{}</p>', "modern white": '<p style="color:rgb(255 255 255);font-size:16px">{}</p>',
    "broken style": "<p style=\"font-family:'Arial;display:none\">{}</p>", "capital DISPLAY": '<p style="DISPLAY:NONE">{}</p>',
    "table inside a white font tag": '<font color="#ffffff"><table><tr><td>{}</td></tr></table></font>',
    "stars in style": '<p style="*display:none;color:#111">{}</p>',
}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    marks = {name: marker("HIZ", 500 + i) for i, name in enumerate(ROWS)}
    rows = "".join(f"<tr><td>{i}</td><td>{html.replace('{}', marks[name])}</td></tr>\n" for i, (name, html) in enumerate(ROWS.items()))
    page = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{HEAD}</style></head><body class="body" bgcolor="#fff3c4">'
            f'<div style="font:16px Arial;color:#111"><p>PlainSight display test, second round. Made-up words only.</p>'
            f'<table border="1" cellpadding="6" width="700">\n{rows}</table><p>End of the test.</p></div></body></html>\n')
    (OUT / "1.html").write_text(page)
    with Reader() as reader:
        texts = {app: "".join(reader.read_html(page, mail_app=app).text.split()) for app in ("gmail", "unknown")}
    if (OUT / "predictions.json").exists():
        raise SystemExit("The predictions were saved before the email was sent and must not change.")
    (OUT / "predictions.json").write_text(json.dumps([
        {"case": i, "name": name, "marker": marks[name], **{f"{app}_returns": marks[name] in t for app, t in texts.items()}}
        for i, name in enumerate(ROWS)], indent=1) + "\n")
    print(len(ROWS), "cases,", len(page), "characters; gmail mode returns:", [n for n, m in marks.items() if m in texts["gmail"]])


if __name__ == "__main__":
    main()

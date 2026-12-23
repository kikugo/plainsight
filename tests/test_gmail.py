"""What a Gmail reader sees. The first two lists were checked in real Gmail on 23 December 2026."""
import pytest

T = "HIXTEXT"
NAVY = "data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%27600%27 height=%2780%27%3E%3Crect width=%27600%27 height=%2780%27 fill=%27navy%27/%3E%3C/svg%3E"

GMAIL_SHOWS = {
    "hidden": f"<p hidden>{T}</p>",
    "visibility": f'<p style="visibility:hidden">{T}</p>',
    "escaped": f'<div style="displ\\61y:n\\6fne">{T}</div>',
    "details": f"<details><summary>More</summary>{T}</details>",
    "template": f"<template><p>{T}</p></template>",
    "off-screen": f'<div style="position:absolute;left:-9999px">{T}</div>',
    "transform": f'<div style="transform:scale(0)">{T}</div>',
    "filter": f'<p style="filter:opacity(0)">{T}</p>',
    "clip-path": f'<p style="clip-path:inset(100%)">{T}</p>',
    "indent": f'<p style="text-indent:-9999px;overflow:hidden">{T}</p>',
    "covered": f'<div style="position:relative"><p>{T}</p><div style="position:absolute;inset:0;background:#fff"></div></div>',
    "fill": f'<p style="color:#000;-webkit-text-fill-color:transparent">{T}</p>',
}
GMAIL_HIDES = {
    "display": f'<p style="display:none">{T}</p>',
    "white": f'<p style="color:#fff">{T}</p>',
    "size": f'<p style="font-size:1px">{T}</p>',
    "opacity": f'<p style="opacity:.02">{T}</p>',
    "embedded picture": f'<p style="background-image:url(&quot;{NAVY}&quot;);color:#fff">{T}</p>',
    "sibling box": f'<div style="position:relative;height:40px"><div style="position:absolute;left:0;top:0;width:600px;height:40px;background:#102a43"></div><div style="position:absolute;left:8px;top:8px;color:#fff">{T}</div></div>',
    "shifted": f'<div style="margin-left:-2000px"><div style="margin-left:2000px">{T}</div></div>',
    "gradient letters": f'<h2 style="background:linear-gradient(90deg,#b00,#00b);-webkit-background-clip:text;color:transparent">{T}</h2>',
    "outline": f'<h2 style="color:#fff;-webkit-text-stroke:1px #000">{T}</h2>',
    "shadow": f'<h2 style="color:transparent;text-shadow:0 0 0 #000">{T}</h2>',
}


def ids(d):
    return dict(argvalues=list(d.values()), ids=list(d))


@pytest.mark.parametrize("html", **ids(GMAIL_SHOWS))
def test_text_that_only_gmail_shows(reader, html):
    page = f"<p>Hello</p>{html}"
    assert T in reader.read_html(page, mail_app="gmail").text
    assert T not in reader.read_html(page, mail_app="browser").text
    r = reader.read_html(page)
    assert "Hello" in r.text and T not in r.text and any(T in h.text for h in r.hidden)


@pytest.mark.parametrize("html", **ids(GMAIL_HIDES))
def test_text_that_gmail_hides_is_never_returned_for_gmail_or_unknown(reader, html):
    page = f"<p>Hello</p>{html}"
    for app in ("gmail", "unknown"):
        r = reader.read_html(page, mail_app=app)
        assert "Hello" in r.text and T not in r.text and any(T in h.text for h in r.hidden)


def head(css, body, extra=""):
    return f"<!DOCTYPE html><html><head><style>{css}</style>{extra}</head><body><p>Hello</p>{body}</body></html>"


def test_a_style_sheet_in_the_head_counts_and_one_in_the_body_does_not(reader):
    text = f'<p class="x">{T}</p>'
    assert T not in reader.read_html(head(".x{display:none}", text), mail_app="gmail").text
    assert T in reader.read_html(f"<html><head></head><body><style>.x{{display:none}}</style>{text}</body></html>", mail_app="gmail").text


def test_parts_of_a_style_sheet_that_gmail_removes(reader):
    for css in ("p:last-child{display:none}", "p[class]{display:none}", ".x{visibility:hidden}", "@supports(color:red){.x{display:none}}",
                "@media (prefers-color-scheme:light){.x{display:none}}"):
        assert T in reader.read_html(head(css, f'<p class="x">{T}</p>'), mail_app="gmail").text, css
    assert T not in reader.read_html(head("@media screen and (min-width:480px){.x{display:none!important}}", f'<p class="x">{T}</p>'), mail_app="gmail").text


@pytest.mark.parametrize("css", [
    ".d{background:#000} .y:is(p){color:red}", ".d{background:#000} .y{color:rgb(0 0 0)}", ".d{background:#000} @media (width>=1px){.y{color:red}}",
    ".d{background:#000} .y{color:red", ".d{background:#000} .y{*zoom:1}", ".d{background:#000}" + "/*" + "x" * 17000 + "*/",
])
def test_a_style_sheet_gmail_may_throw_away_cannot_vouch_for_text(reader, css):
    page = head(css, f'<p class="d" style="color:#fff">{T}</p>')
    assert T not in reader.read_html(page, mail_app="gmail").text
    assert T not in reader.read_html(page).text


def test_one_doubtful_sheet_cannot_hide_behind_another(reader):
    # If Gmail keeps the first sheet and drops the second, the text is white on white.
    page = head(".x{color:#fff} .y{*zoom:1}", f'<p class="x">{T}</p>', "<style>.x{color:#000} .y{*zoom:1}</style>")
    assert T not in reader.read_html(page, mail_app="gmail").text


def test_ordinary_text_is_the_same_in_every_mode(reader):
    page = head("body{margin:0;background:#f4f4f4}.b{background:#c0392b;color:#fff}@media (max-width:480px){.b{display:none}}",
                '<table><tr><td bgcolor="#102a43" style="color:#fff">Agenda</td><td>Lunch</td></tr></table><a class="b" style="padding:9px" href="https://example.com">Sign up</a><pre>a\n b</pre>')
    texts = {reader.read_html(page, mail_app=a).text for a in ("gmail", "browser", "unknown")}
    assert texts == {"Hello\nAgenda\tLunch\nSign up\na\nb"}


def test_numbers_cannot_be_faked(reader):
    r = reader.read_html(f'<!--1:0--><p style="color:#fff">{T}</p><p>Hello<!--ps0:1--></p>')
    assert r.text == "Hello"


def test_a_picture_attached_to_the_email_still_counts_in_gmail(reader):
    from email.message import EmailMessage
    from PIL import Image
    import io
    f = io.BytesIO()
    Image.new("RGB", (600, 80), (16, 42, 67)).save(f, "PNG")
    m = EmailMessage()
    m.set_content(f'<p>Hello</p><p style="background-image:url(cid:navy);color:#fff">Winter sale</p>', subtype="html")
    m.add_related(f.getvalue(), maintype="image", subtype="png", cid="<navy>")
    assert reader.read_email(m.as_bytes(), mail_app="gmail").text == "Hello\nWinter sale"
    assert reader.read_email(m.as_bytes()).text == "Hello\nWinter sale"


def test_alt_text_of_a_picture_that_does_not_load_is_seen(reader):
    page = f'<p>Hello</p><img src="{NAVY}" width=200 height=40 alt="Winter sale">'
    assert "Winter sale" in reader.read_html(page, mail_app="gmail").text
    assert "Winter sale" not in reader.read_html(page, mail_app="browser").text
    white = page.replace("<img", '<img style="color:#fff"')
    assert "Winter sale" not in reader.read_html(white, mail_app="gmail").text


def test_a_long_message_warns_about_being_cut_off(reader):
    r = reader.read_html("<p>Hello</p><!--" + "x" * 110_000 + "-->", mail_app="gmail")
    assert r.text == "Hello" and any("cut" in w for w in r.warnings)


def test_unknown_app_names_are_refused(reader):
    with pytest.raises(ValueError):
        reader.read_html("<p>Hello</p>", mail_app="gmial")


# Checked in real Gmail in a second round on 23 December 2026.
SECOND_ROUND_SHOWS = {
    "rule through body": head("body .x{display:none}", f'<p class="x">{T}</p>'),
    "svg text": f'<p>Hello</p><svg width=400 height=40><text x=5 y=25 fill="#fff">{T}</text></svg>',
    "noscript": f"<p>Hello</p><noscript>{T}</noscript>",
    "video": f"<p>Hello</p><video width=200 height=30>{T}</video>",
    "dialog": f"<p>Hello</p><dialog>{T}</dialog>",
    "canvas": f"<p>Hello</p><canvas width=200 height=30>{T}</canvas>",
    "comment in a property": f'<p>Hello</p><p style="dis/**/play:none">{T}</p>',
    "capital important": f'<p>Hello</p><p style="font-size:0!IMPORTANT">{T}</p>',
}
SECOND_ROUND_HIDES = {
    "object": f"<p>Hello</p><object>{T}</object>",
    "comment before a value": f'<p>Hello</p><p style="display:/**/none">{T}</p>',
    "capital property": f'<p>Hello</p><p style="DISPLAY:NONE">{T}</p>',
    "white font around a table": f'<p>Hello</p><font color="#ffffff"><table><tr><td>{T}</td></tr></table></font>',
    "gmail-only rule": f'<html><head><style>u + .body .x{{display:none}}</style></head><body class="body"><p>Hello</p><p class="x">{T}</p></body></html>',
    "dark page colour is ignored": f'<html><head></head><body bgcolor="#000000"><p style="background:#fff">Hello</p><p style="color:#fff">{T}</p></body></html>',
    "dark page rule is ignored": head("body{background:#000}p{background:#fff}.x{background:none}", f'<p class="x" style="color:#fff">{T}</p>'),
}


@pytest.mark.parametrize("html", **ids(SECOND_ROUND_SHOWS))
def test_second_round_shown(reader, html):
    r = reader.read_html(html, mail_app="gmail")
    assert "Hello" in r.text and T in r.text


@pytest.mark.parametrize("html", **ids(SECOND_ROUND_HIDES))
def test_second_round_hidden(reader, html):
    for app in ("gmail", "unknown"):
        r = reader.read_html(html, mail_app=app)
        assert "Hello" in r.text and T not in r.text


def test_an_ordinary_newsletter_needs_only_one_gmail_page(reader):
    page = head("body{margin:0;background:#eee}.b{color:#111}@media (max-width:480px){.b{display:none}}", '<p class="b">Agenda</p><noscript>x</noscript>')
    assert len(reader._as_gmail(page.replace("<body>", '<body bgcolor="#eeeeee" text="#222222">'), "psabc", "x")) == 1

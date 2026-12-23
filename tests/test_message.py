"""Which part of an email is the body."""
from email.message import EmailMessage

from plainsight.message import displayed_part


def make(*, plain=None, html=None):
    m = EmailMessage()
    if plain is not None:
        m.set_content(plain)
        if html is not None:
            m.add_alternative(html, subtype="html")
    else:
        m.set_content(html, subtype="html")
    return m


def test_html_wins_over_plain():
    part = displayed_part(make(plain="moved to Thursday", html="<p>Wednesday</p>").as_bytes())
    assert part.kind == "html" and "Wednesday" in part.content and "Thursday" not in part.content


def test_plain_only():
    part = displayed_part(make(plain="Wednesday").as_bytes())
    assert part.kind == "plain" and part.content.strip() == "Wednesday"


def test_attached_email_is_not_the_body():
    inner = make(html="<p>Thursday</p>")
    m = make(html="<p>Wednesday</p>")
    m.add_attachment(inner)
    part = displayed_part(m.as_bytes())
    assert "Wednesday" in part.content and "Thursday" not in part.content


def test_only_an_attached_email_gives_nothing():
    m = EmailMessage()
    m.make_mixed()
    m.add_attachment(make(html="<p>Thursday</p>"))
    assert displayed_part(m.as_bytes()).kind == "none"


def test_embedded_image_is_inlined():
    m = make(html='<img src="cid:logo">')
    m.add_related(b"\x89PNG", maintype="image", subtype="png", cid="<logo>")
    assert "data:image/png;base64," in displayed_part(m.as_bytes()).content


def test_unknown_charset_does_not_crash():
    raw = b"Content-Type: text/html; charset=x-made-up\r\n\r\n<p>caf\xe9 Wednesday</p>"
    assert "Wednesday" in displayed_part(raw).content


def test_empty_input():
    assert displayed_part(b"").kind == "none"


def test_latin1_label_means_windows_characters_as_in_browsers():
    raw = b"Content-Type: text/html; charset=iso-8859-1\r\n\r\n<p>\x95 Wednesday \x96 2 PM</p>"
    assert "\u2022 Wednesday \u2013 2 PM" in displayed_part(raw).content

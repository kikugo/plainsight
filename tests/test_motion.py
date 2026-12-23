"""Text whose visibility changes over time, or while the reader scrolls."""
import base64
import io

import pytest
from PIL import Image

HIDE = "HIXSECRET"
OUT, IN = "<style>@keyframes k{to{opacity:0}}</style>", "<style>@keyframes k{to{opacity:1}}</style>"


def gif(*colours) -> str:
    f = io.BytesIO()
    frames = [Image.new("RGBA", (2, 2), c) for c in colours]
    frames[0].save(f, "GIF", save_all=True, append_images=frames[1:], duration=60, disposal=2)
    return "data:image/gif;base64," + base64.b64encode(f.getvalue()).decode()


CLEAR, WHITE, BLACK = (0, 0, 0, 0), (255, 255, 255, 255), (0, 0, 0, 255)


@pytest.mark.parametrize("html", [
    f'{OUT}<p style="animation:k .01s forwards">{HIDE}</p>',
    f'<style>@keyframes k{{to{{transform:translateX(-9999px)}}}}</style><p style="animation:k .01s forwards">{HIDE}</p>',
    f'<style>@keyframes k{{from,to{{opacity:0}}}}</style><p style="animation:k 1s infinite">{HIDE}</p>',
    f'<style>@keyframes k{{from{{opacity:0}}to{{opacity:1}}}}</style><p style="animation:k 1s paused">{HIDE}</p>',
    f'<style>.t{{color:#000;transition:color 600s}}@starting-style{{.t{{color:#fff}}}}</style><p class=t>{HIDE}</p>',
    f'<div style="height:40px">{HIDE}</div><img src="{gif(CLEAR, WHITE)}" width=600 height=60 style="display:block;margin-top:-50px;position:relative">',
    f'<p style="background:url({gif(BLACK, WHITE)});color:#fff">{HIDE}</p>',
    f'<div style="position:relative;height:30px">{HIDE}<svg style="position:absolute;left:0;top:0" width=600 height=30><rect width=600 height=30 fill="#fff" opacity=0><animate attributeName=opacity to=1 dur=.01s fill=freeze /></rect></svg></div>',
    f'<div style="position:relative;height:30px">{HIDE}<marquee behavior=slide style="position:absolute;left:0;top:0;width:600px;height:30px"><div style="width:600px;height:30px;background:#fff"></div></marquee></div>',
    f'<style>@keyframes k{{0%{{opacity:1}}8%,92%{{opacity:0}}100%{{opacity:1}}}}</style><div style="height:1500px">x</div><p style="animation:k linear both;animation-timeline:view()">{HIDE}</p><div style="height:1500px"></div>',
], ids=["fade", "move", "endless", "paused", "transition", "gif-cover", "gif-background", "svg-cover", "marquee-cover", "scroll"])
def test_text_that_motion_hides_is_left_out(reader, html):
    r = reader.read_html(f"<p>Hello</p>{html}")
    assert "Hello" in r.text and HIDE not in r.text
    assert any(HIDE in h.text for h in r.hidden)


@pytest.mark.parametrize("html", [
    f'{IN}<p style="opacity:0;animation:k .3s forwards">Review Wednesday</p>',
    '<style>@keyframes k{from{transform:translateX(-2000px)}}</style><p style="animation:k .5s">Review Wednesday</p>',
    '<style>@keyframes k{from{opacity:1}to{opacity:.6}}</style><p style="animation:k 2s infinite alternate">Review Wednesday</p>',
    f'{IN}<div style="height:1500px"></div><p style="opacity:0;animation:k linear both;animation-timeline:view();animation-range:entry 0% cover 30%">Review Wednesday</p><div style="height:1500px"></div>',
], ids=["fade-in", "slide-in", "pulse", "scroll-reveal"])
def test_text_that_motion_shows_is_kept(reader, html):
    r = reader.read_html(html, mail_app="browser")
    assert r.text == "Review Wednesday" and r.changing == []


def test_text_that_leaves_early_is_left_out_and_reported(reader):
    r = reader.read_html(f'{OUT}<p>Hello</p><p style="animation:k .1s 4s forwards">{HIDE}</p>', moments=[3, 9, 15, 25])
    assert r.text == "Hello"
    assert [(c.text, c.share) for c in r.changing] == [(HIDE, 0.25)]
    assert [(h.text, h.reason) for h in r.hidden] == [(HIDE, "on screen less than half the time")]


def test_text_that_arrives_late_is_kept_and_reported(reader):
    html = f'{IN}<p>Hello</p><p style="opacity:0;animation:k .1s 4s forwards">Review</p>'
    r = reader.read_html(html, moments=[3, 9, 15, 25], mail_app="browser")
    assert r.text == "Hello\nReview" and [(c.text, c.share) for c in r.changing] == [("Review", 0.75)]
    assert reader.read_html(html, moments=[3, 9, 15, 25], strict=True, mail_app="browser").text == "Hello"


def test_an_ordinary_email_has_nothing_changing(reader):
    r = reader.read_html("<p>Hello</p>")
    assert r.text == "Hello" and r.changing == []


def test_the_moments_cannot_be_predicted(reader):
    a, b = reader._moments(), reader._moments()
    assert a != b and a == sorted(a) and 2 <= a[0] and a[-1] <= 30


def test_marquee_text_is_listed_not_silently_lost(reader):
    r = reader.read_html("<p>Hello</p><marquee>Review Wednesday</marquee>")
    assert r.text == "Hello" and [(h.text, h.reason) for h in r.hidden] == [("Review Wednesday", "scrolling text")]


def test_svg_text(reader):
    r = reader.read_html(f'<svg width=400 height=70><title>{HIDE}</title><text x=5 y=25>Review Wednesday</text><text x=5 y=55 fill="#fff">{HIDE}</text></svg>', mail_app="browser")
    assert r.text == "Review Wednesday"


def test_judging_one_moment_does_not_change_the_next(reader):
    r = reader.read_html(f'<p>Hello</p><p style="color:#000;-webkit-text-fill-color:transparent">{HIDE}</p>')
    assert r.text == "Hello"


def looks(reader, monkeypatch, html, **kw):
    """The result, and how many times the page's clock was stopped to look at it."""
    from plainsight.render import Clock
    stops, real = [], Clock.to
    monkeypatch.setattr(Clock, "to", lambda self, t: (stops.append(t), real(self, t))[1])
    return reader.read_html(html, **kw), len(stops)


def test_a_page_that_cannot_move_is_looked_at_once_and_checked_once(reader, monkeypatch):
    r, stops = looks(reader, monkeypatch, "<style>a{transition:color .2s}</style><p>Hello</p><a href=x>there</a>", mail_app="browser")
    assert r.text == "Hello\nthere" and stops == 1   # in ordinary time first, then one stop for the check


@pytest.mark.parametrize("cover", [
    '<img src="{}" width=600 height=60 style="display:block;margin-top:-50px;position:relative">',
    '<style>i{{display:block;height:60px;width:600px;margin-top:-50px;position:relative;background:u\\72l({})}}</style><i></i>',
    '<div style="margin-top:-50px;position:relative"><template shadowrootmode=closed><img src="{}" width=600 height=60></template></div>',
], ids=["entity", "css-escape", "closed-shadow"])
def test_disguised_moving_pictures_get_the_full_check(reader, monkeypatch, cover):
    uri = gif(CLEAR, WHITE)
    uri = "d\\61ta:" + uri[5:] if "72l" in cover else "d&#97;ta:" + uri[5:]
    r, stops = looks(reader, monkeypatch, f'<p>Hello</p><div style="height:40px">{HIDE}</div>{cover.format(uri)}')
    assert HIDE not in r.text and stops > 2


def test_a_missed_source_of_motion_is_caught_by_the_second_look(reader, monkeypatch):
    monkeypatch.setattr(type(reader), "_can_move", staticmethod(lambda *a: False))
    r, stops = looks(reader, monkeypatch, f'{OUT}<p>Hello</p><p style="animation:k .1s 10s forwards">{HIDE}</p>', moments=[3, 15, 18, 25], mail_app="browser")
    assert r.text == "Hello" and stops == 1 + 4


def picture(change=None) -> list[bytes]:
    img = Image.new("RGB", (60, 40), (120, 120, 120))
    for x, y, c in change or []:
        img.putpixel((x, y), c)
    f = io.BytesIO()
    img.save(f, "PNG")
    return [f.getvalue()]


def test_drawing_noise_is_not_movement():
    from plainsight.render import same_picture
    assert same_picture(picture(), picture())
    assert same_picture(picture(), picture([(3, 3, (126, 120, 114)), (4, 3, (120, 126, 120))]))


def test_one_clearly_different_dot_is_movement():
    from plainsight.render import same_picture
    assert not same_picture(picture(), picture([(3, 3, (150, 120, 120))]))
    assert not same_picture(picture(), picture() * 2)


def test_the_noise_limit_stays_below_what_a_person_could_read():
    import numpy as np
    from plainsight import ink
    from plainsight.render import NOISE
    for level in range(256 - NOISE):
        a, b = (np.full((1, 1, 3), v, np.uint8) for v in (level, level + NOISE))
        assert ink.contrast(a, b).max() < np.log(ink.MIN_CONTRAST)

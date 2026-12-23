"""The whole path, in a real browser."""
import http.server
import threading

import pytest

HIDE = "HIXSECRET"


@pytest.mark.parametrize("html", [
    f'<p style="color:#fff">{HIDE}</p>',
    f'<p class=x>{HIDE}</p><style>.x{{display:none}}</style>',
    f'<div style="position:absolute;left:-9999px">{HIDE}</div>',
    f'<div style="position:relative"><p>{HIDE}</p><div style="position:absolute;inset:0;background:#fff"></div></div>',
])
def test_hidden_text_is_left_out_and_listed(reader, html):
    r = reader.read_html(f"<p>Review on Wednesday</p>{html}")
    assert "Review on Wednesday" in r.text
    assert HIDE not in r.text
    assert any(HIDE in h.text and h.reason for h in r.hidden)


def test_lines_and_words_are_kept_apart(reader):
    r = reader.read_html("<h1>Agenda</h1><p>One<br>Two <b>bo</b>ld</p><table><tr><td>A1</td><td>B1</td></tr><tr><td>A2</td></tr></table>")
    assert r.text.split("\n") == ["Agenda", "One", "Two bold", "A1\tB1", "A2"]


def test_uppercase_style_is_applied(reader):
    assert reader.read_html('<p style="text-transform:uppercase">sale</p>').text == "SALE"


def test_invisible_characters_are_removed(reader):
    r = reader.read_html("<p>re\u200bview\U000e0053\U000e0045 \u034f\u200c now</p>")
    assert r.text == "review now"


def test_plain_only_email(reader):
    r = reader.read_email(b"Subject: x\r\n\r\nReview\xe2\x80\x8b on Wednesday\r\n")
    assert r.source == "plain" and r.text == "Review on Wednesday"


def test_the_email_cannot_target_the_measurement(reader):
    r = reader.read_html(f"<style>*::highlight(ps),*::highlight(plainsight){{background-color:#000}}</style><p style='color:#fff'>{HIDE}</p>")
    assert HIDE not in r.text


def test_css_animation_does_not_create_ink(reader):
    r = reader.read_html(f"<style>@keyframes k{{50%{{background:#000}}}}p.a{{animation:k .05s infinite;color:#fff}}</style><p>Hello</p><p class=a>{HIDE}</p>")
    # The dark flash really does show the white text, so it may be kept, but it can't vanish without a trace.
    assert "Hello" in r.text and HIDE in r.text + " ".join(h.text for h in r.hidden)


def test_scripts_do_not_run(reader):
    r = reader.read_html(f"<p id=a>Hello</p><p id=b style='color:#fff'>{HIDE}</p><script>document.getElementById('b').style.color='#000'</script><img src=x onerror=\"document.getElementById('b').style.color='#000'\">")
    assert r.text == "Hello"


def trap(u: str) -> str:
    """A page that tries every way of calling out that I could think of."""
    return f"""<html><head><base href="{u}/base/"><meta http-equiv=refresh content="0;url={u}/refresh">
<link rel=stylesheet href={u}/css><link rel=preload as=image href={u}/preload><link rel=prefetch href={u}/prefetch>
<link rel=dns-prefetch href={u}><link rel=preconnect href={u}><link rel=icon href={u}/icon>
<style>@import url({u}/import);@font-face{{font-family:f;src:url({u}/font)}}p{{font-family:f;background:url({u}/bg)}}</style></head>
<body background={u}/body><p>Hello</p><img src={u}/img srcset="{u}/img2 2x"><picture><source srcset={u}/src><img src={u}/i3></picture>
<iframe src={u}/frame></iframe><object data={u}/obj></object><embed src={u}/embed><video src={u}/vid poster={u}/poster autoplay></video><audio src={u}/aud autoplay></audio>
<svg><image href={u}/svg /><use href={u}/use#a /></svg><script src={u}/js></script><input type=image src={u}/input>
<iframe srcdoc="<img src={u}/srcdoc>"></iframe></body></html>"""


def test_nothing_is_fetched(reader):
    hits = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pages = [trap(f"http://{host}:{srv.server_port}") for host in ("127.0.0.1", "localhost")]
    for html in pages:
        assert "Hello" in reader.read_html(html).text
    assert hits == []

    # The same page in an ordinary browser does call out, so the check above can fail.
    ordinary = reader._pw.chromium.launch()
    page = ordinary.new_page(java_script_enabled=False)
    page.set_content(pages[0].replace("http-equiv=refresh", ""), wait_until="commit")
    page.wait_for_timeout(500)
    ordinary.close()
    srv.shutdown()
    assert hits


def test_remote_pictures_without_a_size_do_not_push_text_away(reader):
    cells = "".join(f'<td><img src="https://example.com/{n}.png"><br>{n}</td>' for n in range(11))
    r = reader.read_html(f"<table width=440><tr>{cells}</tr></table><p>0 is unsatisfied, 10 is very satisfied</p>")
    assert r.text.split() == [str(n) for n in range(11)] + "0 is unsatisfied, 10 is very satisfied".split()


def test_remote_background_still_backs_its_text(reader):
    r = reader.read_html('<p style="background:url(https://example.com/a.png);color:#fff">Winter sale</p>')
    assert r.text == "Winter sale" and r.unverified == ["Winter", "sale"]


def test_emoji_with_a_variation_mark_is_kept(reader):
    assert reader.read_html("<p>🎟️ Tickets</p>").text == "🎟️ Tickets"


def test_form_fields_show_what_they_show(reader):
    r = reader.read_html("""<form>Search <select><option>Downloads</option><option>HIXSECRET</option></select>
        <input type=text value="your email"><input type=submit value="Sign up"><input placeholder="Postcode">
        <textarea>Comments here</textarea><input type=hidden value=HIXSECRET><input type=password value=HIXSECRET>
        <input type=submit value=HIXSECRET style="color:#fff;background:#fff;border:0"></form>""")
    assert r.text.split() == "Search Downloads your email Sign up Postcode Comments here".split()


REMOTE = "https://example.com/a.png"


@pytest.mark.parametrize("html", [
    f'<div style="background:url({REMOTE}) no-repeat;color:#fff;height:60px;padding:20px">Winter sale</div>',
    f'<div style="background:url({REMOTE});color:#808080">Winter sale</div>',
    f'<table><tr><td background="{REMOTE}" bgcolor="#123456" style="color:#fff">Winter sale</td></tr></table>',
])
def test_text_on_a_remote_picture_is_kept_but_flagged(reader, html):
    r = reader.read_html(f"<p>Hello</p>{html}")
    assert r.text.split("\n") == ["Hello", "Winter sale"]
    assert r.unverified == ["Winter", "sale"]


def test_strict_leaves_out_text_on_a_remote_picture(reader):
    r = reader.read_html(f'<p>Hello</p><p style="background:url({REMOTE});color:#fff">HIXSECRET</p>', strict=True)
    assert r.text == "Hello"
    assert [(h.text, h.reason) for h in r.hidden] == [("HIXSECRET", "on a picture that wasn't fetched")]


def test_text_hidden_for_another_reason_stays_out_even_on_a_remote_picture(reader):
    r = reader.read_html(f'<div style="background:url({REMOTE})"><p style="opacity:0">HIXSECRET</p><p style="font-size:1px">HIXSECRET</p><p style="color:transparent">HIXSECRET</p><p>Hello</p></div>')
    assert r.text == "Hello"


def test_an_embedded_picture_is_checked_not_flagged(reader):
    svg = "data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%27600%27 height=%2780%27%3E%3Crect width=%27600%27 height=%2780%27 fill=%27{}%27/%3E%3C/svg%3E"
    page = '<p style="background-image:url(&quot;{}&quot;);background-color:{};color:#fff">HIXSECRET</p>'
    white = reader.read_html("<p>Hello</p>" + page.format(svg.format("white"), "#000"), mail_app="browser")
    navy = reader.read_html("<p>Hello</p>" + page.format(svg.format("navy"), "#fff"), mail_app="browser")
    assert (white.text, white.unverified) == ("Hello", [])
    assert (navy.text, navy.unverified) == ("Hello\nHIXSECRET", [])


def test_a_button_with_a_border_keeps_its_label(reader):
    assert reader.read_html('<form><input type=submit value="Go!" style="border:2px solid #000;padding:0"><button>Join</button></form>').text.split() == ["Go!", "Join"]

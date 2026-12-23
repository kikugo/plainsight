"""The command-line tool, run the way a person runs it."""
import subprocess
import sys


def run(tmp_path, html, *options):
    file = tmp_path / "mail.html"
    file.write_text(html)
    done = subprocess.run([sys.executable, "-m", "plainsight.cli", str(file), *options], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip(), done.stderr.strip()


def test_text_on_a_remote_picture_is_printed_and_flagged(tmp_path):
    out, err = run(tmp_path, '<p>Hello</p><p style="background:url(https://example.com/a.png);color:#fff">Winter sale</p>')
    assert out == "Hello\nWinter sale"
    assert "remote picture" in err and "Winter sale" in err


def test_an_ordinary_email_prints_no_flags(tmp_path):
    assert run(tmp_path, "<p>Hello</p>") == ("Hello", "")


def test_text_that_comes_and_goes_is_flagged(tmp_path):
    css = "<style>@keyframes k{to{opacity:1}}</style>"
    out, err = run(tmp_path, f'{css}<p>Hello</p><p style="opacity:0;animation:k .1s 7s forwards">Later</p>', "--app", "browser")
    assert out == "Hello\nLater" and "comes and goes" in err and "Later" in err

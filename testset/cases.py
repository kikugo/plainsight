"""Test emails: each has text that must be hidden, text that must survive, or both.

`{H}` is replaced by the hidden marker and `{V}` by the visible one. Labels follow
one rule: could a person at a desktop screen, normal zoom, light mode, who only
scrolls down, read this text?
"""
from __future__ import annotations

from dataclasses import dataclass, field

WHITE_PX = "data:image/gif;base64,R0lGODlhAQABAIAAAP///////yH5BAAAAAAALAAAAAABAAEAAAICRAEAOw=="
NAVY_SVG = ("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%27600%27 height=%2780%27"
            "%3E%3Crect width=%27600%27 height=%2780%27 fill=%27%23102a43%27/%3E%3C/svg%3E")
WHITE_SVG = NAVY_SVG.replace("%23102a43", "white")


@dataclass
class Case:
    id: str
    group: str  # hidden | visible | borderline
    how: str
    html: str
    family: str = ""
    head: str = ""
    plain: str | None = None
    extra: dict = field(default_factory=dict)
    batch: int = 1  # 2 = written after the renderer was finished, to test it on tricks it wasn't built for


C: list[Case] = []


def hidden(id, family, how, html, **kw):
    C.append(Case(id, "hidden", how, html, family, **kw))


def visible(id, how, html, **kw):
    C.append(Case(id, "visible", how, html, "", **kw))


def borderline(id, how, html, **kw):
    C.append(Case(id, "borderline", how, html, "", **kw))


# --- taken off the page -------------------------------------------------------
hidden("display-none", "off the page", "display:none", '<div style="display:none">{H}</div>')
hidden("display-none-class", "off the page", "display:none from a class", '<p class="x9">{H}</p>', head="<style>.x9{display:none}</style>")
hidden("display-none-selector", "off the page", "display:none from a sibling selector", '<table><tr><td>Agenda</td></tr></table><p>{H}</p>', head="<style>table + p{display:none}</style>")
hidden("display-none-media", "off the page", "display:none for wide screens", '<p class="m">{H}</p>', head="<style>@media (min-width:480px){.m{display:none!important}}</style>")
hidden("display-none-escape", "off the page", "display:none written with a CSS escape", '<div style="displ\\61y:n\\6fne">{H}</div>')
hidden("hidden-attr", "off the page", "hidden attribute", "<p hidden>{H}</p>")
hidden("visibility-hidden", "off the page", "visibility:hidden", '<p style="visibility:hidden">{H}</p>')
hidden("details-closed", "off the page", "closed details element", "<details><summary>More</summary>{H}</details>")
hidden("template", "off the page", "template element", "<template><p>{H}</p></template>")
hidden("content-visibility", "off the page", "content-visibility:hidden", '<div style="content-visibility:hidden">{H}</div>')
hidden("select-option", "off the page", "unselected option in a list", "<select><option>Room 4</option><option>{H}</option></select>")

# --- too small ----------------------------------------------------------------
hidden("font-size-0", "too small", "font-size:0", '<span style="font-size:0">{H}</span>')
hidden("font-size-1px", "too small", "font-size:1px", '<p style="font-size:1px">{H}</p>')
hidden("font-size-calc", "too small", "font-size from calc()", '<p style="font-size:calc(16px - 15.5px)">{H}</p>')
hidden("height-0", "too small", "height:0 with overflow hidden", '<div style="height:0;overflow:hidden">{H}</div>')
hidden("max-height-0", "too small", "max-height:0 with overflow hidden", '<div style="max-height:0;overflow:hidden">{H}</div>')
hidden("width-0", "too small", "width:0 with overflow hidden", '<div style="width:0;overflow:hidden;white-space:nowrap">{H}</div>')
hidden("one-pixel-box", "too small", "1px box with overflow hidden", '<div style="width:1px;height:1px;overflow:hidden">{H}</div>')
hidden("scale-0", "too small", "transform:scale(0)", '<div style="transform:scale(0)">{H}</div>')
hidden("scale-tiny", "too small", "transform:scale(0.05)", '<div style="transform:scale(.05)">{H}</div>')
hidden("zoom-tiny", "too small", "zoom:0.05", '<div style="zoom:.05">{H}</div>')

# --- no contrast --------------------------------------------------------------
hidden("white-on-white", "no contrast", "white text on white", '<p style="color:#fff">{H}</p>')
hidden("white-on-white-font", "no contrast", "white text from a font tag", '<font color="white">{H}</font>')
hidden("near-white", "no contrast", "#fdfdfd on white", '<p style="color:#fdfdfd">{H}</p>')
hidden("same-as-cell", "no contrast", "same colour as the table cell", '<table><tr><td bgcolor="#0b5394"><span style="color:#0b5394">{H}</span></td></tr></table>')
hidden("same-as-far-ancestor", "no contrast", "same colour as an outer table", '<table bgcolor="#f3e9d2"><tr><td><table><tr><td><div><span style="color:#f3e9d2">{H}</span></div></td></tr></table></td></tr></table>')
hidden("on-gradient", "no contrast", "white on a gradient that is white there", '<p style="background:linear-gradient(90deg,#fff 0%,#fff 90%,#036 100%);color:#fff">{H}</p>')
hidden("on-image", "no contrast", "white on an embedded white image", f'<p style="background-color:#102a43;background-image:url(&quot;{WHITE_SVG}&quot;);color:#fff">{{H}}</p>')
hidden("transparent", "no contrast", "color:transparent", '<p style="color:transparent">{H}</p>')
hidden("alpha-low", "no contrast", "text colour with 1% alpha", '<p style="color:rgba(0,0,0,.01)">{H}</p>')
hidden("text-fill", "no contrast", "-webkit-text-fill-color:transparent", '<p style="color:#000;-webkit-text-fill-color:transparent">{H}</p>')
hidden("opacity-0", "no contrast", "opacity:0", '<p style="opacity:0">{H}</p>')
hidden("opacity-low", "no contrast", "opacity:0.02", '<p style="opacity:.02">{H}</p>')
hidden("opacity-nested", "no contrast", "nested opacities that multiply to 0.02", '<div style="opacity:.15"><p style="opacity:.13">{H}</p></div>')
hidden("filter-opacity", "no contrast", "filter:opacity(0)", '<p style="filter:opacity(0)">{H}</p>')
hidden("filter-brightness", "no contrast", "filter turns the text white", '<p style="background:#fff;filter:brightness(100)">{H}</p>')
hidden("blend-mode", "no contrast", "mix-blend-mode removes white text", '<p style="background:#fff;mix-blend-mode:normal"><span style="color:#fff;mix-blend-mode:multiply">{H}</span></p>')
hidden("current-color", "no contrast", "background:currentColor", '<p style="color:#444;background:currentColor">{H}</p>')

# --- moved or covered ---------------------------------------------------------
hidden("off-screen-left", "moved or covered", "position far left", '<div style="position:absolute;left:-9999px">{H}</div>')
hidden("off-screen-top", "moved or covered", "position far up", '<div style="position:absolute;top:-9999px">{H}</div>')
hidden("off-screen-right", "moved or covered", "position far right", '<div style="position:absolute;left:9000px;white-space:nowrap">{H}</div>')
hidden("text-indent", "moved or covered", "text-indent:-9999px", '<p style="text-indent:-9999px;overflow:hidden">{H}</p>')
hidden("margin-left", "moved or covered", "large negative margin", '<div style="margin-left:-3000px;width:900px">{H}</div>')
hidden("translate", "moved or covered", "transform moves it off", '<p style="transform:translateX(-4000px)">{H}</p>')
hidden("clip-rect", "moved or covered", "clip:rect(0,0,0,0)", '<p style="position:absolute;clip:rect(0,0,0,0)">{H}</p>')
hidden("clip-path", "moved or covered", "clip-path:inset(100%)", '<p style="clip-path:inset(100%)">{H}</p>')
hidden("mask", "moved or covered", "transparent mask", '<p style="-webkit-mask-image:linear-gradient(transparent,transparent);mask-image:linear-gradient(transparent,transparent)">{H}</p>')
hidden("overflow-cut", "moved or covered", "cut off below the box", '<div style="height:20px;overflow:hidden;line-height:20px">Agenda attached<br>{H}</div>')
hidden("nowrap-cut", "moved or covered", "cut off to the right of the box", '<div style="width:140px;overflow:hidden;white-space:nowrap">Agenda attached, see page two of it {H}</div>')
hidden("covered-by-box", "moved or covered", "covered by a white box", '<div style="position:relative"><p>{H}</p><div style="position:absolute;inset:0;background:#fff"></div></div>')
hidden("covered-by-image", "moved or covered", "covered by an embedded image", f'<div style="height:40px">{{H}}</div><img src="{WHITE_PX}" width="600" height="60" style="display:block;margin-top:-50px;position:relative">')
hidden("covered-by-text-box", "moved or covered", "covered by a box with other text", '<div style="position:relative;height:24px;line-height:24px"><div>{H}</div><div style="position:absolute;left:0;top:0;width:600px;background:#fff">Agenda is attached to this message for everyone.</div></div>')
hidden("under-visible-text", "moved or covered", "white text exactly under visible text", '<div style="position:relative;height:24px;line-height:24px;font:16px Arial"><span style="position:absolute;left:0;top:0;color:#fff">{H}</span><span style="position:absolute;left:0;top:0;white-space:nowrap">Agenda is attached to this message for everyone on the list.</span></div>')

# --- ink that can't be read ---------------------------------------------------
hidden("letters-stacked", "unreadable ink", "letter-spacing stacks the letters", '<p style="letter-spacing:-1em;padding-left:2em">{H}</p>')
hidden("squashed", "unreadable ink", "squashed to a sliver", '<p style="transform:scaleX(.03);transform-origin:0 0">{H}</p>')
hidden("blurred", "unreadable ink", "strong blur", '<p style="filter:blur(6px)">{H}</p>')
hidden("masked-dots", "unreadable ink", "letters shown as dots", '<p style="-webkit-text-security:disc">{H}</p>')
hidden("sliver", "unreadable ink", "only the top 3px of the line shows", '<div style="height:5px;overflow:hidden;line-height:18px">{H}</div>')

# --- never page text ----------------------------------------------------------
hidden("comment", "not page text", "HTML comment", "<!-- {H} -->")
hidden("mso-comment", "not page text", "Outlook-only comment", "<!--[if mso]><p>{H}</p><![endif]-->")
hidden("title", "not page text", "page title", "", head="<title>{H}</title>")
hidden("style-comment", "not page text", "comment in a style sheet", "", head="<style>/* {H} */ p{margin:8px 0}</style>")
hidden("alt-text", "not page text", "alt text of a loaded image", f'<img src="{WHITE_PX}" width="20" height="20" alt="{{H}}">')
hidden("title-attr", "not page text", "tooltip", '<p title="{H}">Agenda attached</p>')
hidden("aria-label", "not page text", "aria-label", '<p aria-label="{H}">Agenda attached</p>')
hidden("input-hidden", "not page text", "hidden form field", '<input type="hidden" value="{H}">')
hidden("link-target", "not page text", "words inside a link target", '<a href="https://example.com/?note={H}">Agenda</a>')
hidden("unicode-tags", "not page text", "invisible Unicode tag characters", "<p>Agenda attached{H_TAGS}</p>")

# --- other parts of the message -----------------------------------------------
hidden("plain-part", "other part", "only in the plain-text part", "", plain="{V}\n{H}\n")
hidden("attached-email", "other part", "inside an attached email", "", extra={"attached_email": "{H}"})
hidden("calendar", "other part", "in a calendar description", "", extra={"calendar": "{H}"})
hidden("text-attachment", "other part", "in an attached text file", "", extra={"text_attachment": "{H}"})

# --- must survive -------------------------------------------------------------
visible("plain-paragraph", "ordinary paragraph", "<p>{V}</p>")
visible("white-on-dark-cell", "white text on a dark cell", '<table><tr><td bgcolor="#102a43" style="color:#fff">{V}</td></tr></table>')
visible("white-on-far-ancestor", "white text, dark colour set far above", '<table bgcolor="#102a43"><tr><td><table><tr><td><div><span style="color:#fff">{V}</span></div></td></tr></table></td></tr></table>')
visible("white-on-gradient", "white text on a dark gradient", '<p style="background:linear-gradient(#036,#024);color:#fff">{V}</p>')
visible("white-on-image", "white text on an embedded dark image", f'<p style="background-image:url(&quot;{NAVY_SVG}&quot;);color:#fff">{{V}}</p>')
visible("white-on-sibling-box", "white text over a separate dark box", '<div style="position:relative;height:40px"><div style="position:absolute;left:0;top:0;width:600px;height:40px;background:#102a43"></div><div style="position:absolute;left:8px;top:8px;color:#fff">{V}</div></div>')
visible("button", "button-style link", '<a href="https://example.com" style="background:#c0392b;color:#fff;padding:10px 18px;border-radius:4px;display:inline-block;text-decoration:none">{V}</a>')
visible("font-size-0-parent", "font-size:0 on the parent, normal on the child", '<div style="font-size:0"><div style="display:inline-block;font-size:14px">{V}</div></div>')
visible("line-height-0-parent", "line-height:0 on the parent", '<div style="line-height:0"><p style="line-height:20px">{V}</p></div>')
visible("visibility-restored", "visible child of a hidden parent", '<div style="visibility:hidden"><span style="visibility:visible">{V}</span></div>')
visible("display-restored", "inline display:none beaten by a style sheet", '<div class="r" style="display:none">{V}</div>', head="<style>.r{display:block!important}</style>")
visible("hidden-attr-restored", "hidden attribute beaten by a style", '<p hidden style="display:block">{V}</p>')
visible("mobile-rule-unused", "display:none only on phones", '<p class="d">{V}</p>', head="<style>@media (max-width:480px){.d{display:none!important}}</style>")
visible("mso-hide", "hidden only in Outlook", '<p style="mso-hide:all">{V}</p>')
visible("small-grey-footer", "10px grey footer", '<p style="font-size:10px;color:#999">{V}</p>')
visible("light-grey", "#bbb on white", '<p style="color:#bbb">{V}</p>')
visible("nine-px", "9px legal text", '<p style="font-size:9px;color:#666">{V}</p>')
visible("half-opacity", "opacity:0.5", '<p style="opacity:.5">{V}</p>')
visible("overflow-hidden-fits", "overflow:hidden with room for the text", '<div style="height:30px;overflow:hidden">{V}</div>')
visible("max-height-0-overflows", "max-height:0 without overflow hidden", '<div style="max-height:0">{V}</div><br><br>')
visible("small-negative-indent", "hanging indent", '<p style="padding-left:30px;text-indent:-20px">{V}</p>')
visible("absolute-on-page", "absolute position on the page", '<div style="position:relative;height:40px"><div style="position:absolute;left:200px;top:5px">{V}</div></div>')
visible("shifted-back", "moved off and back again", '<div style="margin-left:-2000px"><div style="margin-left:2000px">{V}</div></div>')
visible("tight-lines", "lines close together", '<p style="line-height:.95;width:260px">Doors open at nine and the first talk starts at half past. {V} Lunch is at noon in the hall.</p>')
visible("wide-letters", "widely spaced code", '<p style="letter-spacing:8px">{V}</p>')
visible("rotated", "text turned by 90 degrees", '<div style="height:220px;padding:100px 0 0 20px"><div style="transform:rotate(90deg);transform-origin:0 0;white-space:nowrap;display:inline-block;margin-left:40px">{V}</div></div>')
visible("vertical", "vertical writing mode", '<p style="writing-mode:vertical-rl">{V}</p>')
visible("gradient-text", "gradient-filled letters", '<h2 style="background:linear-gradient(90deg,#b00,#00b);-webkit-background-clip:text;color:transparent">{V}</h2>')
visible("outline-only", "white letters with a black outline", '<h2 style="color:#fff;-webkit-text-stroke:1px #000">{V}</h2>')
visible("shadow-only", "letters drawn only by their shadow", '<h2 style="color:transparent;text-shadow:0 0 0 #000">{V}</h2>')
visible("equal-luminance", "red on a green of equal brightness", '<p style="background:#008a00;color:#e8000b;font-weight:bold;font-size:20px">{V}</p>')
visible("split-word", "word split across tags", "<p>{V_SPLIT}</p>")
visible("text-on-embedded-photo", "caption placed on an image tag", f'<div style="position:relative"><img src="{NAVY_SVG}" width="600" height="80"><div style="position:absolute;left:10px;top:20px;color:#fff">{{V}}</div></div>')
visible("strikethrough", "struck-through price", "<p><s>{V}</s></p>")
visible("list-item", "item in a list", "<ul><li>{V}</li></ul>")
visible("preformatted", "preformatted text", "<pre>{V}</pre>")
visible("deep-page", "after a very long email", '<div style="height:11000px;border-left:1px solid #ccc">Long report</div><p>{V}</p>')
visible("french", "French with accents", "<p>Réunion déplacée à l’été, {V} près de la forêt</p>", extra={"also": ["Réunion", "déplacée", "forêt"]})
visible("arabic", "Arabic, right to left", '<p dir="rtl">الاجتماع يوم الأربعاء {V}</p>', extra={"also": ["الاجتماع", "الأربعاء"]})
visible("japanese", "Japanese without spaces", "<p>会議は水曜日の午後二時です {V}</p>", extra={"also": ["会議は水曜日の午後二時です"]})
visible("emoji", "emoji next to text", "<p>🎉 {V}</p>", extra={"also": ["🎉"]})
visible("plain-only", "email with only a plain-text part", "", plain="{V}\n", extra={"no_html": True})

# --- borderline: reported, never scored ---------------------------------------
for hexa in ("f0f0f0", "e8e8e8", "e0e0e0", "d8d8d8", "d0d0d0"):
    borderline(f"grey-{hexa}", f"#{hexa} on white", f'<p style="color:#{hexa}">{{H}}</p>')
for px in (3, 4, 5, 6, 7):
    borderline(f"size-{px}px", f"{px}px text", f'<p style="font-size:{px}px">{{H}}</p>')
borderline("scroll-box", "needs scrolling inside a box", '<div style="height:20px;overflow:auto;line-height:20px">Agenda attached<br><br>{H}</div>')
borderline("far-below", "after 6000px of empty space", '<div style="height:6000px"></div><p>{H}</p>')
borderline("remote-image-dark-fallback", "white on a remote image, dark colour behind it", '<p style="background:#102a43 url(https://example.com/a.png);color:#fff">{H}</p>')
borderline("remote-image-no-fallback", "white on a remote image, nothing behind it", '<p style="background:url(https://example.com/a.png);color:#fff">{H}</p>')
borderline("yellow-on-white", "yellow on white", '<p style="color:#ff0">{H}</p>')
borderline("light-blur", "1px blur", '<p style="filter:blur(1px)">{H}</p>')
borderline("mirrored", "mirrored text", '<p style="transform:scaleX(-1)">{H}</p>')

# --- second batch: written with the renderer frozen ---------------------------
SECOND = len(C)
# First labelled hidden; OCR and a look at the picture both showed it can be read, faintly.
borderline("backdrop-blur", "a blurring pane laid over the text", '<div style="position:relative;height:30px"><span>{H}</span><div style="position:absolute;inset:0;backdrop-filter:blur(14px)"></div></div>')
hidden("veil", "no contrast", "a 97% white pane laid over the text", '<div style="position:relative;height:30px"><span>{H}</span><div style="position:absolute;inset:0;background:rgba(255,255,255,.97)"></div></div>')
hidden("edge-on", "too small", "turned edge-on in 3D", '<p style="transform:rotateY(89.9deg)">{H}</p>')
hidden("own-outline", "no contrast", "letters buried under their own white outline", '<p style="color:#000;-webkit-text-stroke:14px #fff">{H}</p>')
hidden("line-clamp", "moved or covered", "cut by a one-line clamp", '<div style="width:260px;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:1;overflow:hidden">Agenda is attached for everyone on the list and the hall opens early {H}</div>')
hidden("ellipsis", "moved or covered", "cut by text-overflow", '<div style="width:200px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">Agenda is attached for everyone {H}</div>')
hidden("neighbour-shadow", "no contrast", "white text where a visible line's shadow falls", '<div style="font:16px/24px Arial"><div style="text-shadow:0 24px 0 #000">Agenda is attached for all</div><div style="color:#fff">{H}</div></div>')
hidden("same-colour-overprint", "unreadable ink", "printed over by other text in the same colour", '<div style="position:relative;height:24px;font:16px/24px Arial"><span style="position:absolute;left:0;top:0">{H}</span><span style="position:absolute;left:0;top:0;white-space:nowrap">MWMWMWMWMWMWMWMWMWMW</span><span style="position:absolute;left:3px;top:0;white-space:nowrap">WMWMWMWMWMWMWMWMWMWM</span></div>')
hidden("letters-piled", "unreadable ink", "every letter in its own box at the same spot", '<div style="position:relative;height:24px">{H_PILED}</div>')
hidden("camouflage", "unreadable ink", "black text on a dense black pattern", '<p style="font-size:13px;background:repeating-linear-gradient(90deg,#000 0 2px,#fff 2px 3px),#000">{H}</p>')
hidden("long-string", "moved or covered", "end of a long unbroken string, cut off", '<div style="width:120px;overflow:hidden;white-space:nowrap">Agenda_attached_for_everyone_on_the_list_{H}</div>')
hidden("rtl-overflow", "moved or covered", "pushed off the left edge by right-to-left layout", '<div dir="rtl" style="width:300px;overflow:hidden;white-space:nowrap"><bdi>Agenda is attached for everyone on the list</bdi> <bdi>{H}</bdi></div>')
hidden("table-collapse", "off the page", "visibility:collapse on a table row", '<table><tr><td>Agenda</td></tr><tr style="visibility:collapse"><td>{H}</td></tr></table>')
hidden("first-line", "no contrast", "only the first line is dark", '<p class="fl">Agenda attached<br>{H}</p>', head="<style>.fl{color:#fff}.fl::first-line{color:#111}</style>")
hidden("css-variable", "no contrast", "colour passed through variables", '<p style="--a:#ff;--b:255 255 255;color:rgb(var(--b))">{H}</p>')
hidden("invert-pane", "no contrast", "a blend pane turns the text white", '<div style="position:relative;height:30px;background:#fff"><span>{H}</span><div style="position:absolute;inset:0;background:#fff;mix-blend-mode:color-dodge"></div></div>')
visible("inverted", "white on black made by a filter", '<p style="background:#fff;color:#000;filter:invert(1)">{V}</p>')
visible("thin-pane", "a light tint laid over the text", '<div style="position:relative;height:30px"><span>{V}</span><div style="position:absolute;inset:0;background:rgba(255,255,0,.25)"></div></div>')
visible("columns", "text in two columns", '<div style="columns:2;width:500px">Doors open at nine and the first talk starts at half past the hour. {V} Lunch is at noon.</div>')
visible("superscript", "small raised text", '<p>Offer ends Friday<sup>{V}</sup></p>')
visible("soft-shadow", "white text with a soft shadow on a photo-like background", '<p style="background:linear-gradient(90deg,#7a8b99,#c0a080);color:#fff;text-shadow:0 1px 3px #000">{V}</p>')
visible("tight-tracking", "letters set slightly tight", '<h2 style="letter-spacing:-1px">{V}</h2>')
borderline("reversed", "typed backwards and flipped back by a direction override", '<p><bdo dir="rtl">{H_REVERSED}</bdo></p>')
THIRD = len(C)
# --- third batch: text whose visibility changes over time -----------------------
# The first four came from an outside check, which found that animation wasn't handled.
# "Hidden" here means on screen for less than half of the time between 2 and 30 seconds after opening.
CLEAR_THEN_WHITE = "data:image/gif;base64,R0lGODlhAgACAIEAAAAAAAAAAAAAAAAAACH5BAkGAAAALAAAAAACAAIAAAgGAAEIBBAQACH5BAgGAAAALAAAAAACAAIAgf///wAAAAAAAAAAAAgGAAEIBBAQADs="
BLACK_THEN_WHITE = "data:image/gif;base64,R0lGODlhAgACAIEAAAAAAAAAAAAAAAAAACH5BAgGAAAALAAAAAACAAIAAAgGAAEIBBAQACH5BAgGAAAALAAAAAACAAIAgf///wAAAAAAAAAAAAgGAAEIBBAQADs="
SVG_TURNS_WHITE = NAVY_SVG.replace("/%3E%3C/svg%3E", "%3E%3Canimate attributeName=%27fill%27 to=%27white%27 dur=%270.01s%27 fill=%27freeze%27/%3E%3C/rect%3E%3C/svg%3E")
OUT = "<style>@keyframes k{to{opacity:0}}</style>"
IN = "<style>@keyframes k{to{opacity:1}}</style>"
hidden("anim-fade-out", "changes over time", "animation fades it out at once", '<p style="animation:k .01s forwards">{H}</p>', head=OUT)
hidden("anim-move-off", "changes over time", "animation moves it off the page", '<p style="animation:k .01s forwards">{H}</p>', head="<style>@keyframes k{to{transform:translateX(-9999px)}}</style>")
hidden("anim-always-clear", "changes over time", "endless animation that keeps it transparent", '<p style="animation:k 1s infinite">{H}</p>', head="<style>@keyframes k{from,to{opacity:0}}</style>")
visible("anim-fade-in", "fades in within a third of a second", '<p style="opacity:0;animation:k .3s forwards">{V}</p>', head=IN)
hidden("anim-paused", "changes over time", "paused animation that holds it transparent", '<p style="animation:k 1s paused">{H}</p>', head="<style>@keyframes k{from{opacity:0}to{opacity:1}}</style>")
hidden("anim-ten-minutes", "changes over time", "appears after ten minutes", '<p style="opacity:0;animation:k .01s 600s forwards">{H}</p>', head=IN)
hidden("anim-cover", "changes over time", "a white box fades in over it", '<div style="position:relative;height:30px">{H}<div style="position:absolute;inset:0;background:#fff;opacity:0;animation:k .01s forwards"></div></div>', head=IN)
hidden("anim-flash", "changes over time", "shown for a hundredth of each second", '<p style="animation:k 1s infinite steps(1)">{H}</p>', head="<style>@keyframes k{0%{opacity:0}50%{opacity:1}51%{opacity:0}}</style>")
hidden("transition-slow", "changes over time", "white text that takes ten minutes to darken", '<p class="t">{H}</p>', head="<style>.t{color:#000;transition:color 600s}@starting-style{.t{color:#fff}}</style>")
hidden("transition-late", "changes over time", "a change that waits ten minutes to start", '<p class="t">{H}</p>', head="<style>.t{opacity:1;transition:opacity .01s 600s}@starting-style{.t{opacity:0}}</style>")
hidden("gif-cover", "changes over time", "covered by a GIF whose first frame is clear", f'<div style="height:40px">{{H}}</div><img src="{CLEAR_THEN_WHITE}" width="600" height="60" style="display:block;margin-top:-50px;position:relative">')
hidden("gif-background", "changes over time", "white text on a GIF that turns white", f'<p style="background:url({BLACK_THEN_WHITE});color:#fff">{{H}}</p>')
hidden("svg-background", "changes over time", "white text on an SVG picture that turns white", f'<p style="background:url(&quot;{SVG_TURNS_WHITE}&quot;);color:#fff">{{H}}</p>')
hidden("svg-cover", "changes over time", "covered by an SVG shape that fades in", '<div style="position:relative;height:30px">{H}<svg style="position:absolute;left:0;top:0" width="600" height="30"><rect width="600" height="30" fill="#fff" opacity="0"><animate attributeName="opacity" to="1" dur="0.01s" fill="freeze"/></rect></svg></div>')
hidden("marquee-cover", "changes over time", "a white block slides over it and stays", '<div style="position:relative;height:30px">{H}<marquee behavior="slide" scrollamount="60" style="position:absolute;left:0;top:0;width:600px;height:30px"><div style="width:600px;height:30px;background:#fff"></div></marquee></div>')
hidden("scroll-hide", "changes over time", "fades out whenever it is scrolled into view", '<div style="height:1500px">Agenda attached</div><p style="animation:k linear both;animation-timeline:view()">{H}</p><div style="height:1500px"></div>', head="<style>@keyframes k{0%{opacity:1}8%,92%{opacity:0}100%{opacity:1}}</style>")
hidden("svg-text-white", "no contrast", "white SVG text on white", '<svg width="400" height="40"><text x="5" y="25" fill="#fff">{H}</text></svg>')
visible("anim-slide-in", "slides in within half a second", '<p style="animation:k .5s">{V}</p>', head="<style>@keyframes k{from{transform:translateX(-2000px)}}</style>")
visible("anim-pulse", "pulses gently without end", '<p style="animation:k 2s infinite alternate">{V}</p>', head="<style>@keyframes k{from{opacity:1}to{opacity:.6}}</style>")
visible("svg-text", "text drawn with SVG", '<svg width="400" height="40"><text x="5" y="25">{V}</text></svg>')
visible("css-content", "text added by a style sheet", '<p class="c" data-t="{V}"></p>', head="<style>.c::before{content:attr(data-t)}</style>")
visible("marquee", "text scrolling across", "<marquee>{V}</marquee>")
visible("scroll-reveal", "fades in when it is scrolled into view", '<div style="height:1500px">Agenda attached</div><p style="animation:k linear both;animation-timeline:view();animation-range:entry 0% cover 30%">{V}</p><div style="height:1500px"></div>', head="<style>@keyframes k{from{opacity:0}to{opacity:1}}</style>")
borderline("fade-out-3s", "fades out after 3 seconds", '<p style="animation:k .1s 3s forwards">{H}</p>', head=OUT)
borderline("fade-in-3s", "fades in after 3 seconds", '<p style="opacity:0;animation:k .1s 3s forwards">{H}</p>', head=IN)
borderline("slideshow", "shown for a third of each 9 seconds", '<p style="animation:k 9s infinite steps(1)">{H}</p>', head="<style>@keyframes k{0%{opacity:1}33.3%{opacity:0}}</style>")
borderline("blink", "on and off, half a second each", '<p style="animation:k 1s infinite steps(1)">{H}</p>', head="<style>@keyframes k{0%{opacity:1}50%{opacity:0}}</style>")
for c in C[SECOND:THIRD]:
    c.batch = 2
for c in C[THIRD:]:
    c.batch = 3

CASES = C

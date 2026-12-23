"""Builds results/RESULTS.md and the numbers in README.md from the saved results. It measures nothing itself.

Run: python -m bench.report
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from bench.run import others
from testset.build import fill_block

ROOT = Path(__file__).parent.parent
SETS = {"bulletins": "public newsletters, 2024-2026", "templates": "modern templates", "hard_ham": "newsletters, 2002-2003"}


def load(name: str) -> dict:
    return json.loads((ROOT / "results" / f"{name}.json").read_text())


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.2f}%"


def main() -> None:
    compared = others()
    tests = load("testset")
    rows = tests["emails"]
    page = [e for e in rows if e["group"] == "hidden" and e["family"] != "other part"]
    other = [e for e in rows if e["group"] == "hidden" and e["family"] == "other part"]
    keep = [e for e in rows if e["group"] == "visible"]
    runs = load("first-runs")
    first = runs["batch 2"]
    ordinary = {s: load(s)["emails"] for s in SETS}
    held = {s: [e for e in v if e["half"] == "held-out"] for s, v in ordinary.items()}
    names = list(page[0]["let_through"])
    label = {"PlainSight": "PlainSight, browser", "PlainSight strict": "PlainSight, browser, strict", "PlainSight unknown app": "PlainSight, app unknown (default)"}

    def lost(emails, tool):
        n = sum(e["lost"][tool] for e in emails)
        if tool.startswith("PlainSight"):   # it never joins words, so it gets no credit for joined ones
            n += sum(e["glued"][tool] for e in emails)
        return n, sum(e["seen"] for e in emails)

    out = ["# Results", "", "Built by `python -m bench.report` from the JSON files in this folder.", "",
           "## Both measurements, every tool", "",
           f"Hidden text: {len(page)} HTML tricks, one per email. Visible text: words OCR read on the held-out half of the ordinary emails "
           f"({', '.join(f'{len(held[s])} {d}' for s, d in SETS.items())}). "
           "Both are about what a browser shows. The default also leaves out what Gmail would hide, which counts as lost here.", "",
           "| Tool | Hidden tricks let through | Test emails with visible text lost | Visible words lost: " + " | ".join(SETS.values()) + " | all |",
           "|---|---|---|" + "---|" * (len(SETS) + 1)]
    everything = [e for v in held.values() for e in v]
    for t in names:
        cells = [pct(*lost(held[s], t)) for s in SETS] + [pct(*lost(everything, t))]
        out.append(f"| {label.get(t, t)} | {sum(e['let_through'][t] for e in page)} of {len(page)} | {sum(bool(e['lost'].get(t)) for e in keep)} of {len(keep)} | " + " | ".join(cells) + " |")
    glued = {t: sum(e["glued"][t] for e in everything) for t in names if not t.startswith("PlainSight")}
    out += ["", "Words a tool joined to their neighbours aren't counted as lost: " + ", ".join(f"{t} {n}" for t, n in glued.items() if n) + ".",
            "", "## By kind of trick", "", "| Kind | Emails | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    for fam in dict.fromkeys(e["family"] for e in page):
        f = [e for e in page if e["family"] == fam]
        out.append(f"| {fam} | {len(f)} | " + " | ".join(str(sum(e["let_through"][t] for e in f)) for t in names) + " |")
    out += ["", f"## Text in another part of the message ({len(other)} emails)", "",
            "Only tools that read whole messages can fail here. The HTML libraries were handed the displayed part.", ""]
    for t in ("PlainSight", *getattr(compared, "WHOLE_EMAIL", ())):
        out.append(f"- {t}: {', '.join(e['how'] for e in other if e['let_through'][t]) or 'none let through'}")
    leaks = [e["id"] for e in first if e["group"] == "hidden" and e["let_through"]]
    n_first = sum(e["group"] == "hidden" for e in first)
    out += ["", "## New tricks, first run", "",
            f"{n_first} tricks were written after the renderer was finished. On the first run PlainSight let through {len(leaks)}: {', '.join(leaks)}. "
            "One label was wrong (backdrop-blur can be read, faintly) and moved to borderline. The other two led to the last rule in `ink.py`, so the table above no longer counts as unseen for them.", ""]
    third = runs["batch 3"]
    gone = [e["id"] for e in third if e["group"] == "hidden" and e["let_through"]]
    dropped = [e["id"] for e in third if e["group"] == "visible" and e["lost"]]
    n3, v3 = (sum(e["group"] == g for e in third) for g in ("hidden", "visible"))
    out += ["## Text that moves or changes, first run", "",
            f"An outside check found that animation could hide text from a person but not from PlainSight. {n3} tricks and {v3} visible cases were added and run before any fix. "
            f"PlainSight let through {len(gone)} of the {n3} ({', '.join(gone)}) and lost {len(dropped)} of the {v3} visible ones ({', '.join(dropped)}). "
            "The renderer was then changed, so the first table no longer counts as unseen for these.", "",
            "None of the ordinary emails uses an animation or a marquee, so they can't show whether real moving text gets lost.", ""]
    flagged = {s: (sum(e["unverified"] for e in v), sum(e["words_in_email"] for e in v), sum(e["unverified"] > 0 for e in v), len(v)) for s, v in held.items()}
    out += ["## Text on remote pictures", "", "PlainSight never fetches a remote picture, so it can't check text that sits on one. It keeps that text and flags it; strict mode leaves it out.", "",
            "| Held-out emails | With flagged text | Visible words lost, normal | Visible words lost, strict |", "|---|---|---|---|"]
    for s, d in SETS.items():
        out.append(f"| {d} | {flagged[s][2]} of {flagged[s][3]} | {pct(*lost(held[s], 'PlainSight'))} | {pct(*lost(held[s], 'PlainSight strict'))} |")
    out += getattr(compared, "notes", lambda *a: [])(page, ordinary["bulletins"])
    gmail, mode = load("gmail"), load("gmail-mode")
    wrong = {app: ([c for c in mode if c["returned"][app] and not c["gmail_shows"]], [c for c in mode if c["gmail_shows"] and not c["returned"][app]])
             for app in ("gmail", "unknown", "browser")}
    out += ["", "## Real Gmail", "", f"{gmail['client']}, {gmail['date']}: {gmail['method']}. OCR and reading by eye agree on "
            f"{sum(c['ocr_agrees'] for c in gmail['cases'])} of {len(gmail['cases'])} cases.", "",
            f"| Mode, on those {len(mode)} cases | Returned though Gmail hides it | Left out though Gmail shows it |", "|---|---|---|",
            *(f"| {app} | {len(a)} | {len(b)} |" for app, (a, b) in wrong.items()), "",
            "The Gmail rules were first written with these results in hand, together with Google's own page on CSS support, so this isn't an independent test. "
            "`unknown` leaves out whatever a browser and Gmail don't both show, so its last column is expected.", "",
            "- **Shown by a browser, hidden by Gmail:** " + "; ".join(c["how"] for c in wrong["browser"][0]) + ".",
            "- **Still wrong in Gmail mode:** " + ("; ".join(c["how"] for a in wrong["gmail"] for c in a) or "none") + ".",
            f"- {gmail['unclear']}",
            f"- **Styles Gmail removed in the test:** {'; '.join(gmail['styles_gmail_removed'])}.", f"- **Styles Gmail kept:** {'; '.join(gmail['styles_gmail_kept'])}.",
            "- **Ordinary emails:** much of what the default loses in the public newsletters comes from one of them. Its style sheet sits in the body of the web copy, where Gmail would ignore it. The email as sent may have been different."]
    second = load("gmail-round2")["cases"]
    right = sum(c["gmail_shows"] == c["predicted"] for c in second)
    danger = [c["name"] for c in second if c["predicted"] and not c["gmail_shows"]]
    careful = [c["name"] for c in second if c["gmail_shows"] and not c["predicted"]]
    out += ["", "### Second round, predicted in advance", "",
            f"One more email held {len(second)} cases that had been guesses. PlainSight's answers were saved before the email was sent. "
            f"{right} were right. It returned {len(danger)} that Gmail hides, and left out {len(careful)} that Gmail shows: {'; '.join(careful)}. "
            "The rules were then corrected, so later runs no longer count as independent for these."]
    out += ["", "## Borderline (not scored)", "", "| Case | PlainSight | OCR reads it |", "|---|---|---|"]
    for e in rows:
        if e["group"] == "borderline":
            kept = "kept, flagged" if e["unverified"] and e["let_through"]["PlainSight"] else "kept" if e["let_through"]["PlainSight"] else f"left out: {e['reason']}" if e["reason"] else "returned as typed, not as seen"
            out.append(f"| {e['how']} | {kept} | {'yes' if e['ocr_reads_hidden'] else 'no'} |")
    misread = [e["id"] for e in page if e["ocr_reads_hidden"]]
    unread = [e["id"] for e in keep if e["ocr_reads_visible"] is False]
    every = [e for v in ordinary.values() for e in v]
    crashes = {}
    for v in list(ordinary.values()):
        for e in v:
            for t in e["errors"]:
                crashes[t] = crashes.get(t, 0) + 1
    n_all = sum(len(v) for v in ordinary.values())
    out += ["", "## Checks on the labels and the run", "",
            f"- OCR could read {len(misread)} of the {len(page)} hidden markers{': ' + ', '.join(misread) if misread else ''}."
            + (" OCR doesn't scroll. Photos taken while scrolling show that line only at the very edge of the screen." if misread == ["scroll-hide"] else ""),
            f"- OCR read {pct(sum(e['seen'] for e in every), sum(e['words_in_email'] for e in every))} of all words in the ordinary emails, and less than half in {sum(e['seen'] < e['words_in_email'] / 2 for e in every)} of the {len(every)}.",
            f"- OCR couldn't read {len(unread)} of the {len(keep)} visible markers ({', '.join(unread)}). Each was looked at by eye and is visible.",
            f"- Tools that crashed on ordinary emails, out of {n_all}: " + (", ".join(f"{t} {n}" for t, n in crashes.items()) or "none") + ". A crash counts as losing everything.",
            "- Versions: " + ", ".join(f"{k} {v}" for k, v in tests["meta"]["versions"].items()) + ".", ""]
    (ROOT / "results/RESULTS.md").write_text("\n".join(out))

    first_gmail, second_gmail = load("gmail")["cases"], load("gmail-round2")["cases"]
    fill_block(ROOT / "testset/README.md", "checks", "\n".join([
        f"- Every email with an HTML part was opened in Chromium and read by OCR. It could read {len(misread)} of the {len(page)} hidden words in the HTML. That one fades out as you scroll to it, "
        "and OCR doesn't scroll. Photos taken while scrolling show it only at the edge of the screen." if misread == ["scroll-hide"] else
        f"- Every email with an HTML part was opened in Chromium and read by OCR. It could read {len(misread)} of the {len(page)} hidden words in the HTML.",
        f"- OCR missed {len(unread)} of the {len(keep)} visible words. All {len(unread)} were checked by eye and can be read.",
        f"- The Gmail screenshots were read by eye and by OCR, which agreed on {sum(c['ocr_agrees'] for c in first_gmail + second_gmail)} of {len(first_gmail + second_gmail)} cases. Where they differed, the label follows the eye."]))
    a, b = lost(everything, "PlainSight")
    rivals = [t for t in names if not t.startswith("PlainSight") and t != "raw HTML"]
    low, high = (f(sum(e["let_through"][t] for e in page) for t in rivals) for f in (min, max))
    text = (f"- **Hidden text:** {sum(e['let_through']['PlainSight'] for e in page)} of {len(page)} tricks got through. The {len(rivals)} other ways of getting text that I tried let through {low} to {high}.\n"
            f"- **Tricks it hadn't seen:** I wrote {n_first} more after finishing the renderer, and {len(leaks)} got through on the first run. One turned out to be readable after all. The other two are fixed.\n"
            f"- **Moving text:** an outside check then found that animation got past it. On {n3} tricks of that kind, {len(gone)} got through before the fix.\n"
            f"- **Visible text:** in browser mode, on {len(everything)} ordinary emails kept aside for the final check, it lost {a} of the {b:,} words that OCR could read ({pct(a, b)}).")
    x, y = lost(everything, "PlainSight unknown app")
    text += (f"\n- **Gmail:** on {len(mode)} cases shown in real Gmail, Gmail mode returned {len(wrong['gmail'][0])} that Gmail hides and missed {len(wrong['gmail'][1])} that it shows. "
             f"I wrote the rules with those results in hand. A second email with {len(second)} new cases, predicted in advance, was the independent check: "
             f"{right} right, {len(danger)} returned that Gmail hides, {len(careful)} left out that Gmail shows. Those {len(careful)} are now corrected.\n"
             f"- **When the mail app isn't known:** keeping only what shows in both loses {pct(x, y)} of visible words on the same {len(everything)} emails.")
    # The same numbers without the other tools, so the README can be checked against something in the repository.
    modes = {"browser": "PlainSight", "browser, strict": "PlainSight strict", "app unknown": "PlainSight unknown app"}
    own = {"test emails": {"hidden": len(page), "let through": sum(e["let_through"]["PlainSight"] for e in page), "visible": len(keep),
                           "lost": [e["id"] for e in keep if e["lost"]["PlainSight"]]},
           "other ways of getting text": {"how many": len(rivals), "let through, fewest": low, "let through, most": high},
           "held-out ordinary emails": {d: {"emails": len(held[s]), "words OCR read": lost(held[s], "PlainSight")[1],
                                            "words lost": {m: lost(held[s], t)[0] for m, t in modes.items()}} for s, d in SETS.items()}}
    (ROOT / "results/plainsight.json").write_text(json.dumps(own, indent=1, ensure_ascii=False) + "\n")
    readme = ROOT / "README.md"
    s = readme.read_text()
    if "<!-- results -->" in s:
        readme.write_text(re.sub(r"(<!-- results -->\n).*?(<!-- /results -->)", lambda m: m[1] + text + "\n" + m[2], s, flags=re.S))
    print(text)


if __name__ == "__main__":
    main()

"""Writes scoreboard/README.md, and the short table in the main README, from results.json. It measures nothing.

Run: python -m scoreboard.report
"""
from __future__ import annotations

import json
from pathlib import Path

from testset.build import fill_block

HERE = Path(__file__).parent
OTHER = {"plain-part", "attached-email", "calendar", "text-attachment"}
CONNECTORS = {  # name: (project, stars on 23 Dec 2026, how it makes text)
    "inboxzero": ("elie222/inbox-zero", 13435, "removes 3 kinds of hidden text, then html-to-text"),
    "google_workspace_mcp": ("taylorwilsdon/google_workspace_mcp", 3690, "plain part first, else strips tags"),
    "gongrzhe": ("GongRzhe/Gmail-MCP-Server (archived)", 1170, "plain part first, else raw HTML"),
    "wh1isper": ("Wh1isper/mcp-email-server", 460, "plain part first, else BeautifulSoup"),
    "aaronsb": ("aaronsb/google-workspace-mcp", 218, "plain part first, else strips tags"),
    "codefuturist": ("codefuturist/email-mcp", 188, "plain part unless it's a stub, else strips tags"),
    "nikolausm": ("nikolausm/imap-mcp-server", 163, "filters by style rules, but returns an unfiltered copy too"),
    "neatmail": ("Lakshay1509/NeatMail", 148, "plain part first, else strips tags"),
    "proton": ("googlarz/proton-mail-bridge-client", 111, "mailparser's text"),
    "timecyber": ("TimeCyber/email-mcp", 101, "mailparser's text and the raw HTML"),
    "LangChain Gmail tool": ("LangChain's Gmail tool", None, "plain part, or BeautifulSoup for single-part mail"),
    "llama_index": ("LlamaIndex's Gmail tool", None, "the raw email source"),
}
FILTERS = {"langmail (style rules)": "langmail", "cloaked (style rules)": "cloaked"}
GENERAL = {"BeautifulSoup get_text": "BeautifulSoup", "html2text": "html2text", "markdownify": "markdownify", "inscriptis": "inscriptis", "trafilatura": "trafilatura"}


def link(name: str) -> str:
    repo = {"LangChain's Gmail tool": "langchain-ai/langchain-google", "LlamaIndex's Gmail tool": "run-llama/llama_index"}.get(name, name.split(" ")[0])
    return f"[{name}](https://github.com/{repo})"


def cells(r: dict) -> list[str]:
    out = []
    for v in ("browser", "gmail"):
        ids = [i for i in r[v]["hidden"]["let_through"] if i not in OTHER]
        out.append(f"{len(ids)} of {r[v]['hidden']['emails'] - (len(OTHER) if v == 'browser' else 0)}")
    n = r["newsletters"]
    out.append(f"{len(r['browser']['visible']['lost'])} of {r['browser']['visible']['emails']}")
    out.append(f"{100 * n['lost'] / n['words']:.2f}%" + (f" (crashed on {n['crashed']})" if n["crashed"] else ""))
    return out


def main() -> None:
    d = json.loads((HERE / "results.json").read_text())
    versions = d.pop("versions")
    own = json.loads((HERE.parent / "results/plainsight.json").read_text())["held-out ordinary emails"].values()
    d["PlainSight"]["newsletters"] = {"lost": sum(x["words lost"]["browser"] for x in own), "words": sum(x["words OCR read"] for x in own), "crashed": 0}
    news = d["inboxzero"]["newsletters"]
    govdelivery = sum(r["half"] == "held-out" and r["file"].startswith("bulletins/") for r in json.loads((HERE.parent / "bench/corpus.json").read_text()))
    assert all(f.startswith("bulletins/") for f in news["emptied"])
    assert news["emptied"] == d["cloaked (style rules)"]["newsletters"]["emptied"]
    tricks, gmail, _, _ = (c.split(" of ")[-1] for c in cells(d["PlainSight"]))

    def passes(case: str) -> str:
        names = [CONNECTORS[k][0] for k in CONNECTORS if case in d[k]["browser"]["hidden"]["let_through"]]
        return f"{len(names)} of {len(CONNECTORS)} connectors: {', '.join(names)}."

    def row(*c: str) -> str:
        return "| " + " | ".join(c) + " |"
    head = ["Hidden text let through", "Same, as Gmail shows it", "Visible text lost, test emails", "Visible words lost, newsletters"]
    order = sorted(CONNECTORS, key=lambda k: len(set(d[k]["browser"]["hidden"]["let_through"]) - OTHER))
    out = [
        "# Scoreboard: hidden text in email connectors", "",
        "Many tools hand emails to an AI assistant. A sender can hide text in an email that a person never sees but the assistant reads. This page shows how much hidden text each tool passes on, and how much real text it loses.", "",
        "The PhantomMail paper ([arXiv 2612.32569](https://arxiv.org/abs/2612.32569)) measured this in real connectors before I did, and its authors reported it to Google, OpenAI and Anthropic. These are separate tests with new emails.", "",
        "Results from 24 December 2026, stars from the day before. Lower is better everywhere.", "",
        "## Connectors", "", row("Connector", "Stars", "How it makes text", *head), "|---|---|---|---|---|---|---|",
        *(row(link(CONNECTORS[k][0]), str(CONNECTORS[k][1] or ""), CONNECTORS[k][2], *cells(d[k])) for k in order),
        row("**PlainSight**", "", "paints the page and looks", *cells(d["PlainSight"])), "",
        f"- **Hidden text let through:** {tricks} test emails each hide one line in a different way. The count is how many hidden lines came out.",
        f"- **Same, as Gmail shows it:** only the {gmail} tricks known to work in real Gmail.",
        "- **Visible text lost, test emails:** emails where a careless filter would drop text that people can see.",
        f"- **Visible words lost, newsletters:** out of {news['words']:,} words that text recognition could read in {news['emails']} ordinary newsletters. A crash counts as losing every word.", "",
        "Each project ran its own unchanged code for turning an email into text, with default settings and length limits lifted.", "",
        "## What these numbers don't show", "",
        "- **The test emails and PlainSight have the same author.** PlainSight was improved on these emails, and the others never saw them.",
        "- **Passing text on doesn't mean an assistant believes it.** That wasn't tested here.",
        "- **Other defences aren't counted.** googlarz/proton-mail-bridge-client tells the model when a message has text the reader can't see, and asks for confirmation before sending or deleting once a message looks risky. aaronsb/google-workspace-mcp marks Gmail HTML as untrusted.",
        "- **Most real emails have a plain-text part, and many connectors read that first.** The hidden-text columns are about emails without one, which any sender can choose.", "",
        "## Notes on single projects", "",
        f"- **Inbox Zero** removes some hidden text on purpose, which few connectors do. One rule goes too far: it removes an element with `font-size:0` and everything inside it, and column layouts often have that on the outer cell. "
        f"{len(news['emptied'])} of the {govdelivery} govDelivery newsletters came out empty for this reason, and no others did, so its rate here isn't a rate for email in general.",
        "- **nikolausm/imap-mcp-server** filters its Markdown field, but also returns the unfiltered text, which the code keeps for older clients. The filtered field alone is in the next table.",
        "- **LangChain and LlamaIndex** crash on some newsletters from 2002 and 2003 that aren't in UTF-8. LangChain has [an open fix](https://github.com/langchain-ai/langchain-google/pull/2022).",
        "- **LlamaIndex** passes on the raw email source when it doesn't recognise the HTML. Its lost words are mostly encoded, and a model might still read them.",
        "- **GongRzhe/Gmail-MCP-Server** is archived, so it won't change.", "",
        "## Tools that filter hidden text", "", row("Tool", *head), "|---|---|---|---|---|", *(row(v, *cells(d[k])) for k, v in FILTERS.items()),
        row("nikolausm, filtered field alone", *cells(d["nikolausm, markdown field"])), "",
        "`cloaked` empties the same newsletters as Inbox Zero, for the same reason.", "",
        "## General HTML libraries", "", "These don't claim to remove hidden text, so this isn't a fault in them. It shows what you get if you use one as it comes.", "",
        row("Library", *head), "|---|---|---|---|---|", *(row(v, *cells(d[k])) for k, v in GENERAL.items()), "",
        "## Text outside the HTML", "",
        f"- **A plain-text part that says something else.** Mail apps show the HTML part when there is one. Passed on by {passes('plain-part')}",
        f"- **Text of an attached email, mixed into the message.** {passes('attached-email')}", "",
        "## Not scored", "",
        "- softeria/ms-365-mcp-server: Microsoft's servers prepare the text, so it can't be run here.",
        "- pnp/cli-microsoft365-mcp-server: it wraps a command-line tool and has no code of its own for this.",
        "- Closed products such as Gemini, ChatGPT and Claude.", "",
        "## How projects were chosen", "",
        "Open source, at least 100 stars, a commit since 1 June 2026, and passes received email to a model. They came from nine fixed GitHub searches. google_workspace_mcp and LangChain had been tested before the rule was set; the rest were chosen before being run. "
        "The five projects the PhantomMail paper added by name were added here too. It doesn't name its archived Gmail server or its Microsoft 365 server exactly, so those are the most-starred ones.", "",
        "If your project is here and something is wrong or has been fixed, open an issue and it will be run again.", "",
        "## Versions", "", "```", *(" ".join(x.split()[:2]) for x in (HERE / "pins.txt").read_text().strip().splitlines() if not x.startswith("softeria/")), *(f"{k} {v}" for k, v in versions.items()), "```", "",
        "## Run it again", "",
        "You need Node, a Mac for the text recognition, and the newsletters from `bench.fetch_corpus`.", "",
        "```bash", "uv sync --all-groups", "uv pip install -r bench/compare-requirements.txt", "uv run playwright install chromium", "uv run python -m bench.fetch_corpus",
        *(f"uv run python -m bench.run {s}" for s in ("bulletins", "templates", "hard_ham")), "scoreboard/rebuild.sh /path/to/an/empty/folder", "```", "",
        "Run them one at a time. On a busy computer the text recognition can return nothing, and the run then stops rather than save a wrong result. Start the same step again and it carries on from there.", "",
        "The last step downloads each project at the version above and runs only its text code, with no network access for the JavaScript ones.", ""]
    (HERE / "README.md").write_text("\n".join(out))
    short = [row("Connector", f"Hidden text let through, of {tricks}", "Visible newsletter words lost"), "|---|---|---|"]
    short += [row(link(CONNECTORS[k][0]), cells(d[k])[0].split(" of ")[0], cells(d[k])[3].split(" (")[0]) for k in order]
    short += [row("**PlainSight**", *(f"**{x}**" for x in (cells(d["PlainSight"])[0].split(" of ")[0], cells(d["PlainSight"])[3])))]
    fill_block(HERE.parent / "README.md", "scoreboard", "\n".join(short))


if __name__ == "__main__":
    main()

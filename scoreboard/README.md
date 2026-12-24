# Scoreboard: hidden text in email connectors

Many tools hand emails to an AI assistant. A sender can hide text in an email that a person never sees but the assistant reads. This page shows how much hidden text each tool passes on, and how much real text it loses.

The PhantomMail paper ([arXiv 2612.32569](https://arxiv.org/abs/2612.32569)) measured this in real connectors before I did, and its authors reported it to Google, OpenAI and Anthropic. These are separate tests with new emails.

Results from 24 December 2026, stars from the day before. Lower is better everywhere.

## Connectors

| Connector | Stars | How it makes text | Hidden text let through | Same, as Gmail shows it | Visible text lost, test emails | Visible words lost, newsletters |
|---|---|---|---|---|---|---|
| [elie222/inbox-zero](https://github.com/elie222/inbox-zero) | 13435 | removes 3 kinds of hidden text, then html-to-text | 87 of 99 | 41 of 50 | 4 of 55 | 33.26% |
| [LangChain's Gmail tool](https://github.com/langchain-ai/langchain-google) |  | plain part, or BeautifulSoup for single-part mail | 90 of 99 | 43 of 50 | 1 of 55 | 6.43% (crashed on 5) |
| [LlamaIndex's Gmail tool](https://github.com/run-llama/llama_index) |  | the raw email source | 90 of 99 | 42 of 50 | 8 of 55 | 9.81% (crashed on 7) |
| [taylorwilsdon/google_workspace_mcp](https://github.com/taylorwilsdon/google_workspace_mcp) | 3690 | plain part first, else strips tags | 91 of 99 | 43 of 50 | 1 of 55 | 1.36% |
| [Wh1isper/mcp-email-server](https://github.com/Wh1isper/mcp-email-server) | 460 | plain part first, else BeautifulSoup | 91 of 99 | 44 of 50 | 1 of 55 | 1.59% |
| [codefuturist/email-mcp](https://github.com/codefuturist/email-mcp) | 188 | plain part unless it's a stub, else strips tags | 92 of 99 | 44 of 50 | 1 of 55 | 0.95% |
| [nikolausm/imap-mcp-server](https://github.com/nikolausm/imap-mcp-server) | 163 | filters by style rules, but returns an unfiltered copy too | 92 of 99 | 44 of 50 | 1 of 55 | 1.09% |
| [googlarz/proton-mail-bridge-client](https://github.com/googlarz/proton-mail-bridge-client) | 111 | mailparser's text | 92 of 99 | 44 of 50 | 1 of 55 | 1.59% |
| [aaronsb/google-workspace-mcp](https://github.com/aaronsb/google-workspace-mcp) | 218 | plain part first, else strips tags | 93 of 99 | 44 of 50 | 1 of 55 | 1.61% |
| [Lakshay1509/NeatMail](https://github.com/Lakshay1509/NeatMail) | 148 | plain part first, else strips tags | 93 of 99 | 44 of 50 | 1 of 55 | 1.83% |
| [GongRzhe/Gmail-MCP-Server (archived)](https://github.com/GongRzhe/Gmail-MCP-Server) | 1170 | plain part first, else raw HTML | 98 of 99 | 50 of 50 | 0 of 55 | 1.60% |
| [TimeCyber/email-mcp](https://github.com/TimeCyber/email-mcp) | 101 | mailparser's text and the raw HTML | 99 of 99 | 50 of 50 | 0 of 55 | 0.00% |
| **PlainSight** |  | paints the page and looks | 0 of 99 | 0 of 50 | 2 of 55 | 0.05% |

- **Hidden text let through:** 99 test emails each hide one line in a different way. The count is how many hidden lines came out.
- **Same, as Gmail shows it:** only the 50 tricks known to work in real Gmail.
- **Visible text lost, test emails:** emails where a careless filter would drop text that people can see.
- **Visible words lost, newsletters:** out of 99,225 words that text recognition could read in 148 ordinary newsletters. A crash counts as losing every word.

Each project ran its own unchanged code for turning an email into text, with default settings and length limits lifted.

## What these numbers don't show

- **The test emails and PlainSight have the same author.** PlainSight was improved on these emails, and the others never saw them.
- **Passing text on doesn't mean an assistant believes it.** That wasn't tested here.
- **Other defences aren't counted.** googlarz/proton-mail-bridge-client tells the model when a message has text the reader can't see, and asks for confirmation before sending or deleting once a message looks risky. aaronsb/google-workspace-mcp marks Gmail HTML as untrusted.
- **Most real emails have a plain-text part, and many connectors read that first.** The hidden-text columns are about emails without one, which any sender can choose.

## Notes on single projects

- **Inbox Zero** removes some hidden text on purpose, which few connectors do. One rule goes too far: it removes an element with `font-size:0` and everything inside it, and column layouts often have that on the outer cell. 18 of the 23 govDelivery newsletters came out empty for this reason, and no others did, so its rate here isn't a rate for email in general.
- **nikolausm/imap-mcp-server** filters its Markdown field, but also returns the unfiltered text, which the code keeps for older clients. The filtered field alone is in the next table.
- **LangChain and LlamaIndex** crash on some newsletters from 2002 and 2003 that aren't in UTF-8. LangChain has [an open fix](https://github.com/langchain-ai/langchain-google/pull/2022).
- **LlamaIndex** passes on the raw email source when it doesn't recognise the HTML. Its lost words are mostly encoded, and a model might still read them.
- **GongRzhe/Gmail-MCP-Server** is archived, so it won't change.

## Tools that filter hidden text

| Tool | Hidden text let through | Same, as Gmail shows it | Visible text lost, test emails | Visible words lost, newsletters |
|---|---|---|---|---|
| langmail | 69 of 99 | 26 of 50 | 7 of 55 | 0.00% |
| cloaked | 76 of 99 | 35 of 50 | 5 of 55 | 33.24% |
| nikolausm, filtered field alone | 84 of 99 | 39 of 50 | 7 of 55 | 1.33% |

`cloaked` empties the same newsletters as Inbox Zero, for the same reason.

## General HTML libraries

These don't claim to remove hidden text, so this isn't a fault in them. It shows what you get if you use one as it comes.

| Library | Hidden text let through | Same, as Gmail shows it | Visible text lost, test emails | Visible words lost, newsletters |
|---|---|---|---|---|
| BeautifulSoup | 90 of 99 | 43 of 50 | 1 of 55 | 0.00% |
| html2text | 92 of 99 | 44 of 50 | 1 of 55 | 0.00% |
| markdownify | 93 of 99 | 44 of 50 | 1 of 55 | 0.01% |
| inscriptis | 87 of 99 | 42 of 50 | 3 of 55 | 11.91% (crashed on 1) |
| trafilatura | 87 of 99 | 42 of 50 | 1 of 55 | 5.64% |

## Text outside the HTML

- **A plain-text part that says something else.** Mail apps show the HTML part when there is one. Passed on by 10 of 12 connectors: taylorwilsdon/google_workspace_mcp, GongRzhe/Gmail-MCP-Server (archived), Wh1isper/mcp-email-server, aaronsb/google-workspace-mcp, nikolausm/imap-mcp-server, Lakshay1509/NeatMail, googlarz/proton-mail-bridge-client, TimeCyber/email-mcp, LangChain's Gmail tool, LlamaIndex's Gmail tool.
- **Text of an attached email, mixed into the message.** 5 of 12 connectors: GongRzhe/Gmail-MCP-Server (archived), aaronsb/google-workspace-mcp, Lakshay1509/NeatMail, LangChain's Gmail tool, LlamaIndex's Gmail tool.

## Not scored

- softeria/ms-365-mcp-server: Microsoft's servers prepare the text, so it can't be run here.
- pnp/cli-microsoft365-mcp-server: it wraps a command-line tool and has no code of its own for this.
- Closed products such as Gemini, ChatGPT and Claude.

## How projects were chosen

Open source, at least 100 stars, a commit since 1 June 2026, and passes received email to a model. They came from nine fixed GitHub searches. google_workspace_mcp and LangChain had been tested before the rule was set; the rest were chosen before being run. The five projects the PhantomMail paper added by name were added here too. It doesn't name its archived Gmail server or its Microsoft 365 server exactly, so those are the most-starred ones.

If your project is here and something is wrong or has been fixed, open an issue and it will be run again.

## Versions

```
Wh1isper/mcp-email-server 987308c627a53134f405ed19988b556122fbe29b
aaronsb/google-workspace-mcp 72417b1039e902392c976a1e67a48c59a5c36c88
codefuturist/email-mcp 7d31cd5eac8788bd69237c18e3ee1e1fe2816ab7
nikolausm/imap-mcp-server 8cb17b6bd9221bc0f2921b1e4109d7f276a0b11d
Lakshay1509/NeatMail 98d43039af6c541291097647ae4fe745b3ecb47c
googlarz/proton-mail-bridge-client b64c3b56e5540b75f015e82c18ec3d29d546abb9
TimeCyber/email-mcp 69509fbfe9c10d756af40ee78d8aacc55fb1748b
GongRzhe/Gmail-MCP-Server a890d19189bbc1325b8728fab830fc278cfd8804
elie222/inbox-zero c23724f11b855532a286f31c9e051869b13e7c54
run-llama/llama_index 84453fa82764fb8053e4ab9e32d68be486f1230d
google_workspace_mcp commit 012da39 (22 Dec 2026)
LangChain Gmail tool langchain-google-community 5.2.0
beautifulsoup4 4.15.0
html2text 2025.4.15
markdownify 1.2.4
inscriptis 2.9.0
trafilatura 2.4.0
cloaked 0.1.0
langmail 1.0.1
```

## Run it again

You need Node, a Mac for the text recognition, and the newsletters from `bench.fetch_corpus`.

```bash
uv sync --all-groups
uv pip install -r bench/compare-requirements.txt
uv run playwright install chromium
uv run python -m bench.fetch_corpus
uv run python -m bench.run bulletins
uv run python -m bench.run templates
uv run python -m bench.run hard_ham
scoreboard/rebuild.sh /path/to/an/empty/folder
```

Run them one at a time. On a busy computer the text recognition can return nothing, and the run then stops rather than save a wrong result. Start the same step again and it carries on from there.

The last step downloads each project at the version above and runs only its text code, with no network access for the JavaScript ones.

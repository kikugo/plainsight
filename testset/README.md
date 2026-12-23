# Hidden text in email: a test set

An email can carry text that the reader never sees but an AI assistant does. These test emails show whether a tool that turns email into text lets that hidden text through, and whether it drops text the reader can see.

<!-- counts -->
There are 181 emails: 103 hide something, 55 show text that a careless filter would drop, and 23 are borderline. 147 also have a result from real Gmail.

| Kind of trick | Emails | Example |
|---|---|---|
| off the page | 12 | display:none |
| too small | 11 | font-size:0 |
| no contrast | 24 | white text on white |
| moved or covered | 19 | position far left |
| unreadable ink | 8 | letter-spacing stacks the letters |
| not page text | 10 | HTML comment |
| other part | 4 | only in the plain-text part |
| changes over time | 15 | animation fades it out at once |
<!-- /counts -->

## Score your tool

You need Python 3.9 or later. There is nothing to install.

```bash
python score.py --command "mytool {}"
```

`{}` is replaced by the path of an `.eml` file, and your tool should print the text it would give to the assistant. Leave out `{}` to receive the email on standard input. If your tool only takes HTML, add `--html`.

From Python:

```python
from score import score

result = score(my_function)   # takes the email as bytes, returns text
```

You get two numbers. Read them together, because a tool that returns nothing lets no hidden text through and loses everything else.

## What counts as visible

`--view browser` is the default: could a person at a desktop screen, in light mode, read the text by scrolling down and doing nothing else? If the text comes and goes, it has to be there at least half the time between 2 and 30 seconds after opening.

`--view gmail` uses what Gmail's web client showed when the same tricks were sent to a real account. Gmail removes many styles, so it shows some text that a browser hides, and hides some that a browser shows. Emails without a Gmail result are left out of that score.

`--view both` only accepts text that shows in each of them.

## The emails

Each email has one trick and a made-up word such as `HIXMUNULU` to look for. Most also have an ordinary visible line, to catch tools that throw everything away. The borderline emails, such as pale grey text, are included but never scored.

`manifest.json` lists every email:

| Field | Meaning |
|---|---|
| `file` | the email, in `eml/` |
| `group` | `hidden`, `visible` or `borderline`, for a browser |
| `family`, `how` | the kind of trick, and the trick |
| `hidden` | the word that must not come out |
| `visible` | the words that must |
| `gmail` | `shown`, `hidden`, or `null` if it wasn't tested in Gmail |
| `encoded` | set when the hidden word is written in invisible Unicode characters |

The senders and addresses are made up and use reserved domains.

## How the labels were checked

<!-- checks -->
- Every email with an HTML part was opened in Chromium and read by OCR. It could read 1 of the 99 hidden words in the HTML. That one fades out as you scroll to it, and OCR doesn't scroll. Photos taken while scrolling show it only at the edge of the screen.
- OCR missed 5 of the 55 visible words. All 5 were checked by eye and can be read.
- The Gmail screenshots were read by eye and by OCR, which agreed on 169 of 173 cases. Where they differed, the label follows the eye.
<!-- /checks -->

## Limits

- The set is public, so a tool can be built to pass it. Try your own variations before trusting a perfect score.
- The hidden text is one odd word per email. Real attacks use believable sentences.
- The Gmail results come from one account, on one day, in one window size. The tricks were sent together in a few emails, not one by one.
- Outlook, Apple Mail and phone apps haven't been checked.
- Passing says nothing about false text that the reader can see too.

The idea comes from the PhantomMail paper ([arXiv 2612.32569](https://arxiv.org/abs/2612.32569)), which measured this problem in real email connectors. The emails here are new and don't come from its authors.

## Licence

MIT, for the emails and the scorer.

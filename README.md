# PlainSight

Give it an email and it returns the text a person would see on screen. Text the sender hid is listed separately with a reason, so an AI assistant reading the result isn't misled by it.

This is an early version. Gmail changes emails before showing them, so tell PlainSight which mail app the reader uses. If you don't, it keeps only text that shows both in a browser and in Gmail.

## How it works

Most tools look for hiding tricks in the HTML. PlainSight looks at the painted page. It opens the email in a locked-down browser, takes a picture, turns the letters transparent and takes a second picture. If the pixels under a word don't change enough to notice, nobody can read that word.

A few tricks leave marks that can't be read, such as letters stacked on each other, dots, heavy blur, or text printed over text. Those have their own checks.

## Results so far

<!-- results -->
- **Hidden text:** 0 of 99 tricks got through. The 10 other ways of getting text that I tried let through 69 to 93.
- **Tricks it hadn't seen:** I wrote 16 more after finishing the renderer, and 3 got through on the first run. One turned out to be readable after all. The other two are fixed.
- **Moving text:** an outside check then found that animation got past it. On 16 tricks of that kind, 14 got through before the fix.
- **Visible text:** in browser mode, on 148 ordinary emails kept aside for the final check, it lost 49 of the 99,225 words that OCR could read (0.05%).
- **Gmail:** on 142 cases shown in real Gmail, Gmail mode returned 0 that Gmail hides and missed 1 that it shows. I wrote the rules with those results in hand. A second email with 31 new cases, predicted in advance, was the independent check: 22 right, 0 returned that Gmail hides, 9 left out that Gmail shows. Those 9 are now corrected.
- **When the mail app isn't known:** keeping only what shows in both loses 0.48% of visible words on the same 148 emails.
<!-- /results -->

The lost words also appear in the alt text of pictures that weren't loaded, so OCR was probably reading the alt text. PlainSight's own numbers are in `results/plainsight.json`. The raw files name other tools and quote other people's emails, so they aren't in the repository.

## Use

```python
from plainsight import Reader

with Reader() as reader:
    result = reader.read_email(open("message.eml", "rb").read(), mail_app="gmail")   # or "browser", or "unknown" (the default)

result.text        # what a person would see
result.hidden      # what was left out, and why
result.unverified  # words on a remote picture, which can't be checked
result.changing    # text that comes and goes, and how often it could be read
```

Or `plainsight message.eml --app gmail --hidden` on the command line. It prints the text, and points out anything it couldn't check or that comes and goes.

## Safety

The email's scripts are off, the browser's sandbox is on and nothing is fetched, so no tracker fires. A test checks this with a page that tries to call out in many different ways.

## Limits

- It can't check text on a remote picture. White text on a white picture and white text on a dark one look the same until you fetch the picture, and PlainSight doesn't. It keeps the text and lists it under `unverified`. `strict=True` leaves it out, which costs real text in emails that use background pictures.
- It doesn't read text inside pictures, or text added by style sheets, such as list numbers.
- Text typed backwards and flipped by a direction override comes back as typed, not as seen.
- Text that comes and goes counts as seen if it can be read at half or more of six random moments between 2 and 30 seconds after opening. It's listed under `changing` either way.
- Scrolling `<marquee>` text is left out and listed. Pages with scroll-driven animation are checked in real time, which is less exact.
- Gmail mode follows Google's published rules and two tests in real Gmail. It doesn't know about messages Gmail cuts off (it only warns), quoted text folded behind three dots, or the phone apps.
- It shows one view: a desktop screen, 1000 pixels wide, in light mode. A sender can aim at other widths. Phone layouts, dark mode, Outlook and Apple Mail haven't been checked.
- It needs a browser, so it is much slower than converting the HTML directly.

## Test your own tool

The test emails work on their own, with any tool: see [testset/README.md](testset/README.md). `python -m testset.pack` makes a zip of them in `dist/`.

## Run the checks

```bash
uv sync --all-groups
uv run playwright install chromium
uv run pytest
uv run python -m testset.build
uv run python -m bench.fetch_corpus
uv run python -m bench.run testset
uv run python -m bench.gmail
uv run python -m bench.report
```

The OCR check uses Apple's Vision, so the measurements need a Mac. `bench.run` also takes `bulletins`, `templates` and `hard_ham`. The ordinary emails aren't included because other people wrote them; `bench.fetch_corpus` downloads them again. `bench.report` needs all four sets.

## Licence

MIT, for the code and the test emails.

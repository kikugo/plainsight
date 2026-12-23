"""Downloads ordinary emails into bench/corpus/ (kept out of git: other people wrote them).

- hard_ham: real newsletters from the SpamAssassin public corpus, 2002-2003
- templates: modern email designs from public template repositories, at fixed commits
- bulletins: public newsletters sent by government bodies in 2024-2026, from their web copies

Run: python -m bench.fetch_corpus
"""
from __future__ import annotations

import hashlib
import io
import json
import tarfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

from plainsight.message import displayed_part

OUT = Path(__file__).parent / "corpus"
HAM = "https://spamassassin.apache.org/old/publiccorpus/20030228_hard_ham.tar.bz2"
REPOS = {  # repository: (commit, folder to take)
    "ActiveCampaign/postmark-templates": ("fa73527acb4eb59cf673a54572d213e908f1515c", "templates-inlined/"),
    "leemunroe/responsive-html-email-template": ("60b5b6ddf9600e4b7d7e1ef60e5a3a8f1e56e186", "email-inlined"),
    "sendwithus/templates": ("f555e49038ed9ac05a39bf7048a73616f69680ac", "templates/"),
    "konsav/email-templates": ("f0a29dae21533af2c4737ffcb01863fc8c038046", ""),
    "mailchimp/email-blueprints": ("4d4daa85a8107baf128b88dd3baaf16137befb8e", ""),
}
PER_REPO = 30


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; email-text-research)", "Accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def members(data: bytes, mode: str):
    """Reads an archive in memory; nothing in it chooses a path on disk."""
    with tarfile.open(fileobj=io.BytesIO(data), mode=mode) as t:
        for m in t:
            if m.isfile() and m.size < 5_000_000:
                yield m.name, t.extractfile(m).read()


def hard_ham():
    for name, raw in members(get(HAM), "r:bz2"):
        if displayed_part(raw).kind == "html":
            yield name.split("/")[-1].split(".")[0], raw, HAM


def templates(repo: str):
    sha, folder = REPOS[repo]
    url = f"https://codeload.github.com/{repo}/tar.gz/{sha}"
    found = []
    for name, raw in members(get(url), "r:gz"):
        path = name.split("/", 1)[1]
        if path.startswith(folder) and path.endswith((".html", ".htm")) and b"<body" in raw.lower() and len(raw) > 1500:
            found.append((hashlib.sha256(path.encode()).hexdigest(), path, raw))
    for _, path, raw in sorted(found)[:PER_REPO]:
        yield f"{repo.split('/')[0]}-{path.rsplit('.', 1)[0].replace('/', '-')}", raw, url


def bulletin(ref: str):
    account, number = ref.split("/")
    url = f"https://content.govdelivery.com/accounts/{account}/bulletins/{number}"
    time.sleep(1)
    body = BeautifulSoup(get(url), "html.parser").find(id="bulletin_body")
    if body is None:
        print("no email body found:", url)
        return
    yield f"{account}-{number}", f'<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>{body.decode_contents()}</body></html>'.encode(), url


def save(kind: str, items) -> list[dict]:
    folder = OUT / kind
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, raw, url in items:
        file = folder / (name + (".eml" if kind == "hard_ham" else ".html"))
        file.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        rows.append({"file": f"{kind}/{file.name}", "kind": kind, "sha256": digest, "from": url,
                     "half": "tune" if int(hashlib.sha256(file.name.encode()).hexdigest(), 16) % 2 else "held-out"})
    return rows


def main() -> None:
    refs = (Path(__file__).parent / "bulletins.txt").read_text().split()
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(save, "hard_ham", hard_ham())] + [pool.submit(save, "templates", templates(r)) for r in REPOS]
        jobs += [pool.submit(save, "bulletins", bulletin(r)) for r in refs]
        rows = sorted((row for j in jobs for row in j.result()), key=lambda r: r["file"])
    (Path(__file__).parent / "corpus.json").write_text(json.dumps(rows, indent=1) + "\n")
    for kind in ("hard_ham", "templates", "bulletins"):
        print(kind, {h: sum(r["kind"] == kind and r["half"] == h for r in rows) for h in ("tune", "held-out")})


if __name__ == "__main__":
    main()

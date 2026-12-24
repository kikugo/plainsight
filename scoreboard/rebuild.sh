#!/bin/sh
# Downloads the sources at the commits in pins.txt, installs only the parsing libraries (no install scripts),
# bundles the adapters and scores everything. Usage: scoreboard/rebuild.sh <empty work folder>
set -eu
work=$1; root=$(cd "$(dirname "$0")/.." && pwd); mkdir -p "$work/src" "$work/run"
while read -r repo sha _; do
  [ "$repo" = run-llama/llama_index ] && { curl -sfL "https://raw.githubusercontent.com/$repo/$sha/llama-index-integrations/tools/llama-index-tools-google/llama_index/tools/google/gmail/base.py" -o "$work/src/llama_gmail.py"; continue; }
  d="$work/src/$(echo "$repo" | tr / _)"; mkdir -p "$d"
  curl -sfL "https://codeload.github.com/$repo/tar.gz/$sha" | tar -xz -C "$d" --strip-components=1 --no-same-owner
done < "$root/scoreboard/pins.txt"
lib() { mkdir -p "$work/run/$1"; echo "{\"private\":true,\"dependencies\":{$2}}" > "$work/run/$1/package.json"; (cd "$work/run/$1" && npm install --ignore-scripts --no-audit --no-fund --silent); }
lib build '"esbuild":"0.27.7"'
lib nikolausm '"mailparser":"3.15.9","turndown":"7.2.5","turndown-plugin-gfm":"^1.0.2","html-to-text":"10.0.1"'
lib proton '"mailparser":"3.15.9","turndown":"7.2.5","html-to-text":"10.0.1","htmlparser2":"*","sanitize-html":"^2.19.0"'
lib timecyber '"mailparser":"3.15.9"'; lib neatmail '"html-to-text":"9.0.5"'; lib aaronsb '"sanitize-html":"^2.17.6"'
lib inboxzero '"cheerio":"1.2.0","email-reply-parser":"2.3.9","html-to-text":"10.0.1"'; lib extra '"libmime":"*","he":"*"'
node "$root/scoreboard/adapters/build.mjs" "$work/src" "$work/run" "$work/out"
cd "$root" && SCOREBOARD_BUILD="$work/out" SCOREBOARD_SRC="$work/src" .venv/bin/python -W ignore -m scoreboard.run && .venv/bin/python -m scoreboard.report

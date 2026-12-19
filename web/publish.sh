#!/usr/bin/env bash
# publish.sh — puts the built site (dist/) online and waits until the public address serves it.
#   bash web/publish.sh "what changed"        (run web/build.py and the tests first)
set -euo pipefail
cd "$(dirname "$0")/.."
REPO=https://MOHAMED66677@github.com/MOHAMED66677/moroccan-used-cars-ai.git
URL=https://mohamed66677.github.io/moroccan-used-cars-ai/
DIST=$PWD/dist
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
export GIT_TERMINAL_PROMPT=0

git clone -q --depth 1 --branch gh-pages --single-branch "$REPO" "$TMP/site"
cd "$TMP/site"
git config user.name MOHAMED66677
git config user.email MOHAMED66677@users.noreply.github.com
git config core.autocrlf false
git rm -rqf .                # only this temporary copy: everything is replaced by dist/
tar -C "$DIST" --exclude=.git -cf - . | tar -xf -
git add -A
git diff --cached --quiet || { git commit -q -m "Publish: ${1:?say what changed}

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; git push -q origin gh-pages; }

# every page, script, style and the engine must be the new version (GitHub needs about a minute)
list=$(cd "$DIST" && find . -type f \( -name '*.html' -o -path './static/js/*' -o -path './static/css/*' -o -path './web/*' -o -path './static/models/*' \) | sed 's|^\./||')
for _ in $(seq 1 100); do
  old=0
  for f in $list; do
    [ "$(curl -s "$URL$f?v=$RANDOM" | sha1sum)" = "$(sha1sum < "$DIST/$f")" ] || { old=1; break; }
  done
  [ $old = 0 ] && { echo "online: $URL"; exit 0; }
  sleep 3
done
echo "not updated yet: $f"; exit 1

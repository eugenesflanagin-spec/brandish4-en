#!/bin/sh
# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
# Re-render a Markdown document in docs/ to PDF (needs pandoc and weasyprint).
#   dev/render-guide.sh                    docs/USER-GUIDE.md -> docs/USER-GUIDE.pdf (default)
#   dev/render-guide.sh docs/MANUAL.md     docs/MANUAL.md     -> docs/MANUAL.pdf
# The page title and the page footer come from the document's first "# " heading.
set -e
cd "$(dirname "$0")/.."
src=${1:-docs/USER-GUIDE.md}
case "$src" in
    *.md) ;;
    *) echo "usage: dev/render-guide.sh [docs/FILE.md]" >&2; exit 2 ;;
esac
[ -f "$src" ] || { echo "no such file: $src" >&2; exit 2; }
out=${src%.md}.pdf
title=$(sed -n 's/^# //p' "$src" | head -n 1)
[ -n "$title" ] || title="Brandish 4 English"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp docs/guide.css "$tmp/guide.css"
# guide.css carries the User Guide footer; other documents get their own title in the footer.
esc=$(printf '%s' "$title" | sed 's/\\/\\\\/g; s/"/\\"/g')
printf '@page { @bottom-center { content: "%s   |   page " counter(page) " of " counter(pages); } }\n' \
    "$esc" > "$tmp/title.css"
pandoc -f gfm -t html5 --standalone --metadata pagetitle="$title" \
    --metadata lang=en -c guide.css -c title.css "$src" -o "$tmp/doc.html"
(cd "$tmp" && weasyprint doc.html doc.pdf)
cp "$tmp/doc.pdf" "$out"
echo "$out rebuilt"

#!/bin/sh
# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
# Re-render docs/USER-GUIDE.pdf from docs/USER-GUIDE.md (needs pandoc and weasyprint).
set -e
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp docs/guide.css "$tmp/guide.css"
pandoc -f gfm -t html5 --standalone --metadata pagetitle="Brandish 4 English - User Guide" \
    --metadata lang=en -c guide.css docs/USER-GUIDE.md -o "$tmp/guide.html"
(cd "$tmp" && weasyprint guide.html guide.pdf)
cp "$tmp/guide.pdf" docs/USER-GUIDE.pdf
echo "docs/USER-GUIDE.pdf rebuilt"

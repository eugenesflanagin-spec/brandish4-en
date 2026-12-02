#!/bin/sh
# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
#
# Build dist/Brandish4-English-<version>-<arch>.AppImage from this source tree.
# The AppImage holds only this project (installer, launcher, English data). It runs with the
# system's python3 and Wine; nothing of the game is inside.
#
#   packaging/build-appimage.sh                  build (needs appimagetool in PATH or $APPIMAGETOOL)
#   packaging/build-appimage.sh --appdir-only    only assemble build/AppDir (no appimagetool needed)
#
# appimagetool: https://github.com/AppImage/appimagetool/releases
set -eu
cd "$(dirname "$0")/.."
VERSION=$(sed -n "s/^VERSION = '\(.*\)'/\1/p" brandish4en/__init__.py)
ARCH=${ARCH:-$(uname -m)}
APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/brandish4-en" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/scalable/apps" "$APPDIR/usr/share/man/man1" \
         "$APPDIR/usr/share/doc/brandish4-en"

install -m 755 brandish4-en "$APPDIR/usr/bin/brandish4-en"
cp -r brandish4en data "$APPDIR/usr/share/brandish4-en/"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +
install -m 644 packaging/brandish4-en.desktop "$APPDIR/usr/share/applications/brandish4-en.desktop"
install -m 644 packaging/brandish4-en.svg "$APPDIR/usr/share/icons/hicolor/scalable/apps/brandish4-en.svg"
install -m 644 docs/brandish4-en.1 "$APPDIR/usr/share/man/man1/brandish4-en.1"
install -m 644 README.md CREDITS.md CHANGELOG.md LICENSE LICENSE-TRANSLATION docs/USER-GUIDE.md docs/USER-GUIDE.pdf docs/MANUAL.md docs/MANUAL.pdf \
        "$APPDIR/usr/share/doc/brandish4-en/"
cp packaging/brandish4-en.desktop packaging/brandish4-en.svg "$APPDIR/"
cp packaging/brandish4-en.svg "$APPDIR/.DirIcon"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
# Brandish 4 English AppImage entry point: system python3 runs the bundled launcher.
HERE=$(dirname "$(readlink -f "$0")")
command -v python3 >/dev/null 2>&1 || { echo "brandish4-en needs python3 (3.8 or newer)" >&2; exit 1; }
exec python3 "$HERE/usr/bin/brandish4-en" "$@"
EOF
chmod 755 "$APPDIR/AppRun"
echo "AppDir ready: $APPDIR (version $VERSION)"
[ "${1:-}" = "--appdir-only" ] && exit 0

TOOL=${APPIMAGETOOL:-}
[ -n "$TOOL" ] || TOOL=$(command -v appimagetool || command -v appimagetool-x86_64.AppImage || true)
if [ -z "$TOOL" ]; then
    echo "appimagetool not found - get it from https://github.com/AppImage/appimagetool/releases" >&2
    echo "and run again with APPIMAGETOOL=/path/to/appimagetool" >&2
    exit 1
fi
mkdir -p dist
OUT="dist/Brandish4-English-$VERSION-$ARCH.AppImage"
ARCH=$ARCH "$TOOL" --no-appstream "$APPDIR" "$OUT"
echo "built $OUT"

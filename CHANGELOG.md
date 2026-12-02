# Changelog

Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under the GNU GPL v3.0 or later (installer and tools) and CC BY-NC 4.0 (English translation text).

## 0.1.0 - unreleased (2026-12-02)

First public version.

- `brandish4-en install`: builds the English game from the player's own disc image (`.iso`, raw
  `.bin`) or folder. Every disc file is checked by sha256; every English line by the fingerprint of
  the Japanese line it replaces. The result is compared with the release build.
- `brandish4-en run`: Wine with Japanese settings; gamescope integer scaling when available
  (`--window`, `--fullscreen`, `--filter`, `--scale`, `--no-gamescope`, `--safe`, `--dry-run`).
- `brandish4-en uninstall` (saves are backed up) and `brandish4-en doctor`.
- Wine prefix: code page 932, Japanese font substitution (fontconfig picks an installed Japanese
  font), wineusb disabled, no Mono/Gecko.
- Menu entry and icon (the icon is taken from the player's own `BR4_WIN.EXE`).
- English: early-game dialog, Quien's opening, signboards and tablets, prologues and endings, all
  items, names, system messages, item and STATUS screens. See `data/english/RELEASE.txt`.
- Packaging: AppImage build script, Arch PKGBUILD draft, man page.
- Safety: the game folder gets a marker file; install never writes into, and uninstall never
  deletes, a folder it did not create. Wine is checked before anything is copied.
- `dev/export-english.py` (translator side, atomic, `--reference` check) and `dev/selftest.py`.

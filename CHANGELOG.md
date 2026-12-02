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
- English: all dialog (message files 2-16: every area and every hero, shops, tavern, casino,
  arena, the Lore Speaker), signboards and tablets, prologues and all 14 endings, all items and
  descriptions, names, menus, choices, save/load and record screens, system messages, error
  dialogs and the event pop-ups. See `data/english/RELEASE.txt`.
- Event pop-ups (archive VTW_DAT6): new `data/english/evnt.tsv` (file, id, offset, length,
  fingerprint of the original bytes, English); written in place with the original byte length,
  padded with spaces, because the text sits inside the event bytecode.
- EXE: 895 strings; new code patch for the roulette colour names (colour table rewritten with a
  4-byte stride and one `lea` re-encoded with the same length).
- The install result (EXE, VTW_DAT0, VTW_DAT6, VTW_SV00-04) is byte-identical to the translator's
  independent private build (checked with `dev/export-english.py --reference` and a real install
  from the disc image).
- Packaging: AppImage build script, Arch PKGBUILD draft, man page.
- Safety: the game folder gets a marker file; install never writes into, and uninstall never
  deletes, a folder it did not create. Wine is checked before anything is copied.
- `dev/export-english.py` (translator side, atomic, `--reference` check) and `dev/selftest.py`.

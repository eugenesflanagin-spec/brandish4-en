# Changelog

Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under the GNU GPL v3.0 or later (installer and tools) and CC BY-NC 4.0 (English translation text).

## 0.1.1 - 2026-12-02

- New `docs/MANUAL.md` and `docs/MANUAL.pdf`: an original, fan-written English game manual (controls, menus, fighting, magic and elements, items, shops, saving), linked from the README and the User Guide; `dev/render-guide.sh` now takes the Markdown file to render.

## 0.1.0 - 2026-12-02

First public version.

- `brandish4-en install`: builds the English game from the player's own disc image (`.iso`, raw
  `.bin`) or folder. Every disc file is checked by sha256; every English line by the fingerprint of
  the Japanese line it replaces. The result is compared with the release build; a file missing
  from `expected-output.sha256` stops the install. `--replace` moves an existing install to a new
  `--dest` / `--prefix` (without it, a second install elsewhere is refused). Wine 9 or newer is
  checked first (it only warns with `--no-prefix`).
- `brandish4-en run`: Wine with Japanese settings; gamescope integer scaling when available
  (`--window`, `--fullscreen`, `--filter`, `--scale`, `--no-gamescope`, `--safe`, `--dry-run`;
  the dry run works without Wine).
- `brandish4-en uninstall` (saves are backed up) and `brandish4-en doctor`.
- Wine prefix: code page 932, Japanese font substitution (fontconfig picks an installed Japanese
  font), wineusb disabled, no Mono/Gecko.
- Menu entry and icon (the icon is taken from the player's own `BR4_WIN.EXE`); the `Exec=` line
  is quoted per the Desktop Entry spec, and `$APPIMAGE` is used only when running from that
  AppImage. Started from the menu without zenity or kdialog, the program opens a terminal
  emulator, or else shows a notification and writes `~/.local/state/brandish4-en/messages.log`.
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
- Player documentation: `docs/USER-GUIDE.md` and `docs/USER-GUIDE.pdf` (what you need, installing,
  playing, display options, saves, updating, troubleshooting, uninstalling, what is still Japanese,
  glossary); linked from the README and installed with the AppImage and the Arch package.
- Safety: the game folder and the Wine prefix each get a marker file. Install writes only into a
  folder that is new, empty or marked; a non-empty folder without the marker (your own game copy,
  the Wine prefix of another program) is refused before anything in it is changed. Uninstall
  removes only marked folders: one the installer created is deleted, one that already existed
  empty is emptied and kept; if a folder has no marker, nothing is removed, the install record is
  kept and the exit status is 1. The game folder may not be or hold the program's data folder,
  and the saves backup always goes outside the game folder. Files are staged inside the game
  folder and the marker says "installing" until the last file is in place, so an interrupted
  install is finished by running it again (and `run` refuses a half-installed game). The checks
  (folders, Wine) come before anything is written, and nothing is moved into place before the
  disc files and the result have passed their checks.
- Safety, second round: the marker records the folder's resolved path and its device and inode
  number, and counts only in that folder, so a marker copied or moved elsewhere (a `cp -a`
  backup given as `--dest`) never makes a folder "ours" for install, run, uninstall, `--replace`
  or doctor (the inode is compared only while the device number is unchanged, since btrfs can
  renumber devices after a reboot). `run` checks the prefix on every start: a deleted or emptied
  prefix is made again with the Japanese settings, another program's prefix is refused before any
  `wine` call; doctor reports it. Markers of the unreleased early test builds (no recorded path)
  count only in the default folders, and one without a recorded origin only in the default
  prefix; an old install record whose folders this version never uses (for example the game
  folder set to the data folder) is refused cleanly by uninstall, run and `--replace`. A first
  install writes its install record before the first file moves in, so a killed install with
  `--dest` is finished by the next install (also without `--dest`, or a start from the menu)
  or removed by uninstall; a start from the menu asks for the disc again instead of failing. A
  dangling symbolic link given as a folder is reported as such. README and man page: uninstall
  removes everything inside a folder it owns (also files added later), except the backed-up saves.
- `dev/export-english.py` (translator side, atomic, `--reference` check), `dev/selftest.py`
  (format round trips) and `dev/test_safety.py` (folder safety, in a throw-away folder with a stub
  `wine`).

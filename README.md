Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under the GNU GPL v3.0 or later (installer and tools) and CC BY-NC 4.0 (English translation text).

This covers the translation and the tools only. Brandish 4 is (C) Nihon Falcom Corporation. This is an unofficial fan project and is not affiliated with or endorsed by Nihon Falcom.

# Brandish 4 English

**New here? Read the [User Guide](docs/USER-GUIDE.md)** ([PDF](docs/USER-GUIDE.pdf)): installing, playing, saves, troubleshooting and uninstalling, in plain words.

**How to play:** the [Game Manual](docs/MANUAL.md) ([PDF](docs/MANUAL.pdf)) is a new, fan-written English manual: controls, menus, fighting, magic, items, shops and saving.

An English fan translation of **Brandish 4: Nemureru Kami no Tou** (Nihon Falcom, 1998, Windows 95/98), with a Linux installer and launcher that runs the game under Wine.

## In plain words

- You need **your own copy of the game**: the Brandish 4 Windows disc, as a disc image (`.iso`) or as a folder.
- This project contains **no game files**. The installer reads your disc, checks it, and builds the English version on your computer. Nothing is downloaded.
- Three commands:

  ```
  brandish4-en install ~/Games/brandish_4.iso   # build the English game from your disc
  brandish4-en run                              # play
  brandish4-en doctor                           # check Wine, fonts and the install
  ```

- Or start `brandish4-en` with no command (or from your applications menu). It asks for the disc image the first time and starts the game after that.
- Start a **NEW GAME**. Character names come from the new-game files, so saves made with the Japanese version keep Japanese names.

## What is in English

`data/english/RELEASE.txt` lists exactly what this release contains. Right now:

- **All dialog:** every conversation from the first tower floor to the final area, for all five heroes (the town, the guardian demons and spirits, Movue, Xanon, Saras, Mermelada and Garahad's own scenes, the Lore Speaker's hints and book readings), all NEW GAME prologues and all 14 endings.
- **Shops and games:** shop and trade replies, the weapon and item shops, the tavern and its patrons, the Eighth Wonder casino (the BLADE card game, roulette, the dice game, the Medal Exchange) and the underground arena.
- **Items:** all item names and item descriptions, the item window and the STATUS screen (classes, elements, area names).
- **Menus and messages:** menus and choices, the save and load screens, the record screen, ranking, the one-line messages at the bottom of the screen, trap and item messages, error dialogs.
- **Events:** the short pop-ups inside event scenes ("Received the Whip, and equipped it.").
- **Names:** speakers, the heroes and monsters. The stone tablets and signboards.

Still in Japanese: pictures with Japanese text drawn into them (the title logo subtitle, the credits, the four skill buttons next to the message window, the STATUS status icons, the "Garahad" name plate), the name-entry screen (its kana and kanji alphabet), the developers' hidden debug menus, and the settings comments the game writes into the Windows registry. The 4 Greek letters on the tablets stay Greek on purpose: they are passwords. The installer still needs a Japanese font so the remaining Japanese shows correctly.

## What you need

| What | Why | Notes |
|---|---|---|
| The Brandish 4 Windows disc | the game itself | The 2005 re-release disc is the one checked. Other pressings are refused with a clear message; please report them on the project's issue tracker (https://github.com/eugenesflanagin-spec/brandish4-en/issues). |
| Python 3.8 or newer | runs the installer | standard library only, nothing to `pip install` |
| Wine 9 or newer | runs the Windows game | your system Wine; no Wine is bundled |
| A Japanese font | menus that are still Japanese | Noto Sans CJK JP or IPAGothic (any Japanese font works) |
| The `ja_JP.UTF-8` locale | Japanese code page for Wine | Arch: enable it in `/etc/locale.gen`, run `locale-gen`. Debian/Ubuntu: `sudo dpkg-reconfigure locales`. Fedora: `glibc-langpack-ja` |
| gamescope (optional) | sharp full-screen scaling | without it the game plays in a 640x480 window |
| zenity or kdialog (optional) | dialogs when started from the menu | without them, see [Started from the menu](#started-from-the-menu) |

`brandish4-en doctor` checks all of this.

## Install

```
brandish4-en install SOURCE [--dest DIR] [--prefix DIR] [--original-intro-speed] [--no-wave] [--no-prefix] [--no-desktop] [--replace]
```

`SOURCE` is your disc image (`.iso`, or a raw `.bin`) or a folder: a mounted disc, a copy of the disc, or a game folder installed from it.

What happens, step by step:

1. The installer finds `BR4_WIN.EXE` and the data archives on your disc and copies the game files to the game folder (about 60 MB, plus about 360 MB of CD music if your disc has the WAVE folder). Every file is checked by its sha256 against the known disc.
2. It reads the Japanese text from your files, in memory, and swaps in the English line by line. Each English line carries a short fingerprint of the Japanese line it replaces, so a different disc version is noticed instead of producing garbled text.
3. It rebuilds the text archive, writes the event pop-ups into the event archive (in place, same length), patches `BR4_WIN.EXE` in place (English strings, a Wine palette fix, a faster prologue typewriter for the longer English text, the roulette colour names) and writes the English names into the new-game files.
4. It checks the result against the release (sha256), then creates a Wine prefix with Japanese settings and a menu entry. The icon comes from your own `BR4_WIN.EXE`.

The folder and Wine checks come before anything is written. The disc files are then checked while they are copied into a hidden folder inside the game folder, and nothing is moved into place until every check has passed; if a check fails, a game folder made by this run is removed again. If an install is interrupted (power cut, full disk, the program killed), run the same command again, `brandish4-en install SOURCE` without `--dest`, or start it from the menu: it finishes the install in the same folder (the install record names that folder from the moment the first file moves in). Until then `run` refuses to start the half-installed game; `uninstall` removes it.

Options:

- `--dest DIR`: game folder (default `~/.local/share/brandish4-en/game`). Must be new, empty, or an earlier install made by this program; a folder with your own game copy is never written to, and neither is a copy of an install (say a `cp -a` backup): the marker file only counts in the folder it was written for. It must not be (or hold) the program's data folder `~/.local/share/brandish4-en`, and inside that folder only the default `game` is allowed. Your saves (`save/`) are kept when you reinstall.
- `--prefix DIR`: Wine prefix (default `~/.local/share/brandish4-en/prefix`). Must be new, empty, or a prefix made earlier by this program. **The Wine prefix of another program (for example `~/.wine`) is refused before anything in it is changed.** The game folder and the prefix must be two separate folders.
- `--original-intro-speed`: keep the original prologue typing speed. The English prologue has about twice as many letters as the Japanese, so by default it types twice as fast.
- `--no-wave`: do not copy the CD music (the disc's WAVE folder, about 360 MB). The game's default MIDI music still works; only the "WAVE" music option stays off.
- `--no-prefix`: do not create the Wine prefix now; the first `run` does it.
- `--no-desktop`: no menu entry and icon.
- `--replace`: only needed when the game is already installed somewhere else. Without it, an install with a different `--dest` or `--prefix` is refused, so that the first copy is not forgotten. With it, the game is installed in the new place and then the old game folder (saves are backed up first) and the old prefix are removed, as `uninstall` would. Folders not made by this program are left alone.
- Wine: without `--no-prefix`, the install stops when Wine is missing or older than version 9. With `--no-prefix` it only warns.

## Play

```
brandish4-en run [--window | --fullscreen] [--filter nearest|linear|fsr|nis|pixel] [--scale N] [--no-gamescope] [--safe] [--dry-run] [-- GAME ARGS]
```

- With gamescope (default): the game runs at its real 640x480 and is scaled up by a whole number (2x, 3x ...) to fill the screen, with sharp pixels.
- `--window`: a window instead of full screen. `--fullscreen`: full screen (also without gamescope).
- `--filter`: how gamescope scales. `nearest` (default) keeps sharp pixels; `linear`, `fsr` and `nis` are smoother.
- `--scale N`: fixed scale factor instead of "fit the screen".
- `--no-gamescope`: plain Wine. The game then plays in a 640x480 Wine window (or full screen with `--fullscreen`).
- `--safe`: starts the game with its own `/SAFE` switch (no music, no intro movie) if something hangs at start-up.
- `--dry-run`: only print the command that would be started (works without Wine).

A log of every run is written to `~/.local/state/brandish4-en/`.

## Uninstall and checks

```
brandish4-en uninstall [--purge] [--keep-prefix] [--yes]
brandish4-en doctor
```

`uninstall` removes the game folder, the Wine prefix, the menu entry and the icon. Your saves are copied to `~/.local/share/brandish4-en/saves-backup-<date>/` first (always outside the game folder), unless you add `--purge`. `--keep-prefix` keeps the prefix.

Uninstall removes only folders this program made: each one carries a small marker file (`.brandish4-en-game`, `.brandish4-en-prefix`) that records the folder's own path, so a marker copied or moved into another folder does not count. **Everything inside such a folder is removed, also files you put there yourself later**; only `save/` (and `clear/`, the cleared-game records) is backed up first. Keep your own files somewhere else. A folder that already existed (empty) before the install is emptied but kept. If the game folder or the prefix has no valid marker, nothing at all is removed: the command says which folder it is and why, keeps the install record and ends with an error. It also reports a folder that you already deleted yourself.

`run` checks the Wine prefix every time it starts the game: if you deleted or emptied it, it is made again (with the Japanese settings); if it is not this program's prefix (another program's prefix, a copied marker), the game is not started and Wine is not called.

`doctor` checks Wine, gamescope, the locale, the font, re-checks every installed file and checks that the game folder and the prefix are the ones this program made.

## Started from the menu

The menu entry starts `brandish4-en` without a terminal. The first time, it asks for the disc image with a zenity or kdialog file dialog. Without zenity or kdialog it opens itself in a terminal emulator (konsole, gnome-terminal, xfce4-terminal, kitty, alacritty, foot, xterm and others) and asks there. With no terminal emulator either, it shows a desktop notification (`notify-send`) saying how to install from a terminal. All such messages are also written to `~/.local/state/brandish4-en/messages.log`. `BRANDISH4_EN_NO_GUI=1` turns all of this off.

## How this stays legal (as far as a fan translation can)

- The repository and the packages contain **only our own work**: the installer, our own tools for the game's file formats, and the English text.
- They contain **no Falcom data**: no game files, no program code from the game, no Japanese script text, no graphics, no music, and no patch file that could rebuild game data.
- The English text is stored per line (file and line number) with a 12-character sha256 fingerprint of the Japanese line. The Japanese text itself is never stored; it comes from your disc at install time.
- Small EXE changes are stored as "at this position, if the original bytes have this fingerprint, write this English text or these few code bytes".

Fan translations are tolerated, not guaranteed legal. **Takedown on request:** if you are a rights holder and want this project taken down, say so on the project's issue tracker (https://github.com/eugenesflanagin-spec/brandish4-en/issues) or write to eflanagin@pm.me and it will be removed.

## Packages

- **AppImage:** `packaging/build-appimage.sh` builds `dist/Brandish4-English-<version>-x86_64.AppImage` (needs `appimagetool`). The AppImage contains only this project; it uses the system's Python 3 and Wine.
- **Arch Linux:** `packaging/PKGBUILD` (draft for the AUR).
- **From the source tree:** run `./brandish4-en` directly; nothing needs to be built.

## Updating the English data (for the translator)

`dev/export-english.py --project <private translation tree>` regenerates `data/` from the translator's working files. It writes only ASCII files (so no Japanese can leak), replaces each Japanese line by its fingerprint, then runs the installer's own build on the original disc files and records the expected result in `data/english/expected-output.sha256`. `--reference DIR` also compares that build with an independent build of the private tools; `--files` picks the message files. The export stops instead of silently dropping English it cannot carry (anything new that the installer does not handle yet), and `data/` is only replaced when every check has passed.

`dev/test_safety.py [--disc DISC.iso]` tests the folder safety rules (foreign Wine prefixes, copied markers, markers of the early test builds, folder checks, interrupted and killed installs, the prefix check on every start, uninstall reports, menu-entry quoting) in a throw-away folder with a stub `wine`; it never touches a real install, prefix or Wine. With `--disc` it also builds and interrupts real installs.

`dev/selftest.py DISC.iso` checks the format code against a disc without writing anything: every archive repacks identically, every compressed member round-trips, every message file rebuilds byte-identically without English and keeps all its pointers with synthetic English of other lengths, and the English build matches the release.

## Licence

- Installer, launcher and tools: GNU General Public License v3.0 or later, see [LICENSE](LICENSE).
- English translation text (`data/english/`): Creative Commons Attribution-NonCommercial 4.0, see [LICENSE-TRANSLATION](LICENSE-TRANSLATION).
- Brandish 4 itself, its text, graphics, music and program, belong to Nihon Falcom Corporation and are not covered by these licences.

## Credits

- **Nihon Falcom** for Brandish 4. Please support Falcom's current games.
- **Gu4n** for the earlier partial English translation of Brandish 4 ([gu4n.github.io/br4](https://gu4n.github.io/br4)). Their public pages were read for reference (a few name spellings); no files were copied.
- **78514.com** for the Brandish 4 maps ([78514.com/br4](http://78514.com/br4)) and **magami** for the Brandish 4 walkthrough (magami.cocolog-nifty.com): the fan resources chosen as references for names, places and context. No text was copied.
- **XSEED Games** for the English localization of *Brandish: The Dark Revenant*, followed where the same Japanese term appears in both games.
- Falcom's own English spellings from the Brandish 4 manual and the game always come first.
- **How the translation was made:** the English text was written by Claude, an AI model by Anthropic, working under the owner's direction. It was translated line by line against a fixed glossary (Falcom's spellings first), not with a machine-translation engine, and every line passes automatic checks for control codes, line widths and the game's size limits. The owner chose the style and tests it in the game. Corrections are welcome.
- See [CREDITS.md](CREDITS.md) for details.

## Words used here

- **Disc image (.iso):** a single file that holds a copy of a CD.
- **Wine:** runs Windows programs on Linux.
- **Wine prefix:** a folder that acts as one private Windows installation for Wine.
- **gamescope:** a small program that shows a game in its own window or full screen and scales it up.
- **Integer scaling:** making every game pixel exactly 2, 3 or 4 screen pixels wide, so the picture stays sharp.
- **Locale / code page:** the language settings of the system; the game expects the Japanese one (code page 932).
- **sha256 / fingerprint:** a short code computed from a file or text; the same input always gives the same code, so it shows whether two things are identical without storing them.

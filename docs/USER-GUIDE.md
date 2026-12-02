Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under the GNU GPL v3.0 or later (installer and tools) and CC BY-NC 4.0 (English translation text).

This covers the translation and the tools only. Brandish 4 is (C) Nihon Falcom Corporation. This is an unofficial fan project and is not affiliated with or endorsed by Nihon Falcom.

# Brandish 4 English - User Guide

For version 0.1.0. This guide is for players. It explains, in plain words first and in detail after,
how to install the English fan translation of Brandish 4 on Linux, play it, keep your saves safe and
fix the usual problems. Words that may be new to you are explained in the [Glossary](#16-glossary) at the end.
How to play the game itself (controls, menus, fighting, items, shops) is in the [Game Manual](https://github.com/eugenesflanagin-spec/brandish4-en/blob/main/docs/MANUAL.md) (`MANUAL.md` / `MANUAL.pdf`, next to this guide).

## Contents

- [1. What this is](#1-what-this-is)
- [2. What this is not](#2-what-this-is-not)
- [3. What you need](#3-what-you-need)
- [4. Getting the program](#4-getting-the-program)
- [5. Installing the game (first start)](#5-installing-the-game-first-start)
- [6. Playing](#6-playing)
- [7. Display options](#7-display-options)
- [8. Your saves](#8-your-saves)
- [9. Updating to a newer translation](#9-updating-to-a-newer-translation)
- [10. Troubleshooting](#10-troubleshooting)
- [11. Wayland notes](#11-wayland-notes)
- [12. Uninstalling](#12-uninstalling)
- [13. What is still in Japanese](#13-what-is-still-in-japanese)
- [14. Command reference](#14-command-reference)
- [15. Credits, licences and takedown](#15-credits-licences-and-takedown)
- [16. Glossary](#16-glossary)

## 1. What this is

**In plain words:** Brandish 4 is a 1998 Japanese action role-playing game by Nihon Falcom for
Windows 95/98. This project lets you play it in English on Linux. You bring your own copy of the
game; the program turns it into the English version and starts it for you.

The project gives you one program, `brandish4-en`, with four commands:

```
brandish4-en install /path/to/brandish4.iso   # build the English game from your disc
brandish4-en run                              # play
brandish4-en doctor                           # check that everything is in order
brandish4-en uninstall                        # remove it again (your saves are backed up)
```

In more detail:

- `install` reads your disc (or disc image), checks every file, writes the English text into the
  game's own files, makes a private Windows setup for Wine (a "Wine prefix") with Japanese system
  settings, and adds "Brandish 4 (English)" to your applications menu.
- `run` starts the game with Wine. If gamescope is installed, the game fills the screen with sharp,
  blocky pixels (the game itself is only 640x480 pixels).
- Nothing is downloaded. The English is built on your own computer from your own files.

What is in English: all dialog for all five heroes (every area, the town, the guardians, all
prologues and all 14 endings), shops, the tavern, the casino and the arena, all item names and
descriptions, the STATUS screen, menus, choices, the save, load and record screens, the one-line
messages at the bottom of the screen, trap and item messages, error dialogs, the short pop-ups
inside event scenes, speakers, heroes and monsters, and the stone tablets and signboards. A few
pictures are still Japanese; see [section 13](#13-what-is-still-in-japanese).

## 2. What this is not

- **It does not contain the game.** There are no game files, no game program code, no Japanese
  script text, no graphics and no music in this project. **You need your own Brandish 4 Windows
  disc.** Without it, the program can do nothing.
- **It is not a patch file** (no .ips, .xdelta or similar). The English text is stored line by line
  and written into your copy at install time.
- **It is not an official Falcom product**, and Falcom does not support it.
- **It does not include Wine.** It uses the Wine that your Linux system already has.
- **It does not add gamepad support.** Brandish 4 is played with a mouse. See
  [Playing](#6-playing) for an optional way to use a gamepad.
- **It does not accept every disc.** The 2005 re-release of the Windows game is the version the
  translation is made for and checked against. Other pressings are refused with a clear message
  (see ["Disc not recognised"](#disc-not-recognised)).
- **It is not a Windows or macOS program.** It is a Linux installer and launcher.

## 3. What you need

**In plain words:** a Linux computer with Wine 9 or newer, Python 3, a Japanese font, your
Brandish 4 disc (or a copy of it), and a mouse. gamescope is recommended for a nice full-screen
picture. Run `brandish4-en doctor` at any time; it checks all of this for you.

| What | Needed? | Why | Notes |
|---|---|---|---|
| Brandish 4 Windows disc | yes | the game itself | as a disc image (`.iso` or raw `.bin`) or a folder; see below |
| Linux on x86-64 | yes | the program and Wine run there | |
| Python 3.8 or newer | yes | runs the installer | only the standard library; nothing to `pip install` |
| Wine 9 or newer | yes | runs the Windows game | your system Wine |
| A Japanese font | strongly advised | the parts that are still Japanese | Noto Sans CJK JP or IPAGothic; any Japanese font works |
| The `ja_JP.UTF-8` locale | advised | Japanese settings for Wine | see below |
| A mouse | yes | the game is played with the mouse | no gamepad support |
| gamescope | optional | sharp full-screen scaling | without it the game plays in a 640x480 window |
| zenity or kdialog | optional | dialogs when started from the menu | without them a terminal window or a notification is used |
| About 450 MB of disk space, plus room for the Wine prefix | yes | about 60 MB of game files plus about 360 MB of CD music | the music is optional (`--no-wave`) |

### The disc

You can give the installer any of these:

- a **disc image file**: `.iso`, or a raw `.bin` (the kind that comes with a `.cue` file; give the
  `.bin` file itself),
- a **folder**: a mounted disc, a copy of the disc's files, or a game folder that was installed from
  the disc on Windows.

The installer looks for the game program `BR4_WIN.EXE` with the data file `VTW_DAT0.HDR` next to it,
and for the disc's `WAVE` folder (the CD music). Then it checks the files:

- The **86 game files** (about 60 MB) must match the 2005 re-release disc exactly. Each one is
  checked with a sha256 fingerprint. If even one is different or missing, the install stops and
  nothing is changed.
- The **42 CD music files** (the `WAVE` folder, about 360 MB) are checked too, but a missing or
  different music file only gives a note at the end. The game's normal MIDI music works without
  them; only the game's "WAVE" music option needs them.

If your disc is a different pressing, please report it on the issue tracker (see
[section 15](#15-credits-licences-and-takedown)).

### Japanese locale and font

The game expects Japanese Windows settings. The Wine prefix is always given the Japanese code page.
In addition, the game is started with the `ja_JP.UTF-8` locale when your system has it:

- **Arch Linux:** remove the `#` in front of `ja_JP.UTF-8 UTF-8` in `/etc/locale.gen`, then run
  `sudo locale-gen`.
- **Debian / Ubuntu:** `sudo dpkg-reconfigure locales` and tick `ja_JP.UTF-8`.
- **Fedora:** install `glibc-langpack-ja`.

For the font, install for example **Noto Sans CJK JP** (Arch: `noto-fonts-cjk`) or **IPAGothic**
(Arch: `otf-ipafont`). The English text does not need it: the game draws English letters with its
own built-in font. The Japanese font is only for what is still Japanese (for example the
name-entry screen). Without one, those parts show empty boxes.

**Install the font before you install the game.** The font is chosen when the Wine prefix is made.
If you add a font later, see ["Japanese text shows as boxes"](#japanese-text-shows-as-boxes).

## 4. Getting the program

There are three ways. All three give you the same `brandish4-en` program.

### From the source code (works everywhere, nothing to build)

```
git clone https://github.com/eugenesflanagin-spec/brandish4-en.git
cd brandish4-en
./brandish4-en install /path/to/brandish4.iso
```

Run `./brandish4-en` straight from the folder. Nothing needs to be compiled or installed. Keep the
folder where it is: the menu entry points to it (if you move it, see
[Updating](#9-updating-to-a-newer-translation), the same steps apply).

### AppImage

An AppImage is one file that holds the whole program. The project has a build script for it:

```
packaging/build-appimage.sh
```

It needs `appimagetool` and makes `dist/Brandish4-English-0.1.0-x86_64.AppImage`. (If a release on
the project page offers this file ready-made, you can use that instead.) The AppImage contains only
this project; it still uses your system's Python 3 and Wine. On most systems an AppImage also needs
FUSE support, which your distribution provides.

Make it executable and use it in place of `brandish4-en`:

```
chmod +x Brandish4-English-0.1.0-x86_64.AppImage
./Brandish4-English-0.1.0-x86_64.AppImage install /path/to/brandish4.iso
./Brandish4-English-0.1.0-x86_64.AppImage run
```

The menu entry that the install makes points to the AppImage file, so keep it in one place (for
example `~/Applications/`). If you move or rename it, see
[Updating](#9-updating-to-a-newer-translation).

### Arch Linux package (draft)

`packaging/PKGBUILD` is a **draft** for the Arch User Repository (AUR). It is not published there
yet. Until its release checksum is filled in, `makepkg` stops at the download / checksum step on
purpose. Once it is published, install it the usual AUR way. The package:

- needs `python` and `wine`,
- suggests `gamescope`, `zenity` or `kdialog`, `libnotify`, and a Japanese font (`otf-ipafont` or
  `noto-fonts-cjk`),
- installs the `brandish4-en` command, a menu entry, an icon, the manual page (`man brandish4-en`)
  and this guide (in `/usr/share/doc/brandish4-en/`).

**In the rest of this guide, `brandish4-en` means whichever of these you use** (`./brandish4-en`
in the source folder, or the AppImage file).

## 5. Installing the game (first start)

**In plain words:** run `brandish4-en install` with your disc image, wait a minute, then play with
`brandish4-en run` or from the menu. Or just run `brandish4-en` without a command (or
double-click the AppImage) and it asks you for the disc.

### From a terminal

```
brandish4-en install ~/Games/brandish_4.iso
```

What you see, step by step:

1. `Installing Brandish 4 English 0.1.0 ...`
2. `Copying and checking 86 game files from ...` - every file is checked while it is copied.
3. `Building the English files ...` - one line per text file, then
   `result is identical to the release build`. The result is compared with the official release
   build; a different result stops the install.
4. `Preparing the Wine prefix ... (this can take a minute) ...` and the Japanese font that was
   chosen.
5. A summary: the game folder, the Wine prefix, the menu entry, and the reminder
   `Start a NEW GAME: character names come from the new-game templates.`
   Any notes (for example a missing music folder) are listed at the end.

The default places are:

| What | Where |
|---|---|
| Game folder (the English game and your saves) | `~/.local/share/brandish4-en/game` |
| Wine prefix | `~/.local/share/brandish4-en/prefix` |
| Install record | `~/.local/share/brandish4-en/install.json` |
| Menu entry | `~/.local/share/applications/brandish4-en.desktop` |
| Icon (taken from your own `BR4_WIN.EXE`) | `~/.local/share/icons/hicolor/` |
| Logs | `~/.local/state/brandish4-en/` |

(If you set `XDG_DATA_HOME` or `XDG_STATE_HOME`, those are used instead of `~/.local/share` and
`~/.local/state`.)

### Without a command (menu or double-click)

Run `brandish4-en` with no command, or double-click the AppImage. With the Arch package there is
also a menu entry, **Brandish 4 (English)**, from the start (with the source folder or the
AppImage, the menu entry is made by the first install):

- **Not installed yet:** a file dialog asks for your disc image. With zenity, a second dialog lets
  you pick a folder instead if you cancel the first one. With kdialog there is one file dialog. In a
  terminal you are asked: `Path to your Brandish 4 disc image (.iso) or game folder:`
- **Already installed:** the game starts.
- **The very first install was interrupted:** it asks for the disc again and finishes the
  install.

Without zenity or kdialog, the program opens itself in a terminal window (konsole,
gnome-terminal, xfce4-terminal, kitty, alacritty, foot, xterm and others) and asks there. Without
any terminal program either, it shows a desktop notification saying how to install from a terminal.
All such messages are also written to `~/.local/state/brandish4-en/messages.log`.

### Install options

All are optional. The full list is in the [Command reference](#14-command-reference).

- `--no-wave` - do not copy the CD music (saves about 360 MB). MIDI music still works.
- `--original-intro-speed` - keep the original typing speed of the prologue text. The English
  prologue has about twice as many letters as the Japanese, so by default it types twice as fast.
- `--dest DIR` and `--prefix DIR` - put the game folder or the Wine prefix somewhere else. Each must
  be a new or empty folder (or one this program made earlier), and they must be two separate
  folders.
- `--no-desktop` - no menu entry and no icon.
- `--no-prefix` - do not make the Wine prefix now; the first `run` makes it. With this option the
  install also works without Wine (it only warns).
- `--replace` - move an existing install to a new `--dest` / `--prefix` (see
  ["Already installed elsewhere"](#already-installed-elsewhere)).

### Safe by design

The installer checks the folders and Wine **before it writes anything**. The disc files are copied
into a hidden folder inside the game folder and checked there; nothing is moved into place until
every check has passed. If a check fails, a game folder made by this run is removed again.

If an install is interrupted (power cut, full disk, the program was killed), just run the same
`install` command again (also without `--dest`). It finishes the install in the same folder. (If
it was the very first install, starting `brandish4-en` without a command also asks for the disc
and finishes it.) Until then, `run` and the menu entry refuse to start the half-installed game.

## 6. Playing

**In plain words:** start "Brandish 4 (English)" from your applications menu, or type
`brandish4-en run`. Choose **NEW GAME**. Play with the mouse.

```
brandish4-en run
```

It prints `Starting Brandish 4 English (log: ...)` and starts the game. The menu entry made by the
install also has a second action, **Play in a window** (right-click the entry in most menus).

### Start a NEW GAME

Character names come from the game's new-game files. **Start a NEW GAME to see the English names.**
Saves made with the Japanese version still load, but the names stored in them stay Japanese.

### The game needs a mouse

Brandish 4 is played with the mouse (and the keyboard). **It has no gamepad support, and this
project does not add any.** If you want to play from the couch, you can use a separate program
such as **AntiMicroX** to turn gamepad sticks and buttons into mouse movement, mouse clicks and
key presses. AntiMicroX is not part of this project; set it up with its own documentation.

### Music

The game plays MIDI music by default. If the CD music was copied at install time (the default), the
game's "WAVE" music option is also available. With `--no-wave`, or when your disc source had no
`WAVE` folder, that option stays off.

### If the game hangs at start-up

```
brandish4-en run --safe
```

This starts the game with its own `/SAFE` switch: no music and no intro movie.

### Extra game arguments

Anything after `--` is passed to the game program itself, for example
`brandish4-en run -- /SAFE` (the same as `--safe`).

## 7. Display options

**In plain words:** with gamescope installed, the game fills your screen with sharp pixels. Add
`--window` to play in a window. Without gamescope, the game plays in a small 640x480 window.

The game draws a 640x480 picture. gamescope makes it bigger by a whole number (2x, 3x, 4x ...) so
every game pixel becomes a clean square block. That is called integer scaling.

| You type | With gamescope | Without gamescope (or with `--no-gamescope`) |
|---|---|---|
| `brandish4-en run` | full screen, scaled to fit | 640x480 window (a Wine "virtual desktop") |
| `run --fullscreen` | full screen, scaled to fit | full screen: Wine changes the screen mode |
| `run --window` | a window (without `--scale`: one step smaller when the fitting size would cover the whole screen, to leave room for panels) | 640x480 window |

Further options (only with gamescope; without gamescope they have no effect):

- `--scale N` - a fixed size: 640x480 times N (for example `--scale 2` gives 1280x960). By default
  the program picks the largest whole number that fits your screen.
- `--filter NAME` - how gamescope scales the picture:
  - `nearest` (default): sharp, blocky pixels,
  - `linear`: smooth (softer),
  - `fsr`: AMD FidelityFX Super Resolution,
  - `nis`: NVIDIA Image Scaling,
  - `pixel`: gamescope's "pixel" filter.

Other `run` options:

- `--no-gamescope` - do not use gamescope even when it is installed.
- `--dry-run` - only print the command that would be started (works even without Wine). Useful
  to see what the program does.

Examples:

```
brandish4-en run --window --scale 2           # a 1280x960 window
brandish4-en run --filter linear              # full screen, smoother picture
brandish4-en run --no-gamescope --fullscreen  # plain Wine, full screen
```

## 8. Your saves

**In plain words:** your saves live in the `save` folder inside the game folder. Reinstalling keeps
them. Uninstalling copies them to a backup folder first.

| What | Where (default) |
|---|---|
| Save games | `~/.local/share/brandish4-en/game/save/` |
| Cleared-game records | `~/.local/share/brandish4-en/game/clear/` |
| Backups made by uninstall | `~/.local/share/brandish4-en/saves-backup-DATE-TIME/` |

(If you chose another game folder with `--dest`, the `save` and `clear` folders are inside that
folder.)

- **Reinstalling** (`install` again, into the same folder) keeps `save/` and `clear/`.
- **Uninstalling** copies `save/` and `clear/` to a new `saves-backup-...` folder first (always
  outside the game folder), unless you add `--purge`.
- **Moving** the install with `--replace` backs up the saves of the old copy the same way. They
  are not copied into the new game folder, whose `save` folder starts empty: copy them over as in
  "Restoring a backup" below.
- **Your own backup:** copy the `save` folder anywhere you like, at any time when the game is not
  running.
- **Restoring a backup:** install the game again, then copy the files from the backup's `save` (and
  `clear`) folder into the game folder's `save` (and `clear`) folder.

The saves are in the game folder, not in the Wine prefix. Deleting or remaking the prefix does not
touch them.

## 9. Updating to a newer translation

**In plain words:** get the new version of the program, then run `install` again with your
original disc. Your saves stay.

There is no separate update command. To update:

1. Get the new version: `git pull` in the source folder, a new AppImage, or the updated package.
2. Run the install again with your **original disc** (not the English game folder; its files are
   already changed and would fail the disc check):

   ```
   brandish4-en install /path/to/brandish4.iso
   ```

   Leave out `--dest` and `--prefix`: the install goes into the same folders as before.
3. Options such as `--original-intro-speed`, `--no-wave` or `--no-desktop` are not remembered.
   Give them again if you used them the first time.

Your saves are kept. Running `install` from the new program also writes the menu entry again, so it
points to the new program. **Do this as well whenever you move or rename the AppImage or the source
folder**, otherwise the menu entry points to the old place.

Changes to character names only show up in a NEW GAME (see [Playing](#6-playing)).

## 10. Troubleshooting

**In plain words:** run `brandish4-en doctor` first. It checks everything and says what is wrong.
Then look up the message below.

### The doctor command

```
brandish4-en doctor
```

It checks Python, Wine (version 9 or newer), gamescope, the `ja_JP.UTF-8` locale, a Japanese
font, the dialog tools, re-checks every installed file against the install record, and checks that
the game folder and the Wine prefix are the ones this program made. Each line starts with `OK`,
`info`, `WARN` or `FAIL`. An example, before installing (your versions will differ):

```
OK    Python                     3.12.4
OK    Wine                       wine-9.22
OK    gamescope                  found (sharp integer scaling)
OK    ja_JP.UTF-8 locale         installed
OK    Japanese font              IPAGothic
OK    dialogs                    zenity
info  English data               Brandish 4 English data, exported 2026-12-02
info  install                    not installed
```

`FAIL` lines make the command end with an error status. `WARN` lines are worth fixing, but the
game can still run.

### Logs

| Log | What is in it |
|---|---|
| `~/.local/state/brandish4-en/run-DATE-TIME.log` | the output of each game start |
| `~/.local/state/brandish4-en/messages.log` | messages shown while started from the menu without zenity or kdialog |

The run logs are usually almost empty, because Wine's debug output is switched off by default. If
you set the `WINEDEBUG` environment variable yourself, your setting is used and its output goes into
the run log. The MangoHud overlay is switched off for this game on purpose.

### Common messages

In a terminal, error messages start with `error: `. Messages from a failed install start with
`Install failed: `. Below, `<folder>` stands for a path on your computer.

#### Not installed

> Brandish 4 English is not installed. Run: brandish4-en install /path/to/disc.iso

You ran `run` before `install`. Install first (see [section 5](#5-installing-the-game-first-start)).

#### Wine is missing or too old

> Wine was not found. Install Wine 9 or newer first (or use --no-prefix to install only the game files now).

> wine-8.0 is too old: Wine 9 or newer is needed (or use --no-prefix to install only the game files now).

Install Wine 9 or newer from your distribution. `--no-prefix` lets you install the game files
now and set up Wine later (the first `run` makes the prefix).

#### Disc not recognised

> &lt;path&gt;: no such file or folder

The path is wrong. Check for typos; put the path in quotes if it has spaces.

> &lt;path&gt; is not an ISO 9660 image (.iso or raw .bin)

The file is not a disc image the installer can read. Only `.iso` and raw `.bin` images are read
directly. For other image formats, copy the disc's files into a folder (or mount the image with
your usual tools) and give that folder instead.

> no BR4_WIN.EXE with VTW_DAT0.HDR next to it was found - is this the Brandish 4 (Windows) disc?

The image or folder does not hold the Windows game. Check that it is the right disc (not an audio
disc or a different game).

> the source lacks 3 game file(s), e.g. ...

Some game files are missing. If you gave a folder, copy the whole disc (all files and folders).

> BR4_WIN.EXE is not the file this translation was made for (sha256 mismatch). Only the 2005 re-release disc is known to work.

The file (here `BR4_WIN.EXE`; it can be any game file) is different from the disc the translation
is made for. Common reasons:

- the disc is another pressing (another release of the game),
- the folder is a game installed on Windows that was later changed (an update, another fan patch,
  or this English version itself),
- the image file is damaged.

Try the disc image itself instead of an installed folder. If you have a genuine disc that is
refused, please report it on the issue tracker.

> Install failed: mess03._sy: 2 row(s) do not match the original text the translation was made for (first ids: ...)

> the result differs from the release build: ... (please report this)

These should not happen with a disc that passed the file checks. Please report them, with the
output of `brandish4-en doctor`.

A note at the end such as `no WAVE music folder found (the WAVE music option stays off; MIDI music works)`
or `music file ... differs from the known disc (copied anyway)` is not an error: the game is
installed and plays with MIDI music.

#### Folder refused

> &lt;folder&gt; is not empty and was not made by this installer. Choose a new or empty folder (your own game copies are never written to).

You gave `--dest` a folder that already holds other files. The installer never writes into such a
folder. Choose a new or empty folder.

> &lt;folder&gt; is not empty and was not made by this installer. A Wine prefix of another program is never used or changed: choose a new or empty folder for the prefix.

You gave `--prefix` an existing Wine prefix (for example `~/.wine`). It is refused before anything
in it is changed. Choose a new or empty folder.

Other folder messages say that the game folder and the prefix must be two separate folders, or
that a folder may not be (or be inside) the program's own data folder `~/.local/share/brandish4-en`
(there, only the default `game` and `prefix` folders are allowed). Each message names the folder
and the reason.

#### Already installed elsewhere

> Brandish 4 English is already installed (game folder &lt;folder&gt;, Wine prefix &lt;folder&gt;).

You ran `install` with a different `--dest` or `--prefix` than last time. Choose one:

- leave out `--dest` and `--prefix` to reinstall in the old place,
- add `--replace` to install in the new place and remove the old copy (its saves are backed up
  first, but not moved into the new folder - see [Your saves](#8-your-saves); folders not made by
  this program are left alone),
- or run `brandish4-en uninstall` first.

#### An install did not finish

> The last install into &lt;folder&gt; did not finish. Run brandish4-en install again with the same disc to finish it.

Run the same `install` command again with your disc. Or remove the half-made install with
`brandish4-en uninstall`.

#### Not starting the game

`run` refuses to start when the game folder or the Wine prefix is not the one this program made,
for example when it was replaced by a copy or a restored backup. The message starts with
`Not starting the game` and names the folder. In that case Wine is not even called. The message
says what to do (usually: delete the install record and install again).

If you deleted or emptied the Wine prefix yourself, that is fine: `run` simply makes it again,
with the Japanese settings.

#### Japanese text shows as boxes

No Japanese font was found when the Wine prefix was made. Install one (see
[section 3](#japanese-locale-and-font)), then run the install again (your saves stay):

```
brandish4-en install /path/to/brandish4.iso
```

This sets up the prefix again with the new font. The install prints the chosen font:
`Japanese font for full-width text: ...`.

#### The picture is small or blurry

- Install gamescope for full-screen integer scaling.
- Use `--scale N` for a fixed size (see [section 7](#7-display-options)).
- Use `--filter nearest` (the default) for sharp pixels.

#### Nothing happens when started from the menu

Look in `~/.local/state/brandish4-en/messages.log`. Installing zenity or kdialog gives you proper
dialogs. If the menu entry stopped working after you moved the AppImage or the source folder, run
the install again from the new place (see [section 9](#9-updating-to-a-newer-translation)).

#### The menu entry is missing

The install was made with `--no-desktop`, or your desktop has not noticed the new entry yet (log out
and in again). The entry file is `~/.local/share/applications/brandish4-en.desktop`.

#### Reporting a problem

Use the issue tracker: <https://github.com/eugenesflanagin-spec/brandish4-en/issues>. Please
include the output of `brandish4-en doctor`, the exact error message and, for problems while
playing, the newest run log. Remove anything personal (your user name in paths) if you like.

## 11. Wayland notes

**In plain words:** the program itself does not depend on X11 or Wayland. On a Wayland desktop,
use gamescope for the best picture, and give `--scale N` if the automatic size is wrong.

- **Dialogs and the menu start** work on Wayland and X11 alike (zenity, kdialog, terminal windows
  and notifications).
- **Automatic scale:** to pick the largest scale that fits, the program asks `xrandr` for the screen
  size. On Wayland this goes through XWayland. If `xrandr` is not installed or cannot tell, the
  program uses 2x. Give the size yourself with `--scale N` in that case.
- **gamescope** runs as its own window on your Wayland or X11 desktop and scales the game inside
  it. This is the recommended way to play on Wayland.
- **Without gamescope**, Wine shows the game in a 640x480 window. `--fullscreen` without gamescope
  asks Wine to change the screen mode; on Wayland that is up to your desktop and XWayland, so if
  the result is wrong, use gamescope instead.

## 12. Uninstalling

**In plain words:** `brandish4-en uninstall` removes the game, its Wine prefix and the menu entry.
Your saves are copied to a backup folder first. Only folders this program made are touched.

```
brandish4-en uninstall
```

It asks before it removes anything. Options:

- `--yes` - do not ask (needed in scripts; without a terminal or dialog tool the question counts as
  "no").
- `--keep-prefix` - keep the Wine prefix.
- `--purge` - also delete the saves (no backup).

### What is removed

- the game folder (with everything in it),
- the Wine prefix (unless `--keep-prefix`),
- the menu entry and the icons,
- the install record `~/.local/share/brandish4-en/install.json`.

### What is kept

- your saves: copied to `~/.local/share/brandish4-en/saves-backup-DATE-TIME/` first (unless
  `--purge`),
- the Wine prefix with `--keep-prefix`,
- the logs in `~/.local/state/brandish4-en/`,
- your disc image or disc folder (never touched),
- the program itself (the source folder, the AppImage or the package; remove those the usual way).

### Uninstall messages

> Nothing to uninstall (no install record in ~/.local/share/brandish4-en/install.json).

There is no install to remove (it was never installed, or it was already uninstalled).

> Nothing was removed: &lt;reason&gt; Folders not made by this installer (or whose marker file was deleted, or copied in from another folder) are left alone. ...

See the safety rules below.

### The safety rules, in plain words

- When the program makes the game folder and the Wine prefix, it puts a small, hidden marker file
  into each one (`.brandish4-en-game` and `.brandish4-en-prefix`). The marker remembers exactly which
  folder it was made for.
- **Uninstall only removes a folder that has its own valid marker.** A folder you made yourself, the
  Wine prefix of another program, or a copy of the game folder (for example a backup made with
  `cp -a`) never counts as "made by this program", even if a marker file was copied into it.
- **Everything inside a marked folder is removed, also files you put there yourself later.** Only
  `save/` and `clear/` are backed up first. Keep your own files somewhere else.
- A folder that already existed (empty) before the install is emptied, but the folder itself stays.
- If the game folder or the prefix has no valid marker, **nothing at all is removed**. The command
  names the folder and the reason, keeps the install record and ends with an error. Remove such a
  folder yourself if you are sure (or use `--keep-prefix` when only the prefix is the problem), then
  delete `~/.local/share/brandish4-en/install.json` to forget the install.
- A folder that you already deleted yourself is reported as already gone.
- If removing is interrupted, run `uninstall` again; it finishes the job.

## 13. What is still in Japanese

Some Japanese is drawn into pictures, not stored as text, so it cannot be swapped line by line. It
stays Japanese in this version:

- **The title screen subtitle** under the logo. It is the game's subtitle, "Nemureru Kami no Tou"
  ("Tower of the Sleeping God").
- **The four skill buttons** to the right of the message window. Each shows one Japanese character
  for a special skill. Their meanings, in English: crouch (lie low), pray, cat, and steal.
- **The small status icons on the STATUS screen.** Each shows one Japanese character: the three bad
  conditions poison, confusion and curse, and three helpful effects (healing, strength and defence).
- **The end card** shown after an ending: the word "Gekishuu", which means "The End".
- **The credits**, which are pictures.
- **A name plate with Garahad's name** (in Japanese letters).
- **The name-entry screen**: its grid of Japanese letters for typing a name.
- **The developers' hidden debug menus**, and the settings comments the game writes into the
  Windows registry (you only see those with a registry editor).

The Greek letters on some stone tablets stay Greek on purpose: they are passwords.

A Japanese font is still needed so that these remaining parts show correctly (see
[section 3](#japanese-locale-and-font)).

## 14. Command reference

`brandish4-en` with no command plays the game when it is installed; otherwise it asks for the disc
and installs it. `brandish4-en --help` and `brandish4-en COMMAND --help` show short help;
`brandish4-en --version` shows the version. With the Arch package, `man brandish4-en` shows the
manual page.

### install

```
brandish4-en install SOURCE [--dest DIR] [--prefix DIR] [--original-intro-speed]
                            [--no-wave] [--no-prefix] [--no-desktop] [--replace]
```

| Option | Meaning |
|---|---|
| `SOURCE` | your disc image (`.iso` or raw `.bin`) or a folder (mounted disc, copied disc, or a game folder installed from the disc) |
| `--dest DIR` | game folder (default `~/.local/share/brandish4-en/game`): new, empty, or made earlier by this program |
| `--prefix DIR` | Wine prefix (default `~/.local/share/brandish4-en/prefix`): new, empty, or made earlier by this program; another program's prefix is refused |
| `--original-intro-speed` | keep the original prologue typing speed (default: twice as fast for the longer English) |
| `--no-wave` | do not copy the CD music (about 360 MB); MIDI music still works |
| `--no-prefix` | do not make the Wine prefix now (the first `run` does it); Wine missing or too old is then only a warning |
| `--no-desktop` | no menu entry and icon |
| `--replace` | when already installed elsewhere: install here, then remove the old copy (saves backed up first) |

### run

```
brandish4-en run [--window | --fullscreen] [--filter nearest|linear|fsr|nis|pixel]
                 [--scale N] [--no-gamescope] [--safe] [--dry-run] [-- GAME ARGS]
```

| Option | Meaning |
|---|---|
| `--window` | play in a window |
| `--fullscreen` | full screen (the default with gamescope; without gamescope Wine changes the screen mode) |
| `--filter NAME` | gamescope scaler: `nearest` (default, sharp), `linear`, `fsr`, `nis`, `pixel` |
| `--scale N` | gamescope output = 640x480 times N (default: fit the screen) |
| `--no-gamescope` | plain Wine (640x480 window unless `--fullscreen`) |
| `--safe` | start the game with `/SAFE` (no music, no intro movie) |
| `--dry-run` | only print what would be started (works without Wine) |
| `-- GAME ARGS` | extra arguments for the game program |

### uninstall

```
brandish4-en uninstall [--purge] [--keep-prefix] [--yes]
```

| Option | Meaning |
|---|---|
| `--purge` | also delete the saves (no backup) |
| `--keep-prefix` | keep the Wine prefix |
| `--yes` | do not ask |

### doctor

```
brandish4-en doctor
```

Checks Python, Wine, gamescope, the locale, the Japanese font, the dialog tools and the install.

### Environment variables

| Variable | Effect |
|---|---|
| `XDG_DATA_HOME` | base of the default game folder, prefix, install record, menu entry and icons (default `~/.local/share`) |
| `XDG_STATE_HOME` | base of the log folder (default `~/.local/state`) |
| `BRANDISH4_EN_NO_GUI` | when set (for example `BRANDISH4_EN_NO_GUI=1`), never open dialogs, terminal windows or notifications |
| `WINEDEBUG` | Wine's debug output for the game (default: off) |

## 15. Credits, licences and takedown

**Licences**

- Installer, launcher and tools: GNU General Public License v3.0 or later (file `LICENSE`).
- English translation text: Creative Commons Attribution-NonCommercial 4.0 (file
  `LICENSE-TRANSLATION`).
- Brandish 4 itself - its text, graphics, music and program - belongs to Nihon Falcom Corporation
  and is not covered by these licences.

**Credits** (details in `CREDITS.md`)

- **Nihon Falcom** for Brandish 4. Please support Falcom's current games.
- Falcom's own English spellings from the Brandish 4 manual and the game always come first.
- **XSEED Games** for the English localization of *Brandish: The Dark Revenant*, followed where the
  same term appears in both games.
- **Gu4n** for the earlier partial English translation of Brandish 4
  (<https://gu4n.github.io/br4>), read for a few name spellings; no files were copied.
- **78514.com** (Brandish 4 maps) and **magami** (Brandish 4 walkthrough) as references for names,
  places and context; no text was copied.
- The English text was written by Claude, an AI model by Anthropic, under the owner's direction,
  line by line against a fixed glossary (no machine-translation engine), with automatic checks of
  every line. Corrections are welcome.

**How this stays legal (as far as a fan translation can)**

The project contains only its own work: the installer, tools for the game's file formats, and the
English text. The English is stored per line with a short fingerprint of the Japanese line it
replaces; the Japanese text itself is never stored, it comes from your disc at install time.

**Takedown:** if you hold rights to Brandish 4 and want this project taken down, say so on the
issue tracker (<https://github.com/eugenesflanagin-spec/brandish4-en/issues>) or write to
eflanagin@pm.me, and it will be removed.

## 16. Glossary

- **AppImage:** a single file that holds a whole Linux program. You make it executable and run it;
  nothing is installed into the system.
- **AntiMicroX:** a separate, free program that turns gamepad input into mouse and keyboard input.
- **Code page 932:** the Japanese character set of Windows. The game expects it; the Wine prefix is
  set to it.
- **Disc image:** a single file that holds a copy of a CD. `.iso` is the common kind; a raw `.bin`
  (with a `.cue` file next to it) is another.
- **FSR / NIS:** two smoothing upscalers (from AMD and NVIDIA) that gamescope offers.
- **FUSE:** a Linux feature that AppImages use to open themselves.
- **gamescope:** a small program that shows a game in its own window or full screen and scales it
  up.
- **Integer scaling:** making every game pixel exactly 2, 3 or 4 screen pixels wide, so the picture
  stays sharp.
- **Install record:** the file `~/.local/share/brandish4-en/install.json`. It remembers where the
  game folder and the prefix are and the fingerprint of every installed file.
- **Locale:** the language and region settings of a Linux system. The game is started with the
  Japanese one (`ja_JP.UTF-8`) when it is available.
- **Marker file:** a small hidden file (`.brandish4-en-game`, `.brandish4-en-prefix`) that shows a
  folder was made by this program, and for which folder.
- **MIDI / WAVE music:** the game has two kinds of music. MIDI music is built in; WAVE music is the
  CD-quality music from the disc's `WAVE` folder.
- **Pressing:** one particular release of a disc. Different pressings can hold slightly different
  files.
- **sha256 / fingerprint:** a short code calculated from a file or a line of text. The same input
  always gives the same code, so it shows whether two things are identical without storing them.
- **Terminal:** the text window where you type commands (Konsole, GNOME Terminal and others).
- **Wayland / X11 / XWayland:** the two systems Linux desktops use to draw windows. XWayland lets
  older X11 programs (like Wine) run on a Wayland desktop.
- **Wine:** a program that runs Windows programs on Linux.
- **Wine prefix:** a folder that acts as one private Windows installation for Wine. This program
  makes its own, so your other Windows programs are not affected.

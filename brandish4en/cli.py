# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""brandish4-en - install and play the Brandish 4 English fan translation on Linux.

  brandish4-en install SOURCE [--dest DIR] [--prefix DIR] [--original-intro-speed]
                              [--no-wave] [--no-prefix] [--no-desktop]
  brandish4-en run [--window | --fullscreen] [--filter nearest|linear|fsr|nis|pixel]
                   [--scale N] [--no-gamescope] [--safe] [--dry-run] [-- GAME ARGS]
  brandish4-en uninstall [--purge] [--keep-prefix] [--yes]
  brandish4-en doctor
  brandish4-en            (no command: play if installed, otherwise ask for the disc and install)

SOURCE = your Brandish 4 (Windows) disc image (.iso, or raw .bin) or a folder holding the disc
contents / an installed copy. Nothing is downloaded; the English is built from your own files.
"""
import argparse
import json
import os
import shutil
import sys
import time

from . import APP, VERSION, builder, data, ui, wine


# ------------------------------------------------------------------ XDG paths and state
def xdg(var, default):
    v = os.environ.get(var)
    return v if v and os.path.isabs(v) else os.path.expanduser(default)


DATA_HOME = xdg('XDG_DATA_HOME', '~/.local/share')
STATE_HOME = xdg('XDG_STATE_HOME', '~/.local/state')
BASE = os.path.join(DATA_HOME, APP)
STATE = os.path.join(BASE, 'install.json')
DESKTOP = os.path.join(DATA_HOME, 'applications', APP + '.desktop')
ICON_DIR = os.path.join(DATA_HOME, 'icons', 'hicolor')


def load_state():
    try:
        with open(STATE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save_state(st):
    os.makedirs(BASE, exist_ok=True)
    tmp = STATE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f, indent=1, sort_keys=True)
    os.replace(tmp, STATE)


def launcher_path():
    if os.environ.get('APPIMAGE'):
        return os.environ['APPIMAGE']
    return os.path.realpath(sys.argv[0])


def write_desktop(icons):
    paths = []
    for size, png in sorted(icons.items()):
        p = os.path.join(ICON_DIR, '%dx%d' % (size, size), 'apps', APP + '.png')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(png)
        paths.append(p)
    exe = launcher_path()
    q = '"%s"' % exe.replace('\\', '\\\\').replace('"', '\\"') if ' ' in exe else exe
    os.makedirs(os.path.dirname(DESKTOP), exist_ok=True)
    with open(DESKTOP, 'w', encoding='utf-8') as f:
        f.write('[Desktop Entry]\nType=Application\nName=Brandish 4 (English)\n'
                'GenericName=Action RPG\nComment=Brandish 4 with the English fan translation (Wine)\n'
                'Exec=%s run\nIcon=%s\nTerminal=false\nCategories=Game;RolePlaying;\n'
                'Keywords=Falcom;Brandish;RPG;\n'
                'Actions=Window;\n\n[Desktop Action Window]\nName=Play in a window\nExec=%s run --window\n'
                % (q, APP if paths else 'applications-games', q))
    return [DESKTOP] + paths


# ------------------------------------------------------------------ commands
def cmd_install(a):
    st = load_state()
    game_dir = os.path.abspath(os.path.expanduser(a.dest)) if a.dest else (
        st['game_dir'] if st else os.path.join(BASE, 'game'))
    prefix = os.path.abspath(os.path.expanduser(a.prefix)) if a.prefix else (
        st['prefix'] if st else os.path.join(BASE, 'prefix'))
    if os.path.isdir(game_dir) and os.listdir(game_dir) and \
            not os.path.exists(os.path.join(game_dir, builder.MARKER)):
        ui.error('%s is not empty and was not made by this installer - choose an empty folder '
                 '(your own game copies are never written to).' % game_dir)
        return 1
    if not a.no_prefix and not wine.which('wine'):
        ui.error('Wine was not found. Install Wine 9 or newer first (or use --no-prefix).')
        return 1
    src = os.path.abspath(os.path.expanduser(a.source))
    prog = ui.Progress('Installing Brandish 4 English %s ...' % VERSION)
    try:
        res = builder.install(src, game_dir, intro_speed=not a.original_intro_speed, wave=not a.no_wave, log=prog)
        st = {'version': VERSION, 'game_dir': game_dir, 'prefix': prefix, 'source': res['source_label'],
              'intro_speed': not a.original_intro_speed, 'installed': res['installed'],
              'files': res['files'], 'desktop': [], 'prefix_ready': False, 'font': None}
        save_state(st)                           # recorded before the slower steps, so uninstall sees it
        if not a.no_prefix:
            st['font'] = wine.setup_prefix(prefix, log=prog)
            st['prefix_ready'] = True
        st['desktop'] = [] if a.no_desktop else write_desktop(res['icons'])
        save_state(st)
        extra = st['desktop']
    except Exception as e:                       # noqa: BLE001 - reported to the player
        prog.close()
        ui.error('Install failed: %s' % e)
        return 1
    prog.close()
    msg = ['Brandish 4 English %s is installed.' % VERSION, '', 'Game folder: %s' % game_dir]
    if not a.no_prefix:
        msg.append('Wine prefix: %s' % prefix)
    if extra:
        msg.append('Menu entry: Brandish 4 (English)')
    msg += ['', 'Start a NEW GAME: character names come from the new-game templates.',
            'Play with: brandish4-en run']
    if res['warnings']:
        msg += [''] + ['Note: ' + w for w in res['warnings']]
    ui.info('\n'.join(msg))
    return 0


def cmd_run(a):
    st = load_state()
    if not st or not os.path.isfile(os.path.join(st['game_dir'], 'BR4_WIN.EXE')):
        ui.error('Brandish 4 English is not installed. Run: brandish4-en install /path/to/disc.iso')
        return 1
    if not st.get('prefix_ready') and not a.dry_run:
        wine.setup_prefix(st['prefix'])
        st['prefix_ready'] = True
        save_state(st)
    mode = 'window' if a.window else 'fullscreen' if a.fullscreen else 'auto'
    args = list(a.game_args or [])
    if args[:1] == ['--']:
        args = args[1:]
    if a.safe:
        args.append('/SAFE')
    if a.dry_run:
        return wine.run(st['game_dir'], st['prefix'], mode, a.filter, a.scale, not a.no_gamescope, args,
                        dry_run=True)
    logs = os.path.join(STATE_HOME, APP)
    os.makedirs(logs, exist_ok=True)
    log = os.path.join(logs, 'run-%s.log' % time.strftime('%Y%m%d-%H%M%S'))
    print('Starting Brandish 4 English (log: %s)' % log)
    return wine.run(st['game_dir'], st['prefix'], mode, a.filter, a.scale, not a.no_gamescope, args, log)


def _safe_rmtree(path, must_contain):
    if path and os.path.isdir(path) and os.path.exists(os.path.join(path, must_contain)):
        shutil.rmtree(path)
        return True
    return False


def cmd_uninstall(a):
    st = load_state()
    if not st:
        ui.error('Nothing to uninstall (no install record in %s).' % STATE)
        return 1
    if not a.yes and not ui.question('Remove Brandish 4 English from %s%s?' % (
            st['game_dir'], '' if a.keep_prefix else ' and its Wine prefix')):
        return 1
    g = st['game_dir']
    if not a.purge:
        has = [d for d in ('save', 'clear') if os.path.isdir(os.path.join(g, d)) and os.listdir(os.path.join(g, d))]
        if has:
            bak = os.path.join(BASE, 'saves-backup-' + time.strftime('%Y%m%d-%H%M%S'))
            for d in has:
                shutil.copytree(os.path.join(g, d), os.path.join(bak, d))
            print('Saves kept in %s' % bak)
    _safe_rmtree(g, builder.MARKER)
    if not a.keep_prefix:
        _safe_rmtree(st['prefix'], wine.MARKER)
    for p in st.get('desktop', []):
        if os.path.isfile(p):
            os.remove(p)
    os.remove(STATE)
    print('Brandish 4 English removed.')
    return 0


def cmd_doctor(a):
    ok = True

    def line(state, what, detail=''):
        print('%-5s %-26s %s' % (state, what, detail))
    line('OK', 'Python', sys.version.split()[0])
    txt, ver = wine.wine_version()
    if not txt:
        line('FAIL', 'Wine', 'not found - install Wine 9 or newer'); ok = False
    elif ver and ver < (9, 0):
        line('FAIL', 'Wine', '%s - version 9 or newer is needed' % txt); ok = False
    else:
        line('OK', 'Wine', txt)
    line('OK' if wine.which('gamescope') else 'info', 'gamescope',
         'found (sharp integer scaling)' if wine.which('gamescope') else 'not found - plays in a 640x480 window')
    if wine.has_ja_locale():
        line('OK', 'ja_JP.UTF-8 locale', 'installed')
    else:
        line('WARN', 'ja_JP.UTF-8 locale', 'missing - enable it (Arch: /etc/locale.gen + locale-gen; '
             'Debian/Ubuntu: dpkg-reconfigure locales; Fedora: glibc-langpack-ja)')
    f = wine.pick_font()
    line('OK' if f else 'WARN', 'Japanese font', f or 'none - install Noto Sans CJK JP or IPAGothic '
         '(menus that are still Japanese would show boxes)')
    t = ui.tool() or ('zenity' if wine.which('zenity') else 'kdialog' if wine.which('kdialog') else None)
    line('OK' if t else 'info', 'dialogs', t or 'none (terminal prompts only)')
    line('info', 'English data', data.release_info().splitlines()[0] if data.release_info() else VERSION)
    st = load_state()
    if not st:
        line('info', 'install', 'not installed')
    else:
        bad = builder.verify(st['game_dir'], st['files'])
        line('OK' if not bad else 'FAIL', 'install', '%s (%d files %s)' % (
            st['game_dir'], len(st['files']), 'verified' if not bad else 'PROBLEMS: ' + '; '.join(bad[:3])))
        ok = ok and not bad
        line('OK' if os.path.exists(os.path.join(st['prefix'], wine.MARKER)) else 'info', 'Wine prefix', st['prefix'])
    return 0 if ok else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog=APP, description='Brandish 4 English %s - installer and launcher' % VERSION,
                                 epilog='Brandish 4 is (C) Nihon Falcom. This is an unofficial fan translation.')
    ap.add_argument('--version', action='version', version='%s %s' % (APP, VERSION))
    sub = ap.add_subparsers(dest='cmd')
    p = sub.add_parser('install', help='build the English game from your disc image or folder')
    p.add_argument('source', help='Brandish 4 disc image (.iso/.bin) or folder')
    p.add_argument('--dest', help='game folder (default: %s)' % os.path.join(BASE, 'game'))
    p.add_argument('--prefix', help='Wine prefix (default: %s)' % os.path.join(BASE, 'prefix'))
    p.add_argument('--original-intro-speed', action='store_true',
                   help='keep the original prologue typing speed (default: 2x faster for the longer English)')
    p.add_argument('--no-wave', action='store_true',
                   help='do not copy the CD music (WAVE folder, about 360 MB); the default MIDI music still works')
    p.add_argument('--no-prefix', action='store_true', help='do not create the Wine prefix now (done on first run)')
    p.add_argument('--no-desktop', action='store_true', help='no menu entry / icon')
    p = sub.add_parser('run', help='play')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--window', action='store_true', help='play in a window')
    g.add_argument('--fullscreen', action='store_true', help='full screen (default with gamescope)')
    p.add_argument('--filter', default='nearest', choices=['nearest', 'linear', 'fsr', 'nis', 'pixel'],
                   help='gamescope upscaler (default nearest = sharp pixels)')
    p.add_argument('--scale', type=int, default=0, help='gamescope output = 640x480 times N (default: fit the screen)')
    p.add_argument('--no-gamescope', action='store_true', help='plain Wine (640x480 window unless --fullscreen)')
    p.add_argument('--safe', action='store_true', help='start the game with /SAFE (no music, no intro movie)')
    p.add_argument('--dry-run', action='store_true', help='only print what would be started')
    p.add_argument('game_args', nargs=argparse.REMAINDER, help='extra arguments for BR4_WIN.EXE after --')
    p = sub.add_parser('uninstall', help='remove the game files, prefix and menu entry (saves are backed up)')
    p.add_argument('--purge', action='store_true', help='also delete the saves')
    p.add_argument('--keep-prefix', action='store_true', help='keep the Wine prefix')
    p.add_argument('--yes', action='store_true', help='do not ask')
    sub.add_parser('doctor', help='check Wine, gamescope, locale, fonts and the install')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'install':
            return cmd_install(a)
        if a.cmd == 'run':
            return cmd_run(a)
        if a.cmd == 'uninstall':
            return cmd_uninstall(a)
        if a.cmd == 'doctor':
            return cmd_doctor(a)
        # no command: play when installed, else ask for the disc
        if load_state():
            return cmd_run(ap.parse_args(['run']))
        src = ui.choose_source()
        if not src:
            ap.print_help()
            return 1
        return cmd_install(ap.parse_args(['install', src]))
    except KeyboardInterrupt:
        return 130
    except Exception as e:                       # noqa: BLE001
        ui.error(str(e))
        return 1

# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""brandish4-en - install and play the Brandish 4 English fan translation on Linux.

  brandish4-en install SOURCE [--dest DIR] [--prefix DIR] [--original-intro-speed]
                              [--no-wave] [--no-prefix] [--no-desktop] [--replace]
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

from . import APP, VERSION, builder, data, owned, ui, wine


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
DEFAULT_GAME = os.path.join(BASE, 'game')
DEFAULT_PREFIX = os.path.join(BASE, 'prefix')
ui.LOG_FILE = os.path.join(STATE_HOME, APP, 'messages.log')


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
    """the program to put into the menu entry: the AppImage file when running from one, else this
    launcher. $APPIMAGE is trusted only when this code really runs from the AppImage's $APPDIR."""
    me = os.path.realpath(sys.argv[0])
    appimage, appdir = os.environ.get('APPIMAGE'), os.environ.get('APPDIR')
    if appimage and appdir and os.path.isabs(appimage) and os.path.isfile(appimage) and \
            any(owned.inside(p, appdir) for p in (me, os.path.realpath(__file__))):
        return appimage
    return me


_EXEC_RESERVED = set(' \t\n"\'\\><~|&;$*?#()`')


def desktop_exec_arg(arg):
    """one Exec= argument written per the Desktop Entry spec: quoted when it holds a reserved
    character (with ", `, $ and \\ backslash-escaped inside the quotes), % doubled, and then the
    general string escaping (so a literal backslash in a quoted argument becomes four)"""
    if not arg or any(c in _EXEC_RESERVED for c in arg):
        arg = '"' + ''.join('\\' + c if c in '"`$\\' else c for c in arg) + '"'
    arg = arg.replace('%', '%%')
    return arg.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r')


def write_desktop(icons):
    paths = []
    for size, png in sorted(icons.items()):
        p = os.path.join(ICON_DIR, '%dx%d' % (size, size), 'apps', APP + '.png')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(png)
        paths.append(p)
    q = desktop_exec_arg(launcher_path())
    os.makedirs(os.path.dirname(DESKTOP), exist_ok=True)
    with open(DESKTOP, 'w', encoding='utf-8') as f:
        f.write('[Desktop Entry]\nType=Application\nName=Brandish 4 (English)\n'
                'GenericName=Action RPG\nComment=Brandish 4 with the English fan translation (Wine)\n'
                'Exec=%s run\nIcon=%s\nTerminal=false\nCategories=Game;RolePlaying;\n'
                'Keywords=Falcom;Brandish;RPG;\n'
                'Actions=Window;\n\n[Desktop Action Window]\nName=Play in a window\nExec=%s run --window\n'
                % (q, APP if paths else 'applications-games', q))
    return [DESKTOP] + paths


# ------------------------------------------------------------------ owned folders
def check_paths(game_dir, prefix):
    """-> None or why this game folder / prefix pair is refused (one or two sentences)"""
    for what, p, default in (('game folder', game_dir, DEFAULT_GAME), ('Wine prefix', prefix, DEFAULT_PREFIX)):
        if owned.same(p, BASE) or owned.inside(BASE, p):
            return ('The %s %s would hold the data folder of this program, %s (install record, '
                    'save backups).' % (what, p, BASE))
        if owned.inside(p, BASE) and not owned.same(p, default):
            return ('The %s %s is inside the data folder of this program, %s, where only the '
                    'default %s is allowed.' % (what, p, BASE, default))
    if owned.overlap(game_dir, prefix):
        return ('The game folder (%s) and the Wine prefix (%s) must be two separate folders, '
                'neither inside the other.' % (game_dir, prefix))
    return None


def backup_saves(g):
    """copy save/ and clear/ out of the game folder -> backup folder or None"""
    has = [d for d in ('save', 'clear') if os.path.isdir(os.path.join(g, d)) and os.listdir(os.path.join(g, d))]
    if not has:
        return None
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(BASE, 'saves-backup-' + stamp)
    if owned.overlap(bak, g):                    # a record from before the folder checks
        bak = os.path.join(os.path.dirname(owned.real(g)), APP + '-saves-backup-' + stamp)
    for d in has:
        shutil.copytree(os.path.join(g, d), os.path.join(bak, d))
    return bak


def record_problem(g, p):
    """-> None, or why the folders of an install record (from an early test build) are not used"""
    why = check_paths(g, p)
    if why:
        return ('The install record %s was written by an early test build and names folders that '
                'this version never uses or removes: %s Remove the old install yourself if you are '
                'sure, then delete %s to forget it.' % (STATE, why, STATE))
    return None


# Markers of the early test builds have no recorded path (see owned.py). They are trusted only in
# the default folders inside the data folder, and one without a recorded origin (the very first
# build, which also marked prefixes it did not create) only in the default prefix.
def game_old_ok(g):
    return owned.same(g, DEFAULT_GAME)


def prefix_old_ok(p):
    return owned.same(p, DEFAULT_PREFIX)


def game_check(g):
    return owned.check(g, builder.MARKER, game_old_ok(g))


def prefix_check(p):
    return owned.check(p, wine.MARKER, prefix_old_ok(p), prefix_old_ok(p))


def plan_game(g):
    return owned.plan_remove(g, builder.MARKER, game_old_ok(g))


def plan_prefix(p):
    return owned.plan_remove(p, wine.MARKER, prefix_old_ok(p), prefix_old_ok(p))


RESULT_TEXT = {'removed': 'Removed the %s %s.',
               'emptied': 'Emptied the %s %s (the folder existed before the install, so it stays).',
               'gone': 'The %s %s was already gone.',
               'not-ours': 'Left the %s %s alone: it was not made by this installer.'}


def remove_game(g, purge):
    """-> list of report lines (saves are backed up first unless purge)"""
    lines = []
    if plan_game(g) in ('remove', 'empty') and not purge:
        bak = backup_saves(g)
        if bak:
            lines.append('Saves kept in %s' % bak)
    lines.append(RESULT_TEXT[owned.remove(g, builder.MARKER, game_old_ok(g))] % ('game folder', g))
    return lines


def remove_prefix(p):
    r = owned.remove(p, wine.MARKER, prefix_old_ok(p), prefix_old_ok(p))
    return [RESULT_TEXT[r] % ('Wine prefix', p)]


# ------------------------------------------------------------------ commands
def cmd_install(a):
    old = load_state()
    game_dir = os.path.abspath(os.path.expanduser(a.dest)) if a.dest else (
        old['game_dir'] if old else DEFAULT_GAME)
    prefix = os.path.abspath(os.path.expanduser(a.prefix)) if a.prefix else (
        old['prefix'] if old else DEFAULT_PREFIX)
    # --- folder and Wine checks come before anything is written
    why = check_paths(game_dir, prefix)
    if why:
        ui.error(why + ' Choose another folder.')
        return 1
    replacing = bool(old) and not (owned.same(old['game_dir'], game_dir) and owned.same(old['prefix'], prefix))
    unfinished = replacing and plan_game(old['game_dir']) in ('remove', 'empty') and \
        builder.install_state(old['game_dir']) == 'installing'
    if unfinished and not a.replace:
        ui.error('The last install into %s did not finish. To finish it, run the install again without '
                 '--dest and --prefix. To remove it, run brandish4-en uninstall. To install here instead '
                 'and remove it, add --replace.' % old['game_dir'])
        return 1
    if replacing and not a.replace:
        ui.error('Brandish 4 English is already installed (game folder %s, Wine prefix %s).\n'
                 'To reinstall it there, leave out --dest and --prefix. To install it here instead '
                 'and remove the old copy (saves are backed up first), add --replace. Or run '
                 'brandish4-en uninstall first.' % (old['game_dir'], old['prefix']))
        return 1
    if replacing and any(owned.overlap(o, n) and not owned.same(o, n) for o in (old['game_dir'], old['prefix'])
                         for n in (game_dir, prefix)):
        ui.error('The new folders must not be inside the old ones (or the other way round), because '
                 '--replace removes the old copy: old %s and %s, new %s and %s.'
                 % (old['game_dir'], old['prefix'], game_dir, prefix))
        return 1
    why = replacing and record_problem(old['game_dir'], old['prefix'])
    if why:
        ui.error('--replace cannot remove the old copy. ' + why)
        return 1
    s, why = game_check(game_dir)
    if s == 'foreign':
        ui.error('%s Choose a new or empty folder (your own game copies are never written to).' % why)
        return 1
    why = wine.prefix_problem(prefix, prefix_old_ok(prefix))
    if why:
        ui.error(why)
        return 1
    notes = []
    if not wine.which('wine'):
        if not a.no_prefix:
            ui.error('Wine was not found. Install Wine 9 or newer first (or use --no-prefix to install '
                     'only the game files now).')
            return 1
        notes.append('Wine was not found - install Wine 9 or newer before playing.')
    else:
        txt, ver = wine.wine_version()
        if ver and ver < (9, 0):
            if not a.no_prefix:
                ui.error('%s is too old: Wine 9 or newer is needed (or use --no-prefix to install only '
                         'the game files now).' % txt)
                return 1
            notes.append('%s is too old - install Wine 9 or newer before playing.' % txt)
        elif not ver:
            notes.append('could not read the Wine version (%s) - Wine 9 or newer is needed.'
                         % (txt or 'wine --version failed'))
    for n in notes:
        print('warning: ' + n, file=sys.stderr)
    if builder.install_state(game_dir) == 'installing':
        print('Finishing the interrupted install in %s' % game_dir)
    src = os.path.abspath(os.path.expanduser(a.source))
    early = []

    def early_record():
        # first install: record the folder before the first file moves in, so that uninstall and
        # a retry (also one without --dest) know it even when the install is killed
        if old is None and load_state() is None:
            save_state({'version': VERSION, 'game_dir': game_dir, 'prefix': prefix, 'source': None,
                        'state': 'installing', 'intro_speed': not a.original_intro_speed,
                        'installed': None, 'files': {}, 'desktop': [], 'prefix_ready': False, 'font': None})
            early.append(True)
    prog = ui.Progress('Installing Brandish 4 English %s ...' % VERSION)
    try:
        res = builder.install(src, game_dir, intro_speed=not a.original_intro_speed, wave=not a.no_wave, log=prog,
                              old_ok=game_old_ok(game_dir), before_move=early_record)
        st = {'version': VERSION, 'game_dir': game_dir, 'prefix': prefix, 'source': res['source_label'],
              'intro_speed': not a.original_intro_speed, 'installed': res['installed'],
              'files': res['files'], 'desktop': [], 'prefix_ready': False, 'font': None}
        save_state(st)                           # recorded before the slower steps, so uninstall sees it
        if replacing:                            # --replace: the new record is in place, drop the old copy
            if not owned.same(old['game_dir'], game_dir):
                notes += ['Old copy: ' + ln for ln in remove_game(old['game_dir'], purge=False)]
            if not owned.same(old['prefix'], prefix):
                notes += ['Old copy: ' + ln for ln in remove_prefix(old['prefix'])]
        if not a.no_prefix:
            st['font'] = wine.setup_prefix(prefix, log=prog, old_ok=prefix_old_ok(prefix))
            st['prefix_ready'] = True
        st['desktop'] = [] if a.no_desktop else write_desktop(res['icons'])
        save_state(st)
        extra = st['desktop']
    except Exception as e:                       # noqa: BLE001 - reported to the player
        prog.close()
        if early and not os.path.lexists(game_dir) and load_state() and load_state().get('state') == 'installing':
            os.remove(STATE)                     # the folder was taken back: nothing to remember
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
    if res['warnings'] or notes:
        msg += [''] + ['Note: ' + w for w in res['warnings'] + notes]
    ui.info('\n'.join(msg))
    return 0


def cmd_run(a):
    st = load_state()
    if not st or not os.path.isfile(os.path.join(st['game_dir'], 'BR4_WIN.EXE')):
        ui.error('Brandish 4 English is not installed. Run: brandish4-en install /path/to/disc.iso')
        return 1
    g, p = st['game_dir'], st['prefix']
    why = record_problem(g, p)
    if why:
        ui.error('Not starting the game. ' + why)
        return 1
    s, why = game_check(g)
    if s != 'ours':
        ui.error('Not starting the game: %s Delete the install record %s to forget this install, then '
                 'install again.' % (why or 'the game folder %s has no installer marker.' % g, STATE))
        return 1
    if builder.install_state(g) == 'installing':
        ui.error('The last install into %s did not finish. Run brandish4-en install again with the '
                 'same disc to finish it.' % g)
        return 1
    # the prefix is checked on every start: the record can be old, and the prefix may have been
    # deleted or replaced since the install
    old_ok = prefix_old_ok(p)
    why = wine.prefix_problem(p, old_ok)
    if why:
        ui.error('Not starting the game: ' + why)
        return 1
    if not wine.prefix_ready(p, old_ok):
        if a.dry_run:
            print('(the Wine prefix %s is set up before the first real start)' % p)
        else:                                    # missing, empty or set-up interrupted: (re)make it
            st['font'] = wine.setup_prefix(p, old_ok=old_ok)
            st['prefix_ready'] = True
            save_state(st)
    mode = 'window' if a.window else 'fullscreen' if a.fullscreen else 'auto'
    args = list(a.game_args or [])
    if args[:1] == ['--']:
        args = args[1:]
    if a.safe:
        args.append('/SAFE')
    if a.dry_run:
        return wine.run(g, p, mode, a.filter, a.scale, not a.no_gamescope, args, dry_run=True, old_ok=old_ok)
    logs = os.path.join(STATE_HOME, APP)
    os.makedirs(logs, exist_ok=True)
    log = os.path.join(logs, 'run-%s.log' % time.strftime('%Y%m%d-%H%M%S'))
    print('Starting Brandish 4 English (log: %s)' % log)
    return wine.run(g, p, mode, a.filter, a.scale, not a.no_gamescope, args, log, old_ok=old_ok)


def cmd_uninstall(a):
    st = load_state()
    if not st:
        ui.error('Nothing to uninstall (no install record in %s).' % STATE)
        return 1
    g, p = st['game_dir'], st['prefix']
    why = record_problem(g, p)
    if why:
        ui.error('Nothing was removed. ' + why)
        return 1
    # refuse up front, so that nothing is removed when a part cannot be
    blockers = []
    if plan_game(g) == 'not-ours':
        blockers.append(game_check(g)[1] or 'The game folder %s has an unknown marker.' % g)
    if not a.keep_prefix and plan_prefix(p) == 'not-ours':
        blockers.append(prefix_check(p)[1] or 'The Wine prefix %s has an unknown marker.' % p)
    if blockers:
        ui.error('Nothing was removed: %s Folders not made by this installer (or whose marker file '
                 'was deleted, or copied in from another folder) are left alone. Remove them yourself '
                 'if you are sure (or use --keep-prefix to keep the prefix), then delete %s to forget '
                 'the install.' % (' '.join(blockers), STATE))
        return 1
    if not a.yes and not ui.question('Remove Brandish 4 English from %s%s?' % (
            g, '' if a.keep_prefix else ' and its Wine prefix')):
        return 1
    lines = remove_game(g, a.purge)
    lines += ['Kept the Wine prefix %s.' % p] if a.keep_prefix else remove_prefix(p)
    n = 0
    for f in st.get('desktop', []):
        if os.path.isfile(f):
            os.remove(f)
            n += 1
    if n:
        lines.append('Removed the menu entry and icons (%d files).' % n)
    if any(ln.startswith('Left the') for ln in lines):     # changed since the check above
        lines.append('The install record %s is kept.' % STATE)
        ui.error('\n'.join(lines))
        return 1
    os.remove(STATE)
    lines.append('Brandish 4 English is uninstalled.')
    print('\n'.join(lines))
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
        g, p = st['game_dir'], st['prefix']
        why = record_problem(g, p)
        if why:
            line('FAIL', 'install record', why); ok = False
        bad = builder.verify(g, st['files'])
        gst, why = game_check(g)
        if gst != 'ours':
            bad.insert(0, why or 'no installer marker')
        line('OK' if not bad else 'FAIL', 'install', '%s (%d files %s)' % (
            g, len(st['files']), 'verified' if not bad else 'PROBLEMS: ' + '; '.join(bad[:3])))
        ok = ok and not bad
        why = wine.prefix_problem(p, prefix_old_ok(p))
        if why:
            line('FAIL', 'Wine prefix', why + ' The game is not started with it.'); ok = False
        elif wine.prefix_ready(p, prefix_old_ok(p)):
            line('OK', 'Wine prefix', p)
        else:
            line('info', 'Wine prefix', p + ' (set up on the next run)')
    return 0 if ok else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog=APP, description='Brandish 4 English %s - installer and launcher' % VERSION,
                                 epilog='Brandish 4 is (C) Nihon Falcom. This is an unofficial fan translation.')
    ap.add_argument('--version', action='version', version='%s %s' % (APP, VERSION))
    sub = ap.add_subparsers(dest='cmd')
    p = sub.add_parser('install', help='build the English game from your disc image or folder')
    p.add_argument('source', help='Brandish 4 disc image (.iso/.bin) or folder')
    p.add_argument('--dest', metavar='DIR', help='game folder: new, empty or made by this installer (default: %s)'
                   % DEFAULT_GAME)
    p.add_argument('--prefix', metavar='DIR', help='Wine prefix: new, empty or made by this installer; the prefix of '
                   'another program is refused (default: %s)' % DEFAULT_PREFIX)
    p.add_argument('--original-intro-speed', action='store_true',
                   help='keep the original prologue typing speed (default: 2x faster for the longer English)')
    p.add_argument('--no-wave', action='store_true',
                   help='do not copy the CD music (WAVE folder, about 360 MB); the default MIDI music still works')
    p.add_argument('--no-prefix', action='store_true', help='do not create the Wine prefix now (done on first run)')
    p.add_argument('--no-desktop', action='store_true', help='no menu entry / icon')
    p.add_argument('--replace', action='store_true',
                   help='when it is already installed elsewhere: install here and remove the old copy '
                        '(saves are backed up first)')
    p = sub.add_parser('run', help='play')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--window', action='store_true', help='play in a window')
    g.add_argument('--fullscreen', action='store_true', help='full screen (default with gamescope)')
    p.add_argument('--filter', default='nearest', choices=['nearest', 'linear', 'fsr', 'nis', 'pixel'],
                   help='gamescope upscaler (default nearest = sharp pixels)')
    p.add_argument('--scale', type=int, default=0, metavar='N', help='gamescope output = 640x480 times N (default: fit the screen)')
    p.add_argument('--no-gamescope', action='store_true', help='plain Wine (640x480 window unless --fullscreen)')
    p.add_argument('--safe', action='store_true', help='start the game with /SAFE (no music, no intro movie)')
    p.add_argument('--dry-run', action='store_true', help='only print what would be started (works without Wine)')
    p.add_argument('game_args', nargs=argparse.REMAINDER, help='extra arguments for BR4_WIN.EXE after --')
    p = sub.add_parser('uninstall', help='remove the game folder, prefix and menu entry (only folders this installer '
                       'made, with everything in them; saves are backed up)')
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
        # no command: play when installed, else ask for the disc (an unfinished install is
        # finished in the folder its record names)
        st = load_state()
        if st and st.get('state') != 'installing':
            return cmd_run(ap.parse_args(['run']))
        src = ui.choose_source()
        if not src:
            if ui.headless():                    # menu start without zenity/kdialog
                if ui.open_in_terminal([launcher_path()]):
                    return 0
                ui.error('Brandish 4 English is not installed yet. Open a terminal and run:\n'
                         '  brandish4-en install /path/to/your/brandish4.iso')
                return 1
            ap.print_help()
            return 1
        return cmd_install(ap.parse_args(['install', src]))
    except KeyboardInterrupt:
        return 130
    except Exception as e:                       # noqa: BLE001
        ui.error(str(e))
        return 1

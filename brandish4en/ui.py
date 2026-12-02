# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Small dialogs: zenity or kdialog when there is a desktop and no terminal, else plain prompts.

Started from the applications menu without zenity or kdialog, nothing would see the program's
output. Then (see headless()): the no-command start opens itself in a terminal emulator when one is
found; messages go to a desktop notification (notify-send) when available, and are always
appended to LOG_FILE (set by cli: $XDG_STATE_HOME/brandish4-en/messages.log).
BRANDISH4_EN_NO_GUI=1 turns all of this off (plain terminal output only).
"""
import os
import shutil
import subprocess
import sys
import time

LOG_FILE = None
IN_TERMINAL = 'BRANDISH4_EN_IN_TERMINAL'      # set for the copy started in a terminal (no loops)
# terminal emulators and the option that starts a command in them (argv form)
TERMINALS = [('xdg-terminal-exec', []), ('x-terminal-emulator', ['-e']), ('konsole', ['-e']),
             ('gnome-terminal', ['--']), ('ptyxis', ['--']), ('kgx', ['--']), ('xfce4-terminal', ['-x']),
             ('mate-terminal', ['-x']), ('terminator', ['-x']), ('kitty', []), ('alacritty', ['-e']),
             ('foot', []), ('wezterm', ['start', '--']), ('xterm', ['-e'])]


def _desktop():
    return bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'))


def tool():
    """'zenity' | 'kdialog' | None (None = use the terminal)"""
    if os.environ.get('BRANDISH4_EN_NO_GUI') or sys.stdin.isatty() or not _desktop():
        return None
    for t in ('zenity', 'kdialog'):
        if shutil.which(t):
            return t
    return None


def headless():
    """started from a desktop menu with no terminal and no dialog tool: output would be lost"""
    return (not os.environ.get('BRANDISH4_EN_NO_GUI') and not sys.stdin.isatty() and _desktop()
            and tool() is None)


def _log(kind, msg):
    """append a message to LOG_FILE -> path or None"""
    if not LOG_FILE:
        return None
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write('%s %s: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), kind, msg.replace('\n', '\n    ')))
        return LOG_FILE
    except OSError:
        return None


def _notify(kind, msg, title):
    """no dialog tool and no terminal: desktop notification + message log"""
    where = _log(kind, msg)
    if shutil.which('notify-send'):
        body = msg + ('\n\n(also written to %s)' % where if where else '')
        subprocess.run(['notify-send', '--app-name', title, '--icon', 'brandish4-en',
                        '--urgency', 'critical' if kind == 'error' else 'normal', title, body],
                       check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def info(msg, title='Brandish 4 English'):
    t = tool()
    if t == 'zenity':
        subprocess.run(['zenity', '--info', '--no-markup', '--title', title, '--text', msg], check=False)
    elif t == 'kdialog':
        subprocess.run(['kdialog', '--title', title, '--msgbox', msg], check=False)
    else:
        if headless():
            _notify('info', msg, title)
        print(msg)


def error(msg, title='Brandish 4 English'):
    t = tool()
    if t == 'zenity':
        subprocess.run(['zenity', '--error', '--no-markup', '--title', title, '--text', msg], check=False)
    elif t == 'kdialog':
        subprocess.run(['kdialog', '--title', title, '--error', msg], check=False)
    elif headless():
        _notify('error', msg, title)
    print('error: ' + msg, file=sys.stderr)


def terminal_command(cmd):
    """-> argv that runs cmd (a list) in a terminal emulator and keeps the window open, or None"""
    for name, opt in TERMINALS:
        if shutil.which(name):
            hold = ['sh', '-c', '"$@"; rc=$?; printf "\\nPress Enter to close this window. "; read _; '
                    'exit $rc', 'brandish4-en'] + list(cmd)
            return [name] + opt + hold
    return None


def open_in_terminal(cmd):
    """start cmd in a terminal emulator (once: not from a copy already started that way) -> bool"""
    if os.environ.get(IN_TERMINAL) or not headless():
        return False
    argv = terminal_command(cmd)
    if not argv:
        return False
    env = dict(os.environ)
    env[IN_TERMINAL] = '1'
    try:
        subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    return True


def question(msg, title='Brandish 4 English'):
    t = tool()
    if t == 'zenity':
        return subprocess.run(['zenity', '--question', '--no-markup', '--title', title, '--text', msg]).returncode == 0
    if t == 'kdialog':
        return subprocess.run(['kdialog', '--title', title, '--yesno', msg]).returncode == 0
    if not sys.stdin.isatty():
        return False
    return input(msg + ' [y/N] ').strip().lower() in ('y', 'yes')


def choose_source():
    """ask for the disc image or folder -> path or None"""
    t = tool()
    title = 'Brandish 4 English - choose your Brandish 4 disc image (.iso) or game folder'
    if t == 'zenity':
        r = subprocess.run(['zenity', '--file-selection', '--title', title,
                            '--file-filter=Disc images | *.iso *.ISO *.bin *.BIN',
                            '--file-filter=All files | *'], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
        r = subprocess.run(['zenity', '--file-selection', '--directory', '--title',
                            'Or choose a folder (mounted disc or installed game)'], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    if t == 'kdialog':
        r = subprocess.run(['kdialog', '--title', title, '--getopenfilename', os.path.expanduser('~'),
                            'Disc images (*.iso *.ISO *.bin *.BIN)|All files (*)'], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    if not sys.stdin.isatty():
        return None
    p = input('Path to your Brandish 4 disc image (.iso) or game folder: ').strip()
    return os.path.expanduser(p.strip('\'"')) or None


class Progress:
    """pulsating progress window while a long step runs (zenity only); also echoes to stdout"""

    def __init__(self, text):
        self.p = None
        if tool() == 'zenity':
            self.p = subprocess.Popen(['zenity', '--progress', '--pulsate', '--auto-close', '--no-cancel',
                                       '--title', 'Brandish 4 English', '--text', text],
                                      stdin=subprocess.PIPE, text=True)
        print(text)

    def __call__(self, msg):
        print(msg)
        if self.p and self.p.poll() is None:
            try:
                self.p.stdin.write('# %s\n' % msg.strip()[:120]); self.p.stdin.flush()
            except OSError:
                pass

    def close(self):
        if self.p:
            try:
                self.p.stdin.write('100\n'); self.p.stdin.close()
            except OSError:
                pass
            self.p.wait()

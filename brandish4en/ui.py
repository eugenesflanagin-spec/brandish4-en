# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Small dialogs: zenity or kdialog when there is a desktop and no terminal, else plain prompts."""
import os
import shutil
import subprocess
import sys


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


def info(msg, title='Brandish 4 English'):
    t = tool()
    if t == 'zenity':
        subprocess.run(['zenity', '--info', '--no-markup', '--title', title, '--text', msg], check=False)
    elif t == 'kdialog':
        subprocess.run(['kdialog', '--title', title, '--msgbox', msg], check=False)
    else:
        print(msg)


def error(msg, title='Brandish 4 English'):
    t = tool()
    if t == 'zenity':
        subprocess.run(['zenity', '--error', '--no-markup', '--title', title, '--text', msg], check=False)
    elif t == 'kdialog':
        subprocess.run(['kdialog', '--title', title, '--error', msg], check=False)
    print('error: ' + msg, file=sys.stderr)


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

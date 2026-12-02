# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Wine prefix and game start-up. Uses the system Wine (no Wine is bundled).

The game is a 1998 Japanese Windows program: it wants the Japanese code page (932) and asks GDI for
the font "MS Gothic" (Japanese name) for full-width characters. The prefix gets:
  * LANG/LC_ALL=ja_JP.UTF-8 at run time + ACP/OEMCP 932 in the registry
  * FontSubstitutes: MS Gothic & co. -> a Japanese font found with fontconfig
  * wineusb.sys disabled (it can stall start-up), no Mono/Gecko, no menu entries from Wine
English text is drawn with the game's own built-in 8x16 font, so it does not need any font.

Only a prefix this installer made (new, empty, or carrying its marker) is set up, changed or
started; the prefix of another program is refused before anything in it is touched (see owned.py).
"""
import os
import re
import shutil
import subprocess
import tempfile

from . import owned

OVERRIDES = 'mscoree=;mshtml=;winemenubuilder.exe=d;wineusb.sys=d'
MARKER = '.brandish4-en-prefix'
MARKER_TITLE = 'Wine prefix created by brandish4-en'
JA_LOCALE = 'ja_JP.UTF-8'

# monospaced first: the game draws every full-width glyph into a fixed 16x16 cell
FONT_PREFERENCE = ['IPAGothic', 'Noto Sans Mono CJK JP', 'VL Gothic', 'TakaoGothic', 'Takao Gothic',
                   'IPAexGothic', 'Noto Sans CJK JP', 'Source Han Sans JP', 'Source Han Sans',
                   'Sarasa Mono J', 'M+ 1m', 'Droid Sans Japanese', 'Noto Sans JP']
# Windows font names the game (and Wine dialogs) may ask for: MS Gothic, MS Mincho, MS PGothic,
# MS PMincho, MS UI Gothic, in Japanese and English spelling
_MS = '\uff2d\uff33 '
SUBST_NAMES = [_MS + '\u30b4\u30b7\u30c3\u30af', 'MS Gothic', _MS + '\u660e\u671d', 'MS Mincho',
               _MS + '\uff30\u30b4\u30b7\u30c3\u30af', 'MS PGothic', _MS + '\uff30\u660e\u671d',
               'MS PMincho', 'MS UI Gothic']


def which(name):
    return shutil.which(name)


def wine_version(wine='wine'):
    """-> (text, (major, minor)) or (None, None)"""
    if not which(wine):
        return None, None
    try:
        out = subprocess.run([wine, '--version'], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None, None
    m = re.search(r'(\d+)\.(\d+)', out)
    return out, ((int(m.group(1)), int(m.group(2))) if m else None)


def has_ja_locale():
    try:
        out = subprocess.run(['locale', '-a'], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(re.fullmatch(r'ja_JP\.utf-?8', l.strip(), re.I) for l in out.splitlines())


def japanese_fonts():
    """-> list of family names (first alias) that cover Japanese, via fontconfig"""
    if not which('fc-list'):
        return []
    try:
        out = subprocess.run(['fc-list', ':lang=ja', 'family'], capture_output=True, text=True,
                             timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    fams = []
    for ln in out.splitlines():
        aliases = [a.strip() for a in ln.split(',') if a.strip()]
        if aliases:
            fams.append(aliases)
    return fams


def pick_font():
    fams = japanese_fonts()
    names = {a.lower(): al[0] for al in fams for a in al}
    for want in FONT_PREFERENCE:
        if want.lower() in names:
            return names[want.lower()]
    plain = sorted(al[0] for al in fams if all(ord(c) < 128 for c in al[0]))
    return plain[0] if plain else None


def base_env(prefix):
    env = dict(os.environ)
    env.update({'WINEPREFIX': prefix, 'WINEDLLOVERRIDES': OVERRIDES,
                'WINEDEBUG': os.environ.get('WINEDEBUG', '-all'),
                'MANGOHUD': '0', 'DISABLE_MANGOHUD': '1'})   # an overlay hook on 8-bit DirectDraw is not wanted
    env.pop('WINEARCH', None)
    if has_ja_locale():
        env['LANG'] = env['LC_ALL'] = JA_LOCALE
    return env


def _reg_file(font):
    lines = ['Windows Registry Editor Version 5.00', '',
             r'[HKEY_LOCAL_MACHINE\System\CurrentControlSet\Control\Nls\CodePage]',
             '"ACP"="932"', '"OEMCP"="932"', '',
             r'[HKEY_CURRENT_USER\Software\Wine\DllOverrides]',
             '"winemenubuilder.exe"=""', '"wineusb.sys"=""', '"mscoree"=""', '"mshtml"=""', '']
    if font:
        lines.append(r'[HKEY_LOCAL_MACHINE\Software\Microsoft\Windows NT\CurrentVersion\FontSubstitutes]')
        lines += ['"%s"="%s"' % (n, font) for n in SUBST_NAMES]
        lines.append('')
    return '\r\n'.join(lines) + '\r\n'


def prefix_problem(prefix, old_ok=False):
    """-> None when the prefix may be set up / used by this installer, else the reason.
    old_ok: trust a marker of an early test build (those marked any prefix they were given, so the
    caller allows that only for the default prefix)"""
    s, why = owned.check(prefix, MARKER, old_ok, legacy_ok=old_ok)
    if s == 'foreign':
        return ('%s A Wine prefix of another program is never used or changed: choose a new or empty '
                'folder for the prefix.' % why)
    return None


def prefix_ready(prefix, old_ok=False):
    """True when the prefix is ours and its set-up finished"""
    return owned.status(prefix, MARKER, old_ok, legacy_ok=old_ok) == 'ours' and \
        owned.read_marker(prefix, MARKER)['state'] == 'complete'


def setup_prefix(prefix, log=print, old_ok=False):
    """create / update the prefix (only one this installer owns). -> chosen font (or None)"""
    wine = which('wine')
    if not wine:
        raise RuntimeError('wine was not found (install Wine 9 or newer)')
    why = prefix_problem(prefix, old_ok)
    if why:
        raise RuntimeError(why)
    mark, _ = owned.claim(prefix, MARKER, MARKER_TITLE, old_ok, legacy_ok=old_ok)      # marked before wineboot writes anything
    env = base_env(prefix)
    log('Preparing the Wine prefix %s (this can take a minute) ...' % prefix)
    subprocess.run([wine, 'wineboot', '-i'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   check=False, timeout=600)
    font = pick_font()
    fd, path = tempfile.mkstemp(suffix='.reg', prefix='brandish4-en-')
    with os.fdopen(fd, 'wb') as f:
        f.write(b'\xff\xfe' + _reg_file(font).encode('utf-16-le'))
    try:
        r = subprocess.run([wine, 'reg', 'import', path], env=env, capture_output=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError('wine reg import failed: %s' % r.stderr.decode('utf-8', 'replace')[-300:])
    finally:
        os.remove(path)
    if which('wineserver'):
        subprocess.run(['wineserver', '-w'], env=env, timeout=300, check=False)
    owned.write_marker(prefix, MARKER, MARKER_TITLE, mark['origin'], 'complete')
    log('  Japanese font for full-width text: %s' % (font or 'NONE FOUND (install Noto Sans CJK JP or IPAGothic)'))
    return font


def screen_size():
    """best guess of the current output size (X11/XWayland via xrandr), or None"""
    if which('xrandr'):
        try:
            out = subprocess.run(['xrandr', '--current'], capture_output=True, text=True, timeout=10).stdout
            m = re.search(r'current (\d+) x (\d+)', out)
            if m:
                best = None
                for w, h in re.findall(r' connected(?: primary)? (\d+)x(\d+)\+', out):
                    if best is None or int(w) * int(h) > best[0] * best[1]:
                        best = (int(w), int(h))
                return best or (int(m.group(1)), int(m.group(2)))
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def auto_scale(window=False):
    s = screen_size()
    if not s:
        return 2
    k = max(1, min(s[0] // 640, s[1] // 480))
    if window and k > 1 and (640 * k >= s[0] - 64 or 480 * k >= s[1] - 64):
        k -= 1                                   # leave room for panels and window borders
    return k


def run(game_dir, prefix, mode='auto', filt='nearest', scale=0, gamescope=True, game_args=(), log_path=None,
        dry_run=False, old_ok=False):
    """mode: auto (gamescope full screen if available, else a 640x480 window) | window | fullscreen.
    Only a prefix this installer made and finished setting up is used (else RuntimeError, before
    any wine call)."""
    if not dry_run and not prefix_ready(prefix, old_ok):
        raise RuntimeError(prefix_problem(prefix, old_ok) or
                           'the Wine prefix %s is not set up (run brandish4-en run again)' % prefix)
    wine = which('wine')
    if not wine:
        if not dry_run:
            raise RuntimeError('wine was not found (install Wine 9 or newer)')
        wine = 'wine'
    env = base_env(prefix)
    use_gs = gamescope and which('gamescope')
    reg = [wine, 'reg']
    q = dict(env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    if dry_run:
        pass
    elif use_gs or mode == 'fullscreen':
        subprocess.run(reg + ['delete', r'HKCU\Software\Wine\Explorer', '/v', 'Desktop', '/f'], **q)
    else:                                        # Wine virtual desktop of exactly 640x480
        subprocess.run(reg + ['add', r'HKCU\Software\Wine\Explorer', '/v', 'Desktop', '/d', 'Brandish4', '/f'], **q)
        subprocess.run(reg + ['add', r'HKCU\Software\Wine\Explorer\Desktops', '/v', 'Brandish4', '/d',
                              '640x480', '/f'], **q)
    cmd = [wine, 'BR4_WIN.EXE'] + list(game_args)
    if use_gs:
        k = scale or auto_scale(window=(mode == 'window'))
        gs = ['gamescope', '-w', '640', '-h', '480', '-W', str(640 * k), '-H', str(480 * k),
              '-S', 'integer', '-F', filt]
        if mode != 'window':
            gs.append('-f')
        cmd = gs + ['--'] + cmd
    if dry_run:
        desk = 'off' if (use_gs or mode == 'fullscreen') else 'Wine virtual desktop 640x480'
        print('cd %s' % game_dir)
        print(' '.join('%s=%s' % (k, env[k]) for k in ('WINEPREFIX', 'WINEDLLOVERRIDES', 'LANG') if k in env))
        print(' '.join(cmd))
        print('(virtual desktop: %s)' % desk)
        if not which('wine'):
            print('(Wine was not found: install Wine 9 or newer before playing)')
        return 0
    out = open(log_path, 'w') if log_path else None
    try:
        return subprocess.run(cmd, cwd=game_dir, env=env, stdout=out, stderr=subprocess.STDOUT if out else None).returncode
    finally:
        if out:
            out.close()

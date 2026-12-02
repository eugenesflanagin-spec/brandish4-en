# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Install pipeline: copy the player's game files, check them, rebuild the English files.

  1. find BR4_WIN.EXE + VTW_DAT0 in the ISO / folder, copy every file listed in data/disc.sha256
     (sha256 checked while copying; the files to patch stay in memory)
  2. VTW_DAT0: dump the original message files in memory, swap in the English rows by (file, id)
     after checking each row's original-text hash, rebuild, compress, repack
  3. VTW_DAT6: event pop-ups written in place, same byte length (hash-checked)
  4. BR4_WIN.EXE: in-place string + code patches (hash-checked)
  5. VTW_SV00-04.LIB: English names (hash-checked)
  6. compare the result with the release's expected sha256, then move it into the game folder
     (save/, clear/ and omake/ are never touched)

The game folder is claimed first (see owned.py): it must be new, empty or marked by this
installer. Files are staged inside it, and the marker says 'installing' before the first file is
moved in, so an interrupted install leaves a marked folder that the next install finishes.
"""
import hashlib
import os
import shutil
import time

from . import data, evnt, exepatch, icon, lzss, msgtext, names, owned, source, vtw

PATCHED = ['BR4_WIN.EXE', 'VTW_DAT0.HDR', 'VTW_DAT0.LIB', 'VTW_DAT6.HDR', 'VTW_DAT6.LIB'] + names.FILES
GAME_DIRS = ('save', 'clear', 'omake')       # created by the original installer; the game needs them
MARKER = '.brandish4-en-game'                # marks a game folder made by this installer
MARKER_TITLE = 'Game folder created by brandish4-en'
STAGE = '.brandish4-en-staging'              # inside the game folder (same file system for the moves)


class InstallError(Exception):
    pass


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def build_patched(orig, intro_speed=True, log=print):
    """orig = {name: bytes} for the PATCHED files (original disc bytes) -> {name: new bytes}"""
    out = {}
    # --- VTW_DAT0
    msgs = data.message_files()
    stored = vtw.members(orig['VTW_DAT0.HDR'], orig['VTW_DAT0.LIB'])
    override = {}
    total = 0
    for member, english in sorted(msgs.items()):
        if member not in stored:
            raise InstallError('%s is not in VTW_DAT0 of this disc' % member)
        dec, _ = lzss.decompress(stored[member])
        rows = msgtext.dump(member, dec)
        bad = []
        for i, (orig_hash, en) in english.items():
            if i >= len(rows) or msgtext.sha12(rows[i]['jp']) != orig_hash:
                bad.append(i)
                continue
            rows[i]['en'] = en
        if bad:
            raise InstallError('%s: %d row(s) do not match the original text the translation was '
                               'made for (first ids: %s)' % (member, len(bad), bad[:5]))
        new, n = msgtext.rebuild(member, rows, dec)
        override[member] = lzss.compress(new, lzss.limit_for(member))
        total += n
        log('  %-13s %4d English rows, %6d bytes (game limit %d)' % (member, n, len(new), lzss.limit_for(member)))
    out['VTW_DAT0.HDR'], out['VTW_DAT0.LIB'] = vtw.pack(orig['VTW_DAT0.HDR'], orig['VTW_DAT0.LIB'], override)
    # --- VTW_DAT6 (event pop-ups)
    try:
        out['VTW_DAT6.HDR'], out['VTW_DAT6.LIB'], n = evnt.apply(orig['VTW_DAT6.HDR'], orig['VTW_DAT6.LIB'],
                                                                 data.evnt_rows(), log)
    except evnt.EventError as e:
        raise InstallError(str(e))
    log('  VTW_DAT6      %4d event pop-ups' % n)
    # --- EXE
    out['BR4_WIN.EXE'], n = exepatch.apply(orig['BR4_WIN.EXE'], data.exe_entries(), intro_speed)
    log('  BR4_WIN.EXE   %4d patches%s' % (n, '' if intro_speed else ' (original prologue speed)'))
    # --- names
    sv, n = names.apply({f: orig[f] for f in names.FILES}, data.names_rows())
    out.update(sv)
    log('  VTW_SV00-04   %4d name fields' % n)
    return out


def check_expected(out, intro_speed, log=print):
    exp = data.expected_output()
    if not exp:
        raise InstallError('the English data has no expected-output.sha256 list, so the result '
                           'cannot be checked (broken package - please report this)')
    bad, unlisted = [], []
    for name, b in sorted(out.items()):
        key = name if (name != 'BR4_WIN.EXE' or intro_speed) else name + '#no-intro-speed'
        if key not in exp:
            unlisted.append(key)
        elif exp[key] != sha256(b):
            bad.append(name)
    if unlisted:
        raise InstallError('expected-output.sha256 has no entry for %s, so the result cannot be '
                           'checked (broken package - please report this)' % ', '.join(unlisted))
    if bad:
        raise InstallError('the result differs from the release build: %s (please report this)' % ', '.join(bad))
    log('  result is identical to the release build (%d files checked)' % len(out))


def install(src_path, game_dir, intro_speed=True, wave=True, log=print, old_ok=False, before_move=None):
    """-> {'files': {relative path: sha256}, 'icons': {size: png}, 'warnings': [...]}
    old_ok: trust a marker of an early test build (see owned.check).
    before_move: called once every check has passed, just before the first file is moved into
    the game folder (the command line writes its install record there)."""
    src = source.open_source(src_path)
    game_pre, wave_pre = source.locate(src)
    wave_found = wave_pre is not None
    if not wave:
        wave_pre = None
    have = src.files()
    manifest = data.disc_manifest()
    warnings = []
    missing = [rel for kind, rel, _, _ in manifest if kind == 'game' and game_pre + rel not in have]
    if missing:
        raise InstallError('the source lacks %d game file(s), e.g. %s' % (len(missing), missing[0]))
    try:
        mark, fresh = owned.claim(game_dir, MARKER, MARKER_TITLE, old_ok)
    except owned.NotOurs as e:
        raise InstallError(str(e))
    stage = os.path.join(game_dir, STAGE)
    moving = False
    try:
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage)
        orig = {}
        files = {}
        game_entries = [m for m in manifest if m[0] == 'game']
        wave_entries = [m for m in manifest if m[0] == 'wave']
        log('Copying and checking %d game files from %s ...' % (len(game_entries), src_path))
        for kind, rel, size, want in game_entries + (wave_entries if wave_pre is not None else []):
            if kind == 'wave':
                srel = wave_pre + rel
                if srel not in have:
                    warnings.append('music file %s missing (WAVE music option unavailable)' % rel)
                    continue
                drel = 'wave/' + rel
            else:
                srel, drel = game_pre + rel, rel
            h = hashlib.sha256()
            keep = rel in PATCHED and kind == 'game'
            buf = bytearray()
            dst = os.path.join(stage, drel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f:
                for chunk in src.read(srel):
                    h.update(chunk)
                    if keep:
                        buf += chunk
                    else:
                        f.write(chunk)
            if h.hexdigest() != want:
                if kind == 'wave':
                    warnings.append('music file %s differs from the known disc (copied anyway)' % rel)
                else:
                    raise InstallError('%s is not the file this translation was made for (sha256 '
                                       'mismatch). Only the 2005 re-release disc is known to work.' % rel)
            if keep:
                orig[rel] = bytes(buf)
                os.remove(dst)
            else:
                files[drel] = h.hexdigest()
        if not wave_found:
            warnings.append('no WAVE music folder found (the WAVE music option stays off; MIDI music works)')
        log('Building the English files ...')
        out = build_patched(orig, intro_speed, log)
        check_expected(out, intro_speed, log)
        for name, b in out.items():
            with open(os.path.join(stage, name), 'wb') as f:
                f.write(b)
            files[name] = sha256(b)
        try:
            icons = icon.extract_pngs(orig['BR4_WIN.EXE'])
        except icon.IconError as e:
            icons = {}
            warnings.append('no icon: %s' % e)
        # --- move into place (save/, clear/, omake/ and anything else of the player stay).
        # From here on the folder says 'installing' until every file is in place.
        if before_move:
            before_move()
        owned.write_marker(game_dir, MARKER, MARKER_TITLE, mark['origin'], 'installing')
        moving = True
        for rel in sorted(files):
            dst = os.path.join(game_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(os.path.join(stage, rel), dst)
        for d in GAME_DIRS:
            os.makedirs(os.path.join(game_dir, d), exist_ok=True)
        owned.write_marker(game_dir, MARKER, MARKER_TITLE, mark['origin'], 'complete')
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        if fresh and not moving:                 # nothing of the game was moved in: undo the claim
            owned.remove(game_dir, MARKER)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return {'files': files, 'icons': icons, 'warnings': warnings, 'source_label': src.label,
            'installed': time.strftime('%Y-%m-%d %H:%M:%S')}


def install_state(game_dir):
    """-> 'complete' | 'installing' | None (no marker)"""
    m = owned.read_marker(game_dir, MARKER)
    return m['state'] if m else None


def verify(game_dir, files):
    """-> list of problems (re-hash every installed file)"""
    bad = []
    if install_state(game_dir) == 'installing':
        bad.append('the last install did not finish')
    for rel, want in sorted(files.items()):
        p = os.path.join(game_dir, rel)
        if not os.path.isfile(p):
            bad.append('%s missing' % rel); continue
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''):
                h.update(b)
        if h.hexdigest() != want:
            bad.append('%s changed' % rel)
    return bad

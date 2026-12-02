#!/usr/bin/env python3
# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Safety tests of the installer: which folders it may write into and remove.

usage: python3 -I dev/test_safety.py [--scratch DIR] [--disc DISC.iso|FOLDER] [unittest options]

Everything runs inside the scratch folder (default: a new temporary folder): HOME, XDG_DATA_HOME
and XDG_STATE_HOME point into it, and PATH holds only a stub `wine` and `wineserver` (they log
their calls and never run anything), so no real Wine, prefix or install is touched and no
dialog, terminal or notification is opened. The game is never started.

Without --disc only the checks that need no game files run. With --disc, the interrupted
install / resume tests also run (each builds the English files, without the CD music).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = os.path.join(REPO, 'brandish4-en')
SCRATCH = None

STUB_WINE = '''#!%s -I
import os, sys
log = os.environ.get('STUB_WINE_LOG')
if log:
    with open(log, 'a') as f:
        f.write('%%s %%s\\n' %% (os.environ.get('WINEPREFIX', '-'), ' '.join(sys.argv)))
a = sys.argv[1:]
if a[:1] == ['--version']:
    print(os.environ.get('STUB_WINE_VERSION', 'wine-9.0'))
elif a[:1] == ['wineboot']:
    p = os.environ['WINEPREFIX']
    os.makedirs(os.path.join(p, 'drive_c', 'windows'), exist_ok=True)
    open(os.path.join(p, 'system.reg'), 'a').close()
sys.exit(0)
'''


def snapshot(top):
    """-> {relative path: content sha256 | 'dir' | 'link:target'} of a whole tree"""
    out = {}
    for d, dirs, files in os.walk(top):
        for n in dirs + files:
            p = os.path.join(d, n)
            rel = os.path.relpath(p, top)
            if os.path.islink(p):
                out[rel] = 'link:' + os.readlink(p)
            elif os.path.isdir(p):
                out[rel] = 'dir'
            else:
                with open(p, 'rb') as f:
                    out[rel] = hashlib.sha256(f.read()).hexdigest()
    return out


class Sandbox:
    """one hermetic HOME / XDG / PATH for the command line"""

    def __init__(self, name):
        self.root = os.path.join(SCRATCH, name)
        shutil.rmtree(self.root, ignore_errors=True)
        self.home = os.path.join(self.root, 'home')
        self.data = os.path.join(self.home, '.local', 'share')
        self.state_home = os.path.join(self.home, '.local', 'state')
        self.base = os.path.join(self.data, 'brandish4-en')
        self.record = os.path.join(self.base, 'install.json')
        self.bin = os.path.join(self.root, 'bin')
        self.nobin = os.path.join(self.root, 'nobin')
        self.wine_log = os.path.join(self.root, 'wine.log')
        for d in (self.home, self.bin, self.nobin):
            os.makedirs(d)
        for name in ('wine', 'wineserver'):
            p = os.path.join(self.bin, name)
            with open(p, 'w') as f:
                f.write(STUB_WINE % sys.executable)
            os.chmod(p, 0o755)

    def env(self, wine=True, **extra):
        e = {'HOME': self.home, 'XDG_DATA_HOME': self.data, 'XDG_STATE_HOME': self.state_home,
             'XDG_CONFIG_HOME': os.path.join(self.home, '.config'),
             'XDG_CACHE_HOME': os.path.join(self.home, '.cache'),
             'PATH': self.bin if wine else self.nobin, 'LANG': 'C.UTF-8',
             'BRANDISH4_EN_NO_GUI': '1', 'APPIMAGELAUNCHER_DISABLE': '1', 'STUB_WINE_LOG': self.wine_log}
        e.update(extra)
        return e

    def run(self, *args, wine=True, **extra):
        return subprocess.run([sys.executable, '-I', LAUNCHER] + list(args), env=self.env(wine, **extra),
                              capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)

    def wine_calls(self):
        try:
            with open(self.wine_log) as f:
                return f.read().splitlines()
        except OSError:
            return []

    def write_record(self, game_dir, prefix, **more):
        os.makedirs(self.base, exist_ok=True)
        st = {'version': 'test', 'game_dir': game_dir, 'prefix': prefix, 'files': {}, 'desktop': [],
              'prefix_ready': True, 'font': None}
        st.update(more)
        with open(self.record, 'w') as f:
            json.dump(st, f)

    def path(self, *p):
        return os.path.join(self.root, *p)


def own(path, marker, origin='created', state='complete'):
    """make a folder look like one this installer made (marker with the folder's path and inode)"""
    os.makedirs(path, exist_ok=True)
    st = os.stat(path)
    with open(os.path.join(path, marker), 'w') as f:
        f.write('test\norigin=%s\nstate=%s\npath=%s\ndev=%d\nino=%d\n'
                % (origin, state, json.dumps(os.path.realpath(path)), st.st_dev, st.st_ino))


def old_marker(path, marker, origin=None):
    """a marker as the early test builds wrote it: no path; fba998b also no origin"""
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, marker), 'w') as f:
        f.write('Game folder created by brandish4-en\n' + ('origin=%s\nstate=complete\n' % origin
                                                            if origin else ''))


def copy_with_marker(src, dst):
    """`cp -a` of a marked folder, then the user's own files added (the review's case)"""
    shutil.copytree(src, dst, symlinks=True)
    with open(os.path.join(dst, 'my-own-file.txt'), 'w') as f:
        f.write('the user\'s\n')


def foreign_prefix(path, legacy_marker=False):
    """a Wine prefix of some other program (optionally marked by the old, buggy build)"""
    os.makedirs(os.path.join(path, 'drive_c', 'users', 'me'), exist_ok=True)
    with open(os.path.join(path, 'drive_c', 'users', 'me', 'important.txt'), 'w') as f:
        f.write('not yours\n')
    with open(os.path.join(path, 'system.reg'), 'w') as f:
        f.write('WINE REGISTRY Version 2\n')
    if legacy_marker:
        with open(os.path.join(path, '.brandish4-en-prefix'), 'w') as f:
            f.write('Wine prefix created by brandish4-en\n')


GAME_MARKER = '.brandish4-en-game'
PREFIX_MARKER = '.brandish4-en-prefix'


# ====================================================================== command line, no disc
class PrefixSafety(unittest.TestCase):
    def test_install_refuses_foreign_prefix(self):
        for extra in ([], ['--no-prefix']):
            sb = Sandbox('prefix-foreign' + ''.join(extra))
            pfx = sb.path('other-prefix')
            foreign_prefix(pfx)
            before = snapshot(pfx)
            r = sb.run('install', sb.path('no-such.iso'), '--dest', sb.path('game'), '--prefix', pfx, *extra)
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('not made by this installer', r.stderr)
            self.assertEqual(snapshot(pfx), before, 'the foreign prefix was changed')
            self.assertFalse(os.path.exists(os.path.join(pfx, PREFIX_MARKER)))
            self.assertEqual(sb.wine_calls(), [], 'wine was called')
            self.assertFalse(os.path.exists(sb.path('game')))
            self.assertFalse(os.path.exists(sb.record))

    def test_setup_prefix_ownership(self):
        sb = Sandbox('prefix-setup')
        from brandish4en import wine
        with mock.patch.dict(os.environ, sb.env()):
            pfx = sb.path('foreign')
            foreign_prefix(pfx)
            before = snapshot(pfx)
            with self.assertRaises(RuntimeError):
                wine.setup_prefix(pfx, log=lambda *a: None)
            self.assertEqual(snapshot(pfx), before)
            self.assertEqual(sb.wine_calls(), [])
            new = sb.path('new', 'prefix')
            wine.setup_prefix(new, log=lambda *a: None)
            with open(os.path.join(new, PREFIX_MARKER)) as f:
                self.assertIn('origin=created', f.read())
            empty = sb.path('empty')
            os.makedirs(empty)
            wine.setup_prefix(empty, log=lambda *a: None)
            with open(os.path.join(empty, PREFIX_MARKER)) as f:
                self.assertIn('origin=existed-empty', f.read())

    def test_uninstall_keeps_prefix_marked_by_old_build(self):
        sb = Sandbox('uninstall-legacy-prefix')
        game, pfx = sb.path('game'), sb.path('other-prefix')
        own(game, GAME_MARKER)
        os.makedirs(os.path.join(game, 'save'))
        with open(os.path.join(game, 'save', 'SAVE00'), 'w') as f:
            f.write('save')
        foreign_prefix(pfx, legacy_marker=True)
        sb.write_record(game, pfx)
        g0, p0 = snapshot(game), snapshot(pfx)
        r = sb.run('uninstall', '--yes')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Nothing was removed', r.stderr)
        self.assertEqual((snapshot(game), snapshot(pfx)), (g0, p0))
        self.assertTrue(os.path.exists(sb.record))
        r = sb.run('install', sb.path('no-such.iso'))      # reinstall must not touch it either
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('early test build', r.stderr)
        self.assertEqual(snapshot(pfx), p0)
        self.assertEqual(sb.wine_calls(), [])
        r = sb.run('uninstall', '--yes', '--keep-prefix')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(game))
        self.assertEqual(snapshot(pfx), p0)
        self.assertFalse(os.path.exists(sb.record))
        baks = [d for d in os.listdir(sb.base) if d.startswith('saves-backup-')]
        self.assertEqual(len(baks), 1)
        self.assertTrue(os.path.isfile(os.path.join(sb.base, baks[0], 'save', 'SAVE00')))

    def test_uninstall_owned_folders(self):
        sb = Sandbox('uninstall-owned')
        game, pfx = sb.path('game'), sb.path('given-empty-prefix')
        own(game, GAME_MARKER, 'created')
        own(pfx, PREFIX_MARKER, 'existed-empty')
        os.makedirs(os.path.join(pfx, 'drive_c'))
        sb.write_record(game, pfx)
        r = sb.run('uninstall', '--yes')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(game))
        self.assertEqual(os.listdir(pfx), [], 'an existing empty prefix folder is emptied, not removed')
        self.assertIn('uninstalled', r.stdout)


class RunPrefixChecks(unittest.TestCase):
    """item 1: `run` checks the prefix on every start, not only before the first one"""

    def _installed(self, sb, prefix):
        game = sb.path('game')
        own(game, GAME_MARKER)
        with open(os.path.join(game, 'BR4_WIN.EXE'), 'w') as f:
            f.write('x')
        sb.write_record(game, prefix, prefix_ready=True)
        return game

    def test_run_refuses_foreign_prefix_from_record(self):
        for legacy in (False, True):
            sb = Sandbox('run-foreign-prefix-%s' % legacy)
            pfx = sb.path('other-prefix')
            foreign_prefix(pfx, legacy_marker=legacy)
            self._installed(sb, pfx)
            before = snapshot(pfx)
            r = sb.run('run', '--no-gamescope')
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('Not starting the game', r.stderr)
            self.assertEqual(sb.wine_calls(), [], 'wine was called in a foreign prefix')
            self.assertEqual(snapshot(pfx), before)
            r = sb.run('run', '--dry-run')
            self.assertNotEqual(r.returncode, 0)
            r = sb.run('doctor')
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertRegex(r.stdout, r'FAIL +Wine prefix')

    def test_run_remakes_deleted_or_emptied_prefix(self):
        for kind in ('deleted', 'emptied'):
            sb = Sandbox('run-prefix-' + kind)
            pfx = sb.path('prefix')
            if kind == 'emptied':
                os.makedirs(pfx)
            self._installed(sb, pfx)                 # the record says prefix_ready
            r = sb.run('run', '--no-gamescope')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            calls = sb.wine_calls()
            boot = [i for i, c in enumerate(calls) if ' wineboot' in c]
            game = [i for i, c in enumerate(calls) if 'BR4_WIN.EXE' in c]
            self.assertTrue(boot and game and boot[0] < game[0], calls)
            with open(os.path.join(pfx, PREFIX_MARKER)) as f:
                text = f.read()
            self.assertIn('state=complete', text)
            r = sb.run('uninstall', '--yes')
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if kind == 'deleted':
                self.assertFalse(os.path.exists(pfx))
            else:
                self.assertEqual(os.listdir(pfx), [])


class CopiedMarker(unittest.TestCase):
    """item 2: a marker counts only in the folder it was written for"""

    def test_marker_is_tied_to_its_folder(self):
        from brandish4en import owned
        sb = Sandbox('marker-unit')
        a, b = sb.path('a'), sb.path('b')
        os.makedirs(a)
        owned.write_marker(a, GAME_MARKER, 'test', 'created', 'complete')
        self.assertEqual(owned.status(a, GAME_MARKER), 'ours')
        copy_with_marker(a, b)
        self.assertEqual(owned.status(b, GAME_MARKER), 'foreign')
        self.assertEqual(owned.plan_remove(b, GAME_MARKER), 'not-ours')
        self.assertEqual(owned.remove(b, GAME_MARKER), 'not-ours')
        self.assertTrue(os.path.isfile(os.path.join(b, 'my-own-file.txt')))
        os.rename(a, sb.path('moved'))
        self.assertEqual(owned.status(sb.path('moved'), GAME_MARKER), 'foreign')
        os.rename(sb.path('moved'), sb.path('restore-src'))
        shutil.copytree(sb.path('restore-src'), a)    # restored in place from a copy: other inode
        s, why = owned.check(a, GAME_MARKER)
        self.assertEqual(s, 'foreign')
        self.assertIn('replaced by another folder', why)

    def test_copied_game_folder_is_never_ours(self):
        sb = Sandbox('copied-game')
        game, bak = sb.path('game'), sb.path('backup-of-game')
        own(game, GAME_MARKER)
        copy_with_marker(game, bak)
        before = snapshot(bak)
        r = sb.run('install', sb.path('no-such.iso'), '--dest', bak, '--no-prefix')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('copied or moved here', r.stderr)
        sb.write_record(bak, sb.path('prefix-never-made'))
        r = sb.run('uninstall', '--yes')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Nothing was removed', r.stderr)
        self.assertEqual(snapshot(bak), before)
        self.assertTrue(os.path.exists(sb.record))
        r = sb.run('doctor')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('copied or moved here', r.stdout)

    def test_copied_prefix_is_never_ours(self):
        sb = Sandbox('copied-prefix')
        game, pfx, other = sb.path('game'), sb.path('prefix'), sb.path('other-prefix')
        own(game, GAME_MARKER)
        with open(os.path.join(game, 'BR4_WIN.EXE'), 'w') as f:
            f.write('x')
        own(pfx, PREFIX_MARKER)
        foreign_prefix(other)
        shutil.copy2(os.path.join(pfx, PREFIX_MARKER), other)
        before = snapshot(other)
        sb.write_record(game, other)
        r = sb.run('run', '--no-gamescope')
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(sb.wine_calls(), [])
        r = sb.run('uninstall', '--yes')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Nothing was removed', r.stderr)
        self.assertEqual(snapshot(other), before)
        r = sb.run('install', sb.path('no-such.iso'), '--dest', sb.path('g2'), '--prefix', other, '--replace')
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(snapshot(other), before)
        self.assertEqual(sb.wine_calls(), [])


class OldMarkers(unittest.TestCase):
    """item 4: markers of the unreleased early builds"""

    def test_record_with_game_folder_equal_to_data_folder(self):
        sb = Sandbox('legacy-game-is-base')
        base = sb.base
        old_marker(base, GAME_MARKER)                # fba998b allowed --dest = the data folder
        for d in ('save', 'saves-backup-20261101-101010/save'):
            os.makedirs(os.path.join(base, d))
            with open(os.path.join(base, d, 'SAVE00'), 'w') as f:
                f.write('save')
        with open(os.path.join(base, 'BR4_WIN.EXE'), 'w') as f:
            f.write('x')
        sb.write_record(base, sb.path('prefix-never-made'))
        before = snapshot(base)
        for args in (('uninstall', '--yes'), ('uninstall', '--yes', '--purge'),
                     ('install', sb.path('no-such.iso'), '--dest', sb.path('new'), '--replace', '--no-prefix'),
                     ('run', '--dry-run')):
            r = sb.run(*args)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertNotIn('Errno', r.stderr + r.stdout, args)
            self.assertNotIn('Traceback', r.stderr, args)
            self.assertIn('early test build', r.stderr, args)
            self.assertEqual(snapshot(base), before, args)
        self.assertEqual([n for n in os.listdir(sb.data) if 'saves-backup' in n], [])

    def test_old_game_marker_trusted_only_in_default_folder(self):
        sb = Sandbox('legacy-game-marker')
        game = sb.path('custom-game')
        old_marker(game, GAME_MARKER)
        with open(os.path.join(game, 'mine.txt'), 'w') as f:
            f.write('x')
        sb.write_record(game, sb.path('prefix-never-made'))
        before = snapshot(game)
        r = sb.run('uninstall', '--yes')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('early test build', r.stderr)
        self.assertEqual(snapshot(game), before)
        # fe2a323 markers (origin, no path) in the default game folder still work
        sb2 = Sandbox('legacy-game-default')
        dgame = os.path.join(sb2.base, 'game')
        old_marker(dgame, GAME_MARKER, origin='created')
        sb2.write_record(dgame, os.path.join(sb2.base, 'prefix'))
        r = sb2.run('uninstall', '--yes')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(dgame))

    def test_legacy_marker_in_default_prefix_still_trusted(self):
        sb = Sandbox('legacy-default-prefix')
        game, pfx = sb.path('game'), os.path.join(sb.base, 'prefix')
        own(game, GAME_MARKER)
        foreign_prefix(pfx, legacy_marker=True)      # what the first build made at the default
        sb.write_record(game, pfx)
        r = sb.run('uninstall', '--yes')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(pfx))


class UninstallReport(unittest.TestCase):
    def test_unmarked_game_folder_is_reported(self):
        sb = Sandbox('uninstall-unmarked')
        game = sb.path('game')
        os.makedirs(game)
        with open(os.path.join(game, 'BR4_WIN.EXE'), 'w') as f:
            f.write('x')
        sb.write_record(game, sb.path('prefix-never-made'))
        before = snapshot(game)
        r = sb.run('uninstall', '--yes')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Nothing was removed', r.stderr)
        self.assertNotIn('uninstalled', r.stdout)
        self.assertNotIn('removed.', r.stdout.lower())
        self.assertEqual(snapshot(game), before)
        self.assertTrue(os.path.exists(sb.record), 'the install record must be kept')

    def test_already_gone(self):
        sb = Sandbox('uninstall-gone')
        sb.write_record(sb.path('game-deleted'), sb.path('prefix-deleted'))
        r = sb.run('uninstall', '--yes')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('already gone', r.stdout)
        self.assertFalse(os.path.exists(sb.record))


class FolderRules(unittest.TestCase):
    def test_dest_and_prefix_rules(self):
        sb = Sandbox('dest-rules')
        cases = [('--dest', sb.base), ('--dest', sb.data), ('--dest', sb.home),
                 ('--dest', os.path.join(sb.base, 'prefix')), ('--dest', os.path.join(sb.base, 'other')),
                 ('--prefix', sb.base), ('--prefix', os.path.join(sb.base, 'game'))]
        for opt, path in cases:
            r = sb.run('install', sb.path('no-such.iso'), opt, path, '--no-prefix')
            self.assertNotEqual(r.returncode, 0, '%s %s accepted' % (opt, path))
            self.assertIn('Choose another folder', r.stderr, r.stderr)
            self.assertFalse(os.path.exists(sb.base), '%s %s: something was written' % (opt, path))
        g = sb.path('g')
        for pfx in (g, os.path.join(g, 'pfx')):
            r = sb.run('install', sb.path('no-such.iso'), '--dest', g, '--prefix', pfx)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('two separate folders', r.stderr)
            self.assertFalse(os.path.exists(g))
        self.assertEqual(sb.wine_calls(), [])

    def test_dangling_link_dest(self):
        sb = Sandbox('dangling-dest')
        link = sb.path('link')
        os.symlink(sb.path('nowhere'), link)
        r = sb.run('install', sb.path('no-such.iso'), '--dest', link, '--no-prefix')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('dangling symbolic link', r.stderr)
        self.assertFalse(os.path.exists(sb.path('nowhere')))
        r = sb.run('install', sb.path('no-such.iso'), '--dest', sb.path('g'), '--prefix', link)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('dangling symbolic link', r.stderr)
        self.assertEqual(sb.wine_calls(), [])

    def test_second_install_needs_replace(self):
        sb = Sandbox('second-install')
        a_game, a_pfx = sb.path('a', 'game'), sb.path('a', 'prefix')
        own(a_game, GAME_MARKER)
        sb.write_record(a_game, a_pfx)
        r = sb.run('install', sb.path('no-such.iso'), '--dest', sb.path('b', 'game'))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('already installed', r.stderr)
        self.assertIn('--replace', r.stderr)
        self.assertFalse(os.path.exists(sb.path('b')))
        r = sb.run('install', sb.path('no-such.iso'), '--dest', os.path.join(a_game, 'inner'), '--replace')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('must not be inside the old ones', r.stderr)
        self.assertTrue(os.path.isdir(a_game))

    def test_old_wine_blocks_only_the_prefix(self):
        sb = Sandbox('old-wine')
        r = sb.run('install', sb.path('no-such.iso'), '--dest', sb.path('g'), STUB_WINE_VERSION='wine-8.0')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('too old', r.stderr)
        self.assertFalse(os.path.exists(sb.path('g')))
        r = sb.run('install', sb.path('no-such.iso'), '--dest', sb.path('g'), '--no-prefix',
                   STUB_WINE_VERSION='wine-8.0')
        self.assertIn('warning: wine-8.0 is too old', r.stderr)
        self.assertIn('Install failed', r.stderr)       # went on to the (missing) disc image
        self.assertFalse(os.path.exists(sb.path('g')))


class RunChecks(unittest.TestCase):
    def _installed(self, sb, state):
        game = sb.path('game')
        own(game, GAME_MARKER, state=state)
        with open(os.path.join(game, 'BR4_WIN.EXE'), 'w') as f:
            f.write('x')
        sb.write_record(game, sb.path('prefix'), prefix_ready=False)
        return game

    def test_dry_run_without_wine(self):
        sb = Sandbox('dry-run-no-wine')
        self._installed(sb, 'complete')
        r = sb.run('run', '--dry-run', wine=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('wine BR4_WIN.EXE', r.stdout)
        self.assertIn('Wine was not found', r.stdout)
        self.assertFalse(os.path.exists(sb.path('prefix')))

    def test_unfinished_install_is_not_started(self):
        sb = Sandbox('run-unfinished')
        self._installed(sb, 'installing')
        r = sb.run('run', '--dry-run')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('did not finish', r.stderr)
        r = sb.run('doctor')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('did not finish', r.stdout)
        self.assertEqual(sb.wine_calls()[1:], [])      # only `wine --version` from doctor


# ====================================================================== in-process units
class Units(unittest.TestCase):
    def test_check_expected_needs_every_entry(self):
        from brandish4en import builder, data
        out = {'BR4_WIN.EXE': b'a', 'VTW_SV04.LIB': b'b'}
        full = {'BR4_WIN.EXE': builder.sha256(b'a'), 'VTW_SV04.LIB': builder.sha256(b'b')}
        quiet = lambda *a: None                                     # noqa: E731
        with mock.patch.object(data, 'expected_output', return_value=full):
            builder.check_expected(out, True, quiet)
        with mock.patch.object(data, 'expected_output', return_value={'BR4_WIN.EXE': full['BR4_WIN.EXE']}):
            with self.assertRaisesRegex(builder.InstallError, 'no entry for VTW_SV04.LIB'):
                builder.check_expected(out, True, quiet)
        with mock.patch.object(data, 'expected_output', return_value=full):
            with self.assertRaisesRegex(builder.InstallError, 'no-intro-speed'):
                builder.check_expected(out, False, quiet)
        with mock.patch.object(data, 'expected_output', return_value={}):
            with self.assertRaises(builder.InstallError):
                builder.check_expected(out, True, quiet)

    def test_desktop_exec_escaping(self):
        from brandish4en import cli
        self.assertEqual(cli.desktop_exec_arg('/usr/bin/brandish4-en'), '/usr/bin/brandish4-en')
        self.assertEqual(cli.desktop_exec_arg('/a b/x'), '"/a b/x"')
        self.assertEqual(cli.desktop_exec_arg('/a/100%'), '/a/100%%')
        self.assertEqual(cli.desktop_exec_arg('/a/$x'), r'"/a/\\$x"')
        self.assertEqual(cli.desktop_exec_arg('/a/`x`'), r'"/a/\\`x\\`"')
        self.assertEqual(cli.desktop_exec_arg('/a/"x"'), r'"/a/\\"x\\""')
        self.assertEqual(cli.desktop_exec_arg('/a\\b'), r'"/a\\\\b"')
        self.assertEqual(cli.desktop_exec_arg("/it's"), '"/it\'s"')
        if shutil.which('desktop-file-validate', path=os.environ.get('B4_REAL_PATH')):
            sb = Sandbox('desktop-validate')
            weird = sb.path('My Games $HOME `x` "q" 100% back\\slash', 'brandish4-en')
            with mock.patch.object(cli, 'DESKTOP', sb.path('app.desktop')), \
                    mock.patch.object(cli, 'launcher_path', return_value=weird):
                cli.write_desktop({})
            r = subprocess.run([shutil.which('desktop-file-validate', path=os.environ['B4_REAL_PATH']),
                                sb.path('app.desktop')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_appimage_variable_trusted_only_inside_appdir(self):
        from brandish4en import cli
        sb = Sandbox('appimage')
        fake = sb.path('Fake.AppImage')
        with open(fake, 'w') as f:
            f.write('x')
        other = sb.path('elsewhere')
        os.makedirs(other)
        with mock.patch.object(sys, 'argv', [LAUNCHER]):
            with mock.patch.dict(os.environ, {'APPIMAGE': fake, 'APPDIR': other}):
                self.assertEqual(cli.launcher_path(), os.path.realpath(LAUNCHER))
            with mock.patch.dict(os.environ, {'APPIMAGE': fake, 'APPDIR': REPO}):
                self.assertEqual(cli.launcher_path(), fake)
            with mock.patch.dict(os.environ, {'APPIMAGE': fake}):
                os.environ.pop('APPDIR', None)
                self.assertEqual(cli.launcher_path(), os.path.realpath(LAUNCHER))

    def test_menu_start_without_dialog_tools(self):
        from brandish4en import ui
        sb = Sandbox('ui-fallback')
        log = sb.path('state', 'messages.log')
        env = {'DISPLAY': ':99'}
        calls = []

        def which(tools):
            return lambda name, *a, **k: '/usr/bin/' + name if name in tools else None

        def record(argv, **kw):
            calls.append((argv, kw.get('env')))
            return mock.Mock(returncode=0)

        with mock.patch.dict(os.environ, env), mock.patch.object(ui, 'LOG_FILE', log), \
                mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: False)), \
                mock.patch.object(ui.subprocess, 'Popen', side_effect=record), \
                mock.patch.object(ui.subprocess, 'run', side_effect=record):
            for k in ('BRANDISH4_EN_NO_GUI', ui.IN_TERMINAL, 'WAYLAND_DISPLAY'):
                os.environ.pop(k, None)
            with mock.patch.object(ui.shutil, 'which', which({'konsole', 'notify-send'})):
                self.assertTrue(ui.headless())
                self.assertTrue(ui.open_in_terminal(['/opt/b4/brandish4-en']))
                argv, cenv = calls[-1]
                self.assertEqual(argv[:4], ['konsole', '-e', 'sh', '-c'])
                self.assertEqual(argv[-1], '/opt/b4/brandish4-en')
                self.assertEqual(cenv[ui.IN_TERMINAL], '1')
                with mock.patch.dict(os.environ, {ui.IN_TERMINAL: '1'}):
                    self.assertFalse(ui.open_in_terminal(['/opt/b4/brandish4-en']))
                ui.error('first message')
                self.assertEqual(calls[-1][0][0], 'notify-send')
            with mock.patch.object(ui.shutil, 'which', which(set())):
                self.assertFalse(ui.open_in_terminal(['/opt/b4/brandish4-en']))
                n = len(calls)
                ui.error('second message')
                self.assertEqual(len(calls), n, 'nothing to call without notify-send')
            with open(log) as f:
                text = f.read()
            self.assertIn('first message', text)
            self.assertIn('second message', text)
            with mock.patch.dict(os.environ, {'BRANDISH4_EN_NO_GUI': '1'}), \
                    mock.patch.object(ui.shutil, 'which', which({'konsole', 'zenity'})):
                self.assertFalse(ui.headless())
                self.assertFalse(ui.open_in_terminal(['x']))


# ====================================================================== with the disc
class WithDisc(unittest.TestCase):
    def setUp(self):
        if not os.environ.get('B4_TEST_DISC'):
            self.skipTest('needs --disc')

    def test_install_with_disc_refuses_foreign_prefix(self):
        """the review's case: a good disc, --prefix pointing at another program's prefix"""
        sb = Sandbox('disc-foreign-prefix')
        pfx = sb.path('other-prefix')
        foreign_prefix(pfx)
        before = snapshot(pfx)
        r = sb.run('install', os.environ['B4_TEST_DISC'], '--dest', sb.path('game'), '--prefix', pfx,
                   '--no-wave', '--no-desktop')
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('not made by this installer', r.stderr)
        self.assertEqual(snapshot(pfx), before, 'the foreign prefix was changed')
        self.assertEqual(sb.wine_calls(), [], 'wine was called')
        r = sb.run('uninstall', '--yes')                # nothing recorded, so nothing to remove
        self.assertEqual(snapshot(pfx), before)

    def _interrupt_after(self, n):
        """make the n-th move out of the staging folder fail"""
        from brandish4en import builder
        real_replace = os.replace
        count = [0]

        def fake(src, dst, *a, **k):
            if builder.STAGE in str(src):
                count[0] += 1
                if count[0] > n:
                    raise OSError('simulated power cut')
            return real_replace(src, dst, *a, **k)
        return mock.patch.object(os, 'replace', side_effect=fake)

    def test_reinstall_interrupted_then_finished(self):
        from brandish4en import builder
        disc = os.environ['B4_TEST_DISC']
        sb = Sandbox('disc-reinstall')
        game = sb.path('game')
        r = sb.run('install', disc, '--dest', game, '--no-prefix', '--no-wave', '--no-desktop')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sb.run('doctor').returncode, 0)
        with self._interrupt_after(3):
            with self.assertRaises(OSError):
                builder.install(disc, game, wave=False, log=lambda *a: None)
        self.assertEqual(builder.install_state(game), 'installing')
        self.assertFalse(os.path.exists(os.path.join(game, builder.STAGE)))
        r = sb.run('run', '--dry-run')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('did not finish', r.stderr)
        self.assertNotEqual(sb.run('doctor').returncode, 0)
        r = sb.run('install', disc, '--no-prefix', '--no-wave', '--no-desktop')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Finishing the interrupted install', r.stdout)
        self.assertEqual(builder.install_state(game), 'complete')
        self.assertEqual(sb.run('run', '--dry-run').returncode, 0)
        self.assertEqual(sb.run('doctor').returncode, 0)

    def test_first_install_interrupted_then_finished(self):
        from brandish4en import builder
        disc = os.environ['B4_TEST_DISC']
        sb = Sandbox('disc-first')
        game = sb.path('new', 'game')
        with self._interrupt_after(2):
            with self.assertRaises(OSError):
                builder.install(disc, game, wave=False, log=lambda *a: None)
        self.assertEqual(builder.install_state(game), 'installing')    # marked, so a retry is allowed
        r = sb.run('install', disc, '--dest', game, '--no-prefix', '--no-wave', '--no-desktop')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(builder.install_state(game), 'complete')
        with open(sb.record) as f:
            files = json.load(f)['files']
        self.assertEqual(builder.verify(game, files), [])
        self.assertFalse([n for n in os.listdir(sb.path('new')) if n != 'game'], 'staging left behind')

    KILL = """import os, sys
sys.path.insert(0, sys.argv[1])
from brandish4en import builder, cli
real_replace, n = os.replace, [0]
def fake(src, dst, *a, **k):
    if builder.STAGE in str(src):
        n[0] += 1
        if n[0] > 2:
            os._exit(9)                          # killed: no handler, no clean-up
    return real_replace(src, dst, *a, **k)
os.replace = fake
cli.main(sys.argv[2:])
"""

    def _killed_install(self, sb, *args):
        r = subprocess.run([sys.executable, '-I', '-c', self.KILL, REPO] + list(args), env=sb.env(),
                           capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 9, r.stdout + r.stderr)

    def test_killed_first_install_with_dest_is_recorded(self):
        from brandish4en import builder
        disc = os.environ['B4_TEST_DISC']
        opts = ('--no-prefix', '--no-wave', '--no-desktop')
        sb = Sandbox('disc-killed-first')
        game = sb.path('my', 'game')
        self._killed_install(sb, 'install', disc, '--dest', game, *opts)
        self.assertEqual(builder.install_state(game), 'installing')
        self.assertTrue(os.path.isfile(sb.record), 'the killed install left no record')
        with open(sb.record) as f:
            self.assertEqual(json.load(f)['game_dir'], game)
        r = sb.run('install', disc, '--dest', sb.path('elsewhere'), *opts)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('did not finish', r.stderr)
        self.assertIn(game, r.stderr)
        self.assertFalse(os.path.exists(sb.path('elsewhere')))
        r = sb.run('install', disc, *opts)          # a retry without --dest finishes it there
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Finishing the interrupted install', r.stdout)
        self.assertEqual(builder.install_state(game), 'complete')
        self.assertFalse(os.path.exists(os.path.join(sb.base, 'game')))
        # killed again, then uninstalled instead of finished
        sb2 = Sandbox('disc-killed-uninstall')
        game2 = sb2.path('my', 'game')
        self._killed_install(sb2, 'install', disc, '--dest', game2, *opts)
        r = sb2.run('uninstall', '--yes')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(game2))
        self.assertFalse(os.path.exists(sb2.record))

    def test_menu_start_after_killed_install(self):
        """no command (menu / AppImage start) after a killed first install asks for the disc
        again and finishes the install in the recorded folder"""
        from brandish4en import builder
        disc = os.environ['B4_TEST_DISC']
        sb = Sandbox('disc-killed-menu')
        game = sb.path('my', 'game')
        self._killed_install(sb, 'install', disc, '--dest', game, '--no-prefix', '--no-wave', '--no-desktop')
        code = ('import sys\nsys.path.insert(0, sys.argv[1])\nfrom brandish4en import cli\n'
                'cli.ui.choose_source = lambda *a, **k: sys.argv[2]\nsys.exit(cli.main([]))\n')
        r = subprocess.run([sys.executable, '-I', '-c', code, REPO, disc], env=sb.env(), capture_output=True,
                           text=True, timeout=1800, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Finishing the interrupted install', r.stdout)
        self.assertEqual(builder.install_state(game), 'complete')

    def test_install_over_legacy_default_prefix(self):
        """the first build's marker (no origin, no path) in the default prefix is still trusted"""
        disc = os.environ['B4_TEST_DISC']
        sb = Sandbox('disc-legacy-default-prefix')
        pfx = os.path.join(sb.base, 'prefix')
        foreign_prefix(pfx, legacy_marker=True)
        r = sb.run('install', disc, '--no-wave', '--no-desktop')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(pfx, PREFIX_MARKER)) as f:
            text = f.read()
        for want in ('origin=created', 'state=complete', 'path='):
            self.assertIn(want, text)

    def test_replace_keeps_copied_old_folder(self):
        disc = os.environ['B4_TEST_DISC']
        sb = Sandbox('disc-replace-copied')
        game, bak = sb.path('game'), sb.path('backup-of-game')
        own(game, GAME_MARKER)
        copy_with_marker(game, bak)
        sb.write_record(bak, sb.path('prefix-never-made'))
        before = snapshot(bak)
        r = sb.run('install', disc, '--dest', sb.path('new'), '--replace', '--no-prefix', '--no-wave',
                   '--no-desktop')
        self.assertEqual(snapshot(bak), before, 'the copied folder was changed')
        self.assertIn('Left the game folder', r.stderr + r.stdout)

    def test_failure_before_moving_leaves_nothing(self):
        from brandish4en import builder
        disc = os.environ['B4_TEST_DISC']
        sb = Sandbox('disc-fail-early')
        game = sb.path('game')
        empty = sb.path('empty')
        os.makedirs(empty)
        with mock.patch.object(builder, 'check_expected', side_effect=builder.InstallError('test')):
            for d in (game, empty):
                with self.assertRaises(builder.InstallError):
                    builder.install(disc, d, wave=False, log=lambda *a: None)
        self.assertFalse(os.path.exists(game))
        self.assertEqual(os.listdir(empty), [])


def main():
    global SCRATCH
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--scratch', help='folder for all test files (default: a new temporary folder)')
    ap.add_argument('--disc', help='Brandish 4 disc image or folder (enables the install tests)')
    a, rest = ap.parse_known_args()
    SCRATCH = os.path.abspath(a.scratch) if a.scratch else tempfile.mkdtemp(prefix='brandish4-en-test-')
    os.makedirs(SCRATCH, exist_ok=True)
    os.environ['B4_REAL_PATH'] = os.environ.get('PATH', '')
    if a.disc:
        os.environ['B4_TEST_DISC'] = os.path.abspath(a.disc)
    # in-process imports read XDG paths at import time: point them into the scratch folder first
    home = os.path.join(SCRATCH, 'inproc-home')
    os.environ.update({'HOME': home, 'XDG_DATA_HOME': os.path.join(home, '.local', 'share'),
                       'XDG_STATE_HOME': os.path.join(home, '.local', 'state'),
                       'BRANDISH4_EN_NO_GUI': '1', 'APPIMAGELAUNCHER_DISABLE': '1'})
    sys.path.insert(0, REPO)
    print('scratch: %s' % SCRATCH)
    prog = unittest.main(argv=[sys.argv[0]] + rest, exit=False, verbosity=2)
    return 0 if prog.result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())

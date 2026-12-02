# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Folders this program owns (the game folder and the Wine prefix).

A small marker file inside a folder records that this installer made it. The installer writes
only into a folder that is new, empty, or carries the marker, and uninstall removes only a
marked folder:

  origin=created        the folder did not exist; uninstall removes it
  origin=existed-empty  the folder existed but was empty; uninstall empties it and keeps it
  state=installing      an install into it has started but not finished (a retry finishes it)
  state=complete        the install finished
  path=, dev=, ino=     the folder's resolved path and its device and inode number

The marker counts only in the folder it was written for: the resolved path must be the recorded
one, and so must the inode while the device number is unchanged (btrfs and other file systems can
give a folder another device number after a reboot). A marker copied or moved into another folder
(say a `cp -a` backup that is later given as --dest) does not make that folder ours. Markers of
the early test builds have no path; they count only where the caller allows it (old_ok: the
default folders inside this program's data folder) and, without an origin, only with legacy_ok.

A non-empty folder without a valid marker is never written to or removed.
"""
import json
import os
import shutil

CREATED = 'created'
EMPTY = 'existed-empty'
UNKNOWN = 'unknown'          # marker of an early test build that did not record the origin


class NotOurs(Exception):
    pass


def real(p):
    return os.path.realpath(os.path.abspath(os.path.expanduser(p)))


def inside(child, parent):
    """True when child lies below parent (not equal)"""
    c, p = real(child), real(parent)
    return c != p and c.startswith(p.rstrip(os.sep) + os.sep)


def same(a, b):
    return real(a) == real(b)


def overlap(a, b):
    return same(a, b) or inside(a, b) or inside(b, a)


def read_marker(path, name):
    """-> {'origin': ..., 'state': ..., 'path': ... or None, 'dev', 'ino'} or None when there is
    no marker. The content only: whether it belongs to this folder is checked by status()."""
    try:
        with open(os.path.join(path, name), encoding='utf-8') as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return None
    info = {}
    for ln in text.splitlines():
        k, sep, v = ln.partition('=')
        if sep:
            info[k.strip()] = v.strip()
    info.setdefault('origin', UNKNOWN)
    info.setdefault('state', 'complete')
    try:
        info['path'] = json.loads(info['path']) if 'path' in info else None
        info['dev'], info['ino'] = int(info.get('dev', -1)), int(info.get('ino', -1))
    except (ValueError, TypeError):
        info['path'] = None
    if not isinstance(info['path'], str):
        info['path'] = None
    return info


def write_marker(path, name, title, origin, state):
    st = os.stat(path)
    tmp = os.path.join(path, name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('%s\norigin=%s\nstate=%s\npath=%s\ndev=%d\nino=%d\n'
                % (title, origin, state, json.dumps(real(path)), st.st_dev, st.st_ino))
    os.replace(tmp, os.path.join(path, name))


def check(path, name, old_ok=False, legacy_ok=False):
    """-> (status, reason): status is 'missing' | 'empty' | 'ours' | 'foreign'; reason says why
    a folder is 'foreign' (one sentence), else ''.
    old_ok: trust a marker without a recorded path (early test builds); legacy_ok: also one
    without a recorded origin (counted as 'created')."""
    if not os.path.lexists(path):
        return 'missing', ''
    if os.path.islink(path) and not os.path.exists(path):
        return 'foreign', ('%s is a dangling symbolic link (it points to %s, which does not exist).'
                           % (path, os.readlink(path)))
    if not os.path.isdir(path):
        return 'foreign', '%s is not a folder.' % path
    m = read_marker(path, name)
    if m is None:
        if os.listdir(path):
            return 'foreign', '%s is not empty and was not made by this installer.' % path
        return 'empty', ''
    if m['path'] is None:
        if not old_ok or (m['origin'] == UNKNOWN and not legacy_ok):
            return 'foreign', ('%s carries the marker of an early test build of this installer, which '
                               'is trusted only at the default location, so it is treated as not made '
                               'by this installer.' % path)
        return 'ours', ''
    st = os.stat(path)
    if m['path'] != real(path):
        return 'foreign', ('%s carries a marker file of this installer that was written for another '
                           'folder (%s), so it was copied or moved here; the folder is treated as not '
                           'made by this installer.' % (path, m['path']))
    if m['dev'] == st.st_dev and m['ino'] != st.st_ino:
        return 'foreign', ('%s is not the folder this installer made there: it was replaced by another '
                           'folder (a copy or a restored backup) that carries the old marker file, so it '
                           'is treated as not made by this installer.' % path)
    return 'ours', ''


def status(path, name, old_ok=False, legacy_ok=False):
    """'missing' | 'empty' | 'ours' | 'foreign' (see check)"""
    return check(path, name, old_ok, legacy_ok)[0]


def claim(path, name, title, old_ok=False, legacy_ok=False):
    """make sure we may write into path -> (marker info, True when claimed just now).
    Raises NotOurs for a folder that is not new, empty or ours; nothing is changed then."""
    s, why = check(path, name, old_ok, legacy_ok)
    if s == 'foreign':
        raise NotOurs('%s It is left alone: choose a new or empty folder.' % why)
    if s == 'ours':
        m = read_marker(path, name)
        if m['origin'] == UNKNOWN:               # a trusted legacy marker: rewritten as 'created'
            m['origin'] = CREATED
        return m, False
    if s == 'missing':
        os.makedirs(path)
        origin = CREATED
    else:
        origin = EMPTY
    write_marker(path, name, title, origin, 'installing')
    return {'origin': origin, 'state': 'installing'}, True


def plan_remove(path, name, old_ok=False, legacy_ok=False):
    """what remove() would do: 'gone' | 'remove' | 'empty' | 'not-ours'"""
    s = status(path, name, old_ok, legacy_ok)
    if s in ('missing', 'empty'):
        return 'gone'
    if s == 'foreign':
        return 'not-ours'
    origin = read_marker(path, name)['origin']
    if origin == UNKNOWN:                        # a legacy marker trusted by the caller (legacy_ok)
        origin = CREATED
    return {CREATED: 'remove', EMPTY: 'empty'}.get(origin, 'not-ours')


def _clear(path, keep):
    for n in os.listdir(path):
        if n == keep:
            continue
        p = os.path.join(path, n)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)


def remove(path, name, old_ok=False, legacy_ok=False):
    """remove a folder this installer owns -> 'removed' | 'emptied' | 'gone' | 'not-ours'.
    Everything in it goes, also files added later (the caller backs up the saves first).
    The marker goes last, so an interrupted removal can be finished by running it again."""
    what = plan_remove(path, name, old_ok, legacy_ok)
    if what in ('gone', 'not-ours'):
        return what
    _clear(path, name)
    os.remove(os.path.join(path, name))
    if what == 'remove':
        os.rmdir(path)
        return 'removed'
    return 'emptied'

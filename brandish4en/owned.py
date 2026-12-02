# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Folders this program owns (the game folder and the Wine prefix).

A small marker file inside a folder records that this installer made it. The installer writes
only into a folder that is new, empty, or carries the marker, and uninstall removes only a
marked folder:

  origin=created        the folder did not exist; uninstall removes it
  origin=existed-empty  the folder existed but was empty; uninstall empties it and keeps it
  state=installing      an install into it has started but not finished (a retry finishes it)
  state=complete        the install finished

A non-empty folder without the marker is never written to or removed.
"""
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
    """-> {'origin': ..., 'state': ...} or None when there is no marker"""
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
    return info


def write_marker(path, name, title, origin, state):
    tmp = os.path.join(path, name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write('%s\norigin=%s\nstate=%s\n' % (title, origin, state))
    os.replace(tmp, os.path.join(path, name))


def status(path, name):
    """'missing' | 'empty' | 'ours' | 'foreign'"""
    if not os.path.lexists(path):
        return 'missing'
    if not os.path.isdir(path):
        return 'foreign'
    if read_marker(path, name) is not None:
        return 'ours'
    return 'foreign' if os.listdir(path) else 'empty'


def claim(path, name, title):
    """make sure we may write into path -> (marker info, True when claimed just now).
    Raises NotOurs for a non-empty folder without the marker; nothing is changed then."""
    s = status(path, name)
    if s == 'foreign':
        raise NotOurs('%s is not empty and was not made by this installer - it is left alone. '
                      'Choose a new or empty folder.' % path)
    if s == 'ours':
        return read_marker(path, name), False
    if s == 'missing':
        os.makedirs(path)
        origin = CREATED
    else:
        origin = EMPTY
    write_marker(path, name, title, origin, 'installing')
    return {'origin': origin, 'state': 'installing'}, True


def plan_remove(path, name, legacy_ok=False):
    """what remove() would do: 'gone' | 'remove' | 'empty' | 'not-ours'.
    legacy_ok: treat a marker without a recorded origin as 'created'."""
    s = status(path, name)
    if s in ('missing', 'empty'):
        return 'gone'
    if s == 'foreign':
        return 'not-ours'
    origin = read_marker(path, name)['origin']
    if origin == UNKNOWN and legacy_ok:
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


def remove(path, name, legacy_ok=False):
    """remove a folder this installer owns -> 'removed' | 'emptied' | 'gone' | 'not-ours'.
    The marker goes last, so an interrupted removal can be finished by running it again."""
    what = plan_remove(path, name, legacy_ok)
    if what in ('gone', 'not-ours'):
        return what
    _clear(path, name)
    os.remove(os.path.join(path, name))
    if what == 'remove':
        os.rmdir(path)
        return 'removed'
    return 'emptied'

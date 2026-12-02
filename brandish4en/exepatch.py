# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""In-place patches for BR4_WIN.EXE (data/english/exe.tsv).

Every entry: file offset, length, short hash of the ORIGINAL bytes there, and the new content:
  text  English (ASCII, '\\n' = line feed, '\\\\' = backslash), NUL-padded to the length; every
        string stays at its address, so no pointer changes
  hex   a few code bytes (Wine palette fix, wider item-name box, prologue typing speed, roulette
        colour table + its lea)
Groups: 'string', 'palette' (Wine needs it: the 8-bit palette is never created otherwise),
'code', 'intro-speed' (optional: the English prologue types 2x faster).
"""
import hashlib

COLS = ['offset', 'length', 'orig', 'kind', 'value', 'group', 'label']


class PatchError(Exception):
    pass


def sha12(b):
    return hashlib.sha256(bytes(b)).hexdigest()[:12]


def unescape(s):
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append({'n': '\n', '\\': '\\'}[s[i + 1]]); i += 2
        else:
            out.append(s[i]); i += 1
    return ''.join(out)


def escape(s):
    return s.replace('\\', '\\\\').replace('\n', '\\n')


def new_bytes(e):
    n = int(e['length'])
    if e['kind'] == 'hex':
        b = bytes.fromhex(e['value'])
        if len(b) != n:
            raise PatchError('exe entry %s: hex length mismatch' % e['offset'])
        return b
    t = unescape(e['value'])
    if any(not (0x20 <= ord(c) <= 0x7E or c == '\n') for c in t):
        raise PatchError('exe entry %s: English must be ASCII' % e['offset'])
    b = t.encode('ascii')
    if len(b) >= n:
        raise PatchError('exe entry %s: English does not fit its slot' % e['offset'])
    return b + b'\0' * (n - len(b))


def apply(exe, entries, intro_speed=True):
    """-> (patched bytes, number of entries applied)"""
    d = bytearray(exe)
    used = []
    n = 0
    for e in entries:
        if e['group'] == 'intro-speed' and not intro_speed:
            continue
        o, ln = int(e['offset'], 16), int(e['length'])
        if any(a < o + ln and o < b for a, b in used):
            raise PatchError('exe entry %s overlaps another entry' % e['offset'])
        used.append((o, o + ln))
        if o + ln > len(d) or sha12(exe[o:o + ln]) != e['orig']:
            raise PatchError('BR4_WIN.EXE at 0x%x does not hold the expected original bytes' % o)
        d[o:o + ln] = new_bytes(e)
        n += 1
    return bytes(d), n

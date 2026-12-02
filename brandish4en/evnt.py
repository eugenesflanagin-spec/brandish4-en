# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Event-script pop-ups in the archive VTW_DAT6 (members NNevnt._sy, NN = map number).

A pop-up is opcode 0x2F followed by a 00-terminated string INSIDE the event bytecode. The scripts
are reached through an offset table and contain jumps, so no byte may move: the English is written
in place with exactly the byte length of the original string, padded with ASCII spaces, and the
00 after it stays where it was.

data/english/evnt.tsv: file, id, offset, length, orig, english
  file    archive member without '._sy' (e.g. 09evnt)
  offset  hex position of the string in the DECOMPRESSED member (the byte before it is 0x2F)
  length  byte length of the original string (without the 00)
  orig    12-hex sha256 prefix of the original string bytes (the Japanese is never shipped)
  english ASCII; {crlf} = 0D 0A and {xNN} = one raw byte (the original line breaks, same order)
The game draws pop-ups in its message box: 2 lines, at most 35 columns per line.
"""
import hashlib
import re

from . import lzss, vtw

COLS = ['file', 'id', 'offset', 'length', 'orig', 'english']
TAG = re.compile(r'\{(crlf|x[0-9A-F]{2})\}')
MAXCOL = 35


class EventError(Exception):
    pass


def sha12(b):
    return hashlib.sha256(bytes(b)).hexdigest()[:12]


def encode(en, length, where):
    """English (tagged) -> exactly `length` bytes (space padded)."""
    out = bytearray()
    pos = 0
    for m in TAG.finditer(en):
        out += _plain(en[pos:m.start()], where)
        out += b'\r\n' if m.group(1) == 'crlf' else bytes([int(m.group(1)[1:], 16)])
        pos = m.end()
    out += _plain(en[pos:], where)
    for seg in re.split(r'\{x13\}(?:\{x10\})?|\{crlf\}', en):
        if len(seg) > MAXCOL:
            raise EventError('%s: a line is longer than %d columns' % (where, MAXCOL))
    if len(out) > length:
        raise EventError('%s: English is %d bytes, the original string only %d' % (where, len(out), length))
    if 0 in out:
        raise EventError('%s: English must not contain a 00 byte' % where)
    return bytes(out) + b' ' * (length - len(out))


def _plain(t, where):
    if any(not 0x20 <= ord(c) <= 0x7E for c in t) or '%' in t or '{' in t or '}' in t:
        raise EventError("%s: English must be plain ASCII without '%%' or braces" % where)
    return t.encode('ascii')


def patch_member(name, dec, rows):
    """decompressed member + its rows -> patched bytes (same length). Every row is hash-checked."""
    d = bytearray(dec)
    for r in rows:
        where = '%s pop-up %s' % (name, r['id'])
        o, n = int(r['offset'], 16), int(r['length'])
        if o < 1 or o + n >= len(d) or d[o - 1] != 0x2F or d[o + n] != 0 or sha12(d[o:o + n]) != r['orig']:
            raise EventError('%s: the original text is not where the translation expects it' % where)
        d[o:o + n] = encode(r['english'], n, where)
    return bytes(d)


def apply(hdr, lib, rows, log=print):
    """(VTW_DAT6.HDR, .LIB, evnt rows) -> (new HDR, new LIB, number of pop-ups)"""
    stored = vtw.members(hdr, lib)
    by_file = {}
    for r in rows:
        by_file.setdefault(r['file'] + '._sy', []).append(r)
    override = {}
    n = 0
    for member, rs in sorted(by_file.items()):
        if member not in stored:
            raise EventError('%s is not in VTW_DAT6 of this disc' % member)
        dec, _ = lzss.decompress(stored[member])
        new = patch_member(member, dec, rs)
        override[member] = lzss.compress(new)
        n += len(rs)
        log('  %-13s %4d English pop-up(s)' % (member, len(rs)))
    h, l = vtw.pack(hdr, lib, override)
    return h, l, n

# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Character / actor names in the new-game templates VTW_SV00-04.LIB.

A template holds the save-slot name (0x20), the hero record (0x420) and per map 29 actor records
of 0x7c bytes. A name field is 14 bytes followed by 00 00. Names are padded with spaces: centred
for actors, left-aligned for the hero and the save slot (as in the originals).
English rows are keyed by (file, offset) and carry a short hash of the original name.
"""
import hashlib

FILES = ['VTW_SV%02d.LIB' % i for i in range(5)]
SIZES = {'VTW_SV04.LIB': 66828}           # others 279,180
REC = 0x7C
NAME = 14
SLOT_OFF, HERO_OFF = 0x20, 0x420
RUNTIME_OFF, RUNTIME_N = 0x2020, 98
MAP_BASE, MAP_SIZE, MAP_ACT, MAP_NACT = 0x35AC, 0x19EC, 0x8A0, 29
FW_SPACE = b'\x81\x40'


class NameError_(Exception):
    pass


def _is_lead_at(b, pos):
    i = 0
    while i < pos:
        c = b[i]
        i += 2 if (0x81 <= c <= 0x9F or 0xE0 <= c <= 0xFC) else 1
    return i != pos


def trim(raw):
    b = raw
    while True:
        if b[:1] in (b' ', b'\x00'):
            b = b[1:]
        elif b[:2] == FW_SPACE:
            b = b[2:]
        else:
            break
    while True:
        if b[-1:] in (b' ', b'\x00'):
            b = b[:-1]
        elif b[-2:] == FW_SPACE and not _is_lead_at(b, len(b) - 2):
            b = b[:-2]
        else:
            break
    return b


def decode(raw):
    return trim(raw).decode('cp932')


def sha12(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()[:12]


def fields(data, fname):
    """-> {offset: (record label, align)} for every name field that holds text"""
    if len(data) != SIZES.get(fname, 279180):
        raise NameError_('%s: unexpected size %d' % (fname, len(data)))
    for i in range(RUNTIME_N):
        o = RUNTIME_OFF + i * REC
        if trim(data[o:o + NAME]) != b'':
            raise NameError_('%s: unexpected layout (runtime record %d not blank)' % (fname, i))
    nmaps, rest = divmod(len(data) - MAP_BASE, MAP_SIZE)
    if rest:
        raise NameError_('%s: unexpected size' % fname)
    cand = [('slot', SLOT_OFF, 'left'), ('hero', HERO_OFF, 'left')]
    for m in range(1, nmaps):
        for r in range(MAP_NACT):
            cand.append(('map%02d.r%02d' % (m, r), MAP_BASE + m * MAP_SIZE + MAP_ACT + r * REC, 'center'))
    out = {}
    for lab, o, al in cand:
        if data[o + NAME:o + NAME + 2] != b'\x00\x00':
            raise NameError_('%s 0x%x: unexpected layout' % (fname, o))
        if trim(data[o:o + NAME]):
            out[o] = (lab, al)
    return out


def pad(e, align):
    left = (NAME - len(e)) // 2 if align == 'center' else 0
    return (' ' * left + e + ' ' * (NAME - len(e) - left)).encode('ascii')


def check_english(e, where):
    if any(not 0x20 <= ord(c) <= 0x7E for c in e) or '%' in e:
        raise NameError_('%s: English name must be printable ASCII without %%' % where)
    if e.strip() != e or not e or len(e) > NAME:
        raise NameError_('%s: English name %r has bad spacing or is longer than %d' % (where, e, NAME))


def apply(originals, rows):
    """originals = {file: bytes}; rows = [{'file','offset','record','align','orig','english'}]
    -> ({file: new bytes}, number of fields written). Checks every row against the original."""
    out = {f: bytearray(originals[f]) for f in FILES}
    valid = {f: fields(originals[f], f) for f in FILES}
    allowed = {f: set() for f in FILES}
    n = 0
    for r in rows:
        f, o = r['file'], int(r['offset'], 16)
        where = '%s 0x%05x' % (f, o)
        if f not in valid or o not in valid[f] or valid[f][o] != (r['record'], r['align']):
            raise NameError_('%s: not a name field of this disc' % where)
        if sha12(decode(originals[f][o:o + NAME])) != r['orig']:
            raise NameError_('%s: original name differs from the one the translation was made for' % where)
        check_english(r['english'], where)
        out[f][o:o + NAME] = pad(r['english'], r['align'])
        allowed[f].update(range(o, o + NAME))
        n += 1
    for f in FILES:                       # nothing outside the listed name fields may change
        a, b = originals[f], out[f]
        if len(a) != len(b) or any(a[i] != b[i] and i not in allowed[f] for i in range(len(a))):
            raise NameError_('%s: bytes changed outside the name fields (internal error)' % f)
    return {f: bytes(v) for f, v in out.items()}, n

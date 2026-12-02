# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Message files messNN._sy and the item name list itemlist._sy (archive VTW_DAT0).

dump_*()  turns the player's ORIGINAL decompressed file into rows (offset, refs, tagged text). The
          row number is the key of the English data (data/english/<file>.tsv). Nothing is written
          to disk: the original text only lives in memory during the install.
rebuild() writes the file again with English rows swapped in. The original file is the skeleton:
          pointer table / item records, the gaps between strings and binary records are copied;
          only the text spans change and every pointer is re-computed (pointer ids never move).

Tags used in the English text (one control byte each, plus parameters):
  {n} 02 new line | {clr} 03 clear window | {wait} 04 key wait (dialog) | {wait:NN} 04 NN timed
  pause (auto-text renderers) | {speaker:NN} 06 NN | {name:TEXT} 07 TEXT 00 | {col:NN} 09 NN
  | {chr:NN} 0A NN | {var:NN,MM} 0B | {num:NN,MM} 0C | {str:NN,MM} 0D | {xNN} other byte
  | {@pN} entry point: pointer N enters the string here (no bytes) | {{ literal '{'
"""
import hashlib
import re
import struct

from . import lzss


class TextError(Exception):
    pass


def is_lead(b):
    return 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC


def sha12(s):
    """short hash of an original string (mismatch check; the original text is never shipped)."""
    return hashlib.sha256(s.encode('utf-8')).hexdigest()[:12]


# ------------------------------------------------------------------ tagging
def _text_piece(bs):
    out = []
    i = 0
    while i < len(bs):
        b = bs[i]
        n = 2 if is_lead(b) and i + 1 < len(bs) else 1
        chunk = bs[i:i + n]
        try:
            s = chunk.decode('cp932')
            if s.encode('cp932') != chunk:
                raise ValueError
            out.append(s.replace('{', '{{'))
        except (UnicodeDecodeError, ValueError):
            out.append(''.join('{x%02X}' % c for c in chunk))
        i += n
    return ''.join(out)


def tokenize_msg(d, p, end, wait_param=False, marks=None):
    """one message from p -> (tagged string, position after the 00, terminated?)"""
    out = []
    txt = bytearray()

    def flush():
        if txt:
            out.append(_text_piece(bytes(txt))); txt.clear()
    start = p
    while p < end:
        if marks and p != start and p in marks:
            flush(); out.append('{@%s}' % marks[p])
        b = d[p]
        if b >= 0x20:
            if is_lead(b) and p + 1 < end:
                txt += d[p:p + 2]; p += 2
            else:
                txt.append(b); p += 1
            continue
        flush()
        p += 1
        if b == 0:
            return ''.join(out), p, True
        if b == 2:
            out.append('{n}')
        elif b == 3:
            out.append('{clr}')
        elif b == 4:
            if wait_param:
                out.append('{wait:%02X}' % d[p]); p += 1
            else:
                out.append('{wait}')
        elif b == 6:
            out.append('{speaker:%02X}' % d[p]); p += 1
        elif b == 7:
            q = d.index(0, p, end) if 0 in d[p:end] else end
            out.append('{name:%s}' % _text_piece(d[p:q])); p = q + 1
        elif b == 9:
            out.append('{col:%02X}' % d[p]); p += 1
        elif b == 10:
            out.append('{chr:%02X}' % d[p]); p += 1
        elif b == 11:
            out.append('{var:%02X,%02X}' % (d[p], d[p + 1])); p += 2
        elif b == 12:
            out.append('{num:%02X,%02X}' % (d[p], d[p + 1])); p += 2
        elif b == 13:
            out.append('{str:%02X,%02X}' % (d[p], d[p + 1])); p += 2
        else:
            out.append('{x%02X}' % b)
    flush()
    return ''.join(out), p, False


TAG = re.compile(r'\{\{|\{(@[p0-9,]+|[a-z]+|x[0-9A-F]{2})(?::([^}]*))?\}')
CODE = {'n': 2, 'clr': 3, 'wait': 4, 'speaker': 6, 'name': 7, 'col': 9, 'chr': 10,
        'var': 11, 'num': 12, 'str': 13}


def encode_tagged(s):
    """tagged string -> bytes (without the final 00)."""
    out = bytearray()
    pos = 0
    for m in TAG.finditer(s):
        out += s[pos:m.start()].encode('cp932')
        pos = m.end()
        if m.group(0) == '{{':
            out += b'{'; continue
        name, arg = m.group(1), m.group(2)
        if name.startswith('@'):
            continue
        if name.startswith('x') and len(name) == 3:
            out.append(int(name[1:], 16)); continue
        out.append(CODE[name])
        if name == 'name':
            out += encode_tagged(arg) + b'\0'
        elif arg is not None:
            out += bytes(int(x, 16) for x in arg.split(','))
    out += s[pos:].encode('cp932')
    return bytes(out)


# ------------------------------------------------------------------ dump (original file -> rows)
def table_of(d):
    """u16 pointer table at the start; it ends at the smallest pointer it contains."""
    first = struct.unpack_from('<H', d, 0)[0]
    i = 0
    while i < first:
        v = struct.unpack_from('<H', d, i)[0]; i += 2
        if v >= i:
            first = min(first, v)
    return list(struct.unpack_from('<%dH' % (i // 2), d))


def dump_mess(name, d):
    ptrs = table_of(d)
    tend = len(ptrs) * 2
    refs = {}
    for i, p in enumerate(ptrs):
        refs.setdefault(p, []).append(i)
    binary = {}
    if name == 'mess06._sy':
        # entry 0 = 10-byte binary records ending with 00 00 (a code table, not text)
        s = ptrs[0]; e = s
        while d[e] or d[e + 1]:
            e += 10
        binary[s] = e + 2
    marks = {o: 'p' + ','.join(map(str, v)) for o, v in refs.items()}
    rows, problems = [], []
    p = tend
    wait_param = (name == 'mess13._sy')
    while p < len(d):
        if p in binary:
            rows.append((p, 'p' + ','.join(map(str, refs.get(p, []))) + ' BINARY-records',
                         '{raw:%s}' % d[p:binary[p]].hex()))
            p = binary[p]; continue
        if d[p] == 0:
            if p in refs:
                rows.append((p, 'p' + ','.join(map(str, refs[p])), ''))
            p += 1; continue
        s, q, ok = tokenize_msg(d, p, len(d), wait_param, marks)
        if wait_param:
            # mess13 serves two renderers: 04 NN = timed pause (auto text) or 04 = key wait
            # (dialog). Dialog if the plain parse uses {col:..} or the timed parse gives 0-4 ticks.
            s2, q2, ok2 = tokenize_msg(d, p, len(d), False, marks)
            if ok2 and ('{col:' in s2 or re.search(r'\{wait:0[0-4]\}', s)):
                s, q, ok = s2, q2, ok2
        if p in refs:
            r = 'p' + ','.join(map(str, refs[p]))
        elif p >= 2 and d[p - 1] == 0 and d[p - 2] != 0:
            r = 'cont'
        elif name == 'mess00._sy':
            r = 'footer'
        else:
            r = 'unreferenced'
        inner = [marks[x] for x in sorted(marks) if p < x < q]
        if inner:
            r += ' +inner ' + ' '.join(inner)
        if not ok:
            problems.append('%s: unterminated string at %x' % (name, p))
        if encode_tagged(s) + (b'\0' if ok else b'') != d[p:q]:
            problems.append('%s: round-trip mismatch at %x' % (name, p))
        rows.append((p, r, s))
        p = q
    return rows, problems


def dump_itemlist(d):
    recs = []
    i, end = 0, len(d)
    while i + 31 <= end:
        np_ = struct.unpack_from('<H', d, i + 0x1D)[0]
        end = min(end, np_)
        recs.append((i // 31, np_, struct.unpack_from('<I', d, i + 0x19)[0]))
        i += 31
    refs = {}
    for n, o, price in recs:
        refs.setdefault(o, []).append('item%d(price %d)' % (n, price))
    rows, problems = [], []
    p = i
    while p < len(d):
        if d[p] == 0:
            p += 1; continue
        s, q, ok = tokenize_msg(d, p, len(d))
        if encode_tagged(s) + b'\0' != d[p:q]:
            problems.append('itemlist: round-trip mismatch at %x' % p)
        rows.append((p, ','.join(refs.get(p, ['unreferenced'])), s))
        p = q
    return rows, problems


def dump(name, d):
    """-> list of {'id','off','refs','jp','en'} (en empty)"""
    rows, problems = dump_itemlist(d) if name == 'itemlist._sy' else dump_mess(name, d)
    if problems:
        raise TextError('%s: the original file does not parse cleanly (%s)' % (name, problems[0]))
    return [{'id': i, 'off': off, 'refs': refs, 'jp': s, 'en': ''}
            for i, (off, refs, s) in enumerate(rows)]


# ------------------------------------------------------------------ rebuild (rows -> new file)
PRINTF_FILES = {'mess00._sy', 'mess20._sy', 'itemlist._sy'}   # drawn by the printf-style renderer
NAME_MAX = 14


def encode_marked(s, english=False, printf=False, where=''):
    """tagged string -> (bytes without the final 00, {marker: byte position})."""
    out = bytearray()
    marks = {}

    def text(t):
        if english:
            for ch in t:
                if not 0x20 <= ord(ch) <= 0x7E:
                    raise TextError('%s: character %r is not half-width ASCII' % (where, ch))
            if '%' in t:
                if not printf:
                    raise TextError("%s: '%%' cannot be shown in dialog text" % where)
                t = t.replace('%', '%%')
        return t.encode('cp932')

    pos = 0
    for m in TAG.finditer(s):
        out += text(s[pos:m.start()])
        pos = m.end()
        if m.group(0) == '{{':
            out += b'{'; continue
        name, arg = m.group(1), m.group(2)
        if name.startswith('@'):
            marks[name[1:]] = len(out); continue
        if name.startswith('x') and len(name) == 3:
            out.append(int(name[1:], 16)); continue
        if name not in CODE:
            raise TextError('%s: unknown tag {%s}' % (where, name))
        out.append(CODE[name])
        if name == 'name':
            if english:
                nb, _ = encode_marked(arg, True, False, where)
                if b'%' in nb:
                    raise TextError("%s: '%%' in a {name:} tag" % where)
                if len(nb) > NAME_MAX:
                    raise TextError('%s: {name:%s} is longer than %d bytes' % (where, arg, NAME_MAX))
            else:
                nb = encode_tagged(arg)
            out += nb + b'\0'
        elif arg is not None:
            try:
                out += bytes(int(x, 16) for x in arg.split(','))
            except ValueError:
                raise TextError('%s: bad tag argument %s' % (where, m.group(0)))
        elif name in ('speaker', 'col', 'chr', 'var', 'num', 'str'):
            raise TextError('%s: tag %s needs an argument' % (where, m.group(0)))
    out += text(s[pos:])
    return bytes(out), marks


def pointer_slots(name, d):
    """[(slot position, original target)], end of the table/records"""
    if name == 'itemlist._sy':
        slots, i, end = [], 0, len(d)
        while i + 31 <= end:
            t = struct.unpack_from('<H', d, i + 0x1D)[0]
            end = min(end, t)
            slots.append((i + 0x1D, t))
            i += 31
        return slots, i
    ptrs = table_of(d)
    return [(2 * i, p) for i, p in enumerate(ptrs)], 2 * len(ptrs)


def ref_ids(refs):
    tok = refs.split(' ', 1)[0]
    if not tok.startswith('p') or tok == 'p':
        return []
    return [int(x) for x in tok[1:].split(',') if x]


def rebuild(name, rows, d):
    """-> (new decompressed bytes, number of English rows). Every pointer is checked."""
    printf = name in PRINTF_FILES
    slots, body_start = pointer_slots(name, d)
    rows = sorted(rows, key=lambda r: r['off'])
    out = bytearray(d[:body_start])
    posmap, expect = {}, {}
    cur = body_start
    changed = 0
    for r in rows:
        where = '%s row %d' % (name, r['id'])
        o = r['off']
        if o < cur:
            raise TextError('%s: overlaps the previous row' % where)
        out += d[cur:o]
        jp = r['jp']
        if jp.startswith('{raw:'):
            raw = bytes.fromhex(jp[5:-1])
            if r['en']:
                raise TextError('%s: binary record row cannot be translated' % where)
            posmap[o] = len(out)
            out += raw
            cur = o + len(raw)
            continue
        jb, jmarks = encode_marked(jp)
        if d[o:o + len(jb)] != jb:
            raise TextError('%s: text does not match the original bytes' % where)
        term = o + len(jb) < len(d) and d[o + len(jb)] == 0
        span = len(jb) + (1 if term else 0)
        if r['en']:
            nb, nmarks = encode_marked(r['en'], True, printf, where)
            if set(nmarks) != set(jmarks):
                raise TextError('%s: English must keep the entry markers %s' % (where, sorted(jmarks)))
            if not nb:
                raise TextError('%s: English encodes to nothing' % where)
            changed += 1
        else:
            nb, nmarks = jb, jmarks
        new = len(out)
        posmap[o] = new
        expect[o] = nb + b'\0'
        for k, v in jmarks.items():
            posmap[o + v] = new + nmarks[k]
            expect[o + v] = nb[nmarks[k]:] + b'\0'
        out += nb
        if term or r['en']:
            out.append(0)
        cur = o + span
    out += d[cur:]
    by_target = {}
    for idx, (slot, t) in enumerate(slots):
        by_target.setdefault(t, []).append(idx)
    if name != 'itemlist._sy':
        for r in rows:
            if sorted(ref_ids(r['refs'])) != sorted(by_target.get(r['off'], [])):
                raise TextError('%s row %d: references do not match the pointer table' % (name, r['id']))
    for slot, t in slots:
        if t not in posmap:
            raise TextError('%s: pointer at %X is not a row start or marker' % (name, slot))
        nt = posmap[t]
        if nt > 0xFFFF:
            raise TextError('%s: pointer target does not fit in 16 bits' % name)
        struct.pack_into('<H', out, slot, nt)
    limit = lzss.limit_for(name)
    if limit and len(out) > limit:
        raise TextError('%s: rebuilt file is %d bytes, the game buffer is %d' % (name, len(out), limit))
    for slot, t in slots:                         # every pointer lands on the expected bytes
        e = expect.get(t)
        if e is None:
            continue
        nt = struct.unpack_from('<H', out, slot)[0]
        if out[nt:nt + len(e)] != e:
            raise TextError('%s: pointer at %X does not land on its string (internal error)' % (name, slot))
    return bytes(out), changed

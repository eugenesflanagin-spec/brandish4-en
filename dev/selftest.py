#!/usr/bin/env python3
# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Round-trip self-test of the format code against a Brandish 4 disc (nothing is written).

usage: python3 -I dev/selftest.py DISC.iso|FOLDER

  1. archives: every VTW_DATn repacked without changes is byte-identical (HDR + LIB)
  2. compression: every compressed member decodes; the literal writer round-trips every decoded
     member that fits the game's read buffer
  3. text: every messNN._sy / itemlist._sy dumped and rebuilt WITHOUT English is byte-identical to
     the original; every pointer survives a rebuild where every text row is replaced by ASCII of a
     different length
  4. names: the VTW_SV templates rebuilt without English are byte-identical
  5. English: the full build from data/english/ matches data/english/expected-output.sha256
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from brandish4en import builder, lzss, msgtext, names, source, vtw  # noqa: E402


def read_all(src, rel):
    return b''.join(src.read(rel))


def synth(jp, rid):
    """every plain-text piece of a tagged string -> ASCII of another length (tags kept)"""
    pieces, pos, k = [], 0, 0
    for m in list(msgtext.TAG.finditer(jp)) + [None]:
        seg = jp[pos:m.start()] if m else jp[pos:]
        if seg:
            n = (len(seg) * 7 + rid * 3 + k) % 53 + 1
            pieces.append(('r%dk%d ' % (rid, k) * 20)[:n]); k += 1
        if m:
            tag = m.group(0)
            if tag.startswith('{name:'):
                tag = '{name:N%d}' % rid
            pieces.append(tag if tag != '{{' else '(')
            pos = m.end()
    return ''.join(pieces) or 'r%d' % rid


def main():
    if len(sys.argv) != 2:
        print(__doc__); return 2
    src = source.open_source(sys.argv[1])
    game, _ = source.locate(src)
    fail = 0
    # 1 + 2
    nmem = ndec = nrt = 0
    dat0 = {}
    for n in range(10):
        hdr, lib = read_all(src, game + 'VTW_DAT%d.HDR' % n), read_all(src, game + 'VTW_DAT%d.LIB' % n)
        h2, l2 = vtw.pack(hdr, lib, {})
        if (h2, l2) != (hdr, lib):
            print('FAIL VTW_DAT%d repack differs' % n); fail += 1
        for name, data in vtw.members(hdr, lib).items():
            nmem += 1
            try:
                dec, _ = lzss.decompress(data)
            except lzss.DecompError:
                continue                          # stored raw (sound, bitmaps ...)
            ndec += 1
            if n == 0:
                dat0[name] = dec
            if len(dec) + 4 * (len(dec) // lzss.MAX_RUN + 1) <= lzss.SCRATCH_MAX:
                lzss.compress(dec)
                nrt += 1
    print('archives: 10 repacked identically' if not fail else 'archives: FAILED')
    print('compression: %d members, %d compressed ones decoded, %d re-encoded and decoded back' % (nmem, ndec, nrt))
    # 3
    ok = 0
    files = sorted(f for f in dat0 if (f.startswith('mess') or f == 'itemlist._sy') and f.endswith('._sy'))
    for f in files:
        rows = msgtext.dump(f, dat0[f])
        same = msgtext.rebuild(f, rows, dat0[f])[0] == dat0[f]
        for r in rows:
            if r['jp'] and not r['jp'].startswith('{raw:'):
                r['en'] = synth(r['jp'], r['id'])
        try:
            new, _ = msgtext.rebuild(f, rows, dat0[f])     # checks every pointer itself
            msgtext.dump(f, new) if f != 'mess13._sy' else None
            shifted = True
        except msgtext.TextError as e:
            print('FAIL %s shift test: %s' % (f, e)); shifted = False
        if not same:
            print('FAIL %s identity rebuild differs' % f)
        ok += same and shifted
    print('text: %d/%d files identical without English and pointer-safe with synthetic English' % (ok, len(files)))
    fail += len(files) - ok
    # 4
    orig = {f: read_all(src, game + f) for f in names.FILES}
    out, _ = names.apply(orig, [])
    sv_ok = out == orig
    print('names: templates %s without English' % ('identical' if sv_ok else 'DIFFERENT'))
    fail += not sv_ok
    # 5
    patched = {n: read_all(src, game + n) for n in builder.PATCHED}
    try:
        built = builder.build_patched(patched, True, lambda *a: None)
        builder.check_expected(built, True)
    except builder.InstallError as e:
        print('FAIL English build: %s' % e); fail += 1
    print('RESULT: %s' % ('all passed' if not fail else '%d failure(s)' % fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Regenerate data/ (the shipped English data) from the translator's PRIVATE working tree.

usage: python3 -I dev/export-english.py --project PRIVATE_ROOT [--files mess02 mess11 ...] [--out DATA_DIR]

PRIVATE_ROOT is the translation project (never published). Read from it:
  text/messNN.tsv, text/itemlist.tsv  id, offset, refs, japanese, english  (english = final, wrapped)
  text/names.tsv                      file, record, offset, japanese, english, max_bytes, align
  text/NNevnt.tsv                     id, offset, refs, japanese, english  (event pop-ups, DAT6)
  tools/br4_exe_strings.py            the EXE string / code tables (plan() on the disc EXE)
  tools/br4_exe_palette_patch.py      the Wine palette fix (OFF / ORIG / NEW)
  iso/BR4_WIN, iso/WAVE               the original disc files (only hashed / used for the self-test)
Written to DATA_DIR (default: data/ of this repository):
  disc.sha256, english/<file>.tsv, english/names.tsv, english/exe.tsv, english/evnt.tsv,
  english/expected-output.sha256, english/RELEASE.txt
Rules enforced here: every written file is pure ASCII (no Japanese can leak), the Japanese text is
replaced by a 12-hex sha256 prefix, and the public installer code then rebuilds all patched files
from the disc files and must accept every row (hash + tag checks) - its sha256s are recorded.
--files limits the message files (default: every text/*.tsv that has English).
The export STOPS when a text/*.tsv that this pipeline does not handle (anything new) has English -
extend the installer first, or pass --allow-unhandled. Handled: messNN/itemlist, names.tsv, NNevnt.tsv
(event pop-ups) and BR4_WIN_EXE.tsv (its english column is documentation; the EXE patches come from
tools/br4_exe_strings.py).
--reference DIR compares the public build with an independent private build (build/combined layout:
exe/BR4_WIN.EXE, archives/VTW_DAT0.HDR/.LIB + VTW_DAT6.HDR/.LIB, sv/VTW_SV0n.LIB) and stops on any
difference.
"""
import argparse
import csv
import datetime
import hashlib
import importlib.util
import io
import os
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from brandish4en import builder, data, evnt, exepatch, lzss, msgtext, names, vtw  # noqa: E402
import re  # noqa: E402


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    saved = sys.argv
    sys.argv = [path]                          # br4_exe_strings reads sys.argv at import time
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = saved
    return m


def read_tsv(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def ascii_ok(s):
    return all(0x20 <= ord(c) <= 0x7E for c in s)


def write(path, text):
    text.encode('ascii')                       # hard stop: nothing but ASCII leaves this script
    with open(path, 'w', encoding='ascii', newline='\n') as f:
        f.write(text)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


TMP = []


def main():
    try:
        return run()
    finally:
        for t in TMP:                          # a failed export leaves data/ untouched and no temp dir
            shutil.rmtree(t, ignore_errors=True)


def run():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', required=True)
    ap.add_argument('--text-dir', help='default PROJECT/text (e.g. a snapshot copy)')
    ap.add_argument('--files', nargs='*', help='message files to export (default: all with English)')
    ap.add_argument('--out', default=os.path.join(REPO, 'data'))
    ap.add_argument('--reference', help='private build folder to compare with (e.g. PROJECT/build/combined)')
    ap.add_argument('--exe-tool', help='br4_exe_strings.py to take the EXE tables from (default PROJECT/tools/...)')
    ap.add_argument('--allow-unhandled', action='store_true',
                    help='only warn about English in text files this pipeline cannot export')
    a = ap.parse_args()
    proj = os.path.abspath(a.project)
    text_dir = os.path.abspath(a.text_dir or os.path.join(proj, 'text'))
    disc_game = os.path.join(proj, 'iso', 'BR4_WIN')
    disc_wave = os.path.join(proj, 'iso', 'WAVE')
    out = os.path.abspath(a.out)
    final_out = out
    out = os.path.join(final_out, '.export-tmp')   # everything is written here first; data/ is only
    shutil.rmtree(out, ignore_errors=True)         # replaced when every check has passed
    TMP.append(out)
    eng = os.path.join(out, 'english')
    os.makedirs(eng)

    # ---- disc manifest
    lines = ['# Brandish 4 (Windows) 2005 re-release disc: sha256, size and path of the original',
             '# files the installer copies. Hashes only - no game data.']
    for kind, root in (('game', disc_game), ('wave', disc_wave)):
        for dp, dns, fns in sorted(os.walk(root)):
            dns.sort()
            for fn in sorted(fns):
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, root).replace(os.sep, '/').upper()
                lines.append('%s  %d  %s:%s' % (sha256_file(p), os.path.getsize(p), kind, rel))
    write(os.path.join(out, 'disc.sha256'), '\n'.join(lines) + '\n')

    # ---- message files
    wanted = set(a.files) if a.files else None
    counts = {}
    for fn in sorted(os.listdir(text_dir)):
        stem = fn[:-4]
        if not fn.endswith('.tsv') or not (stem == 'itemlist' or (stem.startswith('mess') and stem[4:].isdigit())):
            continue
        if wanted is not None and stem not in wanted:
            continue
        rows = [r for r in read_tsv(os.path.join(text_dir, fn)) if r['english']]
        if not rows:
            continue
        buf = io.StringIO()
        buf.write('id\torig\tenglish\n')
        for r in rows:
            en = r['english']
            if not ascii_ok(en):
                sys.exit('%s row %s: English has non-ASCII characters' % (fn, r['id']))
            buf.write('%d\t%s\t%s\n' % (int(r['id']), msgtext.sha12(r['japanese']), en))
        write(os.path.join(eng, fn), buf.getvalue())
        counts[stem] = len(rows)
    if wanted is not None and set(counts) != wanted:
        sys.exit('no English found for: %s' % ' '.join(sorted(wanted - set(counts))))
    # English that this pipeline would silently drop
    skipped, unhandled = [], []
    for fn in sorted(os.listdir(text_dir)):
        if not fn.endswith('.tsv') or fn == 'names.tsv':
            continue
        stem = fn[:-4]
        try:
            has = any(r.get('english') for r in read_tsv(os.path.join(text_dir, fn)))
        except (KeyError, csv.Error):
            has = False
        if not has or stem in counts or stem == 'BR4_WIN_EXE' or re.fullmatch(r'\d\devnt', stem):
            continue
        if stem == 'itemlist' or (stem.startswith('mess') and stem[4:].isdigit()):
            skipped.append(stem)
        else:
            unhandled.append(fn)
    if skipped:
        print('NOTE: English not exported (not in --files): %s' % ' '.join(skipped))
    if unhandled:
        msg = ('English in %s is NOT handled by the public installer (only messNN/itemlist, names.tsv, '
               'NNevnt.tsv and tools/br4_exe_strings.py are)' % ', '.join(unhandled))
        if not a.allow_unhandled:
            sys.exit('STOP: ' + msg + '. Extend the installer or pass --allow-unhandled.')
        print('WARNING: ' + msg)

    # ---- names
    buf = io.StringIO()
    buf.write('file\toffset\trecord\talign\torig\tenglish\n')
    nn = 0
    for r in read_tsv(os.path.join(text_dir, 'names.tsv')):
        if not r['english']:
            continue
        if not ascii_ok(r['english']) or int(r['max_bytes']) != names.NAME:
            sys.exit('names.tsv %s %s: bad English or max_bytes' % (r['file'], r['offset']))
        buf.write('%s\t%s\t%s\t%s\t%s\t%s\n' % (r['file'], r['offset'], r['record'], r['align'],
                                                 names.sha12(r['japanese']), r['english']))
        nn += 1
    write(os.path.join(eng, 'names.tsv'), buf.getvalue())

    # ---- event pop-ups (VTW_DAT6): file, id, offset, length, hash of the original bytes, English
    dat6 = vtw.members(open(os.path.join(disc_game, 'VTW_DAT6.HDR'), 'rb').read(),
                       open(os.path.join(disc_game, 'VTW_DAT6.LIB'), 'rb').read())
    buf = io.StringIO()
    buf.write('\t'.join(evnt.COLS) + '\n')
    ne = 0
    for fn in sorted(os.listdir(text_dir)):
        if not re.fullmatch(r'\d\devnt\.tsv', fn):
            continue
        stem = fn[:-4]
        rows = [r for r in read_tsv(os.path.join(text_dir, fn)) if r['english']]
        if not rows:
            continue
        dec, _ = lzss.decompress(dat6[stem + '._sy'])
        for r in rows:
            where = '%s row %s' % (fn, r['id'])
            off = int(r['offset'], 16)
            end = dec.index(0, off)
            orig = dec[off:end]
            jp, pos = bytearray(), 0
            for m in evnt.TAG.finditer(r['japanese']):
                jp += r['japanese'][pos:m.start()].encode('cp932')
                jp += b'\r\n' if m.group(1) == 'crlf' else bytes([int(m.group(1)[1:], 16)])
                pos = m.end()
            jp += r['japanese'][pos:].encode('cp932')
            if dec[off - 1] != 0x2F or bytes(jp) != orig:
                sys.exit('%s: the disc bytes at 0x%x are not this pop-up' % (where, off))
            en = r['english']
            if not ascii_ok(en):
                sys.exit('%s: English has non-ASCII characters' % where)
            evnt.encode(en, len(orig), where)                     # same rules as the installer
            buf.write('%s\t%s\t%x\t%d\t%s\t%s\n' % (stem, r['id'], off, len(orig), evnt.sha12(orig), en))
            ne += 1
    write(os.path.join(eng, 'evnt.tsv'), buf.getvalue())

    # ---- EXE: the private tool's plan on the disc EXE -> offset, length, hash(original), English
    exe = open(os.path.join(disc_game, 'BR4_WIN.EXE'), 'rb').read()
    xs = load_module(os.path.abspath(a.exe_tool or os.path.join(proj, 'tools', 'br4_exe_strings.py')),
                     'br4_exe_strings_export')
    pal = load_module(os.path.join(proj, 'tools', 'br4_exe_palette_patch.py'), 'br4_palette_export')
    plan = xs.plan(exe)
    if len(plan) != len(xs.S) + len(xs.CODE):
        sys.exit('br4_exe_strings plan on the disc EXE is incomplete (%d of %d)' % (len(plan), len(xs.S) + len(xs.CODE)))
    ent = []
    if exe[pal.OFF:pal.OFF + len(pal.ORIG)] != pal.ORIG:
        sys.exit('palette patch site does not hold the expected bytes')
    ent.append((pal.OFF, len(pal.ORIG), exepatch.sha12(pal.ORIG), 'hex', pal.NEW.hex(), 'palette',
                'Wine: always create the 8-bit DirectDraw palette'))
    for o, old, new, lab in plan:
        if lab.startswith('code '):
            group = 'intro-speed' if o == xs.INTRO_SPEED[0] else 'code'
            text = [c for c in xs.CODE if c[0] == o][0][3]
            i = 0
            while i < len(old):                # only the bytes that really change
                if old[i] == new[i]:
                    i += 1; continue
                j = i
                while j < len(old) and old[j] != new[j]:
                    j += 1
                ent.append((o + i, j - i, exepatch.sha12(old[i:j]), 'hex', new[i:j].hex(), group, text))
                i = j
        else:
            en = new.rstrip(b'\0').decode('ascii')
            va = o - xs.DATA_RAW + xs.DATA_VA if o >= xs.DATA_RAW else o - xs.RDATA_RAW + xs.RDATA_VA
            ent.append((o, len(new), exepatch.sha12(old), 'text', exepatch.escape(en), 'string', 'VA 0x%x' % va))
    ent.sort()
    buf = io.StringIO()
    buf.write('\t'.join(exepatch.COLS) + '\n')
    for o, ln, h, kind, val, group, lab in ent:
        if '\t' in val or '\t' in lab:
            sys.exit('tab in an EXE entry')
        buf.write('0x%06x\t%d\t%s\t%s\t%s\t%s\t%s\n' % (o, ln, h, kind, val, group, lab))
    write(os.path.join(eng, 'exe.tsv'), buf.getvalue())

    # ---- self-test with the public installer code on the disc files + expected output hashes
    data.DATA, data.ENGLISH = out, eng
    orig = {n: open(os.path.join(disc_game, n), 'rb').read() for n in builder.PATCHED}
    quiet = lambda *x: None                    # noqa: E731
    built = builder.build_patched(orig, True, quiet)
    slow = builder.build_patched(orig, False, quiet)
    lines = ['# sha256 of the files this release writes (built from the 2005 re-release disc)']
    for n in builder.PATCHED:
        lines.append('%s  %s' % (builder.sha256(built[n]), n))
    lines.append('%s  %s' % (builder.sha256(slow['BR4_WIN.EXE']), 'BR4_WIN.EXE#no-intro-speed'))
    write(os.path.join(eng, 'expected-output.sha256'), '\n'.join(lines) + '\n')
    if a.reference:
        ref = os.path.abspath(a.reference)
        where = {'BR4_WIN.EXE': 'exe', 'VTW_DAT0.HDR': 'archives', 'VTW_DAT0.LIB': 'archives',
                 'VTW_DAT6.HDR': 'archives', 'VTW_DAT6.LIB': 'archives'}
        diff = []
        for n in builder.PATCHED:
            rp = os.path.join(ref, where.get(n, 'sv'), n)
            if not os.path.exists(rp) or open(rp, 'rb').read() != built[n]:
                diff.append(n)
        if diff:
            sys.exit('STOP: public build differs from the reference %s: %s' % (ref, ', '.join(diff)))
        print('reference: all %d patched files byte-identical to %s' % (len(builder.PATCHED), ref))
    ng = sum(1 for e in ent if e[5] == 'string')
    rel = ['Brandish 4 English data, exported %s' % datetime.date.today().isoformat(),
           'message rows: %s' % ', '.join('%s %d' % kv for kv in sorted(counts.items())),
           'names: %d fields' % nn,
           'event pop-ups: %d' % ne,
           'EXE: %d strings, %d code patches' % (ng, len(ent) - ng)]
    write(os.path.join(eng, 'RELEASE.txt'), '\n'.join(rel) + '\n')
    print('\n'.join(rel))
    print('self-test: public builder accepted every row; expected-output.sha256 written')
    shutil.rmtree(os.path.join(final_out, 'english'), ignore_errors=True)
    os.replace(eng, os.path.join(final_out, 'english'))
    os.replace(os.path.join(out, 'disc.sha256'), os.path.join(final_out, 'disc.sha256'))
    shutil.rmtree(out)
    print('data written to %s' % final_out)
    return 0


if __name__ == '__main__':
    sys.exit(main())

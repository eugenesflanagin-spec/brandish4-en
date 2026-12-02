# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""The English data shipped with the program (data/). All files are plain ASCII TSV.

data/disc.sha256           sha256, size and path of every original file the installer copies
                           (game:<path inside the game folder>, wave:<music file>)
data/english/messNN.tsv    id, orig, english       (id = row of the dumped original file,
data/english/itemlist.tsv                           orig = short hash of the original string)
data/english/names.tsv     file, offset, record, align, orig, english
data/english/exe.tsv       offset, length, orig, kind, value, group, label
data/english/evnt.tsv      file, id, offset, length, orig, english   (event pop-ups, VTW_DAT6)
data/english/expected-output.sha256   sha256 of every patched file this release produces
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), 'data')
ENGLISH = os.path.join(DATA, 'english')


class DataError(Exception):
    pass


def read_tsv(path):
    with open(path, encoding='ascii', newline='') as f:
        lines = f.read().split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    head = lines[0].split('\t')
    rows = []
    for n, ln in enumerate(lines[1:], 2):
        if not ln or ln.startswith('#'):
            continue
        cells = ln.split('\t')
        if len(cells) != len(head):
            raise DataError('%s:%d: expected %d columns' % (os.path.basename(path), n, len(head)))
        rows.append(dict(zip(head, cells)))
    return head, rows


NOT_MESSAGES = ('names.tsv', 'exe.tsv', 'evnt.tsv')


def message_files():
    """-> {archive member name: {id: (orig hash, english)}}"""
    out = {}
    for fn in sorted(os.listdir(ENGLISH)):
        if not fn.endswith('.tsv') or fn in NOT_MESSAGES:
            continue
        head, rows = read_tsv(os.path.join(ENGLISH, fn))
        if head != ['id', 'orig', 'english']:
            raise DataError('%s: unexpected columns' % fn)
        member = fn[:-4] + '._sy'
        d = {}
        for r in rows:
            i = int(r['id'])
            if i in d:
                raise DataError('%s: duplicate id %d' % (fn, i))
            d[i] = (r['orig'], r['english'])
        out[member] = d
    return out


def names_rows():
    path = os.path.join(ENGLISH, 'names.tsv')
    if not os.path.exists(path):
        return []
    return read_tsv(path)[1]


def exe_entries():
    path = os.path.join(ENGLISH, 'exe.tsv')
    if not os.path.exists(path):
        return []
    return read_tsv(path)[1]


def evnt_rows():
    path = os.path.join(ENGLISH, 'evnt.tsv')
    if not os.path.exists(path):
        return []
    head, rows = read_tsv(path)
    if head != ['file', 'id', 'offset', 'length', 'orig', 'english']:
        raise DataError('evnt.tsv: unexpected columns')
    return rows


def disc_manifest():
    """-> list of (kind 'game'|'wave', relative path, size, sha256)"""
    out = []
    with open(os.path.join(DATA, 'disc.sha256'), encoding='ascii') as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith('#'):
                continue
            sha, size, where = ln.split(None, 2)
            kind, rel = where.split(':', 1)
            out.append((kind, rel, int(size), sha))
    return out


def expected_output():
    """-> {name: sha256}; name 'BR4_WIN.EXE#no-intro-speed' for the variant"""
    path = os.path.join(ENGLISH, 'expected-output.sha256')
    out = {}
    if os.path.exists(path):
        with open(path, encoding='ascii') as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith('#'):
                    sha, name = ln.split(None, 1)
                    out[name] = sha
    return out


def release_info():
    path = os.path.join(ENGLISH, 'RELEASE.txt')
    if os.path.exists(path):
        with open(path, encoding='ascii') as f:
            return f.read().strip()
    return ''

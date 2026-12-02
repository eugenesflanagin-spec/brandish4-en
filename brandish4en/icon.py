# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Takes the program icon out of the player's own BR4_WIN.EXE (PE resources) and writes PNG files
for the desktop entry. No icon is shipped with this project. Pure standard library."""
import struct
import zlib


class IconError(Exception):
    pass


def _sections(pe):
    if pe[:2] != b'MZ':
        raise IconError('not an EXE')
    o = struct.unpack_from('<I', pe, 0x3C)[0]
    if pe[o:o + 4] != b'PE\0\0':
        raise IconError('not a PE file')
    nsec, optsize = struct.unpack_from('<H', pe, o + 6)[0], struct.unpack_from('<H', pe, o + 20)[0]
    opt = o + 24
    magic = struct.unpack_from('<H', pe, opt)[0]
    ddir = opt + (96 if magic == 0x10B else 112)
    res_rva = struct.unpack_from('<I', pe, ddir + 2 * 8)[0]
    secs = []
    s = opt + optsize
    for i in range(nsec):
        vsize, va, raw_size, raw = struct.unpack_from('<IIII', pe, s + i * 40 + 8)
        secs.append((va, max(vsize, raw_size), raw))
    return res_rva, secs


def _rva2off(rva, secs):
    for va, size, raw in secs:
        if va <= rva < va + size:
            return rva - va + raw
    raise IconError('address outside the sections')


def _resources(pe):
    """-> {(type, name): data} (first language of each)"""
    res_rva, secs = _sections(pe)
    if not res_rva:
        raise IconError('no resources')
    base = _rva2off(res_rva, secs)

    def entries(off):
        named, ids = struct.unpack_from('<HH', pe, off + 12)
        for i in range(named + ids):
            nid, ptr = struct.unpack_from('<II', pe, off + 16 + i * 8)
            yield nid, ptr

    out = {}
    for tid, tptr in entries(base):
        if not tptr & 0x80000000:
            continue
        for nid, nptr in entries(base + (tptr & 0x7FFFFFFF)):
            if not nptr & 0x80000000:
                continue
            for _, lptr in entries(base + (nptr & 0x7FFFFFFF)):
                if lptr & 0x80000000:
                    continue
                drva, dsize = struct.unpack_from('<II', pe, base + lptr)
                out[(tid, nid)] = pe[_rva2off(drva, secs):_rva2off(drva, secs) + dsize]
                break
    return out


def _dib_to_rgba(dib):
    hsize, w, h2, planes, bpp = struct.unpack_from('<IiiHH', dib, 0)
    h = h2 // 2
    if struct.unpack_from('<I', dib, 16)[0] not in (0, 3):
        raise IconError('compressed icon bitmap')
    ncol = struct.unpack_from('<I', dib, 32)[0] or (1 << bpp if bpp <= 8 else 0)
    pal_off = hsize
    pal = [tuple(dib[pal_off + i * 4:pal_off + i * 4 + 3][::-1]) for i in range(ncol)]
    xor_off = pal_off + ncol * 4
    stride = ((w * bpp + 31) // 32) * 4
    and_off = xor_off + stride * h
    astride = ((w + 31) // 32) * 4
    px = []
    for y in range(h):
        row = xor_off + (h - 1 - y) * stride
        arow = and_off + (h - 1 - y) * astride
        line = []
        for x in range(w):
            if bpp == 32:
                b, g, r, a = dib[row + x * 4:row + x * 4 + 4]
                line.append((r, g, b, a)); continue
            if bpp == 24:
                b, g, r = dib[row + x * 3:row + x * 3 + 3]
                c = (r, g, b)
            else:
                bit = x * bpp
                v = (dib[row + bit // 8] >> (8 - bpp - bit % 8)) & ((1 << bpp) - 1)
                c = pal[v]
            masked = arow < len(dib) and (dib[arow + x // 8] >> (7 - x % 8)) & 1
            line.append(c + ((0,) if masked else (255,)))
        px.append(line)
    return w, h, px


def _png(w, h, px):
    raw = b''.join(b'\0' + bytes(c for p in row for c in p) for row in px)

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def extract_pngs(exe, sizes=(32, 64, 128, 256)):
    """-> {size: png bytes}, scaled up with nearest neighbour (crisp pixels)."""
    res = _resources(exe)
    groups = sorted(k for k in res if k[0] == 14)
    if not groups:
        raise IconError('the EXE has no icon')
    grp = res[groups[0]]
    count = struct.unpack_from('<H', grp, 4)[0]
    best = None
    for i in range(count):
        w, h, _, _, _, bpp, _, nid = struct.unpack_from('<BBBBHHIH', grp, 6 + i * 14)
        key = ((w or 256), bpp)
        if (3, nid) in res and (best is None or key > best[0]):
            best = (key, nid)
    if best is None:
        raise IconError('icon image missing')
    w, h, px = _dib_to_rgba(res[(3, best[1])])
    out = {}
    for s in sizes:
        if s < w:
            continue
        k = s // w
        big = [[p for p in row for _ in range(k)] for row in px for _ in range(k)]
        out[s] = _png(w * k, h * k, big)
    return out

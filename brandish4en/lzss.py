# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""The compression used inside the VTW_DATn archives.

Container = one or more blocks:
    u16le block_size   (counts the 2 size bytes too)
    body               (mode chosen by the first body byte)
    u8    more         (non-zero = another block follows, 0 = end)
Back-references index the whole output, not one block.

Mode A, first body byte == 0x00: bit stream (flag bits LSB first, first flag byte 8 bits, later
reloads 16 bits).  Mode B, first body byte != 0x00: byte codes.

decompress() reads both modes. compress() writes only literal byte-code blocks
(size = 4 + n, 0x20 | n >> 8, n & 0xff, n data bytes, more): larger than the original, but the
simplest stream the game accepts. Our own reimplementation, written from observed behaviour.
"""


class DecompError(Exception):
    pass


SCRATCH_MAX = 0x25800      # room for a stored (compressed) member in the game's read buffer
MAX_RUN = 0x1FFF           # longest literal run of one block (13-bit count)


def limit_for(name):
    """game buffer size for a decompressed member (None = not limited here)."""
    n = name.lower()
    if n.startswith('mess') and n.endswith('._sy'):
        return 0x10000
    if n == 'itemlist._sy':
        return 0x4100
    return None


def _bitmode(src, p, out):
    flags = src[p + 1]
    nbits = 8
    p += 2

    def getbit():
        nonlocal flags, nbits, p
        if nbits == 0:
            flags = src[p] | (src[p + 1] << 8)
            p += 2
            nbits = 16
        b = flags & 1
        flags >>= 1
        nbits -= 1
        return b

    def getbits(n):
        v = 0
        for _ in range(n):
            v = (v << 1) | getbit()
        return v

    while True:
        if not getbit():
            out.append(src[p]); p += 1
            continue
        if not getbit():
            off = src[p]; p += 1
        else:
            off = (getbits(5) << 8) | src[p]; p += 1
            if off == 0:
                return p
            if off == 1:
                if not getbit():
                    n = getbits(4)
                else:
                    n = (getbits(4) << 8) | src[p]; p += 1
                b = src[p]; p += 1
                out.extend(bytes([b]) * (n + 0xE))
                continue
        if getbit():
            ln = 2
        elif getbit():
            ln = 3
        elif getbit():
            ln = 4
        elif getbit():
            ln = 5
        elif getbit():
            ln = getbits(3) + 6
        else:
            ln = src[p] + 0xE; p += 1
        if off > len(out):
            raise DecompError('back-reference before the start of the output')
        s = len(out) - off
        for i in range(ln):
            out.append(out[s + i])


def _bytemode(src, p, blocksize, out):
    end = p - 2 + blocksize
    while p < end:
        c = src[p]; p += 1
        if c & 0x80:
            off = ((c & 0x1F) << 8) | src[p]; p += 1
            ln = ((c >> 5) & 3) + 4
            if off > len(out) or off == 0:
                raise DecompError('bad back-reference')
            s = len(out) - off
            for _ in range(ln):
                out.append(out[s]); s += 1
            while p < end and (src[p] & 0xE0) == 0x60:
                n = src[p] & 0x1F; p += 1
                for _ in range(n):
                    out.append(out[s]); s += 1
        elif c & 0x40:
            if c & 0x10:
                n = ((c & 0x0F) << 8) | src[p]; p += 1
            else:
                n = c & 0x0F
            b = src[p]; p += 1
            out.extend(bytes([b]) * (n + 4))
        elif c & 0x20:
            n = ((c & 0x1F) << 8) | src[p]; p += 1
            out.extend(src[p:p + n]); p += n
        else:
            n = c & 0x1F
            out.extend(src[p:p + n]); p += n
    if p != end:
        raise DecompError('byte block overran its size')
    return p


def decompress(src, strict=True):
    """-> (bytes, [(block_offset, block_size, 'bit'|'byte'), ...])"""
    out = bytearray()
    p = 0
    info = []
    while True:
        if p + 3 > len(src):
            raise DecompError('truncated block header')
        blocksize = src[p] | (src[p + 1] << 8)
        if blocksize < 3:
            raise DecompError('bad block size')
        start = p
        p += 2
        try:
            if src[p] == 0:
                mode = 'bit'
                p = _bitmode(src, p, out)
            else:
                mode = 'byte'
                p = _bytemode(src, p, blocksize, out)
        except IndexError:
            raise DecompError('read past the end of the input')
        info.append((start, blocksize, mode))
        if strict and mode == 'bit' and p != start + blocksize:
            raise DecompError('bit block length does not match its size field')
        if p >= len(src):
            raise DecompError('missing continuation byte')
        more = src[p]; p += 1
        if not more:
            break
    if strict and p != len(src):
        raise DecompError('trailing bytes')
    return bytes(out), info


def compress(data, limit=None):
    """literal-only container; checked by decoding it again."""
    data = bytes(data)
    if not data:
        raise ValueError('cannot encode an empty member')
    if limit is not None and len(data) > limit:
        raise ValueError('decompressed size %d exceeds the game buffer (%d)' % (len(data), limit))
    out = bytearray()
    pos = 0
    while pos < len(data):
        n = min(MAX_RUN, len(data) - pos)
        out += (4 + n).to_bytes(2, 'little')
        out += bytes([0x20 | (n >> 8), n & 0xFF])
        out += data[pos:pos + n]
        pos += n
        out.append(1 if pos < len(data) else 0)
    if len(out) > SCRATCH_MAX:
        raise ValueError('compressed size %d exceeds the game read buffer (%d)' % (len(out), SCRATCH_MAX))
    back, info = decompress(bytes(out))
    if back != data or any(m != 'byte' for _, _, m in info):
        raise AssertionError('compressed member does not decode back to the input')
    return bytes(out)

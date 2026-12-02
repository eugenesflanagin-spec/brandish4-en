# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""VTW_DATn.HDR / .LIB archives.

HDR = 16-byte magic, then 32-byte entries: name[16] (NUL padded) + u32le offset + u32le size +
8 reserved bytes. LIB = the members back to back in HDR order, no padding. The game looks members
up by name (linear, case-sensitive), so the original order and raw name fields are kept.
"""
import struct


def read_header(hdr):
    if (len(hdr) - 16) % 32:
        raise ValueError('archive header has an unexpected size')
    ents = []
    for i in range(16, len(hdr), 32):
        raw = hdr[i:i + 16]
        off, size = struct.unpack_from('<II', hdr, i + 16)
        ents.append({'raw': raw, 'name': raw.split(b'\0', 1)[0].decode('ascii'),
                     'off': off, 'size': size, 'rsv': hdr[i + 24:i + 32]})
    return hdr[:16], ents


def members(hdr, lib):
    """-> {name: stored bytes}"""
    _, ents = read_header(hdr)
    out = {}
    for e in ents:
        if e['off'] + e['size'] > len(lib):
            raise ValueError('archive member %s lies outside the LIB file' % e['name'])
        out[e['name']] = lib[e['off']:e['off'] + e['size']]
    return out


def pack(hdr, lib, override):
    """rebuild (HDR, LIB) with some members replaced. override = {name: new stored bytes}"""
    magic, ents = read_header(hdr)
    names = {e['name'] for e in ents}
    extra = sorted(set(override) - names)
    if extra:
        raise ValueError('not members of this archive: %s' % ', '.join(extra))
    new_hdr = bytearray(magic)
    new_lib = bytearray()
    for e in ents:
        data = override.get(e['name'])
        if data is None:
            data = lib[e['off']:e['off'] + e['size']]
        new_hdr += e['raw'] + struct.pack('<II', len(new_lib), len(data)) + e['rsv']
        new_lib += data
    return bytes(new_hdr), bytes(new_lib)

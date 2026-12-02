# Brandish 4 English is Copyright (C) 2026 by Eugene Flanagin. Licensed under GPL-3.0-or-later.
"""Reading the player's game files: an ISO 9660 image (.iso, or a raw 2352-byte-sector .bin) or a
folder (mounted disc, copied disc, or an installed game folder). Pure standard library.

Each source exposes files() -> {relative path (upper case, '/' separated): size} and
read(path) -> iterator of byte chunks.
"""
import os
import struct

CHUNK = 1 << 20


class SourceError(Exception):
    pass


class IsoSource:
    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        self.sector, self.hdr = self._detect()
        pvd = self._read_sectors(16, 1)
        if pvd[0] != 1 or pvd[1:6] != b'CD001':
            raise SourceError('%s: no ISO 9660 primary volume descriptor' % path)
        self.label = pvd[40:72].decode('ascii', 'replace').strip()
        self._files = {}
        root = pvd[156:156 + 34]
        self._walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '', 0)

    def _detect(self):
        for sector, hdr in ((2048, 0), (2352, 16), (2352, 24)):
            self.f.seek(16 * sector + hdr)
            if self.f.read(6)[1:6] == b'CD001':
                return sector, hdr
        raise SourceError('%s is not an ISO 9660 image (.iso or raw .bin)' % self.path)

    def _read_sectors(self, lba, count):
        if self.sector == 2048:
            self.f.seek(lba * 2048)
            return self.f.read(count * 2048)
        out = bytearray()
        for i in range(count):
            self.f.seek((lba + i) * self.sector + self.hdr)
            out += self.f.read(2048)
        return bytes(out)

    def _walk(self, lba, size, prefix, depth):
        if depth > 16:
            raise SourceError('directory tree too deep')
        data = self._read_sectors(lba, (size + 2047) // 2048)[:size]
        p = 0
        while p < len(data):
            ln = data[p]
            if ln == 0:
                p = (p // 2048 + 1) * 2048
                continue
            rec = data[p:p + ln]
            p += ln
            ext, dlen, flags, nlen = (struct.unpack_from('<I', rec, 2)[0], struct.unpack_from('<I', rec, 10)[0],
                                      rec[25], rec[32])
            raw = rec[33:33 + nlen]
            if raw in (b'\x00', b'\x01'):
                continue
            name = raw.decode('ascii', 'replace').split(';', 1)[0].rstrip('.').upper()
            if flags & 0x80:
                raise SourceError('multi-extent files are not supported (%s)' % name)
            rel = prefix + name
            if flags & 0x02:
                self._walk(ext, dlen, rel + '/', depth + 1)
            else:
                self._files[rel] = (ext, dlen)

    def files(self):
        return {k: v[1] for k, v in self._files.items()}

    def read(self, rel):
        lba, size = self._files[rel]
        done = 0
        while done < size:
            n = min(CHUNK, size - done)
            first = lba + done // 2048
            yield self._read_sectors(first, (n + 2047) // 2048)[:n]
            done += n


class DirSource:
    def __init__(self, path):
        self.path = path
        self.label = os.path.basename(os.path.abspath(path))
        self._files = {}
        for dp, dns, fns in os.walk(path):
            dns[:] = [d for d in dns if not d.startswith('.')]
            for fn in fns:
                full = os.path.join(dp, fn)
                if os.path.isfile(full):
                    rel = os.path.relpath(full, path).replace(os.sep, '/').upper()
                    self._files.setdefault(rel, full)

    def files(self):
        return {k: os.path.getsize(v) for k, v in self._files.items()}

    def read(self, rel):
        with open(self._files[rel], 'rb') as f:
            while True:
                b = f.read(CHUNK)
                if not b:
                    break
                yield b


def open_source(path):
    if os.path.isdir(path):
        return DirSource(path)
    if os.path.isfile(path):
        return IsoSource(path)
    raise SourceError('%s: no such file or folder' % path)


def locate(src):
    """-> (game prefix, wave prefix or None): where BR4_WIN.EXE + VTW_DAT0.HDR and the WAVE
    music files are inside the source ('' = source root, else 'DIR/')."""
    files = src.files()
    game = None
    for rel in sorted(files, key=len):
        if rel.rsplit('/', 1)[-1] == 'BR4_WIN.EXE':
            pre = rel[:-len('BR4_WIN.EXE')]
            if pre + 'VTW_DAT0.HDR' in files:
                game = pre
                break
    if game is None:
        raise SourceError('no BR4_WIN.EXE with VTW_DAT0.HDR next to it was found - is this the '
                          'Brandish 4 (Windows) disc?')
    wave = None
    for rel in sorted(files, key=len):
        if rel.rsplit('/', 1)[-1] == 'VT01DA.WAV':
            wave = rel[:-len('VT01DA.WAV')]
            break
    return game, wave

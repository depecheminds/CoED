# -*- coding: utf-8 -*-
"""ProDOS volumes for acim-web: create a blank volume, read a catalog,
extract a file. Pure Python 3, no dependency.

Formatted the way ProDOS FORMAT and CiderPress do it: blocks 0-1 left for a
boot loader (empty here, so the card never shows a B for a blank disk),
the volume directory on blocks 2-5, the free-block bitmap from block 6.
"""
import os
import struct
import time

BLOCK = 512
MAX_BLOCKS = 65535                      # 32 MB minus one block

FILE_TYPES = {
    0x00: "UNK", 0x01: "BAD", 0x02: "PCD", 0x03: "PTX", 0x04: "TXT", 0x05: "PDA", 0x06: "BIN",
    0x07: "FNT", 0x08: "FOT", 0x09: "BA3", 0x0A: "DA3", 0x0B: "WPF", 0x0C: "SOS", 0x0F: "DIR",
    0x19: "ADB", 0x1A: "AWP", 0x1B: "ASP", 0x50: "GWP", 0x52: "GDB", 0x5A: "CFG",
    0x6B: "BIO", 0x80: "GES", 0xA0: "WP ", 0xAB: "GSB", 0xAC: "TDF", 0xAD: "BDF",
    0xB0: "SRC", 0xB1: "OBJ", 0xB2: "LIB", 0xB3: "S16", 0xB4: "RTL", 0xB5: "EXE",
    0xB6: "PIF", 0xB7: "TIF", 0xB8: "NDA", 0xB9: "CDA", 0xBA: "TOL", 0xBB: "DVR",
    0xBC: "LDF", 0xBD: "FST", 0xBF: "DOC", 0xC0: "PNT", 0xC1: "PIC", 0xC8: "FNT",
    0xC9: "FND", 0xCA: "ICN", 0xD5: "MUS", 0xD6: "INS", 0xD7: "MDI", 0xD8: "SND",
    0xE0: "LBR", 0xE2: "ATK", 0xEF: "PAS", 0xF0: "CMD", 0xF9: "P16", 0xFA: "INT",
    0xFB: "IVR", 0xFC: "BAS", 0xFD: "VAR", 0xFE: "REL", 0xFF: "SYS",
}


class ProdosError(Exception):
    pass


# ------------------------------------------------------------ helpers

def valid_name(name):
    """ProDOS rule: 1-15 chars, a letter first, then letters, digits, dots."""
    if not 1 <= len(name) <= 15:
        return False
    if not ("A" <= name[0].upper() <= "Z"):
        return False
    for c in name:
        if not (c.isascii() and (c.isalnum() or c == ".")):
            return False
    return True


def clean_volume_name(s):
    """Best effort from a file name: 'Mon disque 2' -> 'MON.DISQUE.2'."""
    out = []
    for c in s.upper():
        if c.isascii() and c.isalnum():
            out.append(c)
        elif c in " ._-" and out and out[-1] != ".":
            out.append(".")
    name = "".join(out).strip(".")
    if not name or not ("A" <= name[0] <= "Z"):
        name = "V" + name
    return name[:15].rstrip(".") or "BLANK"


def prodos_datetime(t=None):
    lt = time.localtime(t or time.time())
    date = ((lt.tm_year % 100) << 9) | (lt.tm_mon << 5) | lt.tm_mday
    return struct.pack("<HBB", date, lt.tm_min, lt.tm_hour)


def decode_datetime(b):
    if len(b) < 4:
        return None
    date = b[0] | (b[1] << 8)
    if date == 0:
        return None
    year = date >> 9
    month = (date >> 5) & 0x0F
    day = date & 0x1F
    minute = b[2] & 0x3F
    hour = b[3] & 0x1F
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    year += 2000 if year < 40 else 1900
    return "%04d-%02d-%02d %02d:%02d" % (year, month, day, hour, minute)


# ------------------------------------------------------------ create

def blank_volume(volume, blocks):
    """bytes of a freshly formatted, empty ProDOS volume of `blocks` blocks."""
    volume = volume.upper()
    if not valid_name(volume):
        raise ProdosError("nom de volume ProDOS invalide")
    if not 16 <= blocks <= MAX_BLOCKS:
        raise ProdosError("taille hors limites (16 à 65535 blocs)")
    img = bytearray(blocks * BLOCK)
    # volume directory: blocks 2..5, linked both ways
    for i, blk in enumerate((2, 3, 4, 5)):
        off = blk * BLOCK
        prev = 0 if blk == 2 else blk - 1
        nxt = 0 if blk == 5 else blk + 1
        struct.pack_into("<HH", img, off, prev, nxt)
    bitmap_blocks = (blocks + 4095) // 4096
    h = 2 * BLOCK + 4
    img[h] = 0xF0 | len(volume)
    img[h + 1:h + 1 + len(volume)] = volume.encode("ascii")
    img[h + 0x18:h + 0x1C] = prodos_datetime()            # creation
    img[h + 0x1C] = 0                                      # version
    img[h + 0x1D] = 0                                      # min_version
    img[h + 0x1E] = 0xC3                                   # destroy/rename/write/read
    img[h + 0x1F] = 0x27                                   # entry length
    img[h + 0x20] = 0x0D                                   # entries per block
    struct.pack_into("<HHH", img, h + 0x21, 0, 6, blocks)  # file count, bitmap, total
    # bitmap: 1 = free
    used = 6 + bitmap_blocks
    bm = 6 * BLOCK
    for b in range(used, blocks):
        img[bm + (b >> 3)] |= 0x80 >> (b & 7)
    return bytes(img)


def two_mg_header(blocks, comment=b""):
    data_len = blocks * BLOCK
    hdr = bytearray(64)
    hdr[0:4] = b"2IMG"
    hdr[4:8] = b"CGSW"                                     # creator: acim-web
    struct.pack_into("<HH", hdr, 8, 64, 1)                 # header size, version
    struct.pack_into("<I", hdr, 0x0C, 1)                   # format: ProDOS order
    struct.pack_into("<I", hdr, 0x10, 0)                   # flags
    struct.pack_into("<I", hdr, 0x14, blocks)
    struct.pack_into("<I", hdr, 0x18, 64)                  # data offset
    struct.pack_into("<I", hdr, 0x1C, data_len)
    if comment:
        struct.pack_into("<II", hdr, 0x20, 64 + data_len, len(comment))
    return bytes(hdr)


def write_blank(path, volume, blocks, fmt):
    data = blank_volume(volume, blocks)
    tmp = os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".new")
    with open(tmp, "wb") as f:
        if fmt == "2mg":
            f.write(two_mg_header(blocks))
        f.write(data)
    os.replace(tmp, path)


# ------------------------------------------------------------ read

class Volume(object):
    def __init__(self, path):
        self.path = path
        self.f = open(path, "rb")
        self.offset = 0
        size = os.fstat(self.f.fileno()).st_size
        head = self.f.read(64)
        if head[:4] == b"2IMG":
            off = struct.unpack_from("<I", head, 0x18)[0]
            fmt = struct.unpack_from("<I", head, 0x0C)[0]
            if fmt != 1:
                raise ProdosError("image 2MG qui n'est pas en ordre ProDOS")
            self.offset = off if 64 <= off < size else 64
        self.blocks_in_file = (size - self.offset) // BLOCK

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def block(self, n):
        if n >= self.blocks_in_file:
            raise ProdosError("bloc %d hors de l'image" % n)
        self.f.seek(self.offset + n * BLOCK)
        return self.f.read(BLOCK)

    @staticmethod
    def _name(raw, n, case_bytes):
        name = raw[:n].decode("ascii", "replace")
        a, b = case_bytes
        word = None
        if a & 0x80:
            word = (a << 8) | b
        elif b & 0x80:
            word = (b << 8) | a
        if word is not None:
            name = "".join(c.lower() if word & (0x4000 >> i) else c for i, c in enumerate(name))
        return name

    def header(self):
        b = self.block(2)
        st = b[4] >> 4
        if st != 0xF:
            raise ProdosError("pas un volume ProDOS (pas d'en-tête de volume au bloc 2)")
        n = b[4] & 0x0F
        name = b[5:5 + n].decode("ascii", "replace")
        total = struct.unpack_from("<H", b, 4 + 0x25)[0]
        bitmap = struct.unpack_from("<H", b, 4 + 0x23)[0]
        files = struct.unpack_from("<H", b, 4 + 0x21)[0]
        return {"name": name, "total": total, "bitmap": bitmap, "files": files,
                "created": decode_datetime(b[4 + 0x18:4 + 0x1C])}

    def free_blocks(self, h=None):
        h = h or self.header()
        total, bm = h["total"], h["bitmap"]
        free = 0
        nblk = (total + 4095) // 4096
        for i in range(nblk):
            data = self.block(bm + i)
            for j, byte in enumerate(data):
                base = (i * 4096) + j * 8
                if base >= total:
                    break
                if base + 8 <= total:
                    free += bin(byte).count("1")
                else:
                    for k in range(total - base):
                        if byte & (0x80 >> k):
                            free += 1
        return free

    def entries(self, key_block):
        """Directory entries starting at key_block (volume dir is block 2)."""
        out = []
        blk = key_block
        seen = set()
        first = True
        while blk and blk not in seen and len(seen) < 2000:
            seen.add(blk)
            b = self.block(blk)
            nxt = struct.unpack_from("<H", b, 2)[0]
            for e in range(13):
                if first and e == 0:
                    continue                      # header entry
                off = 4 + e * 0x27
                st = b[off] >> 4
                n = b[off] & 0x0F
                if st == 0 or n == 0:
                    continue
                if st in (0xE, 0xF):
                    continue
                ft = b[off + 0x10]
                aux = struct.unpack_from("<H", b, off + 0x1F)[0]
                out.append({
                    "name": self._name(b[off + 1:off + 1 + n], n, (b[off + 0x1C], b[off + 0x1D])),
                    "storage": st,
                    "type": ft,
                    "type_name": FILE_TYPES.get(ft, "$%02X" % ft).strip(),
                    "key": struct.unpack_from("<H", b, off + 0x11)[0],
                    "blocks": struct.unpack_from("<H", b, off + 0x13)[0],
                    "eof": b[off + 0x15] | (b[off + 0x16] << 8) | (b[off + 0x17] << 16),
                    "created": decode_datetime(b[off + 0x18:off + 0x1C]),
                    "modified": decode_datetime(b[off + 0x21:off + 0x25]),
                    "aux": aux,
                    "access": b[off + 0x1E],
                    "dir": st == 0xD,
                    "forked": st == 5,
                })
            first = False
            blk = nxt
        return out

    def find(self, path):
        """'/SUB/FILE' -> entry, or the root (None) for ''."""
        segs = [s for s in path.split("/") if s]
        key = 2
        ent = None
        for i, s in enumerate(segs):
            found = None
            for e in self.entries(key):
                if e["name"].upper() == s.upper():
                    found = e
                    break
            if found is None:
                raise ProdosError("introuvable : %s" % s)
            ent = found
            if i < len(segs) - 1:
                if not found["dir"]:
                    raise ProdosError("%s n'est pas un dossier" % s)
                key = found["key"]
        return ent

    def list_dir(self, path):
        ent = self.find(path) if path.strip("/") else None
        if ent is not None and not ent["dir"]:
            raise ProdosError("pas un dossier")
        return self.entries(ent["key"] if ent else 2)

    def _fork(self, storage, key, eof):
        out = bytearray()

        def data_block(n):
            return bytes(BLOCK) if n == 0 else self.block(n)

        def index(n):
            if n == 0:
                return [0] * 256
            b = self.block(n)
            return [b[i] | (b[256 + i] << 8) for i in range(256)]

        if storage == 1:
            out += data_block(key)
        elif storage == 2:
            for p in index(key):
                if len(out) >= eof:
                    break
                out += data_block(p)
        elif storage == 3:
            for ip in index(key):
                if len(out) >= eof:
                    break
                for p in index(ip):
                    if len(out) >= eof:
                        break
                    out += data_block(p)
        else:
            raise ProdosError("type de stockage %d non géré" % storage)
        return bytes(out[:eof])

    def read_file(self, path):
        e = self.find(path)
        if e is None or e["dir"]:
            raise ProdosError("pas un fichier")
        if e["storage"] == 5:
            b = self.block(e["key"])
            st = b[0]
            key = struct.unpack_from("<H", b, 1)[0]
            eof = b[5] | (b[6] << 8) | (b[7] << 16)
            return e, self._fork(st, key, eof)
        return e, self._fork(e["storage"], e["key"], e["eof"])

# -*- coding: utf-8 -*-
"""Change a ProDOS volume in place, and check its health.

Used by the Catalog dialog: add a file (with its ProDOS type), make a
folder, delete a file or an empty folder, and "Check the disk". The whole
image is loaded in memory (32 MB at most), changed there, and written back
in one go by the caller (atomic replace, a version kept first).

The checker walks every directory and every file the way ProDOS does,
claims each block for its owner, and compares with the volume bitmap:
* blocks used by a file but marked free (ProDOS could hand them out again
  and overwrite the file): serious, fixed by rewriting the bitmap;
* blocks marked used that nothing owns: lost space, fixed the same way;
* a wrong "blocks used" count in an entry, or a wrong file count in a
  directory header: fixed;
* a block claimed twice, a pointer past the end of the volume, a broken
  directory chain: reported, NOT repaired (guessing would lose data;
  CiderPress II or a copy of the files is the way out).

Pure Python 3.
"""
import os
import struct

import prodos

BLOCK = 512
ENTRY = 0x27
PER_BLOCK = 13
ProdosError = prodos.ProdosError


def _u16(b, o):
    return b[o] | (b[o + 1] << 8)


class Disk(object):
    def __init__(self, path):
        with open(path, "rb") as f:
            raw = f.read()
        self.offset = 0
        if raw[:4] == b"2IMG":
            if struct.unpack_from("<I", raw, 0x0C)[0] != 1:
                raise ProdosError("image 2MG qui n'est pas en ordre ProDOS")
            off = struct.unpack_from("<I", raw, 0x18)[0]
            self.offset = off if 64 <= off < len(raw) else 64
        self.head = raw[:self.offset]
        self.img = bytearray(raw[self.offset:])
        self.nblocks = len(self.img) // BLOCK
        h = self.blk(2)
        if h[4] >> 4 != 0xF:
            raise ProdosError("pas un volume ProDOS (pas d'en-tête de volume au bloc 2)")
        self.total = min(_u16(h, 4 + 0x25), self.nblocks)
        self.bitmap = _u16(h, 4 + 0x23)
        self.name = bytes(h[5:5 + (h[4] & 0x0F)]).decode("ascii", "replace")

    def bytes(self):
        return bytes(self.head) + bytes(self.img)

    # ---------------------------------------------------------- blocks
    def blk(self, n):
        if not 0 <= n < self.nblocks:
            raise ProdosError("bloc %d hors de l'image" % n)
        return memoryview(self.img)[n * BLOCK:(n + 1) * BLOCK]

    def put(self, n, data):
        data = bytes(data[:BLOCK]).ljust(BLOCK, b"\0")
        self.img[n * BLOCK:(n + 1) * BLOCK] = data

    def is_free(self, n):
        byte = self.img[(self.bitmap + n // 4096) * BLOCK + (n % 4096) // 8]
        return bool(byte & (0x80 >> (n & 7)))

    def set_free(self, n, free):
        o = (self.bitmap + n // 4096) * BLOCK + (n % 4096) // 8
        if free:
            self.img[o] |= 0x80 >> (n & 7)
        else:
            self.img[o] &= ~(0x80 >> (n & 7)) & 0xFF

    def free_count(self):
        return sum(1 for n in range(self.total) if self.is_free(n))

    def alloc(self):
        for n in range(self.total):
            if self.is_free(n):
                self.set_free(n, False)
                self.put(n, b"")
                return n
        raise ProdosError("disque plein")

    # ---------------------------------------------------------- directories
    def dir_blocks(self, key):
        out, seen = [], set()
        b = key
        while b and b not in seen and len(out) < 4000:
            seen.add(b)
            out.append(b)
            b = _u16(self.blk(b), 2)
        return out

    def slots(self, key):
        """-> [(block, index 0-12, offset in img)] of every entry slot except the header."""
        out = []
        for i, b in enumerate(self.dir_blocks(key)):
            for e in range(PER_BLOCK):
                if i == 0 and e == 0:
                    continue
                out.append((b, e, b * BLOCK + 4 + e * ENTRY))
        return out

    def entries(self, key):
        """-> [(offset, dict)] active entries."""
        out = []
        for b, e, off in self.slots(key):
            st = self.img[off] >> 4
            if st == 0 or (self.img[off] & 0x0F) == 0:
                continue
            n = self.img[off] & 0x0F
            out.append((off, {"name": bytes(self.img[off + 1:off + 1 + n]).decode("ascii", "replace"),
                              "storage": st, "type": self.img[off + 0x10], "key": _u16(self.img, off + 0x11),
                              "used": _u16(self.img, off + 0x13),
                              "eof": self.img[off + 0x15] | (self.img[off + 0x16] << 8) | (self.img[off + 0x17] << 16),
                              "block": b, "index": e}))
        return out

    def find_dir(self, path):
        key = 2
        for seg in [s for s in path.split("/") if s]:
            hit = [e for _o, e in self.entries(key) if e["name"].upper() == seg.upper()]
            if not hit or hit[0]["storage"] != 0xD:
                raise ProdosError("dossier introuvable : %s" % seg)
            key = hit[0]["key"]
        return key

    def _bump_count(self, key, d):
        o = key * BLOCK + 4 + 0x21
        struct.pack_into("<H", self.img, o, max(0, _u16(self.img, o) + d))

    def _free_slot(self, key, parent_entry_off):
        for b, e, off in self.slots(key):
            if self.img[off] >> 4 == 0:
                return off
        if key == 2:
            raise ProdosError("le dossier racine est plein (51 entrées) : rangez dans un dossier")
        blocks = self.dir_blocks(key)
        nb = self.alloc()
        struct.pack_into("<HH", self.img, nb * BLOCK, blocks[-1], 0)
        struct.pack_into("<H", self.img, blocks[-1] * BLOCK + 2, nb)
        if parent_entry_off is not None:
            used = len(blocks) + 1
            struct.pack_into("<H", self.img, parent_entry_off + 0x13, used)
            eof = used * BLOCK
            self.img[parent_entry_off + 0x15:parent_entry_off + 0x18] = bytes((eof & 0xFF, (eof >> 8) & 0xFF, eof >> 16))
        return nb * BLOCK + 4

    def _dir_and_parent(self, path):
        """-> (key block of the dir, offset of its entry in its parent or None)"""
        segs = [s for s in path.split("/") if s]
        key, poff = 2, None
        for seg in segs:
            hit = [(o, e) for o, e in self.entries(key) if e["name"].upper() == seg.upper()]
            if not hit or hit[0][1]["storage"] != 0xD:
                raise ProdosError("dossier introuvable : %s" % seg)
            poff, key = hit[0][0], hit[0][1]["key"]
        return key, poff

    # ---------------------------------------------------------- writing
    def fork(self, data):
        """-> (storage, key, blocks used, eof)"""
        eof = len(data)
        if eof > 0xFFFFFF:
            raise ProdosError("fichier trop gros pour ProDOS (16 Mo)")
        chunks = [data[i:i + BLOCK] for i in range(0, eof, BLOCK)] or [b""]
        n = len(chunks)
        need = n + (0 if n == 1 else 1 if n <= 256 else 1 + (n + 255) // 256)
        if need > self.free_count():
            raise ProdosError("pas assez de place sur le disque (%d blocs libres, %d nécessaires)" % (self.free_count(), need))
        ptrs = []
        for c in chunks:
            n = self.alloc()
            self.put(n, c)
            ptrs.append(n)

        def index(p):
            n = self.alloc()
            b = bytearray(BLOCK)
            for i, x in enumerate(p):
                b[i] = x & 0xFF
                b[256 + i] = x >> 8
            self.put(n, b)
            return n
        if len(ptrs) == 1:
            return 1, ptrs[0], 1, eof
        if len(ptrs) <= 256:
            return 2, index(ptrs), len(ptrs) + 1, eof
        tops = [index(ptrs[i:i + 256]) for i in range(0, len(ptrs), 256)]
        return 3, index(tops), len(ptrs) + len(tops) + 1, eof

    def _names(self, key):
        return {e["name"].upper() for _o, e in self.entries(key)}

    def add_file(self, dirpath, name, ftype, aux, data, rsrc=None):
        key, poff = self._dir_and_parent(dirpath)
        name = name.upper()
        if not prodos.valid_name(name):
            raise ProdosError("nom ProDOS invalide : %s" % name)
        if name in self._names(key):
            raise ProdosError("un fichier porte déjà ce nom sur le disque : %s" % name)
        slot = self._free_slot(key, poff)
        if rsrc is None:
            st, k, used, eof = self.fork(data)
        else:
            ext = self.alloc()
            blk = bytearray(BLOCK)
            used = 1
            for base, f in ((0, data), (0x100, rsrc)):
                s, kk, u, e = self.fork(f)
                blk[base] = s
                struct.pack_into("<HH", blk, base + 1, kk, u)
                blk[base + 5:base + 8] = bytes((e & 0xFF, (e >> 8) & 0xFF, e >> 16))
                used += u
            self.put(ext, blk)
            st, k, eof = 5, ext, BLOCK
        e = bytearray(ENTRY)
        nm = name.encode("ascii")
        e[0] = (st << 4) | len(nm)
        e[1:1 + len(nm)] = nm
        e[0x10] = ftype & 0xFF
        struct.pack_into("<HH", e, 0x11, k, used)
        e[0x15:0x18] = bytes((eof & 0xFF, (eof >> 8) & 0xFF, eof >> 16))
        e[0x18:0x1C] = prodos.prodos_datetime()
        e[0x1E] = 0xE3
        struct.pack_into("<H", e, 0x1F, aux & 0xFFFF)
        e[0x21:0x25] = prodos.prodos_datetime()
        struct.pack_into("<H", e, 0x25, key)
        self.img[slot:slot + ENTRY] = e
        self._bump_count(key, 1)
        return name

    def mkdir(self, dirpath, name):
        key, poff = self._dir_and_parent(dirpath)
        name = name.upper()
        if not prodos.valid_name(name):
            raise ProdosError("nom ProDOS invalide : %s" % name)
        if name in self._names(key):
            raise ProdosError("un fichier porte déjà ce nom sur le disque : %s" % name)
        slot = self._free_slot(key, poff)
        nb = self.alloc()
        h = nb * BLOCK + 4
        nm = name.encode("ascii")
        self.img[h] = 0xE0 | len(nm)
        self.img[h + 1:h + 1 + len(nm)] = nm
        self.img[h + 0x10] = 0x75
        self.img[h + 0x18:h + 0x1C] = prodos.prodos_datetime()
        self.img[h + 0x1E] = 0xC3
        self.img[h + 0x1F] = ENTRY
        self.img[h + 0x20] = PER_BLOCK
        blk_of_slot = (slot - 4) // BLOCK
        idx = ((slot - 4) % BLOCK) // ENTRY + 1
        struct.pack_into("<HHBB", self.img, h + 0x21, 0, blk_of_slot, idx, ENTRY)
        e = bytearray(ENTRY)
        e[0] = 0xD0 | len(nm)
        e[1:1 + len(nm)] = nm
        e[0x10] = 0x0F
        struct.pack_into("<HH", e, 0x11, nb, 1)
        e[0x15:0x18] = bytes((0, 2, 0))
        e[0x18:0x1C] = prodos.prodos_datetime()
        e[0x1E] = 0xC3
        e[0x21:0x25] = prodos.prodos_datetime()
        struct.pack_into("<H", e, 0x25, key)
        self.img[slot:slot + ENTRY] = e
        self._bump_count(key, 1)
        return name

    def delete(self, path):
        segs = [s for s in path.split("/") if s]
        if not segs:
            raise ProdosError("rien à supprimer")
        key = self.find_dir("/".join(segs[:-1]))
        hit = [(o, e) for o, e in self.entries(key) if e["name"].upper() == segs[-1].upper()]
        if not hit:
            raise ProdosError("introuvable : %s" % segs[-1])
        off, e = hit[0]
        if e["storage"] == 0xD:
            if self.entries(e["key"]):
                raise ProdosError("le dossier n'est pas vide")
            blocks = self.dir_blocks(e["key"])
        else:
            blocks = self.file_blocks(e["storage"], e["key"])
        for b in blocks:
            if 0 < b < self.total:
                self.set_free(b, True)
        self.img[off] = 0
        self._bump_count(key, -1)
        return e["name"]

    # ---------------------------------------------------------- ownership
    def _index(self, n):
        b = self.blk(n)
        return [b[i] | (b[256 + i] << 8) for i in range(256)]

    def fork_blocks(self, st, key):
        if key == 0:
            return []
        if st == 1:
            return [key]
        if st == 2:
            return [key] + [p for p in self._index(key) if p]
        if st == 3:
            out = [key]
            for ip in self._index(key)[:128]:
                if ip:
                    out.append(ip)
                    if ip < self.nblocks:
                        out += [p for p in self._index(ip) if p]
            return out
        return []

    def file_blocks(self, st, key):
        if st in (1, 2, 3):
            return self.fork_blocks(st, key)
        if st == 5:
            out = [key]
            ext = self.blk(key)
            for base in (0, 0x100):
                out += self.fork_blocks(ext[base], _u16(ext, base + 1))
            return out
        return [key] if key else []

    # ---------------------------------------------------------- check
    def check(self):
        own = {}
        prob = []          # serious, not repaired
        fix = []           # repaired by repair()
        self._fix_used = []
        self._fix_count = []
        self._fix_parent = []

        def claim(b, who):
            if b == 0:
                return
            if b >= self.total:
                prob.append({"code": "range", "path": who, "n": b})
                return
            if b in own:
                prob.append({"code": "twice", "path": who, "other": own[b], "n": b})
                return
            own[b] = who

        own[0] = "(boot)"
        claim(1, "(boot)")
        for i in range((self.total + 4095) // 4096):
            claim(self.bitmap + i, "(bitmap)")
        nfiles = ndirs = 0
        todo = [(2, "/", None)]
        seen_dirs = set()
        while todo:
            key, path, parent = todo.pop()
            if key in seen_dirs or key >= self.total:
                prob.append({"code": "dirloop", "path": path, "n": key})
                continue
            seen_dirs.add(key)
            blocks = self.dir_blocks(key)
            prev = 0
            for b in blocks:
                claim(b, path)
                if _u16(self.blk(b), 0) != prev:
                    prob.append({"code": "chain", "path": path, "n": b})
                prev = b
            h = key * BLOCK + 4
            hst = self.img[h] >> 4
            if hst != (0xF if key == 2 else 0xE):
                prob.append({"code": "header", "path": path, "n": key})
                continue
            if parent is not None:
                pb, pe = _u16(self.img, h + 0x23), self.img[h + 0x25]
                if (pb, pe) != parent:
                    fix.append({"code": "parent", "path": path})
                    self._fix_parent.append((h, parent))
            ents = self.entries(key)
            if _u16(self.img, h + 0x21) != len(ents):
                fix.append({"code": "count", "path": path, "n": _u16(self.img, h + 0x21), "want": len(ents)})
                self._fix_count.append((h + 0x21, len(ents)))
            for off, e in ents:
                p = path.rstrip("/") + "/" + e["name"]
                if e["storage"] == 0xD:
                    ndirs += 1
                    idx = ((off - 4) % BLOCK) // ENTRY + 1
                    todo.append((e["key"], p, ((off - 4) // BLOCK, idx)))
                    n_used = len(self.dir_blocks(e["key"])) if e["key"] < self.total else 0
                elif e["storage"] in (1, 2, 3, 5):
                    nfiles += 1
                    try:
                        bl = self.file_blocks(e["storage"], e["key"])
                    except ProdosError:
                        prob.append({"code": "range", "path": p, "n": e["key"]})
                        continue
                    for b in bl:
                        claim(b, p)
                    n_used = len(bl)
                else:
                    prob.append({"code": "storage", "path": p, "n": e["storage"]})
                    continue
                if e["used"] != n_used:
                    fix.append({"code": "used", "path": p, "n": e["used"], "want": n_used})
                    self._fix_used.append((off + 0x13, n_used))
        lost = [b for b in range(self.total) if not self.is_free(b) and b not in own]
        unmarked = [b for b in own if b < self.total and self.is_free(b)]
        if unmarked:
            fix.append({"code": "unmarked", "n": len(unmarked)})
        if lost:
            fix.append({"code": "lost", "n": len(lost)})
        self._own = own
        return {"volume": self.name, "total": self.total, "free": self.free_count(), "files": nfiles,
                "dirs": ndirs, "problems": prob[:50], "fixes": fix[:200], "nproblems": len(prob), "nfixes": len(fix),
                "healthy": not prob and not fix, "repairable": bool(fix) and not prob}

    def repair(self):
        r = self.check()
        if not r["repairable"]:
            raise ProdosError("rien à réparer sans risque")
        for b in range(self.total):
            self.set_free(b, b not in self._own)
        for o, n in self._fix_used:
            struct.pack_into("<H", self.img, o, n)
        for o, n in self._fix_count:
            struct.pack_into("<H", self.img, o, n)
        for h, (pb, pe) in self._fix_parent:
            struct.pack_into("<HB", self.img, h + 0x23, pb, pe)
        return r


def file_type_for(name):
    """CiderPress-style 'NAME#TTAAAA' or the extension -> (ProDOS name, type, aux, kind)."""
    import re
    base = os.path.basename(name)
    m = re.match(r"^(.*)#([0-9A-Fa-f]{2})([0-9A-Fa-f]{4})(r?)$", base)
    if m:
        return m.group(1), int(m.group(2), 16), int(m.group(3), 16), "rsrc" if m.group(4) else "raw"
    stem, ext = os.path.splitext(base)
    ext = ext[1:].lower()
    table = {"txt": (0x04, 0, "text"), "text": (0x04, 0, "text"), "bas": (0xFC, 0x0801, "raw"),
             "shr": (0xC1, 0, "raw"), "pic": (0xC1, 0, "raw"), "bin": (0x06, 0, "raw"), "sys": (0xFF, 0x2000, "raw"),
             "png": (0xC1, 0, "image"), "jpg": (0xC1, 0, "image"), "jpeg": (0xC1, 0, "image"), "gif": (0xC1, 0, "image"),
             "bmp": (0xC1, 0, "image"), "webp": (0xC1, 0, "image")}
    t, aux, kind = table.get(ext, (0x06, 0, "raw"))
    return stem, t, aux, kind


def prodos_name(stem, taken):
    base = prodos.clean_volume_name(stem) or "FILE"
    name, n = base[:15], 2
    while name.upper() in taken:
        suf = str(n)
        name = base[:15 - len(suf)] + suf
        n += 1
    return name

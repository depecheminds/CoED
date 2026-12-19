"""Compilations: several ProDOS disks gathered on one bootable hard disk image.

The new volume holds, at its root:
    PRODOS          ProDOS 2.4.x, taken from a disk of the library
    QUIT.SYSTEM     (when that disk has one) the Bitsy Bye launcher
    one folder per game, with all the files of that game's disk

ProDOS 2.4 starts its built-in launcher, Bitsy Bye, when the root holds no
other .SYSTEM program. Bitsy Bye lists the folders: open one, pick the game's
.SYSTEM file, and it runs. Back to the menu: Ctrl-Reset or quit the game.

Everything is written here in pure Python, block by block, following the
ProDOS 8 Technical Reference (chapter B: file organization).
"""
import os
import re
import struct

import prodos
from prodos import BLOCK, ProdosError

ENTRY = 0x27
PER_BLOCK = 13
MAX_BLOCKS = prodos.MAX_BLOCKS
ROOT_SLOTS = 4 * PER_BLOCK - 1           # the volume directory cannot grow
LAUNCHERS = ("PRODOS", "QUIT.SYSTEM", "BITSY.BOOT")   # not games: what a bare ProDOS disk holds


# ------------------------------------------------------------ reading

def raw_entries(vol, key):
    """(raw 39-byte entry, storage type) for each live entry of a directory."""
    out, blk, seen, first = [], key, set(), True
    while blk and blk not in seen and len(seen) < 2000:
        seen.add(blk)
        b = vol.block(blk)
        for e in range(PER_BLOCK):
            if first and e == 0:
                continue
            off = 4 + e * ENTRY
            st = b[off] >> 4
            if st == 0 or (b[off] & 0x0F) == 0 or st in (0xE, 0xF):
                continue
            out.append(bytes(b[off:off + ENTRY]))
        first = False
        blk = struct.unpack_from("<H", b, 2)[0]
    return out


def ent_name(raw):
    return raw[1:1 + (raw[0] & 0x0F)].decode("ascii", "replace")


def _ver24(data):
    t = bytes(c & 0x7F for c in data)
    # "PRODOS 2.4.x" or, in the real 2.4.3, "ProDOS 8 v2.4.3"
    m = re.search(rb"(?i)PRODOS\s+(?:8\s+V)?(2\.4(?:\.\d+)?)", t)
    return m.group(1).decode() if m else ""


def inspect(path):
    """What a disk brings to a compilation.
    -> {ok, why, used, volume, prodos24, system, gsos}"""
    info = {"ok": False, "why": "", "used": 0, "volume": "", "prodos24": "", "system": [], "gsos": False, "quit": False}
    try:
        with prodos.Volume(path) as v:
            h = v.header()
            info["volume"] = h["name"]
            info["used"] = h["total"] - v.free_blocks(h)
            root = v.entries(2)
            names = {e["name"].upper(): e for e in root}
            sysf = [e["name"] for e in root if e["type"] == 0xFF and e["name"].upper() not in LAUNCHERS]
            info["system"] = sysf
            sysdir = names.get("SYSTEM")
            if sysdir and sysdir["dir"]:
                inner = {e["name"].upper() for e in v.entries(sysdir["key"])}
                info["gsos"] = "START.GS.OS" in inner or "P8" in inner
            info["quit"] = "QUIT.SYSTEM" in names
            p = names.get("PRODOS")
            if p and not p["dir"]:
                try:
                    _e, data = v.read_file("PRODOS")
                    info["prodos24"] = _ver24(data)
                except ProdosError:
                    pass
    except (ProdosError, OSError, struct.error, IndexError) as e:
        info["why"] = "notprodos"
        return info
    if info["gsos"]:
        info["why"] = "gsos"
    elif not info["system"]:
        info["why"] = "nosystem"
    else:
        info["ok"] = True
    return info


# ------------------------------------------------------------ writing

class Image(object):
    def __init__(self, volume, blocks):
        self.blocks = blocks
        self.img = bytearray(prodos.blank_volume(volume, blocks))
        self.next = 6 + (blocks + 4095) // 4096
        self.files = 0

    # bitmap: 1 = free
    def _used(self, n):
        self.img[6 * BLOCK + (n >> 3)] &= ~(0x80 >> (n & 7)) & 0xFF

    def alloc(self):
        if self.next >= self.blocks:
            raise ProdosError("full")
        n = self.next
        self.next += 1
        self._used(n)
        return n

    def put(self, n, data):
        data = data[:BLOCK]
        self.img[n * BLOCK:n * BLOCK + len(data)] = data

    def _index(self, ptrs):
        n = self.alloc()
        b = bytearray(BLOCK)
        for i, p in enumerate(ptrs):
            b[i] = p & 0xFF
            b[256 + i] = p >> 8
        self.put(n, b)
        return n

    def fork(self, data):
        """Write one fork. -> (storage type, key block, blocks used, eof)."""
        eof = len(data)
        chunks = [data[i:i + BLOCK] for i in range(0, eof, BLOCK)] or [b""]
        if len(chunks) > 256 * 256:
            raise ProdosError("file too large")
        ptrs, used = [], 0
        for i, c in enumerate(chunks):
            if i and not any(c):                       # sparse: holes stay holes
                ptrs.append(0)
                continue
            n = self.alloc()
            self.put(n, c)
            ptrs.append(n)
            used += 1
        if len(chunks) == 1:
            return 1, ptrs[0], used, eof
        if len(chunks) <= 256:
            return 2, self._index(ptrs), used + 1, eof
        tops = []
        for i in range(0, len(ptrs), 256):
            part = ptrs[i:i + 256]
            if any(part):
                tops.append(self._index(part))
                used += 1
            else:
                tops.append(0)
        return 3, self._index(tops), used + 1, eof

    def make_dir(self, count):
        """Blocks for a subdirectory holding `count` entries (+ header)."""
        n = max(1, (count + 1 + PER_BLOCK - 1) // PER_BLOCK)
        blks = [self.alloc() for _ in range(n)]
        for i, b in enumerate(blks):
            struct.pack_into("<HH", self.img, b * BLOCK, blks[i - 1] if i else 0,
                             blks[i + 1] if i + 1 < n else 0)
        return blks

    def slot(self, blks, i):
        """Byte offset of the i-th entry (0 = first after the header)."""
        k = i + 1
        return blks[k // PER_BLOCK] * BLOCK + 4 + (k % PER_BLOCK) * ENTRY, k // PER_BLOCK, k % PER_BLOCK + 1

    def subdir_header(self, blks, name, count, parent_block, parent_entry):
        h = blks[0] * BLOCK + 4
        nm = name.upper().encode("ascii")
        self.img[h] = 0xE0 | len(nm)
        self.img[h + 1:h + 1 + len(nm)] = nm
        self.img[h + 0x10] = 0x75
        self.img[h + 0x18:h + 0x1C] = prodos.prodos_datetime()
        self.img[h + 0x1E] = 0xC3
        self.img[h + 0x1F] = ENTRY
        self.img[h + 0x20] = PER_BLOCK
        struct.pack_into("<HHBB", self.img, h + 0x21, count, parent_block, parent_entry, ENTRY)

    def write_entry(self, off, raw, storage, key, used, eof, header_block):
        e = bytearray(raw)
        e[0] = (storage << 4) | (e[0] & 0x0F)
        struct.pack_into("<HH", e, 0x11, key, used)
        e[0x15] = eof & 0xFF
        e[0x16] = (eof >> 8) & 0xFF
        e[0x17] = (eof >> 16) & 0xFF
        struct.pack_into("<H", e, 0x25, header_block)
        self.img[off:off + ENTRY] = e

    def dir_entry_raw(self, name):
        e = bytearray(ENTRY)
        nm = name.upper().encode("ascii")
        e[0] = len(nm)
        e[1:1 + len(nm)] = nm
        e[0x10] = 0x0F
        e[0x18:0x1C] = prodos.prodos_datetime()
        e[0x1E] = 0xC3
        e[0x21:0x25] = prodos.prodos_datetime()
        return bytes(e)

    def copy_file(self, vol, raw):
        """Copy a file entry's contents. -> (storage, key, used, eof)."""
        st = raw[0] >> 4
        key = struct.unpack_from("<H", raw, 0x11)[0]
        eof = raw[0x15] | (raw[0x16] << 8) | (raw[0x17] << 16)
        if st in (1, 2, 3):
            return self.fork(vol._fork(st, key, eof))
        if st == 5:
            ext = vol.block(key)
            blk = bytearray(ext)
            total = 1
            for base in (0, 0x100):
                fst = ext[base]
                fkey = struct.unpack_from("<H", ext, base + 1)[0]
                feof = ext[base + 5] | (ext[base + 6] << 8) | (ext[base + 7] << 16)
                s, k, u, e = self.fork(vol._fork(fst, fkey, feof) if fst else b"")
                blk[base] = s
                struct.pack_into("<HH", blk, base + 1, k, u)
                blk[base + 5] = e & 0xFF
                blk[base + 6] = (e >> 8) & 0xFF
                blk[base + 7] = (e >> 16) & 0xFF
                total += u
            n = self.alloc()
            self.put(n, blk)
            return 5, n, total, BLOCK
        raise ProdosError("storage type %d" % st)

    def copy_tree(self, vol, src_key, blks, entries, skip=()):
        """Copy the entries of a source directory into the dir `blks`."""
        i = 0
        for raw in entries:
            if ent_name(raw).upper() in skip:
                continue
            off, bi, en = self.slot(blks, i)
            if raw[0] >> 4 == 0xD:
                sub = raw_entries(vol, struct.unpack_from("<H", raw, 0x11)[0])
                child = self.make_dir(len(sub))
                self.subdir_header(child, ent_name(raw), len(sub), blks[bi], en)
                self.copy_tree(vol, None, child, sub)
                self.write_entry(off, raw, 0xD, child[0], len(child), len(child) * BLOCK, blks[0])
            else:
                s, k, u, e = self.copy_file(vol, raw)
                self.write_entry(off, raw, s, k, u, e, blks[0])
            i += 1
        return i

    def root_add(self, raw, storage, key, used, eof):
        i = self.files
        if i >= ROOT_SLOTS:
            raise ProdosError("root full")
        off, _bi, _en = self.slot([2, 3, 4, 5], i)
        self.write_entry(off, raw, storage, key, used, eof, 2)
        self.files += 1
        struct.pack_into("<H", self.img, 2 * BLOCK + 4 + 0x21, self.files)
        return off

    def root_slot(self):
        _off, bi, en = self.slot([2, 3, 4, 5], self.files)
        return [2, 3, 4, 5][bi], en

    def used(self):
        return self.next


def folder_name(s, taken):
    base = prodos.clean_volume_name(s) or "GAME"
    name, n = base[:15], 2
    while name.upper() in taken:
        suf = str(n)
        name = base[:15 - len(suf)] + suf
        n += 1
    taken.add(name.upper())
    return name


def build(volume, boot_path, games, blocks=None):
    """games: [(path, label)] -> (image bytes, report).
    The boot disk provides blocks 0-1, PRODOS and QUIT.SYSTEM."""
    if len(games) > ROOT_SLOTS - 2:
        raise ProdosError("too many")
    need = 64
    infos = []
    for p, label in games:
        i = inspect(p)
        if not i["ok"]:
            raise ProdosError("not a ProDOS game disk: %s" % label)
        need += i["used"]
        infos.append(i)
    b = inspect(boot_path)
    if not b["prodos24"]:
        raise ProdosError("boot disk has no ProDOS 2.4")
    need += 80
    size = blocks or min(MAX_BLOCKS, max(1600, int(need * 1.08) + 100))
    if need > size:
        raise ProdosError("too big")
    im = Image(volume, size)
    report = {"volume": volume.upper(), "blocks": size, "games": []}
    with prodos.Volume(boot_path) as bv:
        im.put(0, bv.block(0))
        im.put(1, bv.block(1))
        root = {ent_name(r).upper(): r for r in raw_entries(bv, 2)}
        for nm in ("PRODOS", "QUIT.SYSTEM"):
            r = root.get(nm)
            if r is not None and r[0] >> 4 != 0xD:
                im.root_add(r, *im.copy_file(bv, r))
    taken = {"PRODOS", "QUIT.SYSTEM"}
    for (p, label), info in zip(games, infos):
        fname = folder_name(info["volume"] or label, taken)
        with prodos.Volume(p) as v:
            ents = [r for r in raw_entries(v, 2) if ent_name(r).upper() != "PRODOS"]
            child = im.make_dir(len(ents))
            pb, pe = im.root_slot()
            im.subdir_header(child, fname, len(ents), pb, pe)
            im.copy_tree(v, None, child, ents)
            im.root_add(im.dir_entry_raw(fname), 0xD, child[0], len(child), len(child) * BLOCK)
        report["games"].append({"folder": fname, "label": label, "start": info["system"][0]})
    report["used"] = im.used()
    return bytes(im.img), report

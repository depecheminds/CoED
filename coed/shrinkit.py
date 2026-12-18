# -*- coding: utf-8 -*-
"""ShrinkIt (NuFX) archives -> ProDOS disk images the card can mount.

.shk, .sdk and .bxy files are everywhere on Asimov and the IIGS sites.
The card cannot open them, so CoED unpacks them on the NAS:

* a disk image stored in the archive (.sdk, "Disk" records) becomes a .po;
* files stored in the archive are written onto a new ProDOS volume (.po),
  folders, file types, aux types, dates and resource forks kept, so GS/OS
  and ProDOS see them exactly as ShrinkIt would have restored them.

Pure Python 3 standard library. The LZW/1 and LZW/2 decoders follow
NufxLib (Andy McFadden, BSD licence), the reference implementation.
Deflate and bzip2 threads (NuLib2 extensions) use zlib and bz2.
"""
import bz2
import os
import struct
import time
import zlib

import compil
import prodos

EXT = ("shk", "sdk", "bxy")
MASTER = bytes((0x4E, 0xF5, 0x46, 0xE9, 0x6C, 0xE5))      # "NuFile", alternating high bit
RECORD = bytes((0x4E, 0xF5, 0x46, 0xD8))                  # "NuFX"
MAX_OUT = 64 * 1024 * 1024


class ShkError(Exception):
    pass


# ------------------------------------------------------------ LZW/1, LZW/2

_WIDTH = (8, 9, 10, 10, 11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 12, 12, 12)
CHUNK = 4096
CLEAR, FIRST = 0x100, 0x101


class _Lzw(object):
    """Decoder state. LZW/2 keeps it from one 4 KB chunk to the next."""

    def __init__(self):
        self.prefix = [0] * 4096
        self.ch = [0] * 4096
        self.entry = FIRST
        self.oldcode = self.incode = self.finalc = 0
        self.reset_fix = False

    def _string(self, code, out):
        stack = []
        if code >= self.entry:
            if code != self.entry:
                raise ShkError("LZW: bad code")
            stack.append(self.finalc)
            code = self.oldcode
        while code > 0xFF:
            stack.append(self.ch[code])
            code = self.prefix[code]
        self.finalc = code
        out.append(code)
        out.extend(reversed(stack))

    def chunk(self, data, pos, want, type2):
        """Decode `want` bytes starting at data[pos]. -> (bytes, new pos)."""
        out = bytearray()
        bit = pos * 8
        end = len(data) * 8

        def code():
            nonlocal bit
            w = _WIDTH[(self.entry + 1) >> 8]
            if bit + w > end:
                raise ShkError("LZW: data cut short")
            i = bit >> 3
            v = data[i] | (data[i + 1] << 8 if i + 1 < len(data) else 0) | (data[i + 2] << 16 if i + 2 < len(data) else 0)
            c = (v >> (bit & 7)) & ((1 << w) - 1)
            bit += w
            return c

        def start():
            self.entry = FIRST
            if len(out) >= want:
                self.oldcode = self.incode = self.finalc = 0
                return
            c = code()
            if c > 0xFF:
                raise ShkError("LZW: bad first code")
            self.finalc = self.oldcode = self.incode = c
            out.append(c)
            if type2 and len(out) >= want:
                self.reset_fix = True

        if not type2:
            self.entry = FIRST
            start()
        elif self.entry != FIRST or self.reset_fix:
            self.reset_fix = False
        else:
            start()
        while len(out) < want:
            c = code()
            if type2 and c == CLEAR:
                start()
                continue
            self.incode = c
            self._string(c, out)
            if self.entry < 4096:
                self.ch[self.entry] = self.finalc
                self.prefix[self.entry] = self.oldcode
            self.entry += 1
            self.oldcode = self.incode
        if len(out) != want:
            raise ShkError("LZW: chunk overrun")
        return bytes(out), (bit + 7) >> 3


def _unrle(buf, esc):
    out = bytearray()
    i = 0
    n = len(buf)
    while len(out) < CHUNK:
        if i >= n:
            raise ShkError("RLE: data cut short")
        c = buf[i]
        i += 1
        if c == esc:
            if i + 2 > n:
                raise ShkError("RLE: data cut short")
            ch, count = buf[i], buf[i + 1]
            i += 2
            if len(out) + count >= CHUNK:
                break
            out.extend(bytes((ch,)) * (count + 1))
        else:
            out.append(c)
    if len(out) != CHUNK:
        raise ShkError("RLE: bad chunk")
    return bytes(out)


def expand_lzw(data, size, type2):
    if size == 0:
        return b""
    pos = 0 if type2 else 2                      # LZW/1 starts with the CRC
    if len(data) < pos + 2:
        raise ShkError("LZW: thread too short")
    esc = data[pos + 1]                          # volume number, RLE escape char
    pos += 2
    st = _Lzw()
    out = bytearray()
    while len(out) < size:
        last = size - len(out)
        write = CHUNK if last > CHUNK else last
        if type2:
            if pos + 2 > len(data):
                raise ShkError("LZW/2: data cut short")
            rle_len = data[pos] | (data[pos + 1] << 8)
            pos += 2
            lzw = bool(rle_len & 0x8000)
            rle_len &= 0x1FFF
            if lzw:
                pos += 2                         # compressed length of the chunk
        else:
            if pos + 3 > len(data):
                raise ShkError("LZW/1: data cut short")
            rle_len = data[pos] | (data[pos + 1] << 8)
            lzw = data[pos + 2]
            pos += 3
            if lzw not in (0, 1):
                raise ShkError("LZW/1: garbled chunk header")
        rle = rle_len != CHUNK
        if lzw:
            buf, pos = st.chunk(data, pos, rle_len, type2)
            block = _unrle(buf, esc) if rle else buf
        else:
            if rle:
                block = _unrle(data[pos:pos + rle_len], esc)
                pos += rle_len
            else:
                block = data[pos:pos + write]
                pos += write
            st.entry = FIRST
            st.reset_fix = False
        out += block[:write]
        if len(out) > MAX_OUT:
            raise ShkError("too large")
    return bytes(out[:size])


def expand(fmt, comp, size):
    if fmt == 0:
        return bytes(comp[:size])
    if fmt in (2, 3):
        return expand_lzw(comp, size, fmt == 3)
    if fmt == 6:
        return zlib.decompress(comp)[:size]
    if fmt == 7:
        return bz2.decompress(comp)[:size]
    raise ShkError({1: "Squeeze", 4: "Unix compress 12 bits", 5: "Unix compress 16 bits"}.get(
        fmt, "format %d" % fmt) + " compression is not supported")


# ------------------------------------------------------------ archive

def _gs_time(b):
    """GS/OS 8-byte time -> epoch seconds, or None."""
    sec, mn, hr, yr, day, mon = b[0], b[1], b[2], b[3], b[4], b[5]
    if not any(b[:6]) or mon > 11 or day > 30 or hr > 23 or mn > 59:
        return None
    year = yr + 1900 if yr >= 40 else yr + 2000
    try:
        return time.mktime((year, mon + 1, day + 1, hr, mn, min(sec, 59), 0, 0, -1))
    except (OverflowError, ValueError):
        return None


def find_start(data):
    """Offset of the NuFX master header (0, or 128 under a Binary II wrapper)."""
    for off in (0, 128):
        if data[off:off + 6] == MASTER:
            return off
    i = data.find(MASTER, 0, 4096)
    if i < 0:
        raise ShkError("not a ShrinkIt archive")
    return i


def read(data):
    """-> list of records: {"path": [parts], "type", "aux", "access",
    "storage", "ctime", "mtime", "disk": bytes or None, "data": bytes or None,
    "rsrc": bytes or None}"""
    base = find_start(data)
    total = struct.unpack_from("<I", data, base + 8)[0]
    pos = base + 48
    out = []
    for _ in range(min(total, 10000)):
        pos = data.find(RECORD, pos, pos + 64 * 1024)
        if pos < 0:
            break
        attrib, version, threads = struct.unpack_from("<HHI", data, pos + 6)
        fsid, fsinfo, access, ftype, aux, storage = struct.unpack_from("<HHIIIH", data, pos + 14)
        ctime, mtime = data[pos + 32:pos + 40], data[pos + 40:pos + 48]
        sep = chr(fsinfo & 0x7F) if fsinfo & 0x7F else ":"
        name_len = struct.unpack_from("<H", data, pos + attrib - 2)[0]
        name = data[pos + attrib:pos + attrib + name_len]
        th = pos + attrib + name_len
        dpos = th + 16 * threads
        rec = {"type": ftype & 0xFF, "aux": aux & 0xFFFF, "access": access & 0xFF, "storage": storage,
               "ctime": _gs_time(ctime), "mtime": _gs_time(mtime), "disk": None, "data": None, "rsrc": None,
               "fsid": fsid}
        for t in range(min(threads, 64)):
            cls, fmt, kind, _crc, eof, ceof = struct.unpack_from("<HHHHII", data, th + 16 * t)
            comp = data[dpos:dpos + ceof]
            dpos += ceof
            if cls == 3 and kind == 0:                         # file name
                name = comp[:eof]
            elif cls == 2:
                if kind == 1:                                  # disk image
                    if storage <= 13:
                        eof = aux * 512                        # ShrinkIt 3.0.1 stored the size wrong
                    elif storage == 256 and aux == 280 and fsid == 2:
                        eof = aux * 512
                    else:
                        eof = aux * storage
                    rec["disk"] = expand(fmt, comp, eof)
                elif kind in (0, 2):
                    if eof > MAX_OUT:
                        raise ShkError("file too large")
                    rec["data" if kind == 0 else "rsrc"] = expand(fmt, comp, eof)
        if any(c & 0x80 for c in name) and all(c & 0x80 for c in name):
            name = bytes(c & 0x7F for c in name)
        text = name.decode("mac_roman", "replace")
        rec["path"] = [p for p in text.split(sep) if p] or ["UNTITLED"]
        out.append(rec)
        pos = dpos
    if not out:
        raise ShkError("empty archive")
    return out


# ------------------------------------------------------------ to ProDOS

def _entry(name, rec):
    e = bytearray(compil.ENTRY)
    nm = name.upper().encode("ascii")
    e[0] = len(nm)
    e[1:1 + len(nm)] = nm
    e[0x10] = rec.get("type", 0x06)
    e[0x18:0x1C] = prodos.prodos_datetime(rec.get("ctime"))
    e[0x1E] = rec.get("access") or 0xC3
    struct.pack_into("<H", e, 0x1F, rec.get("aux", 0))
    e[0x21:0x25] = prodos.prodos_datetime(rec.get("mtime"))
    return bytes(e)


def _tree(records):
    root = {}
    for r in records:
        node = root
        for part in r["path"][:-1]:
            node = node.setdefault(("d", part), {})
        if r["type"] == 0x0F and r["data"] is None and r["rsrc"] is None:
            node.setdefault(("d", r["path"][-1]), {})
        else:
            node[("f", r["path"][-1], id(r))] = r
    return root


def _write_dir(im, node, blks, root):
    taken = set()
    for i, (key, val) in enumerate(sorted(node.items(), key=lambda kv: (kv[0][0], kv[0][1].upper()))):
        name = compil.folder_name(key[1], taken)
        if root:
            if im.files >= compil.ROOT_SLOTS:
                raise prodos.ProdosError("root full")
        off, bi, en = im.slot(blks, i)
        if key[0] == "d":
            child = im.make_dir(len(val))
            im.subdir_header(child, name, len(val), blks[bi], en)
            _write_dir(im, val, child, False)
            raw = im.dir_entry_raw(name)
            args = (0xD, child[0], len(child), len(child) * prodos.BLOCK)
        else:
            raw = _entry(name, val)
            if val["rsrc"] is not None:
                ext = bytearray(prodos.BLOCK)
                total = 1
                for b, fork in ((0, val["data"] or b""), (0x100, val["rsrc"])):
                    s, k, u, e = im.fork(fork)
                    ext[b] = s
                    struct.pack_into("<HH", ext, b + 1, k, u)
                    ext[b + 5:b + 8] = bytes((e & 0xFF, (e >> 8) & 0xFF, (e >> 16) & 0xFF))
                    total += u
                n = im.alloc()
                im.put(n, ext)
                args = (5, n, total, prodos.BLOCK)
            else:
                args = im.fork(val["data"] or b"")
        if root:
            im.root_add(raw, *args)
        else:
            im.write_entry(off, raw, args[0], args[1], args[2], args[3], blks[0])


def _need(node):
    n = 1
    for key, val in node.items():
        if key[0] == "d":
            n += _need(val)
        else:
            for f in (val["data"] or b"", val["rsrc"]):
                if f is not None:
                    b = (len(f) + 511) // 512
                    n += max(1, b) + (0 if b <= 1 else 1 + b // 256)
            n += 1 if val["rsrc"] is not None else 0
    return n + len(node) // compil.PER_BLOCK


def files_volume(volume, records):
    """The archive's files on a new ProDOS volume. -> bytes"""
    tree = _tree(records)
    need = _need(tree) + 16
    for size in (280, 1600, 3200, 6400, 12800, 25600, 51200, prodos.MAX_BLOCKS):
        if size < need * 1.05 + 8:
            continue
        try:
            im = compil.Image(volume, size)
            _write_dir(im, tree, [2, 3, 4, 5], True)
            return bytes(im.img)
        except prodos.ProdosError as e:
            if "full" not in str(e) or "root" in str(e):
                raise
    raise prodos.ProdosError("too big for a 32 MB volume")


def unpack(data, base_name):
    """-> [(file name, bytes, note)] : one .po per disk record, plus one .po
    for all the plain files together."""
    recs = read(data)
    disks = [r for r in recs if r["disk"] is not None]
    files = [r for r in recs if r["disk"] is None and (r["data"] is not None or r["rsrc"] is not None or r["type"] == 0x0F)]
    out = []
    for r in disks:
        nm = r["path"][-1]
        if os.path.splitext(nm)[1][1:].lower() in ("po", "2mg", "hdv", "dsk", "do", "img", "image"):
            nm = os.path.splitext(nm)[0]
        nm = base_name if len(disks) == 1 else "%s - %s" % (base_name, nm)
        nm = "".join(c if c.isalnum() or c in " ._-()" else "_" for c in nm).strip(" .") or "disk"
        out.append((nm + ".po", r["disk"], "disk"))
    if files:
        vol = prodos.clean_volume_name(base_name)
        out.append((base_name + (" (files)" if disks else "") + ".po", files_volume(vol, files),
                    "%d file(s)" % len(files)))
    if not out:
        raise ShkError("nothing to unpack")
    return out

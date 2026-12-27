# -*- coding: utf-8 -*-
"""CoED extras, all outside ACIM:

1. DOS-order 5.25" images (.dsk, .do) holding a ProDOS volume are turned
   into ProDOS-order .po files the card can mount; ShrinkIt archives (.shk,
   .sdk, .bxy) are unpacked into .po files (shrinkit.py); DOS 3.3, nibble
   (.nib) and WOZ images are recognised and explained instead.
2. Import from a web address (Asimov, Internet Archive...) into the library.
3. Versions: the first time the card writes to a disk on a given day, a
   copy of the disk as it was is kept first. The last N copies stay.
4. "Now on the IIGS": the disks the card read or wrote recently.
5. Disk cards: notes, favourites, a title screen (uploaded, or found on
   the disk itself), and personal folders for friends' accounts.

Pure Python 3 standard library (Pillow is used for screenshots if present).
"""
import gzip
import io
import ipaddress
import json
import os
import re
import shutil
import socket
import struct
import threading
import time
import urllib.parse
import urllib.request
import zipfile
import zlib

import pictures
import prodos
import shrinkit
import woz

C = None            # the coed module, set by init()


def init(coed_module):
    global C
    C = coed_module


# ================================================================ 1. formats

SECTOR = 256
TRACK = 16 * SECTOR
SIZE_525 = 35 * TRACK                    # 143360
DOS_PHYS = [0, 13, 11, 9, 7, 5, 3, 1, 14, 12, 10, 8, 6, 4, 2, 15]      # DOS 3.3 sector -> physical
PRODOS_PHYS = [0, 2, 4, 6, 8, 10, 12, 14, 1, 3, 5, 7, 9, 11, 13, 15]   # ProDOS sector -> physical
_DOS_OF_PHYS = {p: d for d, p in enumerate(DOS_PHYS)}
PRODOS_TO_DOS = [_DOS_OF_PHYS[PRODOS_PHYS[s]] for s in range(16)]       # [0, 14, 13, ... 1, 15]

CONVERTIBLE = ("dsk", "do")
EXPLAINED = ("dsk", "do", "nib", "woz", "shk", "sdk", "bxy", "bny", "d13")


def dos_to_prodos_order(data):
    out = bytearray(len(data))
    for t in range(len(data) // TRACK):
        base = t * TRACK
        for p in range(16):
            d = PRODOS_TO_DOS[p]
            out[base + p * SECTOR:base + (p + 1) * SECTOR] = data[base + d * SECTOR:base + (d + 1) * SECTOR]
    return bytes(out)


def prodos_volume_name(po):
    """Volume name if block 2 of these ProDOS-order bytes is a volume directory."""
    if len(po) < 3 * 512:
        return None
    b = po[1024:1536]
    if b[0] or b[1]:
        return None                                      # no previous block
    st, n = b[4] >> 4, b[4] & 0x0F
    if st != 0xF or n == 0 or b[0x23] != 0x27 or b[0x24] != 0x0D:
        return None
    name = bytes(b[5:5 + n]).decode("ascii", "replace")
    return name if prodos.valid_name(name) else None


def is_dos33(do):
    if len(do) < SIZE_525:
        return False
    v = do[17 * TRACK:17 * TRACK + SECTOR]
    return v[1] == 17 and 1 <= v[2] <= 15 and v[3] == 3 and v[0x27] == 122 and v[0x34] == 35 and v[0x35] == 16


def analyze(path):
    """-> {"kind": ..., "volume": ..., "order": "dos"|"prodos"|None}

    kinds: prodos (convertible), dos33, nib, woz, shrinkit, d13, unknown."""
    ext = os.path.splitext(path)[1][1:].lower()
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            head = f.read(4)
            f.seek(0)
            data = f.read(SIZE_525 * 2) if size <= 64 * 1024 * 1024 else b""
    except OSError:
        return {"kind": "unknown"}
    if head in (b"WOZ1", b"WOZ2") or ext in ("woz", "nib") or size in (232960, 223440):
        k = "woz" if head in (b"WOZ1", b"WOZ2") or ext == "woz" else "nib"
        bad = BITS_FAIL.get(path)
        if bad and bad[0] == os.path.getmtime(path) and bad[1] == size:
            return {"kind": "bits_" + bad[2], "detail": bad[3]}
        return {"kind": k}
    if ext in ("shk", "sdk", "bxy", "bny"):
        bad = SHK_FAIL.get(path)
        if bad and bad[0] == os.path.getmtime(path) and bad[1] == size:
            return {"kind": "shrinkit_bad", "detail": bad[2]}
        return {"kind": "shrinkit" if ext in shrinkit.EXT else "shrinkit_bad"}
    if ext == "d13" or size == 116480:
        return {"kind": "d13"}
    if size % 512 or not data:
        return {"kind": "unknown"}
    if ext == "dsk" or size != SIZE_525:
        vol = prodos_volume_name(data)                     # already ProDOS order?
        if vol:
            return {"kind": "prodos", "volume": vol, "order": "prodos"}
    if size == SIZE_525:
        vol = prodos_volume_name(dos_to_prodos_order(data))
        if vol:
            return {"kind": "prodos", "volume": vol, "order": "dos"}
        if is_dos33(data):
            return {"kind": "dos33"}
    return {"kind": "unknown"}


VERDICTS = {}        # path -> (mtime, size, verdict)


def verdict(path):
    try:
        st = os.stat(path)
    except OSError:
        return {"kind": "unknown"}
    v = VERDICTS.get(path)
    if v and v[0] == st.st_mtime and v[1] == st.st_size:
        return v[2]
    r = analyze(path)
    VERDICTS[path] = (st.st_mtime, st.st_size, r)
    return r


def convert(path):
    """Write a .po beside a ProDOS-in-DOS-order (or misnamed) image. The
    original goes to the trash. Returns the new path, or None."""
    v = analyze(path)
    if v["kind"] != "prodos":
        return None
    with open(path, "rb") as f:
        data = f.read()
    po = dos_to_prodos_order(data) if v["order"] == "dos" else data
    dest = C.unique(os.path.splitext(path)[0] + ".po")
    tmp = os.path.join(os.path.dirname(dest), "." + os.path.basename(dest) + ".conv")
    with open(tmp, "wb") as f:
        f.write(po)
    shutil.copystat(path, tmp)
    os.replace(tmp, dest)
    C.own(dest)
    C.to_trash(path)
    try:
        moved(C.rel_of(path), C.rel_of(dest))
    except Exception:
        pass
    C.weblog("converted %s -> %s (/%s, %s order -> ProDOS order; original in the trash)"
             % (C.rel_of(path), os.path.basename(dest), v["volume"], v["order"].upper()))
    return dest


EMU_HD = 800 * 1024      # apple2js: from this size on, an image goes to the hard disk port


def emu_image(path):
    """The image as ▶ Run here needs it, or None when the file is right as it is.
    apple2js puts everything under 800 KB in the 5.25" drive: a small .hdv is
    dropped without a word there, and any size but 140 KB cannot work. Those
    get empty blocks at the end, up to 800 KB, so that they land on the hard
    disk port. Only the copy sent to the browser grows, never the file."""
    ext = os.path.splitext(path)[1][1:].lower()
    if ext not in ("hdv", "po", "2mg") or os.path.getsize(path) >= EMU_HD + 64:
        return None
    with open(path, "rb") as f:
        data = f.read()
    if ext != "2mg":
        if len(data) >= EMU_HD or (ext == "po" and len(data) == SIZE_525):
            return None
        return data.ljust(EMU_HD, b"\0")
    if len(data) < 64 or data[:4] != b"2IMG" or struct.unpack_from("<I", data, 12)[0] != 1:
        return None                                    # not a 2IMG in ProDOS order
    off, size = struct.unpack_from("<II", data, 24)
    size = size or struct.unpack_from("<I", data, 20)[0] * 512
    if off < 64 or size == SIZE_525 or size >= EMU_HD:
        return None
    head = bytearray(data[:64])
    struct.pack_into("<IIIIIII", head, 20, EMU_HD // 512, 64, EMU_HD, 0, 0, 0, 0)
    return bytes(head) + data[off:off + size].ljust(EMU_HD, b"\0")


MACH = {}           # path -> (mtime, size, "gs" | "8" | "8e" | "")
_PRODOS_VER = re.compile(rb"(?i)PRODOS\s+(?:8\s+V)?(\d\.\d[\d.]*)")


def _boots_iii(path):
    """A floppy with an Apple /// loader of its own (DiagED ///), no SOS files.
    The Apple /// loads the first block at $A000, the Apple II at $0800: a
    loader that starts with a jump to $A0xx is for the ///. One that serves
    both starts like ProDOS's (01 38 B0 03: the II jumps over), then that.
    ProDOS's own loader jumps to $A1xx: every ProDOS disk has it."""
    try:
        with open(path, "rb") as f:
            head = f.read(64)
            if head[:4] == b"2IMG":
                f.seek(max(64, struct.unpack_from("<I", head, 24)[0]))
                head = f.read(64)
    except (OSError, struct.error):
        return False
    j = head[4:7] if head[:4] == b"\x01\x38\xb0\x03" else head[:3]
    return len(j) == 3 and j[0] == 0x4C and j[2] == 0xA0


def machine(path):
    """Which Apple II a disk is for, from what is on it:
    "gs" a GS/OS (SYSTEM/START.GS.OS) or ProDOS 16 (SYSTEM/P16) disk, or IIGS
    programs (S16) only,
    "8e" ProDOS 8 2.0.x, which needs a 65C02 (enhanced //e, IIc, IIGS),
    "8" ProDOS 8 with a .SYSTEM program: every Apple II with enough memory,
    "iii" an Apple /// disk: SOS.KERNEL, no PRODOS (SOS shares ProDOS's layout),
    or its own Apple /// loader,
    "" a data disk, or not a ProDOS volume."""
    try:
        st = os.stat(path)
    except OSError:
        return ""
    c = MACH.get(path)
    if c and c[0] == st.st_mtime and c[1] == st.st_size:
        return c[2]
    m = ""
    try:
        with prodos.Volume(path) as v:
            root = v.entries(2)
            names = {e["name"].upper(): e for e in root}
            sd = names.get("SYSTEM")
            if "SOS.KERNEL" in names and "PRODOS" not in names:
                m = "iii"                                   # an Apple /// (SOS) disk, 1.21
            elif sd and sd["dir"] and {"START.GS.OS", "P16"} & {e["name"].upper() for e in v.entries(sd["key"])}:
                m = "gs"
            else:
                sysf = [e for e in root if e["type"] == 0xFF and not e["dir"]]
                s16 = [e for e in root if e["type"] == 0xB3 and not e["dir"]]
                p = names.get("PRODOS")
                if sysf and p and not p["dir"]:
                    m = "8"
                    try:
                        _e, data = v.read_file("PRODOS")
                        ver = _PRODOS_VER.search(bytes(b & 0x7F for b in data[:16384]))
                        if ver and ver.group(1).startswith(b"2.0"):
                            m = "8e"
                    except Exception:
                        pass
                elif s16 and not sysf:
                    m = "gs"
    except Exception:
        m = ""
    if not m and _boots_iii(path):
        m = "iii"
    MACH[path] = (st.st_mtime, st.st_size, m)
    return m


def why_code(path, ext):
    if ext not in EXPLAINED:
        return None
    return verdict(path)["kind"]


def why_detail(path, ext):
    if ext not in EXPLAINED:
        return ""
    return analyze(path).get("detail", "") if ext in shrinkit.EXT + ("woz", "nib") else ""


SHK_FAIL = {}        # path -> (mtime, size, why): archives CoED could not open, not retried


def unshrink(path):
    """A ShrinkIt archive in the library -> the .po file(s) beside it; the
    archive goes to the trash. Returns the new paths. Raises on a bad archive
    (and remembers it, so the housekeeping loop does not try again)."""
    st = os.stat(path)
    try:
        if st.st_size > 64 * 1024 * 1024:
            raise shrinkit.ShkError("archive too large")
        with open(path, "rb") as f:
            data = f.read()
        outs = shrinkit.unpack(data, os.path.splitext(os.path.basename(path))[0])
    except (shrinkit.ShkError, prodos.ProdosError, struct.error, IndexError, ValueError, OSError,
            zlib.error, EOFError) as e:
        SHK_FAIL[path] = (st.st_mtime, st.st_size, str(e) or e.__class__.__name__)
        VERDICTS.pop(path, None)
        C.weblog("could not unpack %s: %s" % (C.rel_of(path), e))
        raise C.Bad("archive ShrinkIt illisible : %s" % e)
    folder = os.path.dirname(path)
    made = []
    for name, data, note in outs:
        dest = C.unique(os.path.join(folder, re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name)))
        tmp = os.path.join(folder, "." + os.path.basename(dest) + ".unshk")
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dest)
        C.own(dest)
        made.append(dest)
        C.weblog("unpacked %s -> %s (%s, %d blocks)" % (C.rel_of(path), os.path.basename(dest), note, len(data) // 512))
    old = C.rel_of(path)
    C.to_trash(path)
    try:
        moved(old, C.rel_of(made[0]))
    except Exception:
        pass
    return made


BITS_FAIL = {}       # path -> (mtime, size, code, detail): .woz / .nib CoED could not turn into a .po


def prodos_to_dos_order(po):
    out = bytearray(len(po))
    for t in range(len(po) // TRACK):
        base = t * TRACK
        for p in range(16):
            d = PRODOS_TO_DOS[p]
            out[base + d * SECTOR:base + (d + 1) * SECTOR] = po[base + p * SECTOR:base + (p + 1) * SECTOR]
    return bytes(out)


def unbits(path):
    """A .woz / .nib in the library -> a .po beside it when it holds an
    unprotected ProDOS disk; the original goes to the trash. Returns the new
    path, or None (and remembers why, shown under "Skipped")."""
    st = os.stat(path)
    kind = "woz" if os.path.splitext(path)[1].lower() != ".nib" else "nib"
    code, detail = None, ""
    try:
        if st.st_size > 16 * 1024 * 1024:
            raise woz.WozError("fichier trop gros")
        with open(path, "rb") as f:
            data = f.read()
        if data[:4] in (b"WOZ1", b"WOZ2"):
            kind = "woz"
        r = woz.convert(data, kind)
    except (woz.WozError, struct.error, IndexError, ValueError, OSError) as e:
        r = {"po": None, "why": str(e) or e.__class__.__name__}
    po = r.get("po")
    vol = prodos_volume_name(po) if po else None
    if r["why"] is None and vol:
        dest = C.unique(os.path.splitext(path)[0] + ".po")
        tmp = os.path.join(os.path.dirname(dest), "." + os.path.basename(dest) + ".conv")
        with open(tmp, "wb") as f:
            f.write(po)
        os.replace(tmp, dest)
        C.own(dest)
        C.to_trash(path)
        try:
            moved(C.rel_of(path), C.rel_of(dest))
        except Exception:
            pass
        C.weblog("converted %s -> %s (/%s, %s read sector by sector; original in the trash)"
                 % (C.rel_of(path), os.path.basename(dest), vol, kind.upper()))
        return dest
    if r["why"] == "d13":
        code = "d13"
    elif po and is_dos33(prodos_to_dos_order(po)):
        code = "dos33"
    elif r["why"] == "protected":
        code, detail = "protected", "%d/560" % r.get("missing", 0)
    elif po:
        code = "notprodos"
    else:
        code, detail = "bad", r["why"]
    BITS_FAIL[path] = (st.st_mtime, st.st_size, code, detail)
    VERDICTS.pop(path, None)
    C.weblog("kept %s as is: %s %s" % (C.rel_of(path), code, detail))
    return None


def auto_convert_pass():
    if os.environ.get("COED_AUTO_CONVERT", "1") == "0":
        return 0
    L = C.lib()
    if L is None:
        return 0
    with L.lock:
        files = [f.path for f in getattr(L, "all_files", []) if f.ext() in CONVERTIBLE]
        shk = [f.path for f in getattr(L, "all_files", []) if f.ext() in shrinkit.EXT]
        bits = [f.path for f in getattr(L, "all_files", []) if f.ext() in ("woz", "nib")]
    n = 0
    for p in bits:
        if not os.path.isfile(p) or verdict(p)["kind"] not in ("woz", "nib"):
            continue
        try:
            if unbits(p):
                n += 1
        except Exception as e:
            C.weblog("could not convert %s: %s" % (C.rel_of(p), e))
    for p in shk:
        if not os.path.isfile(p) or verdict(p)["kind"] != "shrinkit":
            continue
        try:
            n += len(unshrink(p))
        except Exception:
            pass
    for p in files:
        if verdict(p)["kind"] == "prodos":
            try:
                if convert(p):
                    n += 1
            except Exception as e:
                C.weblog("could not convert %s: %s" % (C.rel_of(p), e))
    if n:
        C.rescan("web: converted %d image(s)" % n)
    return n


# ================================================================ 2. import

JOBS = {}
JOBS_LOCK = threading.Lock()
IMPORT_EXT = ("po", "2mg", "hdv", "dsk", "do", "zip", "gz", "shk", "sdk", "bxy", "woz", "nib",
              "mp3", "m4a", "wav", "aif", "aiff", "flac", "ogg",
              "jpg", "jpeg", "png", "gif", "webp", "bmp")
ZIP_KEEP = ("po", "2mg", "hdv", "dsk", "do", "shk", "sdk", "bxy", "woz", "nib")


def _private(host):
    if os.environ.get("COED_IMPORT_LAN") == "1":
        return False
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return True
    for i in infos:
        a = ipaddress.ip_address(i[4][0].split("%")[0])
        if a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast:
            return True
    return False


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl)
        if u.scheme not in ("http", "https") or _private(u.hostname or ""):
            raise C.Bad("redirection refusée")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _name_from(resp, url):
    cd = resp.headers.get("Content-Disposition") or ""
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
    name = urllib.parse.unquote(m.group(1)) if m else urllib.parse.unquote(urllib.parse.urlparse(resp.geturl()).path.rsplit("/", 1)[-1])
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(" .") or "download"
    return name[:120]


class _Links(__import__("html.parser").parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v:
                    self.links.append(v)


def peek(url):
    """A file -> {"kind": "file"}; a web folder (an Asimov or archive.org
    listing) -> {"kind": "dir", "dirs": [...], "files": [...]}"""
    u = urllib.parse.urlparse(url.strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise C.Bad("adresse http:// ou https:// seulement")
    if _private(u.hostname):
        raise C.Bad("adresse du réseau local refusée")
    op = urllib.request.build_opener(_Redirects)
    req = urllib.request.Request(url.strip(), headers={"User-Agent": "CoED/%s (Apple II disk share)" % C.VERSION})
    with op.open(req, timeout=30) as r:
        ctype = (r.headers.get("Content-Type") or "").lower()
        if "html" not in ctype:
            return {"kind": "file", "name": _name_from(r, url)}
        base = r.geturl()
        page = r.read(3 * 1024 * 1024).decode("utf-8", "replace")
    p = _Links()
    p.feed(page)
    dirs, files, seen = [], [], set()
    root = urllib.parse.urlparse(base)
    for h in p.links:
        full = urllib.parse.urljoin(base, h).split("#")[0]
        f = urllib.parse.urlparse(full)
        if f.scheme not in ("http", "https") or f.netloc != root.netloc or full in seen or "?" in full:
            continue
        seen.add(full)
        name = urllib.parse.unquote(f.path.rstrip("/").rsplit("/", 1)[-1])
        if not name or name in (".", ".."):
            continue
        if f.path.endswith("/"):
            if f.path.startswith(root.path) and len(f.path) > len(root.path):
                dirs.append({"name": name, "url": full})
            continue
        ext = os.path.splitext(name)[1][1:].lower()
        if ext in IMPORT_EXT or ext == "bny":
            files.append({"name": name, "url": full, "ok": ext in IMPORT_EXT})
    return {"kind": "dir", "url": base, "dirs": dirs[:300], "files": files[:500]}


def start_import(url, folder, user):
    u = urllib.parse.urlparse(url.strip())
    if u.scheme not in ("http", "https") or not u.hostname:
        raise C.Bad("adresse http:// ou https:// seulement")
    if _private(u.hostname):
        raise C.Bad("adresse du réseau local refusée")
    jid = "%d" % (time.time() * 1000)
    job = {"id": jid, "url": url.strip(), "folder": C.rel_of(folder) if folder != C.lib().root else "",
           "state": "run", "got": 0, "total": 0, "name": "", "files": [], "error": "", "user": user or "",
           "started": time.time()}
    with JOBS_LOCK:
        for k in [k for k, j in JOBS.items() if j["state"] != "run" and time.time() - j["started"] > 3600]:
            del JOBS[k]
        JOBS[jid] = job
    threading.Thread(target=_run_import, args=(job, folder), daemon=True).start()
    return job


def _run_import(job, folder):
    tmp = None
    try:
        maxb = int(os.environ.get("COED_IMPORT_MAX_MB") or 200) * 1024 * 1024
        op = urllib.request.build_opener(_Redirects)
        req = urllib.request.Request(job["url"], headers={"User-Agent": "CoED/%s (Apple II disk share)" % C.VERSION})
        with op.open(req, timeout=60) as r:
            if "html" in (r.headers.get("Content-Type") or "").lower():
                raise C.Bad("c'est une page web, pas un fichier")
            name = _name_from(r, job["url"])
            ext = os.path.splitext(name)[1][1:].lower()
            if ext == "bny":
                raise C.Bad("archive Binary II : ouvrez-la avec CiderPress II puis importez le .po")
            if ext not in IMPORT_EXT:
                raise C.Bad("type de fichier non pris en charge : .%s" % (ext or "?"))
            job["name"] = name
            job["total"] = int(r.headers.get("Content-Length") or 0)
            if job["total"] > maxb:
                raise C.Bad("fichier trop gros")
            tmp = os.path.join(folder, ".%s.import" % name)
            with open(tmp, "wb") as f:
                while True:
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    job["got"] += len(chunk)
                    if job["got"] > maxb:
                        raise C.Bad("fichier trop gros")
                    f.write(chunk)
        out = []
        if ext == "gz":
            inner = name[:-3]
            if os.path.splitext(inner)[1][1:].lower() not in ZIP_KEEP:
                raise C.Bad("archive .gz sans image disque")
            dest = C.unique(os.path.join(folder, inner))
            part = os.path.join(folder, "." + os.path.basename(dest) + ".part")
            with gzip.open(tmp, "rb") as g, open(part, "wb") as f:
                shutil.copyfileobj(g, f)
            os.replace(part, dest)
            os.remove(tmp)
            out.append(dest)
        elif ext == "zip":
            with zipfile.ZipFile(tmp) as z:
                for zi in z.infolist():
                    base = os.path.basename(zi.filename)
                    if zi.is_dir() or base.startswith(".") or os.path.splitext(base)[1][1:].lower() not in ZIP_KEEP:
                        continue
                    if zi.file_size > maxb:
                        continue
                    dest = C.unique(os.path.join(folder, re.sub(r'[\\/:*?"<>|]', "_", base)))
                    part = os.path.join(folder, "." + os.path.basename(dest) + ".part")
                    with z.open(zi) as src, open(part, "wb") as f:
                        shutil.copyfileobj(src, f)
                    os.replace(part, dest)
                    out.append(dest)
            os.remove(tmp)
            if not out:
                raise C.Bad("aucune image disque dans ce zip")
        else:
            dest = C.unique(os.path.join(folder, name))
            os.replace(tmp, dest)
            out.append(dest)
        tmp = None
        for p in out:
            C.own(p)
        unpacked = []
        for p in out:
            if os.path.splitext(p)[1][1:].lower() in shrinkit.EXT:
                unpacked += unshrink(p)                   # raises with the reason on a bad archive
            else:
                unpacked.append(p)
        out = unpacked
        job["files"] = [C.rel_of(p) for p in out]
        for r in job["files"]:
            set_src(r, job["url"])
        C.weblog("imported %s from %s%s" % (", ".join(job["files"]), urllib.parse.urlparse(job["url"]).hostname,
                                            job["user"] and " (by %s)" % job["user"] or ""))
        auto_convert_pass()
        C.rescan("web: import")
        job["state"] = "done"
    except Exception as e:
        job["state"] = "error"
        job["error"] = str(e.args[0] if isinstance(e, C.Bad) else e)
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def jobs_view():
    with JOBS_LOCK:
        return [dict(j) for j in sorted(JOBS.values(), key=lambda j: -j["started"])][:10]


# ================================================================ 3. versions

VDIR = ".coed-versions"
_vlock = threading.Lock()


def keep_versions():
    try:
        return max(0, int(os.environ.get("COED_VERSIONS") or 7))
    except ValueError:
        return 7


def _vfolder(rel):
    return os.path.join(C.lib().root, VDIR, *rel.split("/"))


def list_versions(rel):
    d = _vfolder(rel)
    out = []
    try:
        names = sorted(os.listdir(d), reverse=True)
    except OSError:
        return out
    for n in names:
        if n.startswith("."):
            continue
        p = os.path.join(d, n)
        try:
            out.append({"id": n, "bytes": os.path.getsize(p), "time": os.path.getmtime(p),
                        "when": os.path.splitext(n)[0]})
        except OSError:
            pass
    return out


def save_version(path, rel, force=False):
    """Copy the disk as it is now into .coed-versions/<rel>/. Without force,
    only once per day."""
    n = keep_versions()
    if not n or not os.path.isfile(path):
        return None
    with _vlock:
        today = time.strftime("%Y-%m-%d")
        have = list_versions(rel)
        if not force and have and have[0]["when"].startswith(today):
            return None
        d = _vfolder(rel)
        os.makedirs(d, exist_ok=True)
        dest = os.path.join(d, time.strftime("%Y-%m-%d %H.%M.%S") + os.path.splitext(path)[1])
        if os.path.exists(dest):
            return None
        shutil.copy2(path, dest + ".part")
        os.replace(dest + ".part", dest)
        for old in list_versions(rel)[n:]:
            try:
                os.remove(os.path.join(d, old["id"]))
            except OSError:
                pass
        return dest


def before_card_write(handler):
    """Called from the PUT hook, before ACIM writes: keep today's first copy."""
    try:
        L = C.lib()
        if not L or not L.sharing or not L.writable or not keep_versions():
            return
        path = urllib.parse.unquote(handler.path.split("?")[0])
        if path.startswith("/files/") or path.startswith("/local/"):
            return
        p = C.cim.resolve_request_path(L.root, path)
        if not p or not os.path.isfile(p):
            return
        rel = C.rel_of(p)
        if save_version(p, rel):
            C.weblog("version kept: %s as it was before today's first write" % rel)
    except Exception as e:
        try:
            C.weblog("version not kept: %s" % e)
        except Exception:
            pass


def restore_version(rel, vid, path):
    src = os.path.join(_vfolder(rel), C.clean_segment(vid, "version"))
    if not os.path.isfile(src):
        raise C.Bad("version introuvable")
    save_version(path, rel, force=True)                   # the current state, just in case
    tmp = os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".restore")
    old = os.path.getmtime(path)
    shutil.copy2(src, tmp)
    os.replace(tmp, path)
    C.own(path)
    C.fresh_mtime(path, old)
    C.weblog("restored %s to the version of %s" % (rel, os.path.splitext(vid)[0]))


def version_file(rel, vid):
    p = os.path.join(_vfolder(rel), C.clean_segment(vid, "version"))
    if not os.path.isfile(p):
        raise C.Bad("version introuvable", 404)
    return p


# ================================================================ 4. now

def now_view(window=900):
    L = C.lib()
    t = time.time()
    names = {}
    with L.lock:
        for i in L.disks.images:
            names[i.rel_path()] = (i.display, i.folder)
    seen = {}
    for k, v in list(L.last_read.items()):
        if t - v < window:
            seen.setdefault(k, {})["read"] = t - v
    for k, v in list(L.last_write.items()):
        if t - v < window:
            seen.setdefault(k, {})["write"] = t - v
    out = []
    for k, d in seen.items():
        if k.startswith("files/"):
            continue
        nm, folder = names.get(k, (k.rsplit("/", 1)[-1], ""))
        ago = min(d.get("read", 1e9), d.get("write", 1e9))
        out.append({"rel": k, "name": nm, "folder": folder, "read": d.get("read"), "write": d.get("write"), "ago": ago})
    out.sort(key=lambda x: x["ago"])
    return out[:8]


# ================================================================ 5. disk cards

_mlock = threading.Lock()
META = {}
META_PATH = None
SHOTS = None
TITLES = {}          # path -> (mtime, result)


def load_meta(data_dir):
    global META, META_PATH, SHOTS
    META_PATH = os.path.join(data_dir, "disks.json")
    SHOTS = os.path.join(data_dir, "shots")
    os.makedirs(SHOTS, exist_ok=True)
    try:
        with open(META_PATH, encoding="utf-8") as f:
            META = json.load(f)
    except (OSError, ValueError):
        META = {}


def _save_meta():
    tmp = META_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(META, f, ensure_ascii=False, indent=1)
    os.replace(tmp, META_PATH)


def card(rel, user):
    m = META.get(rel, {})
    fav = m.get("fav", [])
    return {"note": m.get("note", ""), "note_by": m.get("note_by", ""), "fav": (user or "*") in fav,
            "favs": len(fav), "shot": bool(m.get("shot")),
            "plays": m.get("plays", 0), "played": m.get("played", 0), "src": m.get("src", "")}


def flags(rel, user):
    m = META.get(rel)
    if not m:
        return 0
    return (1 if (user or "*") in m.get("fav", []) else 0) | (2 if m.get("note") else 0) | (4 if m.get("shot") else 0)


def set_note(rel, note, user):
    with _mlock:
        m = META.setdefault(rel, {})
        m["note"] = str(note or "")[:4000]
        m["note_by"] = user or ""
        m["updated"] = int(time.time())
        _save_meta()


def set_emu(rel, machine):
    """The machine ▶ Run here opens this disk on; "" = CoED decides."""
    with _mlock:
        if machine:
            META.setdefault(rel, {})["emu"] = machine
        elif rel in META:
            META[rel].pop("emu", None)
        _save_meta()


def toggle_fav(rel, user):
    who = user or "*"
    with _mlock:
        m = META.setdefault(rel, {})
        f = m.setdefault("fav", [])
        if who in f:
            f.remove(who)
        else:
            f.append(who)
        _save_meta()
        return who in f


def set_shot(rel, data):
    if len(data) > 12 * 1024 * 1024:
        raise C.Bad("image trop grosse")
    name = "%s.png" % re.sub(r"[^0-9a-f]", "", "%x" % abs(hash(rel + str(time.time()))))
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im = im.convert("RGB")
        im.thumbnail((640, 480))
        im.save(os.path.join(SHOTS, name), optimize=True)
    except ImportError:
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise C.Bad("PNG seulement sans Pillow")
        with open(os.path.join(SHOTS, name), "wb") as f:
            f.write(data)
    except Exception:
        raise C.Bad("image illisible")
    with _mlock:
        m = META.setdefault(rel, {})
        old = m.get("shot")
        m["shot"] = name
        _save_meta()
    if old:
        try:
            os.remove(os.path.join(SHOTS, old))
        except OSError:
            pass


def clear_shot(rel):
    with _mlock:
        m = META.get(rel, {})
        old = m.pop("shot", None)
        _save_meta()
    if old:
        try:
            os.remove(os.path.join(SHOTS, old))
        except OSError:
            pass


def shot_file(rel):
    n = META.get(rel, {}).get("shot")
    p = n and os.path.join(SHOTS, n)
    if not p or not os.path.isfile(p):
        raise C.Bad("pas de capture", 404)
    return p


def _boot_words(v, root):
    """Names that the boot program mentions: the first *.SYSTEM file at the
    root (ProDOS runs it at boot) and, for BASIC.SYSTEM, the STARTUP program.
    Their bytes are scanned for words (high bit dropped), so a picture that
    the boot program loads by name (BLOAD TITLE,A$2000) ranks first."""
    words = set()
    want = []
    sys_files = [e for e in root if not e["dir"] and e["type"] == 0xFF and e["name"].upper().endswith(".SYSTEM")
                 and e["name"].upper() != "PRODOS"]
    if sys_files:
        want.append(sys_files[0]["name"])
        if sys_files[0]["name"].upper() == "BASIC.SYSTEM":
            want += [e["name"] for e in root if not e["dir"] and e["name"].upper() == "STARTUP"]
    for name in want:
        try:
            _e, data = v.read_file("/" + name)
        except Exception:
            continue
        txt = bytes(c & 0x7F for c in data[:65536]).decode("latin-1").upper()
        words.update(re.findall(r"[A-Z][A-Z0-9.]{0,14}", txt))
    return words


def find_titles(path):
    """Pictures stored on the disk itself: Super Hi-Res (plain, packed, APF,
    Paintworks, 3,200 colors), Hi-Res and Double Hi-Res, best first. The picture that the
    boot program loads by name comes first, then pictures at the root of the
    disk, then names with TITLE/LOGO/SPLASH/INTRO/PIC, then the rest.
    -> [{"file": "/DIR/NAME", "kind": "shr", "sure": True}, ...] (at most 40;
    kinds in pictures.draw; "sure": the title, not just some picture)."""
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return []
    hit = TITLES.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    found, dos = [], []
    try:
        with prodos.Volume(path) as v:
            root = v.entries(2)
            boot = _boot_words(v, root)
            todo = [("", 2, 0, root)]
            n = 0
            while todo and len(found) < 400:
                prefix, key, depth, ents = todo.pop(0)
                for e in (ents if ents is not None else v.entries(key)):
                    full = prefix + "/" + e["name"]
                    if e["dir"]:
                        if depth < 3:
                            todo.append((full, e["key"], depth + 1, None))
                        continue
                    kind = pictures.kind_of(e)
                    if not kind:
                        continue
                    up = e["name"].upper()
                    named = re.search(r"TITLE|TITRE|LOGO|SPLASH|INTRO|PIC|PRES|MENU", up)
                    score = ((100 if up in boot else 0) + (20 if depth == 0 else 0)
                             + (8 if named else 0) + (0 if kind == "hgr" else 1 if kind == "dhgr" else 2) - depth)
                    sure = pictures.is_title(up)
                    score += 4 if sure else 0
                    sure = sure or up in boot
                    found.append((-score, n, {"file": full, "kind": kind, "sure": sure}))
                    n += 1
            # a type and a size promise a picture; its bytes must look like one
            found.sort(key=lambda t: (t[0], t[1]))
            good = []
            for t in found[:120]:
                try:
                    if pictures.looks(t[2]["kind"], bytes(v.read_file(t[2]["file"])[1])):
                        good.append(t)
                except Exception:
                    pass
                if len(good) >= 40:
                    break
            found = good
            dos = pictures.dos_titles(path, v)
    except Exception:
        found = []
        try:
            dos = pictures.dos_titles(path)      # not ProDOS: a DOS 3.3 floppy, perhaps
        except Exception:
            pass
    res = ([x[2] for x in found] + dos)[:40]
    TITLES[path] = (mt, res)
    return res


def find_title(path, rel=None):
    """The picture shown on the disk card: the one picked by hand (meta
    "title") if it is still on the disk, else the best guess."""
    lst = find_titles(path)
    want = rel and META.get(rel, {}).get("title")
    if want:
        for t in lst:
            if t["file"] == want:
                return t
    return lst[0] if lst else None


def set_title(rel, file):
    with _mlock:
        m = META.setdefault(rel, {})
        if file:
            m["title"] = str(file)[:200]
        else:
            m.pop("title", None)
        _save_meta()


def moved(old, new):
    """Keep notes, favourites and versions when a disk or folder moves."""
    with _mlock:
        changed = False
        for k in list(META):
            if k == old or k.startswith(old + "/"):
                META[new + k[len(old):]] = META.pop(k)
                changed = True
        if changed:
            _save_meta()
    a, b = _vfolder(old), _vfolder(new)
    if os.path.exists(a) and not os.path.exists(b):
        os.makedirs(os.path.dirname(b), exist_ok=True)
        shutil.move(a, b)


# ================================================================ housekeeping

SESS = {}            # rel -> last read time seen by count_plays


def count_plays():
    L = C.lib()
    if L is None:
        return
    changed = False
    for k, v in list(L.last_read.items()):
        if k.startswith("files/"):
            continue
        prev = SESS.get(k)
        if prev is None or v - prev > 1800:
            with _mlock:
                m = META.setdefault(k, {})
                m["plays"] = int(m.get("plays", 0)) + 1
                m["played"] = int(v)
            changed = True
            try:
                C.more.note_play(k)
            except Exception:
                pass
        SESS[k] = v
    if changed:
        with _mlock:
            _save_meta()


def stats_view(rels):
    """{rel: [plays, last played]} for the library list."""
    out = {}
    for r in rels:
        m = META.get(r)
        if m and m.get("plays"):
            out[r] = [m["plays"], m.get("played", 0)]
    return out


# ------------------------------------------------------------ categories

CATS = [   # folder name FR, folder name EN, words in the Asimov path or the disk name
    ("Jeux", "Games", r"/games?/|/jeux/|adventure|arcade|aventure|\bgame|\bjeu"),
    ("IIGS", "IIGS", r"/gs/|/iigs/|\bgs\b|iigs"),
    ("Utilitaires", "Utilities", r"/utilit|/util/|/system/|/prodos|/dos/|copy|disk.?tool|util"),
    ("Éducatif", "Education", r"/educat|/edu/|learn|math|spell|typing|educ"),
    ("Démos", "Demos", r"/demos?/|demo"),
    ("Musique", "Music", r"/music/|/musique/|/sound/|music|musique|sound"),
    ("Graphisme", "Graphics", r"/graphic|/paint|/art/|paint|graphic|draw|dessin"),
    ("Productivité", "Productivity", r"/productivity|/business|/word|appleworks|write|calc"),
]


def guess_category(rel, en=False):
    """A folder for a disk, from the Asimov path it was imported from (best)
    or from its name. None when nothing fits."""
    m = META.get(rel, {})
    for hay in (urllib.parse.unquote(m.get("src", "")).lower(), "/" + rel.lower()):
        if not hay.strip("/"):
            continue
        for fr, eng, rx in CATS:
            if re.search(rx, hay):
                return eng if en else fr
    return None


def set_src(rel, url):
    with _mlock:
        META.setdefault(rel, {})["src"] = str(url)[:500]
        _save_meta()


_COVER_T = [0]


def _cover_pass():
    """Every 2 minutes: a cover or another picture for a few disks never looked at."""
    if time.time() - _COVER_T[0] < 120 or os.environ.get("COED_COVERS", "1") == "0":
        return
    _COVER_T[0] = time.time()
    L = C.lib()
    with L.lock:
        items = [(i.rel_path(), i.path, [i.display, i.volume, os.path.splitext(i.file_name)[0]]) for i in L.disks.images]
    pictures.scan(items)


def loop():
    time.sleep(8)
    while True:
        try:
            count_plays()
        except Exception:
            pass
        try:
            _cover_pass()
        except Exception:
            pass
        try:
            auto_convert_pass()
        except Exception as e:
            try:
                C.weblog("housekeeping: %s" % e)
            except Exception:
                pass
        time.sleep(20)

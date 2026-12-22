# -*- coding: utf-8 -*-
"""CoED: find a picture for every disk  (1.27)

The a2cogs catalog has box covers for many titles, not all. For a disk that
has none, CoED looks further, and stops at the first picture it finds:

  1. on the disk itself, a picture that is clearly the title screen (the boot
     program loads it, or its name says TITLE, LOGO...);
  2. Total Replay (github.com/a2-4am/4cade and 4sports): title screens of
     some 600 Apple II games, matched by name with coed/titles.json;
  3. What is the 2gs?: the box scan, when that list was built (Archives tab);
  4. the Internet Archive: the screen of the same title in its Apple II
     library, which also covers applications and educational software;
  5. on the disk again: any other picture it holds.

What is found is kept as a PNG in /cache/coed/pictures/. Requests go out
only, for disks you have, and carry nothing but the title looked for.
COED_COVERS=0 turns the automatic search off. "Choose a picture" on the disk
card shows everything the sources have; the pick becomes the card's picture.
"""

import hashlib
import io
import json
import os
import re
import struct
import threading
import time
import urllib.parse
import urllib.request

import covers
import prodos
import viewer

C = X = None
DIR = STATE_PATH = None
STATE = {}                       # rel -> {"file","src","label","page","at"} or {"none": at}
LOCK = threading.RLock()
RETRY = {}                       # rel -> when to try again after a network failure
RAW = os.environ.get("COED_TITLES_URL") or "https://raw.githubusercontent.com/"
IA = os.environ.get("COED_IA_URL") or "https://archive.org/"
IA_COLL = "softwarelibrary_apple"            # every Apple II and IIGS title is in it
TITLES = {"projects": [], "games": [], "by": {}}
CAND = {}                        # id -> how to get a picture offered in "Choose a picture"
CAND_MAX = 600
GATE = threading.BoundedSemaphore(4)
AGAIN = 14 * 24 * 3600
FOLDERS = {"t": ("TITLE.HGR.UNPACKED", "hgr"), "T": ("TITLE.DHGR.UNPACKED", "dhgr"), "b": ("ARTWORK.SHR.UNCOMPRESSED", "shr"),
           "a": ("ACTION.HGR.UNCOMPRESSED", "hgr"), "A": ("ACTION.DHGR.UNCOMPRESSED", "dhgr")}


def init(coed_module, extras_module, data_dir):
    global C, X, DIR, STATE_PATH
    C, X = coed_module, extras_module
    DIR = os.path.join(data_dir, "pictures")
    os.makedirs(DIR, exist_ok=True)
    STATE_PATH = os.path.join(data_dir, "pictures.json")
    try:
        with open(STATE_PATH) as f:
            STATE.update(json.load(f))
    except Exception:
        pass
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "titles.json")) as f:
            TITLES.update(json.load(f))
    except Exception:
        pass
    by = TITLES["by"] = {}
    for g in TITLES["games"]:
        by.setdefault(covers.norm(g[0]), g)
    for g in TITLES["games"]:            # "Alf: The First Adventure" is also "Alf"; BOP.N.WRESTLE
        for alias in (g[0].split(":")[0], g[2]):
            if len(covers.norm(alias)) >= 4 or alias != g[2]:
                by.setdefault(covers.norm(alias), g)


def _save():
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(STATE, f)
    os.replace(tmp, STATE_PATH)


def _get(url, limit=12 << 20, stay=""):
    """stay: what the final address must hold (a missing tile leads to notfound.png)."""
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (Apple II disk pictures)" % C.VERSION})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit) if stay in r.geturl() else b""


# ------------------------------------------------------------ drawing

DHGR16 = ((0, 0, 0), (221, 0, 51), (136, 85, 0), (255, 102, 0), (0, 119, 34), (85, 85, 85), (17, 221, 0), (255, 255, 0),
          (0, 0, 153), (221, 34, 221), (170, 170, 170), (255, 153, 136), (34, 34, 255), (102, 170, 255), (68, 255, 153), (255, 255, 255))


def _row(y):
    return (y & 7) * 1024 + (y >> 3 & 7) * 128 + (y >> 6) * 40


def _dhgr(data):
    """16 KB, auxiliary memory first -> RGB, 140 color dots a line."""
    from PIL import Image
    data = data.ljust(16384, b"\0")
    out = bytearray()
    for y in range(192):
        at = _row(y)
        v = 0
        for x in range(40):
            v |= (data[at + x] & 0x7F) << (14 * x) | (data[8192 + at + x] & 0x7F) << (14 * x + 7)
        for x in range(140):
            n = v >> (4 * x) & 15
            # the first dot of a group is the high bit of the color's number
            out += bytes(DHGR16[(n & 1) << 3 | (n & 2) << 1 | (n & 4) >> 1 | n >> 3])
    return Image.frombytes("RGB", (140, 192), bytes(out))


def _lines16(pix, pal, mode640, width):
    """One IIGS line: bytes -> RGB."""
    out = bytearray()
    for b in pix:
        if mode640:
            for off, s in ((8, 6), (12, 4), (0, 2), (4, 0)):
                out += bytes(pal[off + (b >> s & 3)])
        else:
            out += bytes(pal[b >> 4]) + bytes(pal[b & 15])
    return bytes(out[:width * 3]).ljust(width * 3, b"\0")


def _pal(raw):
    w = struct.unpack("<16H", raw[:32].ljust(32, b"\0"))
    return [((c >> 8 & 15) * 17, (c >> 4 & 15) * 17, (c & 15) * 17) for c in w]


def _apf(data):
    """Apple Preferred Format: the MAIN block, each line packed by itself."""
    from PIL import Image
    at = 0
    while at + 5 <= len(data):
        size, n = struct.unpack_from("<I", data, at)[0], data[at + 4]
        name = data[at + 5:at + 5 + n]
        if name == b"MAIN":
            p = at + 5 + n
            mode, width, npal = struct.unpack_from("<HHH", data, p)
            if not 0 < width <= 1280 or npal > 200:
                return None
            pals = [_pal(data[p + 6 + 32 * k:p + 38 + 32 * k]) for k in range(npal)] or [_pal(b"")]
            p += 6 + 32 * npal
            h = struct.unpack_from("<H", data, p)[0]
            if not 0 < h <= 1024:
                return None
            lines = [struct.unpack_from("<HH", data, p + 2 + 4 * k) for k in range(h)]
            p += 2 + 4 * h
            out = b""
            for size, m in lines:
                hi = bool(m & 0x80)
                row = viewer.unpackbytes(data[p:p + size], width // (4 if hi else 2) + 8)
                out += _lines16(row, pals[(m & 15) % len(pals)], hi, width)
                p += size
            im = Image.frombytes("RGB", (width, h), out)
            return im.resize((width, h * 2)) if mode & 0x80 else im
        if size < 5:
            return None
        at += size
    return None


def _paintworks(data):
    from PIL import Image
    pix = viewer.unpackbytes(data[0x222:], 160 * 396)
    h = min(396, len(pix) // 160)
    if h < 100:
        return None
    h = 200 if not any(pix[160 * 200:]) and h > 200 else h
    pal = _pal(data)
    return Image.frombytes("RGB", (320, h), b"".join(_lines16(pix[160 * y:160 * y + 160], pal, False, 320) for y in range(h)))


def _brooks(data):
    """3,200 colors: sixteen of its own for each line, stored backwards."""
    from PIL import Image
    out = b""
    for y in range(200):
        out += _lines16(data[160 * y:160 * y + 160], _pal(data[32000 + 32 * y:32032 + 32 * y])[::-1], False, 320)
    return Image.frombytes("RGB", (320, 200), out)


def draw(kind, data):
    """Bytes of a picture file -> a PIL picture, or None."""
    if kind == "hgr":
        return C.gs._hgr(data)
    if kind == "dhgr":
        return _dhgr(data)
    if kind == "pnt":
        data, kind = viewer.unpackbytes(data), "shr"
    if kind == "shr":
        return C.gs._rgb(data)
    if kind == "apf":
        return _apf(data)
    if kind == "pw":
        return _paintworks(data)
    if kind == "brooks":
        return _brooks(data)
    from PIL import Image
    return Image.open(io.BytesIO(data)).convert("RGB")


def png(im):
    """As a screen shows it: 4:3 for Apple II pictures, else as it comes."""
    if im.size in ((280, 192), (140, 192)):
        im = im.resize((560, 384), 0)
    elif im.size in ((320, 200), (640, 200)):
        im = im.resize((640, 400), 0)
    else:
        im.thumbnail((640, 480))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


# ------------------------------------------------------------ pictures on the disk

def is_title(name):
    """A name that says "title screen". LOGO is not enough: often the publisher's."""
    return bool(re.search(r"TITLE|TITRE|SPLASH|INTRO|COVER", name))


def kind_of(e):
    """A directory entry -> the kind of picture its type promises, or None."""
    t, aux, n = e["type"], e["aux"], e["eof"]
    if t == 0xC1:
        return "shr" if n == 32768 else "brooks" if aux == 2 and n == 38400 else None
    if t == 0xC0:
        return {0: "pw", 1: "pnt", 2: "apf"}.get(aux) if 600 < n < 400000 else None
    if t in (0x06, 0x08):
        if 8184 <= n <= 8192:
            return "hgr"
        if 16376 <= n <= 16384 and (t == 0x08 or re.search(r"\.(A2FC|2FC|DHGR|DHR)$|DHGR|DBL|DOUBLE", e["name"], re.I)):
            return "dhgr"
        if t == 0x06 and n == 32768:
            return "shr"
    return None


def looks_hgr(d, want_near=0.5, want_same=0.2):
    """True for 8 KB that really are a Hi-Res screen. Its lines are scattered in
    memory, 1,024 bytes from one to the next: in a picture a line looks like the
    one above it, in a program or in packed data it does not."""
    d = bytes(d[:8192]).ljust(8192, b"\0")
    rows = [d[_row(y):_row(y) + 40] for y in range(192)]
    lit = same = near = 0
    for y in range(1, 192):
        a, b = rows[y - 1], rows[y]
        for x in range(40):
            p, q = a[x] & 0x7F, b[x] & 0x7F
            if p or q:
                lit += 1
                same += p == q
                near += bin(p ^ q).count("1") <= 2
    if lit < 300 or len(set(d)) < 6:                 # nearly empty, or a plain fill
        return False
    return near >= want_near * lit and same >= want_same * lit


def looks_shr(d):
    """True for 32 KB that really are a Super Hi-Res screen: colors are 12 bits."""
    if len(d) < 32768 or any(b & 0xF0 for b in d[32257:32768:2]) or any(b & 0x10 for b in d[32000:32200]):
        return False
    if len(set(d[32256:32768])) < 4 or len(set(d[:32000])) < 6:
        return False
    same = sum(1 for k in range(160, 32000, 3) if d[k] == d[k - 160])
    return same >= 0.15 * (31840 / 3)


def looks(kind, data):
    if kind == "hgr":                                # the file's type already says so: be kind
        return looks_hgr(data, 0.4, 0.03) and len(set(data)) <= 190
    if kind == "shr":
        return looks_shr(data) or (len(data) == 32768 and len(set(data[32256:])) >= 4)
    if kind == "dhgr":
        return len(set(data)) >= 6
    try:
        im = draw(kind, data)
        return im is not None and len(im.getcolors(1 << 20) or range(9)) >= 3
    except Exception:
        return False


# ---- DOS 3.3: the .dsk that never became ProDOS, and the floppies that the
# "PRODOS (4am pack)" disks hold whole, as a file named SIDE.A

def dos_pictures(d):
    """A DOS 3.3 floppy (bytes, DOS order) -> [(name, score, sure, data)]"""
    if len(d) < 35 * 4096 - 12288 or d[0x11001] != 17 or d[0x11002] > 15 or d[0x11027] != 122:
        return []

    def sector(t, n):
        at = (t * 16 + n) * 256
        return d[at:at + 256] if t < 35 and n < 16 else b""

    def read(t, n, most=40):
        out, seen = b"", set()
        while t and (t, n) not in seen and len(out) < most * 256:
            seen.add((t, n))
            s = sector(t, n)
            if len(s) < 256:
                break
            for k in range(12, 256, 2):
                if len(out) >= most * 256 or not (s[k] or s[k + 1]):
                    break
                out += sector(s[k], s[k + 1]).ljust(256, b"\0")
            t, n = s[1], s[2]
        return out

    files, words, seen = [], set(), set()
    t, n = d[0x11001], d[0x11002]
    while t and (t, n) not in seen:
        seen.add((t, n))
        s = sector(t, n)
        if len(s) < 256:
            break
        for at in range(11, 256 - 34, 35):
            if s[at] and s[at] != 0xFF:
                name = "".join(chr(c & 0x7F) for c in s[at + 3:at + 33]).strip()
                files.append((name, s[at + 2] & 0x7F, s[at], s[at + 1]))
        t, n = s[1], s[2]
    if files and files[0][1] in (1, 2):                # what the first program loads by name
        txt = bytes(c & 0x7F for c in read(files[0][2], files[0][3], 64)).decode("latin-1").upper()
        words = set(re.findall(r"BLOAD ?([A-Z][^,\x00-\x1f\"]*)", txt))
    out = []
    for k, (name, typ, t, n) in enumerate(files):
        if typ != 4 or not name.isprintable():
            continue
        b = read(t, n)
        if len(b) < 4:
            continue
        addr, size = b[0] | b[1] << 8, b[2] | b[3] << 8
        if addr not in (0x2000, 0x4000) or not 8184 <= size <= 8192:
            continue
        named = is_title(name.upper())
        sure = named or name.upper() in words
        out.append((name, (12 if named else 8 if "LOGO" in name.upper() else 0) + (6 if name.upper() in words else 0) - k / 1000.0, sure, b[4:4 + size]))
    return out


def dos_titles(path, v=None):
    """The same shape as extras.find_titles' list; the name after ":" is on
    the DOS 3.3 floppy, "/SIDE.A:TITLE PIC"."""
    found = []

    def add(file, data):
        for name, score, sure, pic in dos_pictures(data):
            if looks("hgr", pic):
                found.append((-score, {"file": file + ":" + name, "kind": "hgr", "sure": sure}))

    if v is None:
        if os.path.getsize(path) == 143360:
            with open(path, "rb") as f:
                add("", f.read())
    else:
        for e in v.entries(2):
            if not e["dir"] and 131072 <= e["eof"] <= 143360:
                add("/" + e["name"], bytes(v.read_file("/" + e["name"])[1]))
    return [t for _s, t in sorted(found, key=lambda x: x[0])][:40]


def read_on_disk(path, file):
    """The bytes of a picture named by find_titles."""
    outer, colon, inner = file.partition(":")
    if outer:
        with prodos.Volume(path) as v:
            data = bytes(v.read_file(outer)[1])
    else:
        with open(path, "rb") as f:
            data = f.read(143360)
    if not colon:
        return data
    for name, _score, _sure, pic in dos_pictures(data):
        if name == inner:
            return pic
    raise ValueError("gone")


# ------------------------------------------------------------ the sources

def plain(n):
    """'airheart 9k file PRODOS (san inc crack).po' -> 'airheart'"""
    n = re.sub(r"\.(po|2mg|hdv|dsk|do|woz|nib)$", "", (n or "").replace("_", " "), flags=re.I)
    n = re.sub(r"\(.*?\)|\[.*?\]", " ", n)
    n = re.sub(r"\s(?:[0-9]+k file|prodos|cracked|crack|v[0-9]+(?:\.[0-9a-z]+)+|(?:disk|side|disque|face) ?[0-9a-d])\b", " ", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip()


def keys(names):
    """The names a disk may go by, normalized, best first."""
    out = []
    for n in names:
        m = re.match(r"[a-z0-9]+_([a-z0-9]+)(?:_d[0-9])?_(?:cracked|modified)\b", n or "")     # publisher_title_cracked
        n = plain(m.group(1) if m else n)
        for s in (n, n.split(" - ")[0]):
            k = covers.norm(s)
            if len(k) >= 3 and k not in out:
                out.append(k)
    return out


def _tr(g, p):
    kind, _, name = p.partition(":")
    folder, how = FOLDERS[kind]
    pr = TITLES["projects"][g[3]]
    return {"src": "tr", "kind": how, "label": "%s (%s)" % (g[0], g[1]),
            "what": {"t": "title", "T": "title", "b": "box"}.get(kind, "game"),
            "url": "%s%s/%s/res/%s/%s" % (RAW, pr["repo"], pr["ref"], folder, urllib.parse.quote(name or g[2])),
            "page": "https://github.com/" + pr["repo"]}


def from_tr(ks, loose=False):
    out = []
    for k in ks:
        g = TITLES["by"].get(k)
        if g:
            out.append(g)
    if loose:
        out += [g for g in TITLES["games"] if any(len(k) >= 4 and k in covers.norm(g[0]) for k in ks)]
    seen, res = set(), []
    for g in out:
        if (g[2], g[3]) not in seen:
            seen.add((g[2], g[3]))
            res += [_tr(g, p) for p in g[4]]
    return res


def from_w2gs(rel, ks, loose=False):
    s = C.sources.W2GS_S
    out = []
    it = C.more.w2gs_item(rel) if rel else None
    items = ([it] if it else []) + [i for i in s.cat.get("items") or [] if loose and any(len(k) >= 4 and k in covers.norm(i["n"]) for k in ks)]
    for i in items:
        if i.get("cov", "").startswith(s.root) and i["cov"] not in [o["url"] for o in out]:
            out.append({"src": "w2gs", "kind": "file", "label": i["n"], "what": "box", "url": i["cov"], "page": i.get("page", "")})
    return out[:12]


def _ia_words(name):
    n = plain(name)
    return " ".join(re.findall(r"[A-Za-z0-9']+", n.split(" - ")[0]))[:60].strip()


def _ia_key(title):
    """'Apple IIgs: Arkanoid II v1.1 (1989)(Taito)' -> 'arkanoid2'"""
    t = re.sub(r"^\s*apple\s*(?:iigs|ii|\]\[)\s*:\s*", "", title, flags=re.I)
    return covers.norm(re.sub(r"\s+v?[0-9]+\.[0-9.]+[a-z]?\b", "", t, flags=re.I))


def _ia_rank(t):
    """Clean copies first: 4am and woz-a-day kept the original title screen, a
    second side or disk rarely shows one."""
    t = t.lower()
    return (4 if re.search(r"(?:disk|side)\s*(?:[2-9b-d]|two)\b", t) else 0) + (0 if "4am" in t or "woz-a-day" in t else 1 if "crack" not in t else 2)


def from_ia(names, loose=False):
    """Titles of the Internet Archive's Apple II library with the same name."""
    out, seen = [], set()
    asked = []
    for name in names:
        w = _ia_words(name)
        if len(w) < 3 or w.lower() in asked:
            continue
        asked.append(w.lower())
        if len(asked) > 2:
            break
        q = 'title:"%s" AND collection:%s' % (w, IA_COLL)
        url = IA + "advancedsearch.php?" + urllib.parse.urlencode(
            [("q", q), ("fl[]", "identifier"), ("fl[]", "title"), ("rows", "150"), ("output", "json")])
        docs = json.loads(_get(url).decode("utf-8", "replace")).get("response", {}).get("docs", [])
        k = _ia_key(w)
        for d in docs:
            title = d.get("title")
            title = title[0] if isinstance(title, list) and title else title
            if not isinstance(title, str) or d.get("identifier") in seen:
                continue
            if loose or _ia_key(title) == k:
                seen.add(d["identifier"])
                out.append({"src": "ia", "kind": "ia", "label": title[:80], "what": "screen", "id": str(d["identifier"]),
                            "url": "", "page": IA + "details/" + urllib.parse.quote(str(d["identifier"]))})
        if out and not loose:
            break
    return sorted(out, key=lambda c: _ia_rank(c["label"]))[:16]


def _ia_picture(ident):
    """The picture of an item: the photo of its screen, else its small tile."""
    i = urllib.parse.quote(ident)
    try:
        return _ia_screen(i)
    except Exception:
        # the files live on other machines (*.archive.org), which some networks block
        data = _get(IA + "services/img/" + i, 2 << 20, stay="services/img/")
        if not data:
            raise ValueError("no picture in this item")
        return data


def _ia_screen(i):
    doc = json.loads(_get(IA + "metadata/" + i).decode("utf-8", "replace"))
    best = []
    for f in doc.get("files") or []:
        n = str(f.get("name", ""))
        if not re.search(r"\.(png|gif|jpe?g)$", n, re.I) or n.startswith("__ia_thumb"):
            continue
        r = 0 if "screenshot" in (n + str(f.get("format", ""))).lower() else 5
        best.append((r, n))
    if not best:
        raise ValueError("no picture in this item")
    return _get(IA + "download/%s/%s" % (i, urllib.parse.quote(min(best)[1])))


def on_disk(path, rel):
    """(clearly the title, the others): what the disk itself holds."""
    sure, rest = [], []
    for t in X.find_titles(path):
        c = {"src": "disk", "kind": t["kind"], "label": t["file"], "what": "disk", "path": path, "file": t["file"], "page": ""}
        (sure if t.get("sure") else rest).append(c)
    return sure, rest


def _empty(im):
    """A black or one-color screen, as an emulator shows when a disk did not start."""
    small = im.convert("RGB").resize((160, 120), 0)
    top = max(n for n, _c in small.getcolors(160 * 120))
    return top > 0.975 * 160 * 120


def fetch(c):
    """A candidate -> PNG bytes."""
    if c["src"] == "disk":
        data = read_on_disk(c["path"], c["file"])
    elif c["src"] == "ia":
        data = _ia_picture(c["id"])
    else:
        data = _get(c["url"])
    im = draw(c["kind"], data)
    if im is None or (c["src"] == "ia" and _empty(im)):
        raise ValueError("not a picture")
    return png(im)


# ------------------------------------------------------------ automatic search

def find(rel, path, names):
    """Look everywhere, keep the first picture. -> True if there is one."""
    if cached(rel):
        return True
    st = STATE.get(rel)
    if st and st.get("none") and time.time() - st["none"] < AGAIN:
        return False
    if RETRY.get(rel, 0) > time.time():
        return False
    ks = keys(names)
    offline = False
    sure, rest = on_disk(path, rel)
    steps = (lambda: sure, lambda: from_tr(ks), lambda: from_w2gs(rel, ks), 
             lambda: [c for c in from_ia(names) if _ia_rank(c["label"]) < 4], lambda: rest)
    for step in steps:
        try:
            got = step()
        except Exception:
            offline = True
            continue
        for c in got[:3]:
            try:
                data = fetch(c)
            except Exception as e:
                offline = offline or (isinstance(e, OSError) and c["src"] != "disk")
                continue
            _keep(rel, c, data)
            return True
    if offline:
        RETRY[rel] = time.time() + 3600          # a source did not answer: not a "no"
    else:
        with LOCK:
            STATE[rel] = {"none": int(time.time())}
            _save()
    return False


def keep_from_disk(rel, path, file):
    """The picture picked with the arrows of the disk card becomes the one shown everywhere."""
    t = next((t for t in X.find_titles(path) if t["file"] == file), None)
    if t:
        c = {"src": "disk", "kind": t["kind"], "label": file, "what": "disk", "path": path, "file": file, "page": ""}
        _keep(rel, c, fetch(c))


def _keep(rel, c, data):
    name = hashlib.sha1(rel.encode("utf-8", "replace")).hexdigest()[:20] + ".png"
    tmp = os.path.join(DIR, name + ".%d.tmp" % threading.get_ident())
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, os.path.join(DIR, name))
    with LOCK:
        STATE[rel] = {"file": name, "src": c["src"], "what": c["what"], "label": c["label"], "page": c["page"], "at": int(time.time())}
        _save()


def cached(rel):
    f = (STATE.get(rel) or {}).get("file")
    p = f and os.path.join(DIR, os.path.basename(f))
    return p if p and os.path.isfile(p) else None


def forget(rel):
    with LOCK:
        STATE.pop(rel, None)
        RETRY.pop(rel, None)
        _save()


def info(rel):
    st = STATE.get(rel) or {}
    if not cached(rel):
        return {"pic": None}
    return {"pic": {k: st.get(k, "") for k in ("src", "what", "label", "page", "at")}}


def look(rel, path, names):
    """The cover first, else a picture from here."""
    try:
        if covers.find(rel, names):
            return True
    except Exception:
        pass
    return find(rel, path, names)


def scan(items, budget=30):
    """Background: disks never looked at, a few at a time. -> how many."""
    n = 0
    for rel, path, names in items:
        if covers.cached(rel) or cached(rel) or X.META.get(rel, {}).get("shot") or RETRY.get(rel, 0) > time.time():
            continue
        if time.time() - (STATE.get(rel) or {}).get("none", 0) < AGAIN:
            continue
        look(rel, path, names)
        n += 1
        if n >= budget:
            break
        time.sleep(0.5)
    return n


# ------------------------------------------------------------ "Choose a picture"

def search(rel, path, names, q=""):
    """Everything the sources have, for the person to choose from."""
    names = [q] if q else names
    ks = keys(names)
    groups, errors = [], []
    if not q:
        sure, rest = on_disk(path, rel)
        groups.append((sure + rest)[:18])
    for label, f in (("Total Replay", lambda: from_tr(ks, True)), ("What is the 2gs?", lambda: from_w2gs(rel if not q else None, ks, True)),
                     ("Internet Archive", lambda: from_ia(names, True))):
        try:
            groups.append(f()[:24])
        except Exception:
            errors.append(label)
    out = []
    with LOCK:
        for c in [c for g in groups for c in g]:
            i = hashlib.sha1(json.dumps(c, sort_keys=True).encode("utf-8")).hexdigest()[:16]
            CAND.pop(i, None)
            CAND[i] = c
            out.append({"id": i, "src": c["src"], "what": c["what"], "label": c["label"], "page": c["page"]})
        while len(CAND) > CAND_MAX:
            CAND.pop(next(iter(CAND)))
    return {"rows": out, "errors": errors, "q": q or _ia_words(names[0] if names else "")}


def candidate(i):
    """PNG of one offered picture (its bytes are kept: seen, then chosen)."""
    c = CAND.get(i)
    if not c:
        return None
    if "png" not in c:
        with GATE:                       # a page of thumbnails: four requests at a time
            data = fetch(c)
        with LOCK:
            held = [x for x in CAND.values() if "png" in x]
            for x in held[:max(0, len(held) - 60)]:
                x.pop("png", None)
            c["png"] = data
        return data
    return c["png"]

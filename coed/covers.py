"""CoED: box covers  (1.7)

The a2cogs.com catalog gives many titles a "cover": the game's box, already
converted to a Super Hi-Res picture for the IIGS (techref, catalog pages).
CoED matches your disks against that catalog by name and keeps the covers it
finds in /cache/coed/covers/ (32 KB each). They show on the disk card and in
the Mosaic view of the library.

Where the catalog comes from, in this order: the Catalog Local copy on the
NAS (catalog.json, no network at all), else catalog-all.json from a2cogs.com,
fetched at most once a day. The covers are the ones a2cogs serves to every
CoGS card; CoED fetches each one once and only for disks you have.

"On the IIGS too": ACIM shows a picture as a disk's box in Browse Disks when
the picture has the disk's name. Put on IIGS copies the cover into the
library folder "Covers" under the disk's name. Off unless you ask.
"""

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

C = None
DIR = None
CATURL = "https://a2cogs.com/disks/catalog-all.json"
LOCK = threading.Lock()
INDEX = {"at": 0, "src": "", "map": {}}       # normalized name -> cover URL
STATE = {}                                    # rel -> {"url", "file", "at"} or {"none": at}
STATE_PATH = None
FOLDER = "Covers"


def init(coed_module, data_dir):
    global C, DIR, STATE_PATH
    C = coed_module
    DIR = os.path.join(data_dir, "covers")
    os.makedirs(DIR, exist_ok=True)
    STATE_PATH = os.path.join(data_dir, "covers.json")
    try:
        with open(STATE_PATH) as f:
            STATE.update(json.load(f))
    except Exception:
        pass


def _save():
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(STATE, f)
    os.replace(tmp, STATE_PATH)


def norm(s):
    """'The Bard's Tale II (Side A).po' -> 'bardstale2'"""
    s = os.path.splitext(s)[0] if re.search(r"\.(po|2mg|hdv|dsk|do)$", s, re.I) else s
    s = s.lower()
    s = re.sub(r"\((.*?)\)|\[(.*?)\]", " ", s)
    s = re.sub(r"\b(disk|side|disque|face)\s*[0-9a-d]\b.*$", " ", s)
    s = re.sub(r"\b(the|le|la|les)\b", " ", s)
    for a, b in ((" iii", "3"), (" ii", "2"), (" iv", "4"), (" vi", "6"), (" v", "5")):
        s = re.sub(r"%s\b" % a, b, s)
    return re.sub(r"[^a-z0-9]", "", s)


def _get(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (box covers)" % C.VERSION})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(limit)


def _load_index():
    """Build the name -> cover map, from the NAS copy if there is one."""
    if INDEX["map"] and time.time() - INDEX["at"] < 24 * 3600:
        return
    raw, src = None, ""
    L = C.lib()
    loc = getattr(L, "local", None)
    p = loc and os.path.join(loc.dir, "catalog.json")
    if p and os.path.isfile(p) and not os.environ.get("COED_A2COGS_CATALOG"):
        with open(p, "rb") as f:
            raw, src = f.read(), "catalog-local"
    else:
        raw, src = _get(os.environ.get("COED_A2COGS_CATALOG") or CATURL, 64 << 20), "a2cogs.com"
    doc = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    m, names = {}, set()
    for v in doc.get("volumes") or []:
        cov = v.get("cover")
        if v.get("name"):
            names.add(norm(v["name"]))
        if cov and v.get("name"):
            m.setdefault(norm(v["name"]), cov)
    INDEX.update(at=time.time(), src=src, map=m, names=names)


def find(rel, names):
    """Cover for a disk (rel), trying each candidate name. Cached on the NAS.
    -> path of the .shr or None."""
    st = STATE.get(rel)
    if st and st.get("file") and os.path.isfile(os.path.join(DIR, st["file"])):
        return os.path.join(DIR, st["file"])
    if st and st.get("none") and time.time() - st["none"] < 7 * 24 * 3600:
        return None
    with LOCK:
        _load_index()
        url = None
        for n in names:
            k = norm(n or "")
            if len(k) >= 3 and k in INDEX["map"]:
                url = INDEX["map"][k]
                break
        if not url:
            STATE[rel] = {"none": int(time.time())}
            _save()
            return None
        fname = re.sub(r"[^A-Za-z0-9._-]", "_", urllib.parse.unquote(url.rsplit("/", 1)[-1]))[:80] or "cover.shr"
        path = os.path.join(DIR, fname)
        if not os.path.isfile(path):
            data = _get(url, 64 * 1024)
            if len(data) < 32000:
                raise ValueError("not a Super Hi-Res picture")
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
        STATE[rel] = {"url": url, "file": fname, "at": int(time.time()), "src": INDEX["src"]}
        _save()
        return path


def cached(rel):
    st = STATE.get(rel) or {}
    f = st.get("file")
    return os.path.join(DIR, f) if f and os.path.isfile(os.path.join(DIR, f)) else None


def info(rel):
    st = STATE.get(rel) or {}
    return {"cover": bool(cached(rel)), "cover_url": st.get("url", ""), "cover_src": st.get("src", ""),
            "on_iigs": bool(st.get("iigs"))}


def forget(rel):
    with LOCK:
        STATE.pop(rel, None)
        _save()


def put_on_iigs(rel, display, root):
    """Copy the cover into <library>/Covers/<display>.shr: ACIM then shows it as
    the disk's box in Browse Disks (it matches pictures to disks by name)."""
    src = cached(rel)
    if not src:
        raise C.Bad("pas de jaquette pour ce disque")
    d = os.path.join(root, FOLDER)
    os.makedirs(d, exist_ok=True)
    name = re.sub(r'[\\/:*?"<>|]', "_", display).strip() or "cover"
    dest = os.path.join(d, name + ".shr")
    with open(src, "rb") as f, open(dest + ".part", "wb") as g:
        g.write(f.read())
    os.replace(dest + ".part", dest)
    C.own(dest)
    with LOCK:
        STATE.setdefault(rel, {})["iigs"] = C.rel_of(dest)
        _save()
    return C.rel_of(dest)


def scan_all(items, budget=40):
    """Background: look for covers for disks never looked at (a few per pass)."""
    n = 0
    for rel, names in items:
        if rel in STATE:
            continue
        try:
            find(rel, names)
        except Exception:
            STATE[rel] = {"none": int(time.time())}
        n += 1
        if n >= budget:
            break
        time.sleep(0.5)
    if n:
        with LOCK:
            _save()

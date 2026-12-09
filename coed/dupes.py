"""Duplicates: the same disk twice in the library, and disks that the
a2cogs catalog or Asimov already have.

Three lists, from surest to loosest:
  same   identical bytes (SHA-1 of the whole file), whatever the names
  name   same game by name (normalized like the box covers: "The Bard's
         Tale II (Side A).po" and "bards tale 2.2mg" match), different bytes
  online disks whose name is in the a2cogs catalog (the card can boot them
         from Browse Disks without a copy here) or on Asimov (info only)
Nothing is deleted here: the page sends the disks the user ticks to the
trash, which can be restored.
"""
import hashlib
import os
import re
import threading

import covers

C = None
A = None              # asimov module
HASH = {}             # path -> ((mtime, size), sha1)
LOCK = threading.Lock()


def init(coed_module, asimov_module):
    global C, A
    C, A = coed_module, asimov_module


SIDE = re.compile(r"\b(?:disk|side|disque|face)\s*([0-9a-d])\b", re.I)


def key(name):
    """Name key that keeps "disk 1" apart from "disk 2" of the same set."""
    m = SIDE.findall(name or "")
    return covers.norm(name or "") + ("#" + "".join(m).lower() if m else "")


def sha1(path):
    st = os.stat(path)
    k = (st.st_mtime, st.st_size)
    with LOCK:
        hit = HASH.get(path)
    if hit and hit[0] == k:
        return hit[1]
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    d = h.hexdigest()
    with LOCK:
        HASH[path] = (k, d)
    return d


def _catalog_names():
    try:
        with covers.LOCK:
            covers._load_index()
            return set(covers.INDEX.get("names") or ())
    except Exception:
        return set()


def _asimov_names():
    with A.LOCK:
        items = list(A.CAT.get("items") or [])
    out = {}
    for it in items:
        k = covers.norm(it.get("n") or "")
        if len(k) >= 4 and k not in out:
            out[k] = (it.get("f") or "") + "/" + (it.get("n") or "")
    return out


def scan():
    L = C.lib()
    with L.lock:
        imgs = [(i.rel_path(), i.display, i.path, i.bytes or 0, i.volume or "") for i in L.disks.images]
    disks = []
    for rel, name, path, size, vol in imgs:
        try:
            mt = os.path.getmtime(path)
        except OSError:
            continue
        disks.append({"rel": rel, "name": name, "bytes": size, "mtime": mt, "volume": vol,
                      "path": path, "key": key(name), "base": covers.norm(name)})
    # 1. identical bytes: only files of the same size can be equal
    by_size = {}
    for d in disks:
        by_size.setdefault(d["bytes"], []).append(d)
    same = []
    in_same = set()
    for group in by_size.values():
        if len(group) < 2:
            continue
        by_hash = {}
        for d in group:
            try:
                by_hash.setdefault(sha1(d["path"]), []).append(d)
            except OSError:
                pass
        for g in by_hash.values():
            if len(g) > 1:
                g.sort(key=lambda d: (d["mtime"], len(d["rel"])))   # oldest first: the one to keep
                same.append(g)
                in_same.update(d["rel"] for d in g)
    # 2. same name, different bytes (disk 1 / disk 2 of a set have different names)
    by_name = {}
    for d in disks:
        if len(d["key"]) >= 4:
            by_name.setdefault(d["key"], []).append(d)
    name = []
    for g in by_name.values():
        if len(g) > 1 and not all(d["rel"] in in_same for d in g):
            g.sort(key=lambda d: -d["mtime"])                         # newest first
            name.append(g)
    # 3. also online
    cat, asi = _catalog_names(), _asimov_names()
    online = []
    for d in disks:
        a, b = d["base"] in cat, asi.get(d["base"])
        if len(d["base"]) >= 4 and (a or b):
            online.append(dict(d, a2cogs=a, asimov=b or ""))
    strip = lambda g: [{k: v for k, v in d.items() if k not in ("path", "key", "base")} for d in g]
    return {"same": [strip(g) for g in same], "name": [strip(g) for g in name],
            "online": strip(sorted(online, key=lambda d: d["name"].lower())),
            "catalog": len(cat), "asimov": len(asi), "disks": len(disks)}

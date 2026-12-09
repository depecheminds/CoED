"""Wish list: titles you want, and a ★ when a version the card can use
turns up.

A wish is a title (normalized like the box covers). CoED looks for it in
the Asimov list (refreshed weekly) and in the a2cogs catalog:
  - an Asimov file the card mounts as is (.po, .2mg, .hdv) that was not
    there when the wish was made is "new";
  - the a2cogs catalog having the title means the card can boot it from
    Browse Disks right away.
A wish made from an Asimov row that was already .po / .2mg is satisfied at
once; one made from a .dsk / .woz waits for a better file.
"""
import json
import os
import threading
import time
import urllib.parse

import covers

C = None
A = None
PATH = None
LOCK = threading.Lock()
W = {"items": []}
CACHE = {"key": None, "out": None}


def init(coed_module, asimov_module, data_dir):
    global C, A, PATH
    C, A = coed_module, asimov_module
    PATH = os.path.join(data_dir, "wishes.json")
    try:
        with open(PATH) as f:
            W.update(json.load(f))
    except Exception:
        pass


def _save():
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(W, f)
    os.replace(tmp, PATH)
    CACHE["key"] = None


def _key(title):
    return covers.norm(title or "")


def _matches(k):
    """Asimov items for a key: [(path, fit, size)]."""
    out = []
    with A.LOCK:
        items = A.CAT.get("items") or []
        for it in items:
            if k in covers.norm(it["n"]):
                p = (it["f"] + "/" if it["f"] else "") + it["n"]
                out.append((p, A.card_fit(it["n"]), it.get("s", 0)))
    return out


def add(title, user, src=""):
    k = _key(title)
    if len(k) < 3:
        raise ValueError("short")
    with LOCK:
        for w in W["items"]:
            if w["k"] == k:
                return w
    seen = [p for p, fit, _s in _matches(k) if fit == "ok"]
    w = {"id": "%x" % int(time.time() * 1000), "k": k, "title": title.strip(), "by": user or "",
         "at": time.time(), "src": src, "seen": seen, "done": False}
    with LOCK:
        W["items"].append(w)
        _save()
    threading.Thread(target=_refresh_catalog, daemon=True).start()
    return w


def _refresh_catalog():
    try:
        with covers.LOCK:
            covers._load_index()
    except Exception:
        pass
    CACHE["key"] = None


def remove(wid):
    with LOCK:
        W["items"] = [w for w in W["items"] if w["id"] != wid]
        _save()


def mark_seen(wid):
    """The user has looked: what is there now is no longer new."""
    with LOCK:
        for w in W["items"]:
            if w["id"] == wid:
                w["seen"] = [p for p, fit, _s in _matches(w["k"]) if fit == "ok"]
                w["cat_seen"] = w["k"] in (covers.INDEX.get("names") or ())
        _save()


def view():
    key = (A.CAT.get("built"), covers.INDEX.get("at"), len(W["items"]), id(W["items"]),
           sum(len(w.get("seen", [])) for w in W["items"]))
    if CACHE["key"] == key:
        return CACHE["out"]
    names = covers.INDEX.get("names") or set()
    root = A.CAT.get("root") or A.ROOT
    out = []
    with LOCK:
        items = [dict(w) for w in W["items"]]
    for w in items:
        m = _matches(w["k"])
        seen = set(w.get("seen") or [])
        good = [{"path": p, "size": s, "fit": fit, "new": fit == "ok" and p not in seen,
                 "url": root + "/".join(urllib.parse.quote(x) for x in p.split("/"))}
                for p, fit, s in m]
        good.sort(key=lambda g: (not g["new"], g["fit"] != "ok", g["path"].lower()))
        cat = w["k"] in names
        w.update(found=good[:30], count=len(good), new=sum(1 for g in good if g["new"]),
                 catalog=cat, cat_new=cat and not w.get("cat_seen"))
        out.append(w)
    res = {"items": out, "alerts": sum(1 for w in out if w["new"] or w["cat_new"]),
           "asimov_built": A.CAT.get("built", 0)}
    CACHE.update(key=key, out=res)
    return res


def loop():
    """Keep the a2cogs title list fresh (Asimov has its own weekly walk)."""
    time.sleep(20)
    while True:
        if W["items"]:
            _refresh_catalog()
        time.sleep(6 * 3600)

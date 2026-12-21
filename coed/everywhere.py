"""CoED: one search across every archive  (1.15)

The Archives tab searches one archive at a time. "Everywhere" asks each
list CoED already keeps on the NAS (Asimov, Brutal Deluxe, What is the 2gs?,
the Apple II Documentation Project) and the CoGS Catalog Local copy, then
shows the answers together with their source. Nothing is fetched from the
Internet for a search: it only reads the lists built in the Archives tab.
"""

import re

import asimov
import bdx
import covers
import sources

C = None
PER_SOURCE = 400          # answers kept per source before paging
EXT = re.compile(r"\.(zip|2mg|po|hdv|dsk|do|shk|sdk|bxy|bny|nib|woz|gz|pdf|txt)$", re.I)


def init(coed_module):
    global C
    C = coed_module


def _archives():
    return (("asi", asimov), ("bdx", bdx), ("w2gs", sources.W2GS_S), ("a2doc", sources.A2DOC_S), ("a3", sources.A3_S))


def _local(words, mach):
    """Titles of the CoGS Catalog Local copy whose image is on the NAS."""
    out = []
    try:
        loc = C.lib().local
        names = dict(C.cim.LOCAL_CATS)
        with loc.lock:
            got = [t for t in loc.titles if t.file in loc.have]
    except Exception:
        return out
    for t in got:
        m = "gs" if t.gs_only() else "8"
        if mach and m != mach:
            continue
        hay = (t.name + " " + t.file).lower()
        if words and not all(w in hay for w in words):
            continue
        out.append({"n": t.name, "f": names.get(t.cat, t.cat), "m": m, "s": t.bytes, "fit": "ok",
                    "local": 1, "boot": t.boot, "url": ""})
    return out


def view(q="", cat="", mach="", fit="", page=0, per=100):
    words = [w for w in (q or "").lower().split() if w]
    lists = {}
    if words and len("".join(words)) >= 2:
        for key, src in _archives():
            if cat and cat != key:
                continue
            try:
                v = src.view(q, "", mach, fit, 0, PER_SOURCE)
            except TypeError:
                v = src.view(q, "", mach, fit, 0)
            lists[key] = (v.get("total", 0), [dict(r, src=key) for r in v.get("rows", [])])
        if (not cat or cat == "local") and fit in ("", "ok"):
            rows = _local(words, mach)
            lists["local"] = (len(rows), [dict(r, src="local") for r in rows[:PER_SOURCE]])
    # what is already in the library gets a mark
    try:
        L = C.lib()
        with L.lock:
            have = set(covers.norm(i.display) for i in L.disks.images)
    except Exception:
        have = set()
    rows = []
    for key in ("local", "w2gs", "asi", "bdx", "a3", "a2doc"):
        for r in lists.get(key, (0, []))[1]:
            k = covers.norm(EXT.sub("", r["n"]))
            if k and k in have:
                r["have"] = 1
            rows.append(r)
    # whole-word matches first, then the rest, each in source order
    if words:
        rx = re.compile(r"\b" + re.escape(words[0]), re.I)
        rows.sort(key=lambda r: 0 if rx.search(r["n"]) else 1)
    total = len(rows)
    page = max(0, int(page or 0))
    built = [s.CAT.get("built", 0) for _, s in _archives()]
    return {"built": max(built or [0]), "root": "", "count": sum(len(s.CAT.get("items") or []) for _, s in _archives()),
            "dirs": 0, "total": total, "page": page, "per": per, "rows": rows[page * per:page * per + per],
            "src": "all", "cats": [(k, lists[k][0]) for k in ("local", "w2gs", "asi", "bdx", "a3", "a2doc") if k in lists],
            "labels": None, "job": {}, "all": 1, "capped": [k for k in lists if lists[k][0] > PER_SOURCE],
            "empty": [k for k, s in _archives() if not s.CAT.get("items")]}

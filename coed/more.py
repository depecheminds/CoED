"""CoED 1.11: disk of the day, richer disk cards, emulator captures, the
"play next" list for the Apple II, audio playlists and radio stations,
and the weekly wall.

Everything stays on the local network. The only outbound requests are the
ones CoED already makes (Asimov listings, the a2cogs catalog); the manuals
come from Asimov's documentation folder, walked like its images.

How the Apple II sees the "play next" list and the playlists: the card
browses this share through ACIM's catalog pages. CoED adds virtual
categories to them (on the fly, ACIM's files are untouched):
  Browse Disks > Y > "> A JOUER"   the disks picked from the iPhone
  Browse Audio > Y > "PL ..."     each playlist, in its own order
and answers the card's radio station list (Browse Audio > R) with the
stations saved in CoED instead of ACIM's empty list.
"""
import datetime
import hashlib
import io
import json
import os
import re
import threading
import time
import urllib.parse

import covers

C = None
X = None            # extras
A = None            # asimov
PATH = None
DOCS_PATH = None
MAN_DIR = None
CAP_DIR = None
LOCK = threading.Lock()
D = {"next": [], "playlists": [], "stations": [], "events": [], "cards": {}, "skip": {}}
DOCS = {"built": 0, "items": []}
DOCS_JOB = {"on": False, "dirs": 0, "files": 0, "error": ""}
NEXT_CAT = "~coed-next"
PL_CAT = "~coed-pl-"
NEXT_MAX = 8
CAP_MAX = 12


def init(coed_module, extras_module, asimov_module, data_dir):
    global C, X, A, PATH, DOCS_PATH, MAN_DIR, CAP_DIR
    C, X, A = coed_module, extras_module, asimov_module
    PATH = os.path.join(data_dir, "more.json")
    DOCS_PATH = os.path.join(data_dir, "asimov-docs.json")
    MAN_DIR = os.path.join(data_dir, "manuals")
    CAP_DIR = os.path.join(data_dir, "captures")
    os.makedirs(MAN_DIR, exist_ok=True)
    os.makedirs(CAP_DIR, exist_ok=True)
    for pth, dst in ((PATH, D), (DOCS_PATH, DOCS)):
        try:
            with open(pth) as f:
                dst.update(json.load(f))
        except Exception:
            pass


def _save():
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(D, f, ensure_ascii=False)
    os.replace(tmp, PATH)


def _images():
    L = C.lib()
    with L.lock:
        return {i.rel_path(): i for i in L.disks.images}


# ------------------------------------------------------------ disk of the day

DISC_N = 40          # discoveries offered per day after your own disks


def _discoveries(day, have_keys):
    """Titles you don't have yet, to discover: the CoGS Catalog Local copy on
    the NAS, then the archives CoED already listed (Asimov, What is the 2gs?,
    Brutal Deluxe). Only what the card can use (mounts as is, or CoED
    converts it on import). The same list all day, mixed between sources."""
    import bdx
    import sources
    h = lambda k: hashlib.sha1((day + k).encode("utf-8", "replace")).hexdigest()
    pools = []
    try:
        loc = C.lib().local
        names = dict(C.cim.LOCAL_CATS)
        with loc.lock:
            got = [t for t in loc.titles if t.file in loc.have and t.boot and not t.added]
        pools.append([{"src": "local", "n": t.name, "where": names.get(t.cat, t.cat),
                       "m": "gs" if t.gs_only() else "8", "k": covers.norm(t.name)} for t in got])
    except Exception:
        pass
    arch = (("w2gs", sources.W2GS_S.CAT, sources.W2GS_S.fit, sources.W2GS_S.url),
            ("asi", A.CAT, lambda it: A.card_fit(it["n"]), lambda it: A.CAT["root"] + "/".join(urllib.parse.quote(x) for x in ((it["f"] + "/" if it["f"] else "") + it["n"]).split("/"))),
            ("bdx", bdx.CAT, lambda it: A.card_fit(it["n"]), lambda it: bdx.CAT["root"] + "/".join(urllib.parse.quote(x) for x in ((it["f"] + "/" if it["f"] else "") + it["n"]).split("/"))))
    for key, cat, fit, url in arch:
        rows = []
        for it in cat.get("items") or []:
            if it.get("doc"):
                continue
            f = fit(it)
            if f not in ("ok", "~"):
                continue
            rows.append((it, f))
        rows.sort(key=lambda r: h(key + r[0]["f"] + r[0]["n"]))
        out = []
        for it, f in rows[:DISC_N * 3]:
            try:
                u = url(it)
            except Exception:
                continue
            out.append({"src": key, "n": it["n"], "where": it.get("f", ""), "m": it.get("m", ""), "fit": f, "url": u,
                        "page": it.get("page", ""), "y": it.get("y", ""), "pub": it.get("pub", ""),
                        "k": covers.norm(re.sub(r"\.(zip|2mg|po|hdv|dsk|do|shk|sdk|bxy)$", "", it["n"], flags=re.I))})
        pools.append(out)
    for p in pools:
        if p and p[0]["src"] == "local":
            p.sort(key=lambda d: h("local" + d["n"]))
    # one from each source in turn, skipping titles already in the library
    picks, seen = [], set(have_keys)
    while len(picks) < DISC_N and any(pools):
        for p in pools:
            while p:
                d = p.pop(0)
                if d["k"] and d["k"] not in seen:
                    seen.add(d["k"])
                    picks.append(d)
                    break
    return picks


def daily():
    """A bootable disk never started by the card, the same all day. "Another"
    goes on with the least played ones, then with titles to discover."""
    day = datetime.date.today().isoformat()
    imgs = _images()
    meta = X.META
    boot = [r for r, i in imgs.items() if i.bootable]
    key = lambda r: hashlib.sha1((day + r).encode()).hexdigest()
    never = sorted((r for r in boot if not meta.get(r, {}).get("plays")), key=key)
    rest = sorted((r for r in boot if r not in never), key=lambda r: (meta.get(r, {}).get("plays", 0), key(r)))[:20]
    order = never + rest
    disc = _discoveries(day, [covers.norm(i.display) for i in imgs.values()])
    total = len(order) + len(disc)
    if not total:
        return None
    n = D["skip"].get(day, 0) % total
    if n >= len(order):
        d = dict(disc[n - len(order)])
        d.pop("k", None)
        return {"disc": d, "name": d["n"], "day": day, "pool": total, "boot": len(boot), "n": n + 1}
    rel = order[n]
    fresh = rel in never
    pool = order
    i = imgs[rel]
    return {"rel": rel, "name": i.display, "folder": i.folder, "day": day, "fresh": fresh,
            "pool": total, "boot": len(boot), "n": n + 1, "cov": bool(covers.STATE.get(rel, {}).get("file")), "pic": bool(C.pictures.cached(rel)),
            "info": info(rel)}


def daily_next():
    day = datetime.date.today().isoformat()
    with LOCK:
        D["skip"] = {day: D["skip"].get(day, 0) + 1}
        _save()
    return daily()


# ------------------------------------------------------------ richer cards

GENRES = [("action", "Action"), ("arcade", "Arcade"), ("adventure", "Aventure"), ("advent", "Aventure"),
          ("rpg", "Jeu de rôle"), ("roleplay", "Jeu de rôle"), ("strategy", "Stratégie"), ("wargame", "Stratégie"),
          ("puzzle", "Réflexion"), ("sports", "Sport"), ("sport", "Sport"), ("simulation", "Simulation"),
          ("flight", "Simulation"), ("educational", "Éducatif"), ("education", "Éducatif"), ("edu", "Éducatif"),
          ("demo", "Démo"), ("music", "Musique"), ("utility", "Utilitaire"), ("utils", "Utilitaire"),
          ("disk_utils", "Utilitaire"), ("graphics", "Graphisme"), ("productivity", "Bureautique"),
          ("pinball", "Flipper"), ("racing", "Course"), ("shooter", "Tir"), ("platform", "Plateforme")]
GENRE_EN = {"Action": "Action", "Arcade": "Arcade", "Aventure": "Adventure", "Jeu de rôle": "RPG",
            "Stratégie": "Strategy", "Réflexion": "Puzzle", "Sport": "Sports", "Simulation": "Simulation",
            "Éducatif": "Educational", "Démo": "Demo", "Musique": "Music", "Utilitaire": "Utility",
            "Graphisme": "Graphics", "Bureautique": "Productivity", "Flipper": "Pinball", "Course": "Racing",
            "Tir": "Shooter", "Plateforme": "Platformer"}
TOSEC = re.compile(r"\(((?:19[7-9]|20[0-2])[0-9x])(?:-[0-9x]{2}){0,2}\)\s*\(([^)]+)\)")
YEAR = re.compile(r"[\(\[ _-]((?:19[7-9]|20[0-2])[0-9])[\)\] _.-]")


def _asimov_match(name):
    k = covers.norm(name)
    if len(k) < 4:
        return None
    with A.LOCK:
        for it in A.CAT.get("items") or []:
            if covers.norm(it["n"]) == k:
                return it
    return None


def guess(rel):
    """Year, publisher and genre read from names: the file name, where it
    came from, and Asimov's file of the same name (Asimov often uses the
    TOSEC style 'Title (1984)(Broderbund).dsk', and sorts by genre)."""
    imgs = _images()
    i = imgs.get(rel)
    name = i.display if i else os.path.basename(rel)
    src = urllib.parse.unquote(X.META.get(rel, {}).get("src") or "")
    texts = [os.path.basename(rel), src]
    it = _asimov_match(name)
    if it:
        texts.append(it["f"] + "/" + it["n"])
    out = {}
    w = w2gs_item(rel)
    if w:
        for k, f in (("y", "year"), ("pub", "pub"), ("genre", "genre")):
            if w.get(k):
                out[f] = w[k]
    for t in texts:
        m = TOSEC.search(t)
        if m:
            out.setdefault("year", m.group(1).replace("x", "?"))
            out.setdefault("pub", m.group(2).strip())
        m = YEAR.search(" " + t + " ")
        if m:
            out.setdefault("year", m.group(1))
    paths = " ".join([src.lower(), (it["f"].lower() if it else ""), rel.lower()])
    for word, g in GENRES:
        if re.search(r"(^|[/_ .-])%s([/_ .s-]|$)" % re.escape(word), paths):
            out.setdefault("genre", g)
            break
    if i is not None:
        out["machine"] = "IIGS" if (i.blocks or 0) >= 1600 and "gs" in paths else ""
    return out


def w2gs_item(rel):
    import sources
    imgs = _images()
    i = imgs.get(rel)
    name = i.display if i else os.path.splitext(os.path.basename(rel))[0]
    return sources.w2gs_for(rel, X.META.get(rel, {}).get("src") or "", covers.norm(name))


def info(rel):
    """What the card shows: the user's own fields win over the guesses."""
    mine = dict(X.META.get(rel, {}).get("info") or {})
    g = guess(rel)
    out = {}
    for k in ("year", "pub", "genre"):
        if mine.get(k):
            out[k] = mine[k]
        elif g.get(k):
            out[k] = g[k]
            out[k + "_guess"] = True
    out["manual"] = mine.get("manual") or ""
    out["genre_en"] = GENRE_EN.get(out.get("genre", ""), out.get("genre", ""))
    return out


def set_info(rel, fields):
    with X._mlock:
        m = X.META.setdefault(rel, {})
        cur = m.setdefault("info", {})
        for k in ("year", "pub", "genre", "manual"):
            if k in fields:
                v = str(fields.get(k) or "").strip()[:80]
                if v:
                    cur[k] = v
                else:
                    cur.pop(k, None)
        X._save_meta()
    return info(rel)


# -- manuals: Asimov's documentation folder

def docs_root():
    return re.sub(r"images/?$", "", A.ROOT.rstrip("/") + "/") + "documentation/"


def _docs_walk():
    root = docs_root()
    items, todo, done = [], [root], set()
    try:
        while todo and len(done) < 3000:
            url = todo.pop(0)
            if url in done:
                continue
            done.add(url)
            DOCS_JOB.update(dirs=len(done), files=len(items))
            try:
                dirs, files = A._listing(url, ("pdf", "txt"))
            except Exception as e:
                DOCS_JOB["error"] = str(e)
                continue
            todo += [d for d in dirs if d.startswith(root) and d not in done]
            for name, full, size in files:
                rel = urllib.parse.unquote(full[len(root):])
                items.append({"n": name, "f": rel.rsplit("/", 1)[0] if "/" in rel else "", "s": size})
            time.sleep(A.PAUSE)
        if items:
            with LOCK:
                DOCS.update(built=int(time.time()), root=root, items=items)
                tmp = DOCS_PATH + ".tmp"
                with open(tmp, "w") as f:
                    json.dump(DOCS, f, separators=(",", ":"))
                os.replace(tmp, DOCS_PATH)
            C.weblog("Asimov manuals: %d files in %d folders" % (len(items), len(done)))
    finally:
        DOCS_JOB["on"] = False


def docs_start():
    if DOCS_JOB["on"]:
        return
    DOCS_JOB.update(on=True, dirs=0, files=0, error="")
    threading.Thread(target=_docs_walk, daemon=True).start()


def manuals_for(rel):
    """Asimov documents whose name holds the game's name."""
    imgs = _images()
    i = imgs.get(rel)
    k = covers.norm(i.display if i else os.path.basename(rel))
    if len(k) < 4:
        return []
    root = DOCS.get("root") or docs_root()
    out = []
    for it in DOCS.get("items") or []:
        if k in covers.norm(it["n"]):
            p = (it["f"] + "/" if it["f"] else "") + it["n"]
            out.append({"name": it["n"], "folder": it["f"], "size": it.get("s", 0),
                        "url": root + "/".join(urllib.parse.quote(x) for x in p.split("/"))})
    out.sort(key=lambda d: (not d["name"].lower().endswith(".pdf"), len(d["name"])))
    import sources
    w = w2gs_item(rel)
    first = [{"name": urllib.parse.unquote(w["man"].rsplit("/", 1)[-1]), "folder": "What is the 2gs?", "size": 0, "url": w["man"]}] if w and w.get("man") else []
    return (first + out[:8] + sources.a2doc_for(k))[:12]


def manual_keep(rel, url):
    """Download a manual to the NAS so it opens even when Asimov is slow."""
    import sources
    roots = [DOCS.get("root") or docs_root(), sources.W2GS_S.root, sources.A2DOC_S.root]
    if not any(url.startswith(r) for r in roots):
        raise ValueError("not asimov")
    data = X._fetch_bytes(url, 64 << 20) if hasattr(X, "_fetch_bytes") else _fetch(url)
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".pdf"
    name = hashlib.sha1(rel.encode()).hexdigest()[:16] + ext
    with open(os.path.join(MAN_DIR, name), "wb") as f:
        f.write(data)
    set_info(rel, {"manual": name})
    return name


def _fetch(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (manual)" % C.VERSION})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read((64 << 20) + 1)
    if len(data) > 64 << 20:
        raise ValueError("too big")
    return data


def manual_path(rel):
    name = (X.META.get(rel, {}).get("info") or {}).get("manual") or ""
    p = os.path.join(MAN_DIR, os.path.basename(name))
    return p if name and os.path.isfile(p) else None


# ------------------------------------------------------------ captures

def add_capture(rel, data):
    if len(data) > 4 << 20 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("png")
    name = "%s-%d.png" % (hashlib.sha1(rel.encode()).hexdigest()[:12], int(time.time() * 1000))
    with open(os.path.join(CAP_DIR, name), "wb") as f:
        f.write(data)
    drop = []
    with X._mlock:
        m = X.META.setdefault(rel, {})
        caps = m.setdefault("caps", [])
        caps.append(name)
        while len(caps) > CAP_MAX:
            drop.append(caps.pop(0))
        X._save_meta()
    for d in drop:
        try:
            os.remove(os.path.join(CAP_DIR, d))
        except OSError:
            pass
    return name


def captures(rel):
    return list(X.META.get(rel, {}).get("caps") or [])


def capture_path(name):
    p = os.path.join(CAP_DIR, os.path.basename(name))
    return p if os.path.isfile(p) else None


def capture_delete(rel, name):
    with X._mlock:
        caps = X.META.get(rel, {}).get("caps") or []
        if name in caps:
            caps.remove(name)
            X._save_meta()
    try:
        os.remove(os.path.join(CAP_DIR, os.path.basename(name)))
    except OSError:
        pass


def capture_promote(rel, name):
    p = capture_path(name)
    if not p:
        raise ValueError("gone")
    with open(p, "rb") as f:
        X.set_shot(rel, f.read())


# ------------------------------------------------------------ play next (from the iPhone)

def next_view():
    imgs = _images()
    return [{"rel": n["rel"], "name": imgs[n["rel"]].display, "by": n.get("by", ""), "at": n.get("at", 0)}
            for n in D["next"] if n["rel"] in imgs]


def next_add(rel, user):
    with LOCK:
        D["next"] = [n for n in D["next"] if n["rel"] != rel]
        D["next"].insert(0, {"rel": rel, "by": user or "", "at": time.time()})
        D["next"] = D["next"][:NEXT_MAX]
        D["next_used"] = True
        _save()
    return next_view()


def next_remove(rel):
    with LOCK:
        D["next"] = [n for n in D["next"] if n["rel"] != rel]
        _save()
    return next_view()


# ------------------------------------------------------------ playlists and stations

def _clean_label(s, n=24):
    s = "".join(ch for ch in str(s or "") if 32 <= ord(ch) < 127).strip()
    return s[:n]


def playlists_view():
    L = C.lib()
    with L.lock:
        tracks = {t.served: t for t in L.audio.tracks}
    out = []
    for p in D["playlists"]:
        items = [{"served": s, "name": tracks[s].display, "secs": tracks[s].secs()} for s in p["tracks"] if s in tracks]
        out.append({"id": p["id"], "name": p["name"], "tracks": items, "missing": len(p["tracks"]) - len(items)})
    return out


def playlist_save(pid, name, tracks):
    name = _clean_label(name) or "Playlist"
    with LOCK:
        p = next((x for x in D["playlists"] if x["id"] == pid), None)
        if p is None:
            p = {"id": "%x" % int(time.time() * 1000)}
            D["playlists"].append(p)
        p["name"] = name
        p["tracks"] = [str(t) for t in tracks][:200]
        _save()
    return playlists_view()


def playlist_delete(pid):
    with LOCK:
        D["playlists"] = [p for p in D["playlists"] if p["id"] != pid]
        _save()
    return playlists_view()


def stations_save(rows):
    out = []
    for r in rows[:60]:
        name = _clean_label(r.get("name"), 40)
        url = str(r.get("url") or "").strip()
        if name and re.match(r"^https?://[^\s]+$", url):
            out.append({"name": name, "url": url})
    with LOCK:
        D["stations"] = out
        _save()
    return out


def _stations_json(q=""):
    rows = [s for s in D["stations"] if not q or q.lower() in s["name"].lower()]
    body = ['{ "pages": 1, "total": %d, "catalog": "stations", "tracks": [\n' % len(rows)]
    for i, s in enumerate(rows):
        body.append('  { "name": %s, "radio": true, "url": %s }%s\n' % (
            json.dumps(s["name"]), json.dumps(s["url"]), "," if i < len(rows) - 1 else ""))
    body.append("] }\n")
    return "".join(body)


# ------------------------------------------------------------ the weekly wall

def note_play(rel):
    """extras.count_plays calls this for each new play."""
    _event("play", rel)


def note_save(rel):
    _event("save", rel)


BY_REL = {}          # rel -> card key that read it last


def saw(rel, key):
    """coed.hook_handler: which card is reading which disk."""
    if rel and key:
        BY_REL[rel] = key


def _active_card(rel=""):
    if rel in BY_REL:
        return BY_REL[rel]
    try:
        with C.CARDS_LOCK:
            cards = sorted(C.CARDS.values(), key=lambda c: -c.get("last", 0))
        for c in cards:
            p = C.watch.parse_ua(c.get("ua", ""))
            if p:
                return p[2] or c["ip"]
    except Exception:
        pass
    return ""


def _event(kind, rel):
    now = time.time()
    card = _active_card(rel)
    with LOCK:
        ev = D["events"]
        if kind == "save" and any(e["k"] == "save" and e["r"] == rel and now - e["t"] < 1800 for e in ev[-50:]):
            return
        ev.append({"k": kind, "r": rel, "t": int(now), "c": card})
        cut = now - 120 * 86400
        D["events"] = [e for e in ev if e["t"] > cut][-5000:]
        _save()


SAVE_SEEN = {}


def watch_saves():
    """A card write after 30 quiet minutes counts as a save."""
    L = C.lib()
    if L is None:
        return
    with L.lock:
        items = list(L.last_write.items())
    for rel, t in items:
        if rel.startswith("files/"):
            continue
        prev = SAVE_SEEN.get(rel)
        if prev is None:
            SAVE_SEEN[rel] = t
            if time.time() - t < 120:
                note_save(rel)
            continue
        if t > prev:
            if t - prev > 1800:
                note_save(rel)
            SAVE_SEEN[rel] = t


def wall(days=7):
    since = time.time() - days * 86400
    imgs = _images()
    names = {r: i.display for r, i in imgs.items()}
    ev = [e for e in D["events"] if e["t"] >= since]
    per = {}
    for e in ev:
        g = per.setdefault(e["r"], {"rel": e["r"], "name": names.get(e["r"], os.path.basename(e["r"])),
                                    "plays": 0, "saves": 0, "last": 0, "cards": set()})
        g["plays" if e["k"] == "play" else "saves"] += 1
        g["last"] = max(g["last"], e["t"])
        if e.get("c"):
            g["cards"].add(e["c"])
    rows = sorted(per.values(), key=lambda g: (-(g["plays"] + g["saves"]), -g["last"]))
    who = {}
    for e in ev:
        c = e.get("c") or "?"
        w = who.setdefault(c, {"card": c, "name": D["cards"].get(c, ""), "plays": 0, "saves": 0, "games": set()})
        w["plays" if e["k"] == "play" else "saves"] += 1
        w["games"].add(e["r"])
    for g in rows:
        g["cards"] = [D["cards"].get(c) or c for c in sorted(g["cards"])]
    whos = [dict(w, games=len(w["games"])) for w in sorted(who.values(), key=lambda w: -(w["plays"] + w["saves"]))]
    recent = [{"kind": e["k"], "rel": e["r"], "name": names.get(e["r"], os.path.basename(e["r"])), "at": e["t"],
               "card": D["cards"].get(e.get("c", ""), "") or e.get("c", "")} for e in reversed(ev[-40:])]
    return {"days": days, "rows": rows[:30], "who": whos, "recent": recent,
            "plays": sum(g["plays"] for g in rows), "saves": sum(g["saves"] for g in rows)}


def name_card(card, name):
    with LOCK:
        n = _clean_label(name, 24)
        if n:
            D["cards"][card] = n
        else:
            D["cards"].pop(card, None)
        _save()


# ------------------------------------------------------------ ACIM hooks

def hook_acim():
    """Virtual categories in ACIM's catalog pages, and the station list."""
    cim = C.cim
    Lib = type(C.lib())
    orig_hub = Lib.hub_json

    def hub_json(self, kind):
        body = orig_hub(self, kind)
        try:
            extra = []
            if kind == "audio":
                for p in playlists_view():
                    if p["tracks"]:
                        extra.append((("PL " + p["name"])[:24], PL_CAT + p["id"], len(p["tracks"])))
            elif kind not in ("pictures",):
                # the card reads the hub once per session: once the list has
                # been used, the row stays even empty so it never goes missing
                n = len(next_view())
                if n or D.get("next_used"):
                    extra.append(("> A JOUER", NEXT_CAT, n))
            if extra:
                doc = json.loads(body)
                doc["cats"] = ([{"name": a, "cat": b, "n": c} for a, b, c in extra] + doc.get("cats", []))[:12]
                body = json.dumps(doc, ensure_ascii=True)
        except Exception:
            pass
        return body
    Lib.hub_json = hub_json

    orig_disk_cat = cim.DiskCatalog.in_category

    def disk_in_category(self, cat, prefix_sub):
        if cat == NEXT_CAT:
            by = {i.rel_path(): i for i in self.images}
            return [(by[n["rel"]], by[n["rel"]].display) for n in D["next"] if n["rel"] in by]
        return orig_disk_cat(self, cat, prefix_sub)
    cim.DiskCatalog.in_category = disk_in_category

    Media = type(C.lib().audio)
    orig_media_cat = Media.in_category

    def media_in_category(self, cat, prefix_sub):
        if cat and cat.startswith(PL_CAT):
            p = next((x for x in D["playlists"] if PL_CAT + x["id"] == cat), None)
            by = {t.served: t for t in self.tracks}
            return [(by[s], by[s].display) for s in (p["tracks"] if p else []) if s in by]
        return orig_media_cat(self, cat, prefix_sub)
    Media.in_category = media_in_category


def stations_reply(handler):
    """True when CoED answered the card's station list (Browse Audio > R)."""
    path = handler.path.split("?")[0]
    q = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
    if path == "/cogs-stations.json" or (path == "/search" and (q.get("i") or [""])[0] == "s"):
        if not D["stations"]:
            return False
        body = _stations_json((q.get("q") or [""])[0]).encode("utf-8")
        handler.send_response(200)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        if handler.command != "HEAD":
            handler.wfile.write(body)
        return True
    return False


def loop():
    time.sleep(25)
    last_docs = 0
    while True:
        try:
            watch_saves()
        except Exception:
            pass
        try:
            if (A.CAT.get("built") and not DOCS_JOB["on"] and not A.JOB.get("on")
                    and time.time() - DOCS.get("built", 0) > 7 * 86400 and time.time() - last_docs > 6 * 3600
                    and os.environ.get("COED_ASIMOV_REFRESH", "1") != "0"):
                last_docs = time.time()
                docs_start()
        except Exception:
            pass
        time.sleep(20)

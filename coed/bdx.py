"""CoED: the Brutal Deluxe archives  (1.11)

Brutal Deluxe (brutaldeluxe.fr) keeps three big Apple II collections as
plain web folders, like Asimov:
  products/gs/           IIGS collections
  products/france/       French publishers, one folder each
  products/underground/  crack groups and demo groups, one folder each
CoED walks them politely (one page at a time, a pause between pages), keeps
the list in /cache/coed/brutaldeluxe.json, and walks again once a week.
The Asimov tab shows it with its source switch set to Brutal Deluxe.
Outbound requests only; nothing on the NAS is opened to the outside.
"""

import json
import os
import threading
import time
import urllib.parse

import asimov

C = None
PATH = None
BASE = os.environ.get("COED_BDX_URL") or "https://brutaldeluxe.fr/products/"
COLLECTIONS = ("gs", "france", "underground")
LOCK = threading.Lock()
CAT = {"built": 0, "root": BASE, "items": [], "dirs": 0}
JOB = {"on": False, "dirs": 0, "files": 0, "error": "", "started": 0, "current": ""}
MAX_DIRS = int(os.environ.get("COED_BDX_MAX_DIRS") or 3000)
REFRESH = 7 * 24 * 3600
LABEL = {"gs": "IIGS", "france": "France", "underground": "Underground"}


def init(coed_module, data_dir):
    global C, PATH
    C = coed_module
    PATH = os.path.join(data_dir, "brutaldeluxe.json")
    try:
        with open(PATH) as f:
            d = json.load(f)
        if d.get("root") == BASE:
            CAT.update(d)
    except Exception:
        pass


def machine(rel):
    return "gs" if rel.startswith("gs/") else asimov.machine(rel)


def _walk():
    items, done = [], set()
    todo = [BASE + c + "/" for c in COLLECTIONS]
    try:
        while todo and len(done) < MAX_DIRS:
            url = todo.pop(0)
            if url in done:
                continue
            done.add(url)
            JOB.update(dirs=len(done), todo=len(todo), current=urllib.parse.unquote(url[len(BASE):]))
            try:
                dirs, files = asimov._listing(url)
            except Exception as e:
                JOB["error"] = "%s: %s" % (urllib.parse.unquote(url[len(BASE):]) or "/", e)
                continue
            for d in dirs:
                if d.startswith(BASE) and d not in done:
                    todo.append(d)
            for name, full, size in files:
                rel = urllib.parse.unquote(full[len(BASE):]) if full.startswith(BASE) else name
                folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
                parts = folder.split("/")
                coll = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
                items.append({"n": name, "f": folder, "s": size, "m": machine(rel), "c": coll})
            JOB["files"] = len(items)
            time.sleep(asimov.PAUSE)
        if items:
            items.sort(key=lambda it: (it["n"].lower(), it["f"]))
            with LOCK:
                CAT.update(built=int(time.time()), root=BASE, items=items, dirs=len(done))
                tmp = PATH + ".tmp"
                with open(tmp, "w") as f:
                    json.dump(CAT, f, separators=(",", ":"))
                os.replace(tmp, PATH)
            C.weblog("Brutal Deluxe list: %d files in %d folders" % (len(items), len(done)))
    finally:
        JOB["on"] = False


def start():
    if JOB["on"]:
        return
    JOB.update(on=True, dirs=0, todo=0, files=0, error="", started=int(time.time()), current="",
               last_dirs=CAT.get("dirs", 0))
    threading.Thread(target=_walk, daemon=True).start()


def loop():
    time.sleep(300)
    while True:
        if (CAT["built"] and time.time() - CAT["built"] > REFRESH and not asimov.JOB.get("on")
                and os.environ.get("COED_ASIMOV_REFRESH", "1") != "0"):
            start()
        time.sleep(3600)


def view(q="", cat="", mach="", fit="", page=0, per=100):
    """Same shape as asimov.view. cat is a collection ("france") or one of
    its folders ("france/absoft")."""
    with LOCK:
        items = CAT["items"]
        cats = {}
        for it in items:
            top = it["c"].split("/")[0]
            cats[top] = cats.get(top, 0) + 1
            if "/" in it["c"]:
                cats[it["c"]] = cats.get(it["c"], 0) + 1
        words = [w for w in (q or "").lower().split() if w]
        rows = []
        for it in items:
            if cat and it["c"] != cat and not it["c"].startswith(cat + "/"):
                continue
            if mach and it["m"] != mach:
                continue
            if fit and asimov.card_fit(it["n"]) != fit:
                continue
            if words:
                hay = (it["n"] + " " + it["f"]).lower()
                if not all(w in hay for w in words):
                    continue
            rows.append(it)
        total = len(rows)
        page = max(0, int(page or 0))
        sl = rows[page * per:page * per + per]
    root = CAT["root"]
    out = [dict(it, fit=asimov.card_fit(it["n"]),
                url=root + "/".join(urllib.parse.quote(x) for x in ((it["f"] + "/" if it["f"] else "") + it["n"]).split("/")))
           for it in sl]
    order = {c: i for i, c in enumerate(COLLECTIONS)}
    return {"built": CAT["built"], "root": root, "count": len(items), "dirs": CAT.get("dirs", 0),
            "total": total, "page": page, "per": per, "rows": out, "src": "bdx",
            "cats": sorted(cats.items(), key=lambda kv: (order.get(kv[0].split("/")[0], 9), kv[0].lower())),
            "labels": LABEL, "job": dict(JOB)}

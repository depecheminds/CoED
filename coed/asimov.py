"""CoED: the Asimov catalog  (1.6)

Asimov (ftp.apple.asimov.net, mirrored at mirrors.apple2.org.za) is the
largest Apple II archive. It has no catalog file, only folders. CoED walks
the folders under /images/ once (politely: one page at a time, a pause
between pages), keeps the list in /cache/coed/asimov.json, and walks again
once a week. The Asimov tab then searches and filters it like the Catalog
Local, and Import sends a file through the same path as "From the web".

Only the list is stored on the NAS (a few MB), never the disks, until
you import one.
"""

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

C = None
X = None            # extras
PATH = None
ROOT = os.environ.get("COED_ASIMOV_URL") or "https://mirrors.apple2.org.za/ftp.apple.asimov.net/images/"
LOCK = threading.Lock()
CAT = {"built": 0, "root": ROOT, "items": [], "dirs": 0}
JOB = {"on": False, "dirs": 0, "files": 0, "error": "", "started": 0, "current": ""}
MAX_DIRS = int(os.environ.get("COED_ASIMOV_MAX_DIRS") or 6000)
PAUSE = float(os.environ.get("COED_ASIMOV_PAUSE") or 0.4)
REFRESH = 7 * 24 * 3600

DISK_EXT = ("po", "2mg", "2img", "hdv", "dsk", "do", "nib", "woz", "shk", "sdk", "bxy", "bny", "zip", "gz", "dc", "dc42", "image")
# What the CoGS card does with each kind of file
CARD_OK = ("po", "2mg", "hdv")                 # mounts as is
CARD_MAYBE = ("dsk", "do", "zip", "gz", "shk", "sdk", "bxy", "woz", "nib")   # ProDOS inside: CoED converts / unpacks


def init(coed_module, extras_module, data_dir):
    global C, X, PATH
    C, X = coed_module, extras_module
    PATH = os.path.join(data_dir, "asimov.json")
    try:
        with open(PATH) as f:
            d = json.load(f)
        if d.get("root") == ROOT:
            CAT.update(d)
    except Exception:
        pass


def _size(s):
    if not s or s == "-":
        return 0
    m = re.fullmatch(r"([0-9.]+)([KMG]?)", s, re.I)
    if not m:
        return 0
    return int(float(m.group(1)) * {"": 1, "K": 1024, "M": 1 << 20, "G": 1 << 30}[m.group(2).upper()])


def _page(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (Apple II disk share; weekly listing)" % C.VERSION})
    with urllib.request.urlopen(req, timeout=40) as r:
        base = r.geturl()
        return base, r.read(4 << 20).decode("utf-8", "replace")


def _listing(url, exts=None):
    """-> (subfolder URLs, [(name, url, size)])"""
    base, page = _page(url)
    p = X._Links()
    p.feed(page)
    sizes = {}
    for line in page.splitlines():          # Apache: name, date, size on one line (table or <pre>)
        m = re.search(r'href="([^"]+)"[^>]*>.*?</a>(.*)$', line, re.I)
        if not m:
            continue
        rest = re.sub(r"<[^>]+>", " ", m.group(2))
        sz = re.search(r"([0-9]{2}-[A-Za-z]{3}-[0-9]{4}|[0-9]{4}-[0-9]{2}-[0-9]{2})\s+[0-9:]+\s+([0-9.]+[KMG]?)\b", rest)
        if sz:
            sizes[m.group(1)] = _size(sz.group(2))
    root = urllib.parse.urlparse(base)
    dirs, files, seen = [], [], set()
    for h in p.links:
        full = urllib.parse.urljoin(base, h).split("#")[0]
        f = urllib.parse.urlparse(full)
        if f.netloc != root.netloc or "?" in full or full in seen:
            continue
        seen.add(full)
        if f.path.endswith("/"):
            if f.path.startswith(root.path) and len(f.path) > len(root.path):
                dirs.append(full)
            continue
        name = urllib.parse.unquote(f.path.rsplit("/", 1)[-1])
        ext = os.path.splitext(name)[1][1:].lower()
        if ext in (exts or DISK_EXT):
            files.append((name, full, sizes.get(h, 0)))
    return dirs, files


def machine(rel):
    r = rel.lower()
    if r.startswith("gs/") or "/gs/" in r or "iigs" in r:
        return "gs"
    return "8"


def card_fit(name):
    ext = os.path.splitext(name)[1][1:].lower()
    return "ok" if ext in CARD_OK else "maybe" if ext in CARD_MAYBE else "no"


def _walk():
    items, todo, done = [], [ROOT], set()
    try:
        while todo and len(done) < MAX_DIRS:
            url = todo.pop(0)
            if url in done:
                continue
            done.add(url)
            JOB.update(dirs=len(done), todo=len(todo), current=urllib.parse.unquote(url[len(ROOT):]))
            try:
                dirs, files = _listing(url)
            except Exception as e:
                JOB["error"] = "%s: %s" % (urllib.parse.unquote(url[len(ROOT):]) or "/", e)
                continue
            for d in dirs:
                if d.startswith(ROOT) and d not in done:
                    todo.append(d)
            for name, full, size in files:
                rel = urllib.parse.unquote(full[len(ROOT):]) if full.startswith(ROOT) else name
                folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
                items.append({"n": name, "f": folder, "s": size, "m": machine(rel), "c": folder.split("/")[0]})
            JOB["files"] = len(items)
            time.sleep(PAUSE)
        if items:
            items.sort(key=lambda it: (it["n"].lower(), it["f"]))
            with LOCK:
                CAT.update(built=int(time.time()), root=ROOT, items=items, dirs=len(done))
                tmp = PATH + ".tmp"
                with open(tmp, "w") as f:
                    json.dump(CAT, f, separators=(",", ":"))
                os.replace(tmp, PATH)
            C.weblog("Asimov list: %d files in %d folders" % (len(items), len(done)))
    finally:
        JOB["on"] = False


def start():
    if JOB["on"]:
        return
    JOB.update(on=True, dirs=0, todo=0, files=0, error="", started=int(time.time()), current="",
               last_dirs=CAT.get("dirs", 0))
    threading.Thread(target=_walk, daemon=True).start()


def loop():
    time.sleep(120)
    while True:
        if CAT["built"] and time.time() - CAT["built"] > REFRESH and os.environ.get("COED_ASIMOV_REFRESH", "1") != "0":
            start()
        time.sleep(3600)


def view(q="", cat="", mach="", fit="", page=0, per=100):
    with LOCK:
        items = CAT["items"]
        cats = {}
        for it in items:
            cats[it["c"]] = cats.get(it["c"], 0) + 1
        words = [w for w in (q or "").lower().split() if w]
        rows = []
        for it in items:
            if cat and it["c"] != cat:
                continue
            if mach and it["m"] != mach:
                continue
            if fit and card_fit(it["n"]) != fit:
                continue
            if words:
                hay = (it["n"] + " " + it["f"]).lower()
                if not all(w in hay for w in words):
                    continue
            rows.append(it)
        total = len(rows)
        page = max(0, int(page or 0))
        sl = rows[page * per:page * per + per]
    out = [dict(it, fit=card_fit(it["n"]), url=CAT["root"] + "/".join(urllib.parse.quote(x) for x in ((it["f"] + "/" if it["f"] else "") + it["n"]).split("/")))
           for it in sl]
    return {"built": CAT["built"], "root": CAT["root"], "count": len(items), "dirs": CAT.get("dirs", 0),
            "total": total, "page": page, "per": per, "rows": out,
            "cats": sorted(cats.items(), key=lambda kv: kv[0].lower()),
            "job": dict(JOB)}

"""CoED: more archives for the Archives tab  (1.13)

  What is the 2gs?  (whatisthe2gs.apple2.org.za) Apple IIGS games and
      software, one HTML page per title with its year, publisher, a
      2image archive (.zip holding a .2mg), often the manual as a PDF
      and the box scan. CoED reads the category pages, then each title's
      page, politely, and keeps the list.
  Apple /// (apple3.org, 1.21)  the Washington Apple Pi Apple /// disk
      library: category pages, each disk with its title and .dsk sides.
  Apple II Documentation Project  (on the mirrors.apple2.org.za mirror)
      manuals, books, schematics. The project publishes index.txt, the
      list of every file: CoED reads that one file instead of walking.

Same rules as Asimov and Brutal Deluxe: outbound requests only, a pause
between pages, the list kept in /cache/coed/<name>.json, a new walk every
week. Nothing on the NAS is opened to the outside.
"""

import html
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import asimov

C = None
REFRESH = 7 * 24 * 3600
DOC_EXT = ("pdf", "txt", "djvu", "doc", "rtf", "htm", "html", "jpg", "png", "gif")


class Source(object):
    key = ""
    label = ""
    root = ""
    rev = 0            # raised when walk() reads the pages better: an older list is walked again

    def __init__(self):
        self.lock = threading.Lock()
        self.cat = {"built": 0, "root": self.root, "items": [], "dirs": 0}
        self.job = {"on": False, "dirs": 0, "files": 0, "error": "", "started": 0, "current": ""}
        self.path = None

    # the same names as the asimov and bdx modules, so coed.py treats them alike
    @property
    def JOB(self):
        return self.job

    @property
    def CAT(self):
        return self.cat

    def init(self, data_dir):
        self.path = os.path.join(data_dir, self.key + ".json")
        try:
            with open(self.path) as f:
                d = json.load(f)
            if d.get("root") == self.root:
                self.cat.update(d)
        except Exception:
            pass

    def _get(self, url, limit=4 << 20):
        req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (Apple II disk share; weekly listing)" % C.VERSION})
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.read(limit).decode("utf-8", "replace")

    def walk(self):            # -> items
        raise NotImplementedError

    def _run(self):
        try:
            items = self.walk()
            if items:
                items.sort(key=lambda it: (it["n"].lower(), it["f"]))
                with self.lock:
                    self.cat.update(built=int(time.time()), rev=self.rev, root=self.root, items=items, dirs=self.job["dirs"])
                    tmp = self.path + ".tmp"
                    with open(tmp, "w") as f:
                        json.dump(self.cat, f, separators=(",", ":"))
                    os.replace(tmp, self.path)
                C.weblog("%s list: %d files" % (self.label, len(items)))
        except Exception as e:
            self.job["error"] = str(e)
        finally:
            self.job["on"] = False

    def start(self):
        if self.job["on"]:
            return
        self.job.update(on=True, dirs=0, todo=0, files=0, error="", started=int(time.time()), current="",
                        last_dirs=self.cat.get("dirs", 0))
        threading.Thread(target=self._run, daemon=True).start()

    def due(self):
        return (self.cat["built"] and (time.time() - self.cat["built"] > REFRESH or self.cat.get("rev", 0) != self.rev) and not self.job["on"]
                and os.environ.get("COED_ASIMOV_REFRESH", "1") != "0")

    def labels(self):
        return None

    def view(self, q="", cat="", mach="", fit="", page=0, per=100):
        with self.lock:
            items = self.cat["items"]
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
                if fit and self.fit(it) != fit:
                    continue
                if words:
                    hay = (it["n"] + " " + it["f"] + " " + it.get("pub", "") + " " + it.get("what", "")).lower()
                    if not all(w in hay for w in words):
                        continue
                rows.append(it)
            total = len(rows)
            page = max(0, int(page or 0))
            sl = rows[page * per:page * per + per]
        out = [dict(it, fit=self.fit(it), url=self.url(it)) for it in sl]
        return {"built": self.cat["built"], "root": self.root, "count": len(items), "dirs": self.cat.get("dirs", 0),
                "total": total, "page": page, "per": per, "rows": out, "src": self.key,
                "cats": sorted(cats.items(), key=lambda kv: kv[0].lower()), "labels": self.labels(), "job": dict(self.job),
                "old": bool(items) and self.cat.get("rev", 0) != self.rev}

    def fit(self, it):
        if it.get("doc"):
            return "doc"
        return asimov.card_fit(it.get("file") or it["n"])

    def url(self, it):
        return it.get("url") or self.root + "/".join(urllib.parse.quote(x) for x in ((it["f"] + "/" if it["f"] else "") + it["n"]).split("/"))


# ------------------------------------------------------------ What is the 2gs?

W2GS_CATS = [
    ("games", "Action", "action-games"), ("games", "Adventure", "adventure-games"), ("games", "Board", "board-games"),
    ("games", "Role-playing", "role-playing-games"), ("games", "Simulation", "sim-games"), ("games", "Sports", "sports-games"),
    ("games", "Unreleased", "unreleased-games"), ("games", "Demos", "demo-games"), ("games", "Shareware", "shareware-games"),
    ("games", "8-bit on 3.5", "8-bit-games-on-3-5-disk"),
    ("apps", "Productivity", "productivity-applications"), ("apps", "Graphics", "creative-visual"),
    ("apps", "Music", "creative-aural"), ("apps", "Hypermedia", "hypermedia-applications"),
    ("apps", "System", "system-applications"), ("apps", "Utilities", "utility-applications"),
    ("apps", "Comms", "comms-applications"), ("apps", "Programming", "programming-applications"),
    ("apps", "Shareware", "shareware-applications"), ("apps", "Unreleased", "unreleased-vapourware"),
    ("apps", "8-bit on 3.5", "8-bit-apps-on-3-5-disk"),
    ("edu", "Reading", "reading"), ("edu", "Maths", "maths"), ("edu", "Science", "science"),
    ("edu", "Social studies", "social-studies"), ("edu", "History, geography", "history-geography"),
    ("edu", "Creative", "creative-educational"), ("edu", "Computer skills", "computer-skills"),
    ("edu", "Special needs", "special-needs"), ("edu", "8-bit on 3.5", "8-bit-educational-on-3-5-disk"),
]
GENRE_OF = {"action-games": "Action", "adventure-games": "Aventure", "board-games": "Réflexion",
            "role-playing-games": "Jeu de rôle", "sim-games": "Simulation", "sports-games": "Sport",
            "creative-aural": "Musique", "creative-visual": "Graphisme", "productivity-applications": "Bureautique",
            "utility-applications": "Utilitaire", "system-applications": "Utilitaire", "demo-games": "Démo"}
# links written any way: href="..", href='..' or href=.. (the category pages differ from the title pages)
A_RE0 = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))[^>]*>(.*?)</a\s*>""", re.I | re.S)
# the site's menu, on every page: hardware and publications are not software
W2GS_NAV = {"ram", "hardware-accelerators", "disc-controllers", "graphics-cards", "soundcards", "modem-cards",
            "scanners", "miscellaneous-hardware", "publications-books", "a-magazine", "incider-magazine",
            "incidera-magazine", "buyers-guide", "gs-magazine", "ii-alive-magazine", "index"}


class _Links(object):
    @staticmethod
    def findall(src):
        return [(a or b or c, t) for a, b, c, t in A_RE0.findall(src) if (a or b or c) and not (a or b or c).startswith("#")]


A_RE = _Links()
HTML_RE = re.compile(r"""["'=(]\s*([A-Za-z0-9_./:%-]+\.html)\b""")


def _text(s):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


def _ksize(t):
    m = re.search(r"\(([0-9.]+)\s*([kKmM])b?\)", t)
    if not m:
        return 0
    return int(float(m.group(1)) * (1024 if m.group(2).lower() == "k" else 1 << 20))


class W2GS(Source):
    def local(self, base, href):
        """A link on the site, as root + path whatever its spelling (relative,
        /absolute, http or https, with or without www.), or None."""
        full = urllib.parse.urljoin(base, html.unescape(href.strip())).split("#")[0].split("?")[0]
        u, r = urllib.parse.urlparse(full), urllib.parse.urlparse(self.root)
        if u.scheme not in ("http", "https") or u.netloc.lower().replace("www.", "") != r.netloc.lower().replace("www.", ""):
            return None
        if not u.path.startswith(r.path):
            return None
        return self.root + u.path[len(r.path):]

    key = "whatisthe2gs"
    label = "What is the 2gs?"
    root = os.environ.get("COED_W2GS_URL") or "https://whatisthe2gs.apple2.org.za/"

    def labels(self):
        return {"games": "Games", "apps": "Applications", "edu": "Educational"}

    def page(self, url):
        """One title's page -> its facts and files."""
        src = self._get(url)
        t = _text(src)
        out = {"files": []}
        for key, rx in (("y", r"Year:\s*([0-9]{4})"), ("pub", r"Publisher:\s*(.+?)\s+(?:Developers?|System 6|Release|Control|RAM|Average|Year)\b"),
                        ("dev", r"Developers?:\s*(.+?)\s+(?:System 6|Release|Control|RAM|Average|Year|Publisher)\b")):
            m = re.search(rx, t)
            if m:
                out[key] = m.group(1).strip()[:60]
        for h, label in A_RE.findall(src):
            full = self.local(url, h)
            if not full or not full.startswith(self.root + "files/"):
                continue
            ext = os.path.splitext(urllib.parse.urlparse(full).path)[1][1:].lower()
            lt = _text(label)
            if "/CoverScan_Thumbnail/" in full:
                out["cov"] = full
            elif "/CoverScan_Highres/" in full:
                out["covhi"] = full
            elif ext == "pdf" and "manual" in (full + lt).lower():
                out["man"] = full
            elif ext in asimov.DISK_EXT:
                out["files"].append((full, lt, _ksize(lt)))
        return out

    def walk(self):
        items, seen = [], set()
        titles, ntitles, nlinks, named_late = [], {}, 0, {}
        cats = set(c[2] for c in W2GS_CATS)
        for n, (top, name, slug) in enumerate(W2GS_CATS):
            url = self.root + slug + ".html"
            # the title pages come after the categories: count them in the estimate
            self.job.update(current="%s (%d titres repérés / titles found)" % (name, len(titles)),
                            dirs=self.job["dirs"] + 1, todo=len(W2GS_CATS) - n - 1 + max(len(titles) * len(W2GS_CATS) // (n + 1), 300))
            try:
                src = self._get(url)
            except Exception as e:
                self.job["error"] = "%s: %s" % (slug, e)
                continue
            links = A_RE.findall(src)
            nlinks += len(links)
            # an <a> with text gives the title; a picture-only <a>, or a bare "x.html"
            # in a script or onclick, is kept too, named after its address
            loose = [(h, "") for h in HTML_RE.findall(src)]
            for h, label in links + loose:
                full = self.local(url, h)
                if not full or not full.endswith(".html") or "/" in full[len(self.root):]:
                    continue
                slug2 = full[len(self.root):-5]
                if slug2 in cats or slug2 in W2GS_NAV:
                    continue
                lt = _text(label)
                if full in seen:
                    if lt and full in named_late:       # a text link after the picture one
                        t = titles[named_late.pop(full)]
                        titles[titles.index(t)] = t[:3] + (lt, full)
                    continue
                if not lt:
                    named_late[full] = len(titles)
                    lt = slug2.replace("-", " ").strip().title()
                seen.add(full)
                titles.append((top, name, slug, lt, full))
                ntitles[slug] = ntitles.get(slug, 0) + 1
            time.sleep(asimov.PAUSE)
        self.job["todo"] = len(titles)
        if not titles:
            raise ValueError("aucun titre dans les pages de catégories (%d liens lus) / no title found in the category pages (%d links read)" % (nlinks, nlinks))
        C.weblog("What is the 2gs?: %d titles (%s)" % (len(titles), ", ".join("%s %d" % kv for kv in sorted(ntitles.items()))))
        for k, (top, name, slug, title, url) in enumerate(titles):
            self.job.update(current=title, dirs=self.job["dirs"] + 1, todo=len(titles) - k - 1)
            try:
                d = self.page(url)
            except Exception as e:
                self.job["error"] = "%s: %s" % (title, e)
                continue
            for full, lt, size in d["files"]:
                fname = urllib.parse.unquote(full.rsplit("/", 1)[-1])
                items.append({"n": title, "file": fname, "f": name, "c": top + "/" + name, "s": size, "m": "gs",
                              "url": full, "page": url, "y": d.get("y", ""), "pub": d.get("pub", ""),
                              "man": d.get("man", ""), "cov": d.get("covhi") or d.get("cov", ""),
                              "genre": GENRE_OF.get(slug, ""), "what": lt[:60]})
            self.job["files"] = len(items)
            time.sleep(asimov.PAUSE)
        return items

    def fit(self, it):
        # a "2image" archive is a .zip holding a .2mg: CoED unpacks it, the card mounts it
        if "2image" in (it.get("what") or "").lower() or "/2Image/" in it.get("url", ""):
            return "ok"
        return asimov.card_fit(it.get("file") or it["n"])


# ------------------------------------------------------------ Apple II Documentation Project

class A2Doc(Source):
    key = "a2docproject"
    label = "Apple II Documentation Project"
    root = os.environ.get("COED_A2DOC_URL") or "https://mirrors.apple2.org.za/Apple%20II%20Documentation%20Project/"

    def labels(self):
        return {}

    def walk(self):
        self.job.update(current="index.txt", dirs=1)
        src = self._get(self.root + "index.txt", 16 << 20)
        items = []
        for line in src.splitlines():
            p = line.strip().lstrip("./")
            if not p or p.endswith("/") or "/" not in p:
                continue
            name = p.rsplit("/", 1)[-1]
            folder = p.rsplit("/", 1)[0]
            ext = os.path.splitext(name)[1][1:].lower()
            parts = folder.split("/")
            c = "/".join(parts[:2]) if len(parts) > 1 else parts[0]
            if ext in asimov.DISK_EXT:
                items.append({"n": name, "f": folder, "c": c, "s": 0, "m": asimov.machine(p)})
            elif ext in DOC_EXT:
                items.append({"n": name, "f": folder, "c": c, "s": 0, "m": asimov.machine(p), "doc": 1})
        self.job["files"] = len(items)
        return items


# ------------------------------------------------------------ Apple /// (apple3.org)

A3_NAME = re.compile(r"^[\s:.-]*(?:PDS?\s+|DISK\s+)?NAME\s*:\s*(.+)$", re.I)
A3_META = re.compile(r"^[\s:.-]*(?:WAP\s*///?\s*SIG\b.*LIBRARY|(?:PDS?\s+|DISK\s+)?NAME\s*:|(?:DISK\s*(?:ID\b|#))|DISK\s+APPLE-3-WAP|(?:NOT\s+)?BOOTABLE)", re.I)
A3_WAP = re.compile(r"APPLE-3-WAP-([A-Z]+-\d+)", re.I)
A3_SIDE = re.compile(r"-\d+([a-z])(\d?)$", re.I)


class Apple3(Source):
    """The Washington Apple Pi Apple /// disk library, kept by apple3.org.
    apple3.html lists the categories (one page each under
    Software/wap/html/a3<topic>.html). On a category page each disk is a
    bold heading, then a <PRE> block: first one .dsk link per side
    (../images/APPLE-3-WAP-gam-01a.dsk, b.dsk) with its catalog, then the
    text, with the title after "PDS NAME:". Some blocks hold several disks,
    some give the title as "APPLE-3-WAP-AWZ-01:  TITLE", in the heading or
    the text, and some give none. CoED reads the index, then each page.
    Checked on the real site on 2026-12-26 (282 disks, 566 images)."""

    key = "apple3"
    label = "Apple /// (apple3.org)"
    root = os.environ.get("COED_A3_URL") or "https://apple3.org/"
    rev = 1            # 1.30.1: titles from the real pages

    def labels(self):
        return {}

    def local(self, base, href):
        full = urllib.parse.urljoin(base, html.unescape(href.strip())).split("#")[0].split("?")[0]
        u, r = urllib.parse.urlparse(full), urllib.parse.urlparse(self.root)
        if u.scheme not in ("http", "https") or u.netloc.lower().replace("www.", "") != r.netloc.lower().replace("www.", ""):
            return None
        return self.root.rstrip("/") + u.path

    def categories(self):
        url = self.root + "apple3.html"
        src = self._get(url)
        out, seen = [], set()
        for h, label in A_RE.findall(src):
            full = self.local(url, h)
            if not full or not re.search(r"/Software/wap/html/a3[^/]*\.html$", full, re.I) or full in seen:
                continue
            seen.add(full)
            out.append((_text(label) or full.rsplit("/", 1)[-1][2:-5].title(), full))
        return out

    def page(self, url, cat):
        """One category page -> items, one per .dsk link."""
        return self.parse(self._get(url), url, cat)

    def titles(self, lines, ids):
        """{disk id: title} from a block's lines (its heading first)."""
        out, names = {}, []
        for i, t in enumerate(lines):
            m = A3_NAME.match(t)
            if m:
                near = A3_WAP.search(" ".join(x for x in lines[i + 1:i + 4] if not A3_NAME.match(x)))
                names.append((near.group(1).upper() if near else "", m.group(1)))
                continue
            m = re.match(r"^\W*(?:DISK\s*(?:ID\s*:)?\s*)?APPLE-3-WAP-([A-Z]+-\d+)\s*:\s*(\S.*)$", t, re.I)
            if m and re.search(r"[A-Za-z]{2}", m.group(2)):
                out.setdefault(m.group(1).upper(), m.group(2))
        for d, name in names:
            if d in ids:
                out[d] = name
        if names and len(ids) == 1:
            out[ids[0]] = names[0][1]
        elif names and ids and ids[0] not in out:
            out[ids[0]] = names[0][1]
        return {d: re.sub(r"\s+", " ", t).strip(" :-")[:60] for d, t in out.items()}

    def parse(self, src, url, cat):
        items, at = [], 0
        for m in re.finditer(r"<pre\b[^>]*>(.*?)(?:</pre>|$)", src, re.S | re.I):
            head, at = src[at:m.start()], m.end()
            block, links = m.group(1), []
            for a in A_RE0.finditer(block):
                full = self.local(url, a.group(1) or a.group(2) or a.group(3) or "")
                if full and full.lower().endswith(".dsk"):
                    links.append(full)
            if not links:
                continue
            # the text without its links ("...a.dsk [Catalog]")
            text = re.sub(r"<a\b[^>]*>.*?</a>", "", block, flags=re.S | re.I)
            body = [t for t in (_text(x) for x in text.split("\n")) if t]
            bold = re.findall(r"<b>(.*?)</b>", head, re.S | re.I)
            lines = ([_text(bold[-1])] if bold else []) + body
            ids = []
            for full in links:
                w = A3_WAP.search(full.rsplit("/", 1)[-1])
                if w and w.group(1).upper() not in ids:
                    ids.append(w.group(1).upper())
            titles = self.titles(lines, ids)
            words = [t for t in body if not A3_META.match(t) and not re.match(r"^\W*APPLE-3-WAP-\S+", t, re.I)
                     and re.search(r"[A-Za-z]{2}", t)]
            what = re.sub(r"^DESCRIPTION\s*:\s*", "", re.sub(r"\s+", " ", " ".join(w.lstrip(" -:") for w in words)), flags=re.I)
            for full in links:
                fname = urllib.parse.unquote(full.rsplit("/", 1)[-1])
                stem = os.path.splitext(fname)[0]
                w = A3_WAP.search(stem)
                did = w.group(1).upper() if w else stem
                ms = A3_SIDE.search(stem)
                side = " (side %d%s)" % (ord(ms.group(1).lower()) - 96, ", " + ms.group(2) if ms.group(2) else "") if ms else ""
                title = titles.get(did, "")
                items.append({"n": (title or did) + side, "file": fname, "f": cat, "c": cat,
                              "s": 0, "m": "iii", "url": full, "page": url, "id": did,
                              "what": ((did + " · ") if title else "") + what[:200]})
        return items

    def walk(self):
        self.job.update(current="apple3.html", dirs=1)
        cats = self.categories()
        if not cats:
            raise ValueError("aucune catégorie dans apple3.html / no category found in apple3.html")
        items, seen = [], set()
        for n, (name, url) in enumerate(cats):
            self.job.update(current=name, dirs=self.job["dirs"] + 1, todo=len(cats) - n - 1)
            try:
                for it in self.page(url, name):
                    if it["url"] not in seen:
                        seen.add(it["url"])
                        items.append(it)
            except Exception as e:
                self.job["error"] = "%s: %s" % (name, e)
            self.job["files"] = len(items)
            time.sleep(asimov.PAUSE)
        return items

    def fit(self, it):
        return "maybe"           # .dsk: CoED turns a DOS-order SOS image into a .po


W2GS_S = W2GS()
A2DOC_S = A2Doc()
A3_S = Apple3()
ALL = (W2GS_S, A2DOC_S, A3_S)


def init(coed_module, data_dir):
    global C
    C = coed_module
    for s in ALL:
        s.init(data_dir)


def loop():
    time.sleep(600)
    while True:
        for s in ALL:
            if s.due() and not asimov.JOB.get("on"):
                s.start()
                while s.job["on"]:
                    time.sleep(30)
        time.sleep(3600)


def w2gs_for(rel, src_url, name_key):
    """The What is the 2gs? entry of a disk: by where it came from, else by name."""
    items = W2GS_S.cat.get("items") or []
    if src_url:
        for it in items:
            if it["url"] == src_url:
                return it
    if len(name_key) >= 4:
        import covers
        for it in items:
            if covers.norm(it["n"]) == name_key:
                return it
    return None


def a2doc_for(name_key):
    if len(name_key) < 4:
        return []
    import covers
    out = []
    for it in A2DOC_S.cat.get("items") or []:
        if it.get("doc") and name_key in covers.norm(it["n"]):
            out.append({"name": it["n"], "folder": "Doc Project · " + it["f"], "size": 0, "url": A2DOC_S.url(it)})
            if len(out) >= 6:
                break
    return out

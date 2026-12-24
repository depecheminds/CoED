# -*- coding: utf-8 -*-
"""CoED on the Apple IIGS, in Super Hi-Res with the mouse (1.22).

COEDGS.SYSTEM (sources in gs/) is a small graphics terminal for the IIGS.
It asks for /gs/... on the ACIM port, through the CoGS card, and draws what
comes back: one drawing order per line, "kind|fields", described at the top
of gs/gs.c. Every screen is laid out here, so new screens come with a new
CoED and the disk stays the same.

Pages: home with the disk of the day, library with a preview of the picked
disk, folders, favorites, "À JOUER", newest, most played, search, a disk's
sheet, the boot, and real floppies (realdisk.py). The pictures are the box covers CoED already keeps for
the web console, else the title screen found on the disk itself, else a
drawing of a disk. They are cut to size here, with one palette of nine
colors every few lines, because the 65816 has better things to do.

Accounts, tokens and codes are those of COED.SYSTEM (coed/a2.py), and so is
the rule that only private (LAN) addresses are answered.

The disk. floppy() makes COEDGS.po, 800 KB: ProDOS 8, COEDGS.SYSTEM, and
COED.CFG with the NAS address. CoED keeps a copy, "CoED IIGS.po", in the
library root.
"""
import hashlib
import json
import os
import struct
import threading
import time
import unicodedata

import a2
import bulletin
import compil
import prodos
import realdisk

C = None             # the coed module
X = None             # extras
M = None             # more
STATE_PATH = None
STATE = {}
CACHE = None         # cut pictures
LOCK = threading.Lock()
LOOKING = set()      # disks whose cover is being looked for
LIB_NAME = "CoED IIGS.po"
PAGE_MAX = 5900      # what the program can hold is 6000
PER_PAGE = 14
PIC_REV = 1          # raise it when the cut pictures change

# the program's colors (base_pal in gs/gs.c)
BLACK, WHITE, DESK, DESK2, GREY, PALE, GOLD = range(7)
GREEN, ORANGE, RED, PURPLE, BLUE, LIGHT, CHIP = range(7, 14)
FIXED = [0x000, 0xFFF, 0x56C, 0x45B, 0x777, 0xFFD, 0xFB0]
STAR, LEFT, RIGHT, DOT, CHECK = "\x01", "\x02", "\x03", "\x04", "\x05"


def init(coed_module, extras_module, more_module, data_dir):
    global C, X, M, STATE_PATH, STATE, CACHE
    C, X, M = coed_module, extras_module, more_module
    STATE_PATH = os.path.join(data_dir, "gs.json")
    CACHE = os.path.join(data_dir, "gs")
    os.makedirs(CACHE, exist_ok=True)
    try:
        with open(STATE_PATH) as f:
            STATE = json.load(f)
    except (OSError, ValueError):
        STATE = {}


def _save():
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(STATE, f)
    os.replace(tmp, STATE_PATH)


# ------------------------------------------------------------ text

def latin(s, n=53):
    """Text for the program's font: ISO 8859-1, accents kept."""
    s = str(s or "")
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("…", "..."),
                 ("œ", "oe"), ("Œ", "OE"), ("|", "/")):
        s = s.replace(a, b)
    out = []
    for c in unicodedata.normalize("NFC", s):
        if ord(c) < 7 or 32 <= ord(c) < 127 or 160 <= ord(c) < 256:
            out.append(c)
        else:
            out.append("".join(d for d in unicodedata.normalize("NFKD", c) if 32 <= ord(d) < 127))
    return "".join(out)[:n]


def wrap(s, n, most):
    out, cur = [], ""
    for w in latin(s, 4000).split():
        while len(w) > n:
            if cur:
                out.append(cur)
                cur = ""
            out.append(w[:n])
            w = w[n:]
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        out.append(cur)
    if len(out) > most:
        out = out[:most]
        out[-1] = out[-1][:n - 3] + "..."
    return out


# ------------------------------------------------------------ a page

class Page(object):
    def __init__(self, lang):
        self.fr = lang != "en"
        self.lines = ["COEDG1"]
        self.fd = False                      # the program writes real floppies

    def T(self, fr, en):
        return fr if self.fr else en

    def add(self, kind, *f):
        self.lines.append(kind + "|" + "|".join(str(x) for x in f))
        return self

    def box(self, x, y, w, h, c, c2=None):
        """c is a color, or a pair (left pixel * 16 + right one) with c2 for the odd lines."""
        if c2 is None:
            c = c2 = c * 17
        return self.add("B", x, y, w, h, c, c2)

    def frame(self, x, y, w, h, c=BLACK):
        return self.add("O", x, y, w, h, c)

    def text(self, x, y, s, c=BLACK, n=53):
        return self.add("T", x, y, c, latin(s, min(n, (318 - x) // 6)))

    def big(self, x, y, s, c=BLACK, n=26):
        return self.add("X", x, y, c, latin(s, min(n, (318 - x) // 12)))

    def item(self, x, y, w, h, style, label, target, preview=""):
        return self.add("I", x, y, w, h, style, latin(label, w // 6), target, preview)

    def row(self, x, y, w, label, target, preview="", first=False):
        return self.item(x, y, w, 10, 16 if first else 0, label, target, preview)

    def button(self, x, y, w, label, target, default=False, first=False):
        return self.item(x, y, w, 14, (2 if default else 1) + (16 if first else 0), label, target)

    def ask(self, x, y, w, h, style, label, target, prompt, hide=False):
        return self.add("Q" if hide else "P", x, y, w, h, style, latin(label, w // 6), target, latin(prompt, 38))

    def pic(self, x, y, target):
        return self.add("C", x, y, target)

    def key(self, c, target):
        return self.add("K", c, target)

    def foot(self, s):
        return self.add("F", latin(s))

    def msg(self, s):
        return self.add("M", latin(s, 52))

    def desktop(self, tab="", menu=True):
        self.box(0, 13, 320, 175, DESK * 17, DESK2 * 16 + DESK)
        self.box(0, 0, 320, 12, WHITE)
        self.box(0, 12, 320, 1, BLACK)
        self.add("G", 4, 2, 1)
        if not menu:
            return self
        x = 48
        for k, fr, en, target in (("home", "Accueil", "Home", "/gs/"), ("all", "Disques", "Disks", "/gs/list?k=all"),
                                  ("fav", "Favoris", "Favorites", "/gs/list?k=fav"),
                                  ("next", "À jouer", "Play next", "/gs/list?k=next"), ("q", "Chercher", "Search", None)):
            lab = self.T(fr, en)
            w = 6 * len(lab) + 10
            if k == tab:
                self.box(x + 4, 10, w - 8, 2, ORANGE)
            if target:
                self.item(x, 0, w, 10, 3, lab, target)
            else:
                self.ask(x, 0, w, 10, 3, lab, "/gs/list?k=q&q=", self.T("Chercher un disque", "Search for a disk"))
            x += w + 2
        self.key("R" if self.fr else "/", "/gs/find")
        return self

    def window(self, x, y, w, h, title):
        """A window in the brand's IIGS look: hard shadow, striped title bar."""
        self.box(x + 4, y + 4, w, h, BLACK)
        self.box(x, y, w, h, WHITE)
        self.frame(x, y, w, h)
        for k in (3, 5, 7, 9):
            self.box(x + 4, y + k, w - 8, 1, BLACK)
        self.box(x, y + 12, w, 1, BLACK)
        t = latin(title, (w - 40) // 6)
        tw = len(t) * 6 + 10
        tx = (x + (w - tw) // 2) & ~1
        self.box(tx, y + 1, tw, 11, WHITE)
        self.text(tx + 6, y + 3, t)
        return self

    def body(self):
        out, n = [], 0
        for l in self.lines:
            b = l.encode("latin-1", "replace") + b"\n"
            if n + len(b) > PAGE_MAX:
                break
            out.append(b)
            n += len(b)
        return b"".join(out)


# ------------------------------------------------------------ the library

def _ours(i):
    return i.rel_path() in (LIB_NAME, a2.LIB_NAME)


def _list(k, q, user):
    return [i for i in a2._list(k, q, user, "gs") if not _ours(i)]


def _isfav(i, user):
    return (user or "*") in X.META.get(i.rel_path(), {}).get("fav", [])


def _k(i):
    return a2._key(i.rel_path())


def _machine(p, i):
    return {"gs": p.T("IIGS seulement", "IIGS only"), "8e": p.T("//e et IIGS", "//e and IIGS"),
            "8": p.T("Tout Apple II", "Any Apple II"), "iii": "Apple ///"}.get(
                X.machine(i.path), p.T("Données", "Data disk"))


def _size(p, i):
    kb = (i.bytes + 1023) // 1024
    if kb >= 2048:
        return ("%.1f " % (kb / 1024.0)) + p.T("Mo", "MB")
    return "%d %s" % (kb, p.T("Ko", "KB"))


def _plays(p, i):
    n = X.META.get(i.rel_path(), {}).get("plays", 0)
    return p.T("jamais lancé", "never started") if not n else p.T("lancé %d fois" % n, "started %d time%s" % (n, "s" if n > 1 else ""))


def _facts(p, i, n):
    """The lines that describe a disk, n characters wide."""
    inf = M.info(i.rel_path())
    y, pub = inf.get("year") or "", inf.get("pub") or ""
    who = [(y + " " + pub).strip()] if len(y) + 1 + len(pub) <= n else [pub, y]
    out = who + [
        inf.get("genre") if p.fr else inf.get("genre_en"), _machine(p, i), _size(p, i), _plays(p, i)]
    return [latin(x, n) for x in out if x]


# ------------------------------------------------------------ pages

def page_home(p, user):
    imgs = [i for i in a2._images() if a2._fits(i, "gs") and not _ours(i)]
    p.desktop("home")
    hello = p.T("Bonjour %s" % user, "Hello %s" % user) if user else p.T("Bonjour", "Hello")
    p.window(8, 20, 304, 160, " - ".join(x for x in (hello, bulletin.now_line(p.fr, "°")) if x))
    p.text(16, 38, p.T("Disque du jour", "Disk of the day"), PURPLE)
    d = M.daily()
    i = d and d.get("rel") and next((x for x in imgs if x.rel_path() == d["rel"]), None)
    first = True
    if i:
        k = _k(i)
        p.frame(15, 48, 130, 82)
        p.box(16, 49, 128, 80, LIGHT)
        p.pic(16, 49, "/gs/pic?s=m&i=" + k)
        for n, l in enumerate(wrap(i.display, 22, 2)):
            p.text(16, 133 + 9 * n, l)
        p.button(18, 158, 58, p.T("Fiche", "Sheet"), "/gs/disk?i=" + k, default=True, first=True)
        p.button(86, 158, 60, p.T("Un autre", "Another"), "=/gs/daily?n=1")
        first = False
    elif d:
        p.text(16, 52, p.T("À découvrir :", "To discover:"), GREY)
        for n, l in enumerate(wrap(d.get("name", ""), 22, 2)):
            p.text(16, 64 + 10 * n, l)
        for n, l in enumerate(wrap(p.T("Pas encore sur le NAS : importez-le depuis la console web.",
                                       "Not on the NAS yet: import it from the web console."), 22, 5)):
            p.text(16, 90 + 9 * n, l, GREY)
        p.button(86, 158, 60, p.T("Un autre", "Another"), "=/gs/daily?n=1")
    else:
        for n, l in enumerate(wrap(p.T("Pas encore de disque qui démarre dans la bibliothèque.",
                                       "No disk that starts in the library yet."), 22, 5)):
            p.text(16, 52 + 9 * n, l, GREY)
    if i or d:
        p.key("A", "=/gs/daily?n=1")
    p.box(152, 36, 1, 138, GREY)
    p.text(160, 38, p.T("%d disques pour ce IIGS" % len(imgs), "%d disks for this IIGS" % len(imgs)), PURPLE)
    fav = sum(1 for x in imgs if _isfav(x, user))
    rows = [(p.T("Bibliothèque de A à Z", "Library, A to Z"), "/gs/list?k=all"),
            (p.T("Par dossier", "By folder"), "/gs/dirs"),
            (p.T("Mes favoris (%d)" % fav, "My favorites (%d)" % fav), "/gs/list?k=fav"),
            (p.T("À jouer (%d)" % len(M.next_view()), "Play next (%d)" % len(M.next_view())), "/gs/list?k=next"),
            (p.T("Derniers arrivés", "Newest"), "/gs/list?k=new"),
            (p.T("Les plus joués", "Most played"), "/gs/list?k=top"),
            (p.T("Météo, actus, messages", "Weather, news, messages"), "/gs/infos"),
            (p.T("Vraies disquettes", "Real floppies"), "/gs/fd/"),
            None,
            (p.T("In English", "En français"), "=/gs/lang?l=" + (p.fr and "en" or "fr")),
            (p.T("Adresse du NAS", "NAS address"), "!host")]
    if user:
        rows.append((p.T("Se déconnecter", "Sign out"), "=/gs/logout"))
    rows.append((p.T("Quitter", "Quit"), "!quit"))
    y = 50
    for r in rows:
        if r is None:
            y += 6
            continue
        p.row(158, y, 146, r[0], r[1], first=first)
        first = False
        y += 11 if len(rows) < 13 else 10
    p.foot(p.T("Flèches ou souris, Return : ouvrir", "Arrows or mouse, Return: open"))
    return p


def page_list(p, q, user):
    k = q.get("k", "all")
    qs = q.get("q", "")
    rows = _list(k, qs, user)
    pages = max(1, (len(rows) + PER_PAGE - 1) // PER_PAGE)
    try:
        n = min(max(0, int(q.get("p") or 0)), pages - 1)
    except ValueError:
        n = 0
    title = {"fav": p.T("Mes favoris", "My favorites"), "next": p.T("À jouer", "Play next"),
             "new": p.T("Derniers arrivés", "Newest"), "top": p.T("Les plus joués", "Most played"),
             "q": p.T('Recherche "%s"' % qs, 'Search "%s"' % qs),
             "dir": "/" + next((i.folder for i in rows), "")}.get(k, p.T("Bibliothèque", "Library"))
    p.desktop(k)
    p.window(4, 16, 308, 166, title)
    if not rows:
        p.text(16, 60, {"fav": p.T("Aucun favori : touche F sur une fiche.", "No favorite yet: key F on a sheet."),
                        "next": p.T("Liste vide : ajoutez depuis une fiche.", "Empty: add from a sheet."),
                        "q": p.T("Rien trouvé.", "Nothing found.")}.get(k, p.T("Rien ici.", "Nothing here.")), GREY)
        p.button(16, 80, 70, p.T("Retour", "Back"), "!back", default=True, first=True)
        return p
    base = "/gs/list?k=%s%s&p=" % (k, "&q=" + a2.q_enc(qs) if qs else "")
    p.box(212, 29, 1, 152, BLACK)
    p.add("D", 216, 32)
    for y, i in enumerate(rows[n * PER_PAGE:(n + 1) * PER_PAGE]):
        inf = M.info(i.rel_path())
        lab = ((STAR if _isfav(i, user) else " ") + latin(i.display, 24).ljust(25) +
               latin(inf.get("year", ""), 4).ljust(5) + ("GS" if X.machine(i.path) == "gs" else ""))
        p.row(5, 30 + 10 * y, 207, lab, "/gs/disk?i=" + _k(i), "/gs/pic?s=s&i=" + _k(i), first=(y == 0))
    p.box(5, 170, 207, 1, GREY)
    p.text(82, 173, "%d / %d" % (n + 1, pages), GREY)
    p.text(142, 173, p.T("%d disques", "%d disks") % len(rows) if len(rows) > 1 else p.T("1 disque", "1 disk"), GREY, 11)
    if n > 0:
        p.item(8, 171, 30, 10, 3, " " + LEFT + " ", "=" + base + str(n - 1))
        p.key("<", "=" + base + str(n - 1)).key("P", "=" + base + str(n - 1))
    if n + 1 < pages:
        p.item(42, 171, 30, 10, 3, " " + RIGHT + " ", "=" + base + str(n + 1))
        p.key(">", "=" + base + str(n + 1)).key("S" if p.fr else "N", "=" + base + str(n + 1))
    p.foot(p.T("Return : fiche  Flèches %s %s : pages  Esc : retour" % (LEFT, RIGHT),
               "Return: sheet   Arrows %s %s: pages   Esc: back" % (LEFT, RIGHT)))
    return p


def page_dirs(p, q):
    count = {}
    for i in a2._images():
        if a2._fits(i, "gs") and not _ours(i):
            count[i.folder or ""] = count.get(i.folder or "", 0) + 1
    names = sorted(count, key=lambda s: C.covers.norm(s))
    pages = max(1, (len(names) + PER_PAGE - 1) // PER_PAGE)
    try:
        n = min(max(0, int(q.get("p") or 0)), pages - 1)
    except ValueError:
        n = 0
    p.desktop("home")
    p.window(4, 16, 308, 166, p.T("Par dossier", "By folder"))
    for y, f in enumerate(names[n * PER_PAGE:(n + 1) * PER_PAGE]):
        lab = latin("/" + f if f else p.T("/ (racine)", "/ (top)"), 42)
        p.row(5, 30 + 10 * y, 306, " " + lab.ljust(43) + "%5d" % count[f], "/gs/list?k=dir&q=" + a2._key(f), first=(y == 0))
    p.text(82, 173, "%d / %d" % (n + 1, pages), GREY)
    if n > 0:
        p.item(8, 171, 30, 10, 3, " " + LEFT + " ", "=/gs/dirs?p=%d" % (n - 1))
        p.key("<", "=/gs/dirs?p=%d" % (n - 1))
    if n + 1 < pages:
        p.item(42, 171, 30, 10, 3, " " + RIGHT + " ", "=/gs/dirs?p=%d" % (n + 1))
        p.key(">", "=/gs/dirs?p=%d" % (n + 1))
    return p


def page_disk(p, q, user, role):
    i = a2._by_key(q.get("i", ""))
    p.desktop()
    if not i:
        p.window(40, 60, 240, 60, p.T("Fiche", "Sheet"))
        p.text(50, 80, p.T("Ce disque n'est plus sur le NAS.", "That disk is no longer on the NAS."))
        p.button(50, 98, 70, p.T("Retour", "Back"), "!back", default=True, first=True)
        return p
    k = _k(i)
    rel = i.rel_path()
    p.window(4, 16, 308, 166, i.display)
    p.frame(11, 33, 162, 102)
    p.box(12, 34, 160, 100, LIGHT)
    p.pic(12, 34, "/gs/pic?s=l&i=" + k)
    y = 34
    for l in wrap(i.display, 21, 2):
        p.text(180, y, l)
        y += 9
    y += 3
    for l in _facts(p, i, 21):
        p.text(180, y, l, GREY)
        y += 9
    if i.folder:
        p.text(180, y, "/" + latin(i.folder), GREY, 21)
        y += 9
    note = X.META.get(rel, {}).get("note", "")
    fd = p.fd and realdisk.source(k)
    lines = wrap(note, 21, max(0, ((123 if fd else 140) - y - 3) // 9)) if note else []
    if lines:
        y += 3
        p.box(178, y - 2, 130, 9 * len(lines) + 3, PALE)
        for l in lines:
            p.text(180, y, l)
            y += 9
    start = False
    if not a2._fits(i, "gs"):
        why = p.T("Pas pour un IIGS : disque Apple ///.", "Not for a IIGS: an Apple /// disk.")
    elif i.bootable:
        start = True
        why = p.T("Démarrer le place dans le lecteur 1 de la carte.", "Start puts it in drive 1 of the CoGS card.")
        p.button(14, 162, 72, p.T("Démarrer", "Start"), "=/gs/boot?i=" + k, default=True, first=True)
        p.key("D" if p.fr else "S", "=/gs/boot?i=" + k)
    else:
        why = p.T("Disque de données : il ne démarre pas.", "Data disk: it does not start.")
    p.text(12, 144, why, GREY)
    if fd:                                   # it fits a floppy
        p.button(180, 125, 124, p.T("Vraie disquette", "Real floppy"), "/gs/fd/w?i=" + k)
        p.key("V" if p.fr else "R", "/gs/fd/w?i=" + k)
    fav = _isfav(i, user)
    p.button(96, 162, 64, (STAR + " " if fav else "") + p.T("Favori", "Favorite"), "=/gs/fav?i=" + k, first=not start)
    p.key("F", "=/gs/fav?i=" + k)
    if C.ROLE_RANK.get(role, 0) >= 1:
        inn = any(n["rel"] == rel for n in M.next_view())
        p.button(166, 162, 70, (CHECK + " " if inn else "") + p.T("À jouer", "Play next"), "=/gs/next?i=" + k)
        p.key("J" if p.fr else "N", "=/gs/next?i=" + k)
    pic = picture(i)[0] != "art"
    if pic:
        p.button(242, 162, 62, p.T("Image", "Picture"), "*/gs/full?i=" + k)
        p.key("I" if p.fr else "P", "*/gs/full?i=" + k)
    keys = [p.T("D : démarrer", "S: start")] if start else []
    keys += [p.T("F : favori", "F: favorite"), p.T("J : à jouer", "N: play next")]
    keys.append(p.T("I : image", "P: picture") if pic else p.T("Esc : retour", "Esc: back"))
    p.foot("  ".join(keys))
    return p


def page_find(p):
    p.desktop("q")
    p.window(40, 56, 240, 70, p.T("Chercher", "Search"))
    p.text(52, 78, p.T("Un mot du titre ou du dossier.", "A word of the title or the folder."))
    p.ask(52, 98, 90, 14, 18, p.T("Écrire", "Type"), "/gs/list?k=q&q=", p.T("Chercher un disque", "Search for a disk"))
    p.button(160, 98, 80, p.T("Retour", "Back"), "!back")
    return p


def page_login(p, q, ip):
    p.desktop(menu=False)
    p.window(40, 36, 240, 120, p.T("Connexion", "Sign in"))
    name = q.get("u", "").strip()
    if not name:
        for n, l in enumerate(wrap(p.T("Votre nom de compte CoED, puis votre code Apple II. Ce code se crée dans la "
                                       "console web, onglet Carte CoGS.",
                                       "Your CoED account name, then your Apple II code. You make that code in the "
                                       "web console, CoGS card tab."), 36, 5)):
            p.text(52, 56 + 10 * n, l)
        p.ask(52, 114, 130, 14, 18, p.T("Nom du compte", "Account name"), "/gs/login?u=", p.T("Nom du compte", "Account name"))
        p.button(196, 114, 72, p.T("Quitter", "Quit"), "!quit")
        p.item(52, 138, 90, 10, 0, p.T("In English", "En français"), "=/gs/lang?l=" + (p.fr and "en" or "fr"))
        return p
    real = next((n for n in C.ACCOUNTS.users if n.lower() == name.lower()), None)
    if "pin" in q:
        ok, why = a2.check_pin(real or name, q.get("pin", ""), ip) if real else (False, "bad")
        if ok:
            p.add("S", a2.make_token(real))
            p.add("R", "/gs/")
            return p
        p.msg(p.T("Trop d'essais : attendez 5 minutes.", "Too many tries: wait 5 minutes.") if why == "locked"
              else p.T("Nom ou code incorrect.", "Wrong name or code."))
    p.text(52, 58, p.T("Compte : ", "Account: ") + name)
    if real and not a2.has_pin(real):
        for n, l in enumerate(wrap(p.T("Ce compte n'a pas encore de code Apple II : console web, onglet Carte CoGS.",
                                       "This account has no Apple II code yet: web console, CoGS card tab."), 36, 3)):
            p.text(52, 74 + 10 * n, l, RED)
    p.ask(52, 114, 80, 14, 18, "Code", "/gs/login?u=%s&pin=" % a2.q_enc(name), p.T("Votre code Apple II", "Your Apple II code"), hide=True)
    p.button(146, 114, 104, p.T("Autre compte", "Other account"), "=/gs/login")
    return p


# ------------------------------------------------------------ pictures

def _rgb(shr):
    """A 32 KB Super Hi-Res screen -> a 320 x 200 RGB picture."""
    import numpy as np
    from PIL import Image
    a = np.frombuffer(shr[:32000].ljust(32000, b"\0"), np.uint8).reshape(200, 160)
    scb = shr[32000:32200].ljust(200, b"\0")
    # 32,768 bytes: palettes after the 56 spare bytes; ACIM's 32,712 have none
    at = 32200 if len(shr) == 32712 else 32256
    pal = np.frombuffer(shr[at:at + 512].ljust(512, b"\0"), "<u2").reshape(16, 16)
    rgb = np.stack([(pal >> 8 & 15) * 17, (pal >> 4 & 15) * 17, (pal & 15) * 17], -1).astype(np.uint8)
    out = np.empty((200, 320, 3), np.uint8)
    for y in range(200):
        p = rgb[scb[y] & 15]
        if scb[y] & 0x80:                   # 640: four pixels a byte, a quarter of the palette each
            q = [p[o + (a[y] >> s & 3)].astype(np.uint16) for o, s in ((8, 6), (12, 4), (0, 2), (4, 0))]
            out[y, 0::2] = (q[0] + q[1]) // 2
            out[y, 1::2] = (q[2] + q[3]) // 2
        else:
            out[y, 0::2] = p[a[y] >> 4]
            out[y, 1::2] = p[a[y] & 15]
    return Image.fromarray(out)


def _hgr(data):
    """A Hi-Res page -> RGB, each lone pixel in its color."""
    import numpy as np
    from PIL import Image
    data = data.ljust(8192, b"\0")
    out = np.zeros((192, 280, 3), np.uint8)
    cols = {(0, 0): (221, 34, 221), (1, 0): (17, 221, 0), (0, 1): (34, 34, 255), (1, 1): (255, 102, 0)}
    for y in range(192):
        at = (y & 7) * 1024 + (y >> 3 & 7) * 128 + (y >> 6) * 40
        row = data[at:at + 40]
        bits = [row[x // 7] >> (x % 7) & 1 for x in range(280)] + [0]
        for x in range(280):
            if bits[x]:
                white = bits[x + 1] or (x and bits[x - 1])
                out[y, x] = (255, 255, 255) if white else cols[(x & 1, row[x // 7] >> 7)]
    return Image.fromarray(out)


def _art(name):
    """No picture anywhere: a 3.5" disk wearing the six stripes."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (320, 200), (0x55, 0x66, 0xCC))
    d = ImageDraw.Draw(im)
    d.rectangle((98, 26, 230, 182), fill=(0x22, 0x33, 0x77))
    d.rectangle((90, 18, 222, 174), fill=(0xDD, 0xDD, 0xDD), outline=(0, 0, 0), width=2)
    d.rectangle((122, 20, 190, 66), fill=(0x99, 0x99, 0x99), outline=(0, 0, 0))
    d.rectangle((166, 26, 180, 60), fill=(0x33, 0x33, 0x33))
    d.rectangle((102, 86, 210, 172), fill=(255, 255, 255), outline=(0, 0, 0))
    stripes = ((0x5E, 0xBD, 0x3E), (0xFF, 0xB9, 0), (0xF7, 0x82, 0), (0xE2, 0x38, 0x38), (0x97, 0x39, 0x99), (0, 0x9C, 0xDF))
    # which stripes are long depends on the name: two disks rarely look alike
    h = hashlib.sha1(name.encode("utf-8")).digest()
    for n, c in enumerate(stripes):
        d.rectangle((108, 94 + n * 12, 140 + h[n] % 64, 100 + n * 12), fill=c)
    return im


def picture(i):
    """Where the picture of a disk comes from: ("png", path) for the one chosen
    on its card, ("cover", path), ("png", path) for one found elsewhere, ("shr",
    "hgr"..., file on the disk) or ("art", ""). Never waits for the network: a
    cover that was never looked for is looked for in the background."""
    rel = i.rel_path()
    try:
        return "png", X.shot_file(rel)
    except C.Bad:
        pass
    c = C.covers.cached(rel)
    if c:
        return "cover", c
    c = C.pictures.cached(rel)
    if c:
        return "png", c
    st = C.covers.STATE.get(rel) or {}
    if rel not in LOOKING and not (st.get("none") and C.pictures.STATE.get(rel)):
        LOOKING.add(rel)
        threading.Thread(target=_look, args=(i.path, rel), daemon=True).start()
    try:
        t = X.find_title(i.path, rel)
    except Exception:
        t = None
    return (t["kind"], t["file"]) if t else ("art", "")


def _look(path, rel):
    try:
        C.pictures.look(rel, path, C._disk_names(path, rel))
    except Exception:
        pass                                  # no network: the title screen or the drawing will do
    finally:
        LOOKING.discard(rel)


def _source(i, kind, f):
    if kind == "cover":
        with open(f, "rb") as h:
            return _rgb(h.read())
    if kind == "png":
        return _fit(f)
    if kind != "art":
        return C.pictures.draw(kind, C.pictures.read_on_disk(i.path, f)) or _art(i.display)
    return _art(i.display)


def _fit(path):
    """A picture of any shape on a 320 x 200 screen: a tall box keeps its shape."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if 1.2 < im.width / im.height < 1.8:
        return im
    im.thumbnail((640, 400))
    out = Image.new("RGB", (640, 400))
    out.paste(im, ((640 - im.width) // 2, (400 - im.height) // 2))
    return out


def _rgb12(c):
    return ((c >> 8 & 15) * 17, (c >> 4 & 15) * 17, (c & 15) * 17)


def cut(im, w, h):
    """im at w x h, in bands of a few lines, each with its own palette: the
    seven fixed colors of the program and nine for the picture.
    -> (palettes, palette number of each line, pixels)."""
    from PIL import Image
    im = im.convert("RGB").resize((w, h), Image.LANCZOS)
    bands = min(14, max(1, h // 6))
    pals, scb, pix = [], [], []
    for b in range(bands):
        y0, y1 = h * b // bands, h * (b + 1) // bands
        part = im.crop((0, y0, w, y1))
        # colors from a slightly taller slice, so that neighbours agree
        q = im.crop((0, max(0, y0 - 3), w, min(h, y1 + 3))).quantize(9, method=Image.MEDIANCUT, dither=Image.Dither.NONE)
        raw = (q.getpalette() or [])[:27]
        nine = [raw[n:n + 3] for n in range(0, len(raw), 3)]
        nine = [((r + 8) // 17 << 8) | ((g + 8) // 17 << 4) | ((bl + 8) // 17) for r, g, bl in nine]
        pal = (FIXED + nine + [0] * 9)[:16]
        ref = Image.new("P", (1, 1))
        flat = [v for c in pal for v in _rgb12(c)]
        ref.putpalette(flat + flat[:3] * 240)
        idx = part.quantize(palette=ref, dither=Image.Dither.FLOYDSTEINBERG).tobytes()
        idx = bytes(v if v < 16 else 0 for v in idx)
        pals.append(pal)
        scb += [b + 1] * (y1 - y0)
        pix.append(bytes(idx[n] << 4 | idx[n + 1] for n in range(0, len(idx), 2)))
    return pals, scb, b"".join(pix)


SIZES = {"s": (92, 58), "m": (128, 80), "l": (160, 100)}


def small(p, i, size):
    """The picture of a disk for a page; the preview also carries its lines."""
    w, h = SIZES[size]
    lines, titles = [], 0
    if size == "s":
        lines = wrap(i.display, 15, 3)
        titles = len(lines)
        lines += _facts(p, i, 15)
        if not i.bootable:
            lines.append(p.T("ne démarre pas", "does not start"))
    kind, f = picture(i)
    stamp = "%s|%s|%s|%d|%d" % (i.rel_path(), kind, f, os.path.getmtime(f if kind in ("cover", "png") else i.path), PIC_REV)
    path = os.path.join(CACHE, "%s-%s.bin" % (hashlib.sha1(stamp.encode("utf-8")).hexdigest()[:20], size))
    try:
        with open(path, "rb") as g:
            data = g.read()
    except OSError:
        try:
            im = _source(i, kind, f)
        except ImportError:
            raise
        except Exception:
            im = _art(i.display)
        pals, scb, pix = cut(im, w, h)
        data = bytes([len(pals)]) + b"".join(struct.pack("<16H", *q) for q in pals) + bytes(scb) + pix
        tmp = "%s.%d.tmp" % (path, threading.get_ident())
        with open(tmp, "wb") as g:
            g.write(data)
        os.replace(tmp, path)
    text = b"".join(bytes([len(l) | (0x80 if n < titles else 0)]) + l.encode("latin-1", "replace") for n, l in enumerate(lines))
    return b"CG" + bytes([w // 2, h, data[0], len(lines)]) + text + data[1:]


def full(i):
    """The whole screen: palettes, line controls, pixels, as the program reads them."""
    kind, f = picture(i)
    if kind == "cover":
        with open(f, "rb") as h:
            shr = h.read()
    elif kind == "shr":
        shr = C.pictures.read_on_disk(i.path, f)
    else:
        im = _source(i, kind, f)
        pals, scb, pix = cut(im, 320, 200)
        pals = (pals + [[0] * 16] * 16)[:16]
        # cut() numbers its palettes from 1
        return b"".join(struct.pack("<16H", *q) for q in pals) + bytes(s - 1 for s in scb) + pix
    at = 32200 if len(shr) == 32712 else 32256
    scb = bytes(b & 0x8F for b in shr[32000:32200])     # no interrupt, no fill mode
    return shr[at:at + 512].ljust(512, b"\0") + scb.ljust(200, b"\0") + shr[:32000]


# ------------------------------------------------------------ the request

def reply(handler):
    """True when the request was for COEDGS.SYSTEM (ACIM's port)."""
    path = handler.path.split("?")[0]
    if not path.startswith("/gs/"):
        return False
    ip = handler.client_address[0].replace("::ffff:", "")
    if not (C.cim.is_private_ipv4(ip) or ip == "::1" or ip.startswith("fe80")):
        return _send(handler, 403, b"")
    lang = "en" if (handler.headers.get("X-CoED-L") or "fr").lower().startswith("en") else "fr"
    q = a2._q(handler)
    try:
        out = answer(path, q, lang, handler, ip)
    except Exception as e:                   # an honest page beats a silent Apple
        import traceback
        traceback.print_exc()
        if path in ("/gs/pic", "/gs/full"):
            return _send(handler, 500, b"")
        p = Page(lang).desktop(menu=False)
        p.window(40, 50, 240, 90, p.T("CoED a eu un souci", "CoED had a problem"))
        for n, l in enumerate(wrap("%s: %s" % (e.__class__.__name__, e), 36, 4)):
            p.text(50, 70 + 10 * n, l)
        p.button(50, 118, 70, p.T("Accueil", "Home"), "/gs/", default=True, first=True)
        out = p
    if out is None:
        return _send(handler, 404, b"")
    if isinstance(out, bytes):
        return _send(handler, 200, out, "application/octet-stream")
    return _send(handler, 200, out.body(), "text/plain; charset=iso-8859-1")


def _send(handler, code, body, kind="text/plain"):
    handler.send_response(code)
    handler.send_header("Content-Type", kind)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    if handler.command != "HEAD" and body:
        handler.wfile.write(body)
    return True


def answer(path, q, lang, handler, ip):
    """-> a Page, bytes (a picture), or None (nothing there)."""
    p = Page(lang)
    p.fd = (handler.headers.get("X-CoED-F") or "").strip() == "1"
    user, role = None, "admin"
    if path == "/gs/lang":
        return p.add("L", "en" if q.get("l") == "en" else "fr").add("R", "/gs/")
    if C.ACCOUNTS.enabled:
        user, u = a2.from_token(handler.headers.get("X-CoED-A2") or "")
        role = u.get("role", "guest") if u else None
        if path in ("/gs/pic", "/gs/full") and not user:
            return None
        if path == "/gs/login" or not user:
            return page_login(p, q if path == "/gs/login" else {}, ip)
    i = a2._by_key(q["i"]) if q.get("i") else None
    if path in ("/gs/pic", "/gs/full"):
        if not i:
            return None
        return full(i) if path == "/gs/full" else small(p, i, q.get("s") if q.get("s") in SIZES else "s")
    if path == "/gs/logout":
        return p.add("S", "").add("R", "/gs/")
    if path == "/gs/":
        return page_home(p, user)
    if path == "/gs/list":
        return page_list(p, q, user)
    if path == "/gs/dirs":
        return page_dirs(p, q)
    if path == "/gs/find":
        return page_find(p)
    if path == "/gs/daily":
        M.daily_next()
        return p.add("R", "/gs/")
    if path.startswith("/gs/fd/"):
        home = C.ACCOUNTS.users[user].get("home") or "" if user else ""
        return realdisk.gs_page(p, path, q, user, role, home)
    if path in bulletin.GS_PATHS:
        return bulletin.gs_page(p, path, q, user, role)
    if path in ("/gs/fav", "/gs/next", "/gs/boot") and i:
        # done, then the sheet again: "R" takes this address out of the history
        rel = i.rel_path()
        if path == "/gs/fav":
            p.msg(p.T("Ajouté aux favoris.", "Added to favorites.") if X.toggle_fav(rel, user)
                  else p.T("Retiré des favoris.", "Removed from favorites."))
        elif path == "/gs/next" and C.ROLE_RANK.get(role, 0) >= 1:
            if any(n["rel"] == rel for n in M.next_view()):
                M.next_remove(rel)
                p.msg(p.T("Retiré de la liste À jouer.", "Removed from Play next."))
            else:
                M.next_add(rel, user)
                p.msg(p.T("Ajouté à la liste À jouer.", "Added to Play next."))
        elif path == "/gs/boot":
            C.lib().log("CoED: the IIGS boots %s (%s)" % (rel, user or "-"))
            # the sheet comes back only if the card refuses the disk
            p.add("Z", handler.base_url() + C.cim.encode_path(rel))
        return p.add("R", "/gs/disk?i=" + q["i"])
    return page_disk(p, q, user, role)


# ------------------------------------------------------------ the disk

def program():
    """COEDGS.SYSTEM without cc65's AppleSingle header."""
    import base64
    import gsbin
    data = base64.b64decode("".join(gsbin.DATA))
    if data[:4] == b"\x00\x05\x16\x00":
        for k in range(struct.unpack(">H", data[24:26])[0]):
            eid, off, ln = struct.unpack(">III", data[26 + 12 * k:38 + 12 * k])
            if eid == 1:
                return data[off:off + ln]
    return data


def floppy(host=None, cfg=None):
    """COEDGS.po: 800 KB, bootable. -> bytes. Raises ProdosError."""
    donor = a2._donor()
    if not donor:
        raise prodos.ProdosError("no prodos")
    im = compil.Image("COED.GS", 1600)
    with prodos.Volume(donor) as bv:
        im.put(0, bv.block(0))
        im.put(1, bv.block(1))
        root = {compil.ent_name(r).upper(): r for r in compil.raw_entries(bv, 2)}
        r = root.get("PRODOS")
        im.root_add(r, *im.copy_file(bv, r))
    im.root_add(a2._file_raw("COEDGS.SYSTEM", 0xFF, 0x2000, 0x21), *im.fork(program()))
    cfg = cfg or ("HOST=%s\r" % (host or a2.host_guess())).encode("ascii")
    im.root_add(a2._file_raw("COED.CFG", 0x04, 0), *im.fork(cfg))
    return bytes(im.img)


def _old_cfg(path, host):
    """The settings the IIGS saved on the library copy (its token, the
    language), with today's NAS address."""
    try:
        with prodos.Volume(path) as v:
            old = bytes(v.read_file("/COED.CFG")[1]).decode("latin-1")
    except Exception:
        return None
    keep = [l for l in old.split("\r") if l and not l.startswith("HOST=")]
    return ("\r".join(["HOST=" + host] + keep) + "\r").encode("latin-1")


def keep_in_library():
    """One copy in the library root, so the card's menu can start it. Made
    once, made again when the program or the NAS address changes (the saved
    sign-in stays), never made again if you delete it."""
    L = C.lib()
    if not L:
        return
    path = os.path.join(L.root, LIB_NAME)
    sha = hashlib.sha256(program()).hexdigest()[:16]
    host = a2.host_guess()
    there = os.path.exists(path)
    if STATE.get("made") and not there:
        return
    if there and STATE.get("sha") == sha and STATE.get("host") == host:
        return
    if there and not STATE.get("made"):
        return                               # a disk of yours has that name
    try:
        data = floppy(host, _old_cfg(path, host) if there else None)
    except prodos.ProdosError:
        return                               # no ProDOS yet: next time
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)
    try:
        C.own(path)
    except Exception:
        pass
    with LOCK:
        STATE.update({"made": time.time(), "sha": sha, "host": host})
        _save()
    C.rescan("Apple IIGS disk")


def loop():
    time.sleep(45)
    while True:
        try:
            keep_in_library()
            _tidy()
        except Exception:
            import traceback
            traceback.print_exc()
        time.sleep(600)


def _tidy():
    """The cut pictures: at most 2000 files, the oldest go first."""
    fs = [os.path.join(CACHE, f) for f in os.listdir(CACHE)]
    if len(fs) > 2000:
        fs.sort(key=os.path.getmtime)
        for f in fs[:len(fs) - 1500]:
            os.remove(f)


def view():
    L = C.lib()
    return {"file": LIB_NAME, "in_library": bool(L) and os.path.exists(os.path.join(L.root, LIB_NAME))}

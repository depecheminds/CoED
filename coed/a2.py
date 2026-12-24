# -*- coding: utf-8 -*-
"""CoED on the Apple II itself: the pages of COED.SYSTEM (1.18).

COED.SYSTEM (sources in a2/) is a small screen terminal for the Apple II.
It asks for /a2/... on the ACIM port, through the CoGS card, and shows
what comes back: a few lines of plain ASCII, one per line, "kind|fields"
(the format is described at the top of a2/coed.c). Every page is made
here, so the menus, the lists and the game sheets grow with CoED without
a new floppy.

Pages: home menu, library A-Z, folders, favorites, "A JOUER", newest,
most played, search, the disk of the day, a game sheet, the boot, and real floppies
(realdisk.py).

Who is asking. With no CoED account the pages are open, on the LAN only,
like the console. With accounts, each person makes a 4-digit Apple II code
in the console (Card tab); the Apple asks for the name and the code once,
gets a short token and keeps it in COED.CFG on its floppy. Only private
(LAN) addresses are answered: the card is always on the LAN.

The floppy. a2_floppy() makes COED.po, 140 KB: ProDOS 2.4 taken from a
disk of the library (as the compilations do), COED.SYSTEM, and COED.CFG
with the NAS address. CoED keeps one copy in the library, "CoED Apple II.po",
so the card's own menu can start it, and the console offers the download
to write a real floppy.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import sys
import threading
import time
import unicodedata
import urllib.parse

import bulletin
import compil
import prodos
import realdisk

C = None             # the coed module
X = None             # extras
M = None             # more
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = None
STATE = {}
LOCK = threading.Lock()
FAILS = {}           # ip -> [count, first]
PER_PAGE = 14
LIB_NAME = "CoED Apple II.po"
W = 38               # text width on the Apple screen


def init(coed_module, extras_module, more_module, data_dir):
    global C, X, M, STATE_PATH, STATE
    C, X, M = coed_module, extras_module, more_module
    STATE_PATH = os.path.join(data_dir, "a2.json")
    realdisk.init(sys.modules[__name__], C, X, data_dir)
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

ACCENTS = "àçéèù"     # the lowercase letters a French Apple character set has


def ascii(s, n=W):
    """Plain ASCII for the Apple screen, '|' replaced. Keeps the five
    accented letters in ACCENTS; Page.body() sends them as Latin-1 bytes
    to a floppy that says it understands them (X-CoED-X) and drops the
    accent for any other client."""
    s = unicodedata.normalize("NFC", str(s or ""))
    for a, b in (("’", "'"), ("–", "-"), ("—", "-"), ("…", "..."), ("œ", "oe"), ("Œ", "OE"), ("€", "EUR"),
                 ("« ", '"'), (" »", '"'), ("«", '"'), ("»", '"'), ("“", '"'), ("”", '"')):
        s = s.replace(a, b)
    s = "".join(c if c in ACCENTS else unicodedata.normalize("NFKD", c) for c in s)
    s = "".join(c for c in s if 32 <= ord(c) < 127 or c in ACCENTS).replace("|", "/")
    # A French (or other national) character set swaps these: on a French
    # Apple IIc "]" shows as a section sign, "[" as a degree sign, "{" as
    # e-acute... Keep the pages to characters every set agrees on.
    s = s.replace("][", "II").translate(_NATIONAL)
    return s[:n]


_PLAIN = str.maketrans("àçéèù", "aceeu")
_NATIONAL = str.maketrans({"[": "(", "]": ")", "{": "(", "}": ")", "\\": "/",
                           "@": "a", "`": "'", "~": "-", "#": "No."})


def wrap(s, n=W, most=6):
    out, cur = [], ""
    for w in ascii(s, 4000).split():
        while len(w) > n:
            if cur:
                out.append(cur)
                cur = ""
            out.append(w[:n])
            w = w[n:]
        if len(cur) + len(w) + (1 if cur else 0) > n:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        out.append(cur)
    return out[:most]


class Page(object):
    def __init__(self, lang, title="", width=40):
        self.fr = lang != "en"
        self.w = 72 if width == 80 else W           # text width inside the window
        self.cols = width
        self.lines = ["COED1"]
        self.lat = False        # client shows ACCENTS (Latin-1 bytes)
        self.acc = False        # its French accents setting is on
        self.demo = False
        self.fd = False         # client can write and read real floppies
        if title:
            self.h(title)

    def T(self, fr, en=None):
        return fr if self.fr or en is None else en

    def add(self, kind, *fields):
        self.lines.append(kind + "|" + "|".join(fields))
        return self

    def h(self, t):
        return self.add("H", ascii(t, 30))

    def t(self, s=""):
        return self.add("T", ascii(s, self.w))

    def u(self, s):
        return self.add("U", ascii(s, self.w))

    def wrap(self, s, most=6):
        for l in wrap(s, self.w, most):
            self.t(l)

    def item(self, label, target):
        return self.add("I", ascii(label, self.w - 4), target)

    def prompt(self, label, target, hide=False):
        return self.add("Q" if hide else "P", ascii(label, 28), target)

    def key(self, c, target):
        return self.add("K", c, target)

    def foot(self, s):
        return self.add("F", ascii(s, 60))

    def msg(self, s):
        return self.add("M", ascii(" " + s, 40))

    def body(self):
        s = "\n".join(self.lines) + "\n"
        if self.lat:
            return s.encode("latin-1", "replace")
        return s.translate(_PLAIN).encode("ascii", "replace")


def q_enc(s):
    return urllib.parse.quote(str(s), safe="")


# ------------------------------------------------------------ who

def _a2_sig(name, u):
    body = "a2|%s|%d|%d" % (name, u.get("gen", 0), u.get("a2gen", 0))
    return hmac.new(C.ACCOUNTS.secret, body.encode("utf-8"), hashlib.sha256).hexdigest()[:20]


def make_token(name):
    u = C.ACCOUNTS.users[name]
    return "%s.%s" % (q_enc(name).replace("%", "~"), _a2_sig(name, u))


def from_token(tok):
    try:
        n, sig = tok.rsplit(".", 1)
        name = urllib.parse.unquote(n.replace("~", "%"))
    except ValueError:
        return None, None
    u = C.ACCOUNTS.users.get(name)
    if not u or not u.get("a2pin") or not hmac.compare_digest(_a2_sig(name, u), sig):
        return None, None
    return name, u


def set_pin(name, pin):
    """Each account's Apple II code: 4 to 8 digits, or "" to remove it."""
    pin = str(pin or "").strip()
    if pin and not re.match(r"^[0-9]{4,8}$", pin):
        raise ValueError("pin")
    A = C.ACCOUNTS
    with LOCK:
        u = A.users.get(name)
        if not u:
            raise ValueError("name")
        if pin:
            u["a2pin"] = A._hash(pin, None, 20000)
        else:
            u.pop("a2pin", None)
        u["a2gen"] = u.get("a2gen", 0) + 1          # forgets the Apple's old token
        A._save()


def has_pin(name):
    return bool((C.ACCOUNTS.users.get(name) or {}).get("a2pin"))


def check_pin(name, pin, ip):
    now = time.time()
    c = FAILS.get(ip)
    if c and c[0] >= 5 and now - c[1] < 300:
        return False, "locked"
    u = C.ACCOUNTS.users.get(name)
    ok = False
    if u and u.get("a2pin"):
        try:
            _, n, salt, _h = u["a2pin"].split("$")
            ok = hmac.compare_digest(C.ACCOUNTS._hash(pin, salt, int(n)), u["a2pin"])
        except (ValueError, KeyError):
            ok = False
    if ok:
        FAILS.pop(ip, None)
        return True, ""
    if not c or now - c[1] > 300:
        c = [0, now]
    c[0] += 1
    FAILS[ip] = c
    time.sleep(1)
    return False, "bad"


# ------------------------------------------------------------ the library

def _key(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def _images():
    L = C.lib()
    with L.lock:
        return list(L.disks.images)


def _by_key(k):
    for i in _images():
        if _key(i.rel_path()) == k:
            return i
    return None


def _fits(i, mach):
    """Can this Apple run it? mach: gs, 2ee (enhanced //e), 2e, 2p (][+)."""
    m = X.machine(i.path)
    if m == "iii":
        return False                     # SOS: for the Apple ///, not an Apple II
    if m == "gs":
        return mach == "gs"
    if m == "8e":
        return mach in ("gs", "2ee")
    return True


def _mach_label(p, m):
    return {"gs": p.T("IIGS seulement", "IIGS only"), "8e": p.T("//e enh., IIc, IIGS", "//e enh., IIc, IIGS"),
            "8": p.T("Tout Apple II", "Any Apple II"), "iii": "Apple ///"}.get(m, p.T("Disque de données", "Data disk"))


def _label(i, user, p=None):
    fav = (user or "*") in X.META.get(i.rel_path(), {}).get("fav", [])
    mach = X.machine(i.path)
    if p is not None and p.cols == 80:
        inf = M.info(i.rel_path())
        m = {"gs": "IIGS", "8e": "//e enh.", "8": "8 bits", "iii": "Apple///"}.get(mach, "")
        plays = X.META.get(i.rel_path(), {}).get("plays", 0)
        return (ascii(i.display, 34).ljust(35) + ascii(inf.get("year", ""), 4).ljust(6) +
                ascii(inf.get("pub", ""), 13).ljust(14) + m.ljust(9) + ("%3d" % plays if plays else "   ") +
                (" *" if fav else ""))
    tag = ("*" if fav else " ") + ("GS" if mach == "gs" else "  ")
    return ascii(i.display, W - 4).ljust(W - 3) + tag


# ------------------------------------------------------------ pages

def page_login(p, q, ip, user_count):
    p.h(p.T("CONNEXION", "SIGN IN"))
    name = q.get("u", "").strip()
    if not name:
        p.t()
        p.wrap(p.T("Entrez votre nom de compte CoED, puis votre code Apple II. Ce code se crée "
                   "dans la console web, onglet Carte.",
                   "Type your CoED account name, then your Apple II code. You make that code in "
                   "the web console, Card tab."), most=6)
        p.t()
        p.prompt(p.T("Nom du compte", "Account name"), "/a2/login?u=")
        p.item(p.T("Quitter", "Quit"), "!quit")
        p.foot(p.T(" Return:Ecrire  Esc:Retour", " Return:Type  Esc:Back"))
        return p
    real = next((n for n in C.ACCOUNTS.users if n.lower() == name.lower()), None)
    if "pin" in q:
        ok, why = check_pin(real or name, q.get("pin", ""), ip) if real else (False, "bad")
        if ok:
            p.add("S", make_token(real))
            p.add("R", "/a2/")
            return p
        p.msg(why == "locked" and p.T("Trop d'essais : 5 minutes.", "Too many tries: 5 minutes.")
              or p.T("Nom ou code incorrect.", "Wrong name or code."))
    p.t()
    p.t(p.T("Compte : ", "Account: ") + name)
    if real and not has_pin(real):
        p.t()
        p.wrap(p.T("Ce compte n'a pas encore de code Apple II. Créez-le dans la console web, "
                          "onglet Carte.", "This account has no Apple II code yet. Make one in the "
                          "web console, Card tab."))
    p.t()
    p.prompt(p.T("Code", "Code"), "/a2/login?u=%s&pin=" % q_enc(name), hide=True)
    p.item(p.T("Autre compte", "Another account"), "/a2/login")
    return p


def page_home(p, user, mach):
    imgs = _images()
    ok = [i for i in imgs if _fits(i, mach)]
    favs = [i for i in ok if (user or "*") in X.META.get(i.rel_path(), {}).get("fav", [])]
    nxt = [n for n in M.next_view()]
    p.h("MENU")
    hello = p.T("Bonjour %s." % user, "Hello %s." % user) if user else p.T("Bonjour.", "Hello.")
    wx = bulletin.now_line(p.fr)
    p.t(next((x for x in (hello + "  " + wx, hello + "  " + wx.rsplit(",", 1)[0]) if wx and len(x) <= p.w), hello))
    p.t(p.T("%d disques sur le NAS pour cet Apple." % len(ok), "%d disks on the NAS for this Apple." % len(ok)))
    p.t()
    p.item(p.T("Bibliothèque de A à Z", "Library, A to Z"), "/a2/list?k=all")
    p.item(p.T("Par dossier", "By folder"), "/a2/dirs")
    p.item(p.T("Mes favoris (%d)" % len(favs), "My favorites (%d)" % len(favs)), "/a2/list?k=fav")
    p.item(p.T("A jouer (%d)" % len(nxt), "Play next (%d)" % len(nxt)), "/a2/list?k=next")
    p.item(p.T("Disque du jour", "Disk of the day"), "/a2/daily")
    p.item(p.T("Météo, actus, messages", "Weather, news, messages"), "/a2/infos")
    p.prompt(p.T("Rechercher", "Search"), "/a2/list?k=q&q=")
    p.item(p.T("Derniers arrivés", "Newest"), "/a2/list?k=new")
    p.item(p.T("Les plus joués", "Most played"), "/a2/list?k=top")
    if p.fd:
        p.item(p.T("Vraies disquettes", "Real floppies"), "/a2/fd/")
    p.t()
    p.item(p.T("In English", "En francais"), "=/a2/lang?l=%s" % (p.fr and "en" or "fr"))
    if p.fr and p.lat and mach in ("2e", "2ee"):   # ][+ has no lowercase
        if p.demo:
            p.item("Accents français (oui/non)", "!acc")
        elif p.acc:
            p.item("Accents : oui (jeu français)", "!acc")
        else:
            p.item("Accents : non", "!acc")
    if p.cols == 80:
        p.item(p.T("Ecran en 40 colonnes", "40-column screen"), "!cols")
    elif p.can80:
        p.item(p.T("Ecran en 80 colonnes", "80-column screen"), "!cols")
    if user:
        p.item(p.T("Se déconnecter", "Sign out"), "=/a2/logout")
    p.item(p.T("Quitter", "Quit"), "!quit")
    room = 17 if p.cols == 80 else 19           # rows on screen: "Quit" must stay visible
    while sum(l[:2] in ("T|", "U|", "I|", "P|") for l in p.lines) > room and "T|" in p.lines:
        p.lines.remove("T|")
    if p.cols == 80:
        p.foot(p.T(" Return:Ouvrir  Esc:Retour", " Return:Open  Esc:Back"))
    else:
        p.foot(p.T(" Return:Ouvrir  Esc:Retour  (c) E.D.", " Return:Open  Esc:Back     (c) E.D."))
    return p


def _list(k, q, user, mach):
    imgs = [i for i in _images() if _fits(i, mach)]
    meta = X.META
    if k == "fav":
        rows = [i for i in imgs if (user or "*") in meta.get(i.rel_path(), {}).get("fav", [])]
    elif k == "next":
        order = {n["rel"]: n_ for n_, n in enumerate(M.next_view())}
        rows = sorted((i for i in imgs if i.rel_path() in order), key=lambda i: order[i.rel_path()])
    elif k == "new":
        def mt(i):
            try:
                return os.path.getmtime(i.path)
            except OSError:
                return 0
        rows = sorted(imgs, key=mt, reverse=True)[:60]
    elif k == "top":
        rows = sorted((i for i in imgs if meta.get(i.rel_path(), {}).get("plays")),
                      key=lambda i: -meta[i.rel_path()]["plays"])[:60]
    elif k == "q":
        words = [w for w in C.covers.norm(q).split() if w] if hasattr(C, "covers") else q.lower().split()
        rows = [i for i in imgs if all(w in C.covers.norm(i.display + " " + i.folder) for w in words)]
    elif k == "dir":
        rows = [i for i in imgs if _key(i.folder or "") == q]
    else:
        rows = imgs
    if k in ("all", "q", "dir", "fav"):
        rows = sorted(rows, key=lambda i: C.covers.norm(i.display))
    return rows


def page_list(p, q, user, mach):
    k = q.get("k", "all")
    qs = q.get("q", "")
    try:
        n = max(0, int(q.get("p") or 0))
    except ValueError:
        n = 0
    rows = _list(k, qs, user, mach)
    names = {"all": p.T("BIBLIOTHEQUE", "LIBRARY"), "fav": p.T("MES FAVORIS", "MY FAVORITES"),
             "next": p.T("A JOUER", "PLAY NEXT"), "new": p.T("DERNIERS ARRIVES", "NEWEST"),
             "top": p.T("LES PLUS JOUES", "MOST PLAYED"), "q": p.T("RECHERCHE", "SEARCH"),
             "dir": p.T("DOSSIER", "FOLDER")}
    pages = max(1, (len(rows) + PER_PAGE - 1) // PER_PAGE)
    n = min(n, pages - 1)
    p.h("%s  %d/%d" % (names.get(k, ""), n + 1, pages))
    if k == "q":
        p.t(p.T('"%s" : %d disque(s)' % (qs, len(rows)), '"%s": %d disk(s)' % (qs, len(rows))))
    elif k == "dir":
        folder = next((i.folder for i in rows), "")
        p.t("/" + (folder or p.T("(racine)", "(top)")) + "  %d" % len(rows))
    else:
        p.t(p.T("%d disque(s)" % len(rows), "%d disk(s)" % len(rows)))
    if not rows:
        p.t()
        p.t({"fav": p.T("Aucun favori : F sur une fiche.", "No favorite yet: F on a sheet."),
             "next": p.T("Liste vide : ajoutez depuis une fiche.", "Empty: add from a sheet."),
             "q": p.T("Rien trouvé.", "Nothing found.")}.get(k, p.T("Rien ici.", "Nothing here.")))
    if rows and p.cols == 80:
        p.t("   " + p.T("Titre", "Title").ljust(35) + p.T("Année", "Year").ljust(6) +
            p.T("Editeur", "Publisher").ljust(14) + "Machine".ljust(9) + p.T("Lanc.", "Plays"))
    base = "/a2/list?k=%s%s&p=" % (k, "&q=" + q_enc(qs) if qs else "")
    for i in rows[n * PER_PAGE:(n + 1) * PER_PAGE]:
        p.item(_label(i, user, p), "/a2/disk?i=" + _key(i.rel_path()))
    if n + 1 < pages:
        p.item(p.T("> Page suivante", "> Next page"), "=" + base + str(n + 1))
        p.key("N", "=" + base + str(n + 1))
    if n > 0:
        p.item(p.T("< Page précédente", "< Previous page"), "=" + base + str(n - 1))
        p.key("P", "=" + base + str(n - 1))
    p.foot(p.T(" Return:Fiche N/P:Pages Esc:Retour", " Return:Sheet N/P:Pages Esc:Back"))
    return p


def page_dirs(p, user, mach):
    imgs = [i for i in _images() if _fits(i, mach)]
    count = {}
    for i in imgs:
        count[i.folder or ""] = count.get(i.folder or "", 0) + 1
    p.h(p.T("PAR DOSSIER", "BY FOLDER"))
    p.t(p.T("%d dossier(s)" % len(count), "%d folder(s)" % len(count)))
    for f in sorted(count, key=lambda s: C.covers.norm(s))[:17]:
        lab = ascii("/" + f if f else p.T("/ (racine)", "/ (top)"), p.w - 10)
        p.item(lab.ljust(p.w - 9) + ("%4d" % count[f]), "/a2/list?k=dir&q=" + _key(f))
    if len(count) > 17:
        p.t(p.T("(+%d : voir la bibliothèque)" % (len(count) - 17), "(+%d: see the library)" % (len(count) - 17)))
    return p


def _sheet(p, i, user, mach):
    rel = i.rel_path()
    inf = M.info(rel)
    m = X.META.get(rel, {})
    mach_of = X.machine(i.path)
    p.u(i.display)
    bits = [b for b in (inf.get("year"), inf.get("pub")) if b]
    if bits:
        p.t(" - ".join(bits))
    g = inf.get("genre_en" if not p.fr else "genre")
    if g:
        p.t(p.T("Genre : ", "Genre: ") + g)
    p.t(p.T("Pour : ", "For: ") + _mach_label(p, mach_of))
    kb = (i.bytes + 1023) // 1024
    size = "%d Ko" % kb if p.fr else "%d KB" % kb
    if kb >= 2048:
        size = ("%.1f Mo" if p.fr else "%.1f MB") % (kb / 1024.0)
    plays = m.get("plays", 0)
    p.t(size + "  -  " + (p.T("jamais lancé", "never started") if not plays else
                          p.T("lancé %d fois" % plays, "started %d times" % plays)))
    if i.folder:
        p.t("/" + i.folder)
    note = m.get("note", "")
    if note:
        p.t()
        p.wrap(note, most=4)
    p.t()


def page_disk(p, q, user, mach, role):
    i = _by_key(q.get("i", ""))
    p.h(p.T("FICHE", "SHEET"))
    if not i:
        p.t(p.T("Ce disque n'est plus sur le NAS.", "That disk is no longer on the NAS."))
        return p
    k = _key(i.rel_path())
    _sheet(p, i, user, mach)
    if not _fits(i, mach):
        p.t(p.T("Ce disque demande un IIGS.", "This disk needs a IIGS.") if X.machine(i.path) == "gs"
            else p.T("Disque Apple /// (SOS) : pas pour un Apple II.", "Apple /// (SOS) disk: not for an Apple II.") if X.machine(i.path) == "iii"
            else p.T("Il faut un 65C02 (//e enhanced).", "Needs a 65C02 (enhanced //e)."))
    elif i.bootable:
        p.item(p.T("Démarrer ce disque", "Start this disk"), "/a2/boot?i=" + k)
        p.key("D" if p.fr else "S", "/a2/boot?i=" + k)
    else:
        p.t(p.T("Disque de données : pas de démarrage.", "Data disk: it does not start."))
    fav = (user or "*") in X.META.get(i.rel_path(), {}).get("fav", [])
    p.item((p.T("Favori : oui", "Favorite: yes") if fav else p.T("Favori : non", "Favorite: no")), "/a2/fav?i=" + k)
    p.key("F", "/a2/fav?i=" + k)
    if C.ROLE_RANK.get(role, 0) >= 1:
        inn = any(n["rel"] == i.rel_path() for n in M.next_view())
        p.item(p.T("Retirer de A JOUER", "Remove from PLAY NEXT") if inn else
               p.T("Ajouter à A JOUER", "Add to PLAY NEXT"), "/a2/next?i=" + k)
        p.key("J" if p.fr else "N", "/a2/next?i=" + k)
    if p.pic and has_picture(i):
        if not p.demo:
            p.item(p.T("Voir l'écran titre", "See the title screen"), "!pic/a2/pic?i=" + k)
        elif k in DEMO_PICS:
            p.item(p.T("Voir l'écran titre", "See the title screen"), "!pic=" + DEMO_PICS[k])
    if p.fd and realdisk.source(k):
        p.item(p.T("Ecrire sur une vraie disquette", "Write to a real floppy"), "/a2/fd/w?i=" + k)
    p.item(p.T("Retour", "Back"), "!back")
    p.foot(p.T(" Return:OK D:Démarrer F:Favori J:A jouer", " Return:OK S:Start F:Fav N:Play next"))
    return p


def page_daily(p, q, user, mach, role):
    if q.get("n"):
        M.daily_next()
        p.add("R", "/a2/daily")
        return p
    d = M.daily()
    p.h(p.T("DISQUE DU JOUR", "DISK OF THE DAY"))
    if not d:
        p.t(p.T("Pas encore de disque amorçable.", "No bootable disk yet."))
        return p
    if d.get("rel"):
        i = next((x for x in _images() if x.rel_path() == d["rel"]), None)
        if i:
            if d.get("fresh"):
                p.t(p.T("Jamais lancé sur la carte :", "Never started on the card:"))
            _sheet(p, i, user, mach)
            if _fits(i, mach):
                p.item(p.T("Démarrer ce disque", "Start this disk"), "/a2/boot?i=" + _key(d["rel"]))
            else:
                p.t(p.T("(pas pour cet Apple)", "(not for this Apple)"))
            p.item(p.T("Voir la fiche", "Open the sheet"), "/a2/disk?i=" + _key(d["rel"]))
    else:
        disc = d.get("disc") or {}
        p.t(p.T("A découvrir :", "To discover:"))
        p.u(d.get("name", ""))
        src = {"local": "CoGS Catalog Local", "asi": "Asimov", "bdx": "Brutal Deluxe",
               "w2gs": "What is the 2gs?"}.get(disc.get("src"), disc.get("src", ""))
        p.t(p.T("Source : ", "Source: ") + src)
        bits = [b for b in (disc.get("y"), disc.get("pub")) if b]
        if bits:
            p.t(" - ".join(bits))
        p.t()
        p.wrap(p.T("Pas encore sur le NAS : importez-le depuis la console web, puis il sera ici.",
                          "Not on the NAS yet: import it from the web console, then it will be here."))
        p.t()
    p.item(p.T("Un autre", "Another one"), "/a2/daily?n=1")
    p.key("A", "/a2/daily?n=1")
    p.item(p.T("Retour", "Back"), "!back")
    p.foot(p.T(" Return:OK  A:Un autre  Esc:Retour", " Return:OK  A:Another  Esc:Back"))
    return p


# ------------------------------------------------------------ the request

def _q(handler):
    qs = urllib.parse.urlparse(handler.path).query
    return {k: v[0] for k, v in urllib.parse.parse_qs(qs, keep_blank_values=True).items()}


def _lan(ip):
    return C.cim.is_private_ipv4(ip) or ip == "::1" or ip.startswith("fe80")


def who(handler):
    """Who sent this request: (allowed, user, role, personal folder)."""
    ip = handler.client_address[0].replace("::ffff:", "")
    if not _lan(ip):
        return False, None, None, ""
    if not C.ACCOUNTS.enabled:
        return True, None, "admin", ""
    user, u = from_token(handler.headers.get("X-CoED-A2") or "")
    return bool(user), user, u and u.get("role", "guest") or None, u and u.get("home") or ""


def reply(handler):
    """True when the request was a page for COED.SYSTEM (ACIM's port)."""
    path = handler.path.split("?")[0]
    if not path.startswith("/a2/") and path != "/a2":
        return False
    ip = handler.client_address[0].replace("::ffff:", "")
    if not _lan(ip):
        handler.send_response(403)
        handler.send_header("Content-Length", "0")
        handler.end_headers()
        return True
    lang = (handler.headers.get("X-CoED-L") or "fr").lower().startswith("en") and "en" or "fr"
    mach = (handler.headers.get("X-CoED-M") or "gs").lower()
    wid = (handler.headers.get("X-CoED-W") or "40").strip()
    q = _q(handler)
    if path == "/a2/pic":
        i = _by_key(q.get("i", ""))
        data = b""
        if i and (who(handler)[0] or not C.ACCOUNTS.enabled):
            try:
                data = hgr_of(i)
            except Exception:
                import traceback
                traceback.print_exc()
        handler.send_response(200 if data else 404)
        handler.send_header("Content-Type", "application/octet-stream")
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        if handler.command != "HEAD":
            handler.wfile.write(data)
        return True
    if path == "/a2/fd/blk":
        if who(handler)[0]:
            realdisk.raw(handler, path, q)
        else:
            handler.send_response(403)
            handler.send_header("Content-Length", "0")
            handler.end_headers()
        return True
    try:
        body = page(path, q, lang, mach, handler, ip, wid).body()
    except Exception as e:                   # an honest page beats a silent Apple
        import traceback
        traceback.print_exc()
        p = Page(lang, "ERREUR")
        p.t(p.T("CoED a eu un souci :", "CoED had a problem:"))
        p.wrap("%s: %s" % (e.__class__.__name__, e), most=4)
        p.item(p.T("Retour", "Back"), "!back")
        body = p.body()
    if len(body) > 4000:
        body = body[:body.rfind(b"\n", 0, 3990) + 1]
    handler.send_response(200)
    handler.send_header("Content-Type", "text/plain; charset=iso-8859-1")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(body)
    return True


def page(path, q, lang, mach, handler, ip, wid="40", demo=False):
    p = Page(lang, width=80 if wid == "80" else 40)
    p.can80 = "80" in wid
    x = handler.headers.get("X-CoED-X") if handler is not None else None
    p.lat = demo or x is not None
    p.acc = (x or "").strip() == "1"
    p.demo = demo
    p.fd = handler is not None and (handler.headers.get("X-CoED-F") or "").strip() == "1"
    p.pic = demo or (handler is not None and (handler.headers.get("X-CoED-P") or "").strip() == "1")
    A = C.ACCOUNTS
    user, role = None, "admin"
    if demo:
        role = "user"
    elif A.enabled:
        user, u = from_token(handler.headers.get("X-CoED-A2") or "")
        role = u and u.get("role", "guest") or None
        if path == "/a2/login" or not user:
            if path != "/a2/lang":
                return page_login(p, q, ip, len(A.users))
    if path == "/a2/lang":
        p.add("L", q.get("l") == "en" and "en" or "fr")
        p.add("R", "/a2/")
        return p
    if path == "/a2/logout":
        p.add("S", "")
        p.add("R", "/a2/")
        return p
    if path in ("/a2/", "/a2"):
        return page_home(p, user, mach)
    if path.startswith("/a2/fd/"):
        home = "" if demo or not user else A.users[user].get("home") or ""
        return realdisk.page(p, path, q, user, role, home)
    if path == "/a2/list":
        return page_list(p, q, user, mach)
    if path == "/a2/dirs":
        return page_dirs(p, user, mach)
    if path == "/a2/disk":
        return page_disk(p, q, user, mach, role)
    if path == "/a2/daily":
        return page_daily(p, q, user, mach, role)
    if path in bulletin.A2_PATHS:
        return bulletin.a2_page(p, path, q, user, role)
    if path == "/a2/fav":
        i = _by_key(q.get("i", ""))
        if i:
            on = X.toggle_fav(i.rel_path(), user)
            p.msg(on and p.T("Ajouté aux favoris.", "Added to favorites.") or
                  p.T("Retiré des favoris.", "Removed from favorites."))
        p.add("R", "/a2/disk?i=" + q.get("i", ""))
        return p
    if path == "/a2/next":
        i = _by_key(q.get("i", ""))
        if i and C.ROLE_RANK.get(role, 0) >= 1:
            rel = i.rel_path()
            if any(n["rel"] == rel for n in M.next_view()):
                M.next_remove(rel)
                p.msg(p.T("Retiré de A JOUER.", "Removed from PLAY NEXT."))
            else:
                M.next_add(rel, user)
                p.msg(p.T("Ajouté à A JOUER.", "Added to PLAY NEXT."))
        p.add("R", "/a2/disk?i=" + q.get("i", ""))
        return p
    if path == "/a2/boot":
        i = _by_key(q.get("i", ""))
        if not i:
            p.h(p.T("FICHE", "SHEET"))
            p.t(p.T("Ce disque n'est plus sur le NAS.", "That disk is no longer on the NAS."))
            return p
        if q.get("ok") != "1":
            # The CoGS SDK's rule for VOL_URL_SET: say what changes on the
            # card and wait for a yes. Unit 1 is kept in the card's flash.
            p.h(p.T("DEMARRER", "START"))
            p.u(i.display)
            p.t()
            p.wrap(p.T("La carte met ce disque dans son lecteur 1 et le garde, "
                    "comme Browse Disks, puis l'Apple II démarre dessus.",
                    "The card puts this disk in its drive 1 and keeps it there, "
                    "as Browse Disks does, then the Apple II starts from it."), most=4)
            p.t()
            p.item(p.T("Oui, démarrer", "Yes, start"), "=/a2/boot?ok=1&i=" + q.get("i", ""))
            p.item(p.T("Non, retour", "No, back"), "!back")
            return p
        url = handler.base_url() + C.cim.encode_path(i.rel_path())
        C.lib().log("CoED: Apple II boots %s (%s)" % (i.rel_path(), user or "-"))
        p.msg(p.T("Démarrage...", "Starting..."))
        p.add("B", url)
        p.add("R", "/a2/disk?i=" + q.get("i", ""))     # shown only if the card refuses
        return p
    p.h("?")
    p.t(p.T("Page inconnue : ", "Unknown page: ") + ascii(path))
    p.item(p.T("Menu", "Menu"), "/a2/")
    return p


# ------------------------------------------------------------ the demo

# Without a CoGS card (an Apple IIc, an emulator), COED.SYSTEM can open a
# demo: pages written on the floppy by this same code, from the library as
# it is when the floppy is made, so what the demo shows is what the card
# would bring. One file per language and width, DEMOF8 = French in 80
# columns, F4 = 40 with an 80-column card, F2 = 40 only (E for English):
#   COEDDEMO n
#   offset path          (n lines; offset of the page from the file start)
#   page lines, then a line "@" after each page
# Nothing that changes anything is visited: favorites, PLAY NEXT, logout
# "another disk of the day" and the boot itself (only its question) stay out.
# ------------------------------------------------------------ title screens

def has_picture(i):
    """A real picture (not the drawing CoED makes up) for this disk."""
    try:
        return C.gs.picture(i)[0] != "art"
    except Exception:
        return False


def _hgr_row(y):
    return (y & 7) << 10 | ((y >> 3) & 7) << 7 | (y >> 6) * 40


VIOLET, GREEN, BLUE, ORANGE = (255, 68, 253), (20, 245, 60), (20, 207, 253), (255, 106, 60)


def _dist(c, ref):
    return abs(c[0] - ref[0]) + abs(c[1] - ref[1]) + abs(c[2] - ref[2])


def to_hgr(im):
    """Any picture -> the 8192 bytes of a Hi-Res page. Brightness decides
    the dots (Floyd-Steinberg on the 280 x 192 grid, which is what a green
    or white monitor shows), and each group of seven dots takes the
    palette (violet/green or blue/orange) closer to the picture's colors
    there, for a color monitor."""
    from PIL import Image
    im = im.convert("RGB")
    if not 1.2 < im.width / im.height < 1.8:
        im.thumbnail((256, 192))
        box = Image.new("RGB", (256, 192))
        box.paste(im, ((256 - im.width) // 2, (192 - im.height) // 2))
        im = box
    im = im.resize((280, 192), Image.LANCZOS)
    rgb = im.tobytes()
    lum = [(r * 299 + g * 587 + b * 114) / 1000.0 for r, g, b in zip(rgb[0::3], rgb[1::3], rgb[2::3])]
    out = bytearray(8192)
    for y in range(192):
        row = y * 280
        nxt = row + 280
        base = _hgr_row(y)
        for bx in range(40):
            v, p0, p1 = 0, 0, 0
            for k in range(7):
                x = bx * 7 + k
                n = row + x
                old = lum[n]
                on = old >= 128
                if on:
                    v |= 1 << k
                err = old - (255 if on else 0)
                if x + 1 < 280:
                    lum[n + 1] += err * 7 / 16
                if y + 1 < 192:
                    if x:
                        lum[nxt + x - 1] += err * 3 / 16
                    lum[nxt + x] += err * 5 / 16
                    if x + 1 < 280:
                        lum[nxt + x + 1] += err / 16
                c = rgb[n * 3:n * 3 + 3]
                p0 += min(_dist(c, VIOLET), _dist(c, GREEN))
                p1 += min(_dist(c, BLUE), _dist(c, ORANGE))
            if p1 < p0:
                v |= 0x80
            out[base + bx] = v
    return bytes(out)


def hgr_of(i):
    """The title screen of a disk as Hi-Res bytes, kept in the cache."""
    kind, f = C.gs.picture(i)
    if kind == "art":
        return b""
    stamp = "%s|%s|%s|%d|hgr1" % (i.rel_path(), kind, f, os.path.getmtime(f if kind in ("cover", "png") else i.path))
    path = os.path.join(os.path.dirname(STATE_PATH), "hgr-%s.bin" % hashlib.sha1(stamp.encode("utf-8")).hexdigest()[:20])
    try:
        with open(path, "rb") as h:
            return h.read()
    except OSError:
        pass
    if kind == "hgr":
        data = bytes(C.pictures.read_on_disk(i.path, f)[:8192]).ljust(8192, b"\0")
    else:
        data = to_hgr(C.gs._source(i, kind, f))
    tmp = "%s.%d.tmp" % (path, threading.get_ident())
    with open(tmp, "wb") as h:
        h.write(data)
    os.replace(tmp, path)
    return data


DEMO_PICS = {}                   # disk key -> PIC1..: title screens on the demo floppy
DEMO_PIC_MAX = 3


def pack(data):
    """The demo floppy's pictures: c < $80, c + 1 bytes as they are;
    c >= $80, the next byte c - $7E times (2 to 129)."""
    out, lit, i, n = bytearray(), bytearray(), 0, len(data)
    while i < n:
        j = i
        while j < n and j - i < 129 and data[j] == data[i]:
            j += 1
        if j - i >= 3:
            while lit:
                out += bytes([len(lit[:128]) - 1]) + lit[:128]
                lit = lit[128:]
            out += bytes([j - i + 0x7E, data[i]])
            i = j
        else:
            lit.append(data[i])
            i += 1
    while lit:
        out += bytes([len(lit[:128]) - 1]) + lit[:128]
        lit = lit[128:]
    return bytes(out)


def unpack(data):
    out, i = bytearray(), 0
    while i < len(data):
        c = data[i]
        if c < 0x80:
            out += data[i + 1:i + 2 + c]
            i += 2 + c
        else:
            out += bytes([data[i + 1]]) * (c - 0x7E)
            i += 2
    return bytes(out)


def demo_pictures(room):
    """Up to DEMO_PIC_MAX title screens for the demo, favorites first, in
    `room` blocks. Sets DEMO_PICS. -> [(name, packed bytes)]."""
    DEMO_PICS.clear()
    out = []
    imgs = [i for i in _images() if _fits(i, "2ee")]
    imgs.sort(key=lambda i: (not X.META.get(i.rel_path(), {}).get("fav"), not i.bootable))
    for i in imgs:
        if len(out) >= DEMO_PIC_MAX:
            break
        if not has_picture(i):
            continue
        try:
            data = pack(hgr_of(i))
        except Exception:
            continue
        need = (len(data) + 511) // 512 + (1 if len(data) > 512 else 0)
        if need > room:
            continue
        room -= need
        name = "PIC%d" % (len(out) + 1)
        DEMO_PICS[_key(i.rel_path())] = name
        out.append((name, data))
    return out


DEMO_VARIANTS = (("F8", "fr", "80"), ("F4", "fr", "40/80"), ("F2", "fr", "40"),
                 ("E8", "en", "80"), ("E4", "en", "40/80"), ("E2", "en", "40"))
DEMO_MAX = 12000                 # bytes per file: six fit beside the program and a few pictures
DEMO_SKIP = ("/a2/fav", "/a2/next", "/a2/logout", "/a2/login", "/a2/say")


class _DemoHandler(object):
    headers = {}

    def base_url(self):
        return "http://demo/"


def _demo_targets(body):
    out = []
    for l in body.decode("ascii", "replace").split("\n"):
        f = l.split("|")
        if len(f) >= 3 and f[0] in ("I", "K"):
            t = f[2]
        elif len(f) >= 2 and f[0] == "R":
            t = f[1]
        else:
            continue
        t = t.lstrip("=")
        if t.startswith("/a2/") and not t.startswith(DEMO_SKIP) and "ok=1" not in t \
                and not t.startswith("/a2/daily?n"):
            out.append(t)
    return out


def demo_file(lang, wid, mach="2ee"):
    """One demo file. -> bytes."""
    seen, order, pages, size = set(), ["/a2/", "/a2/infos"], {}, 0
    h = _DemoHandler()
    while order:
        t = order.pop(0)
        if t in seen:
            continue
        seen.add(t)
        path, _, qs = t.partition("?")
        q = {k: v[0] for k, v in urllib.parse.parse_qs(qs, keep_blank_values=True).items()}
        try:
            body = page(path, q, lang, mach, h, "127.0.0.1", wid, demo=True).body()
        except Exception:
            continue
        if len(body) > 3900 or size + len(body) + len(t) + 12 > DEMO_MAX:
            continue
        pages[t] = body
        size += len(body) + len(t) + 12
        more = [x for x in _demo_targets(body) if x not in seen]
        if path == "/a2/infos":
            order[0:0] = more            # weather and news titles before the game sheets
        else:
            order.extend(more)
    head = "COEDDEMO %d\n" % len(pages)
    idx_len = len(head) + sum(len("%05d %s\n" % (0, t)) for t in pages)
    idx, data, off = [], [], idx_len
    for t, b in pages.items():
        idx.append("%05d %s\n" % (off, t))
        data.append(b + b"@\n")
        off += len(b) + 2
    return (head + "".join(idx)).encode("ascii") + b"".join(data)


# ------------------------------------------------------------ the floppy

# ProDOS 2.4.3 from the ProDOS-8 project's own release repository (the
# prodos8.com site), pinned to a commit and checked by SHA-256, for a
# library that has no ProDOS 2.4 disk of its own.
P243_URL = ("https://raw.githubusercontent.com/ProDOS-8/ProDOS8-Releases/"
            "a95e84426af6b61045b02f9128ea25eb51a0470a/ProDOS_2_4_3.po")
P243_SHA = "398d333cb2ab92df9f8bb2cf64b946f2567116910eb8359cf4bdee5d4194f0fa"
P243 = {"error": ""}


def _p243_path():
    return os.path.join(os.path.dirname(STATE_PATH), "ProDOS_2_4_3.po")


def fetch_prodos():
    """Download ProDOS 2.4.3 once into the CoED data folder. -> path or None."""
    p = _p243_path()
    if os.path.isfile(p):
        return p
    try:
        import urllib.request
        req = urllib.request.Request(P243_URL, headers={"User-Agent": "CoED/%s" % C.VERSION})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read(400000)
        if hashlib.sha256(data).hexdigest() != P243_SHA:
            P243["error"] = "checksum"
            return None
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
        P243["error"] = ""
        C.weblog("ProDOS 2.4.3 downloaded for the Apple II floppy")
        return p
    except Exception as e:
        P243["error"] = str(e)[:120]
        return None


def _donor(fetch=True):
    """The disk the floppy takes ProDOS from: the official ProDOS 2.4.3
    that CoED downloads once (the same bytes on every NAS), else a disk
    of the library that holds ProDOS 2.4."""
    p = _p243_path()
    if os.path.isfile(p):
        return p
    if fetch and fetch_prodos():
        return p
    best = None
    for i in _images():
        if os.path.splitext(i.path)[1].lower() not in (".po", ".2mg", ".hdv"):
            continue
        if os.path.basename(i.path) == LIB_NAME:
            continue
        info = C._inspect(i.path, i.rel_path())
        if info and info.get("prodos24"):
            k = (info.get("quit"), info["prodos24"])
            if best is None or k > best[0]:
                best = (k, i.path)
    return best[1] if best else None


def _file_raw(name, ftype, aux, access=0xC3):
    e = bytearray(compil.ENTRY)
    nm = name.upper().encode("ascii")
    e[0] = len(nm)
    e[1:1 + len(nm)] = nm
    e[0x10] = ftype
    e[0x18:0x1C] = prodos.prodos_datetime()
    e[0x1C] = 0x24                       # made by ProDOS 2.4
    e[0x1E] = access
    struct.pack_into("<H", e, 0x1F, aux)
    e[0x21:0x25] = prodos.prodos_datetime()
    return bytes(e)


def program():
    """COED.SYSTEM without cc65's AppleSingle header."""
    import base64
    import a2bin
    data = base64.b64decode("".join(a2bin.DATA))
    if data[:4] == b"\x00\x05\x16\x00":
        n = struct.unpack(">H", data[24:26])[0]
        for k in range(n):
            eid, off, ln = struct.unpack(">III", data[26 + 12 * k:38 + 12 * k])
            if eid == 1:
                return data[off:off + ln]
    return data


def host_guess():
    return "%s:%d" % (C.cim.lan_ip(), C.cim.LIB.port)


def _prodos_like_master(im, vol, raw):
    """PRODOS laid out as on the ProDOS 2.4.3 master: index block first,
    then the data blocks in order, so the boot block reads it straight
    up the disk from track 0 with no seek back. -> (storage, key, used, eof)"""
    st = raw[0] >> 4
    key = struct.unpack_from("<H", raw, 0x11)[0]
    eof = raw[0x15] | (raw[0x16] << 8) | (raw[0x17] << 16)
    data = vol._fork(st, key, eof)
    chunks = [data[i:i + 512] for i in range(0, len(data), 512)]
    if st != 2 or not 1 < len(chunks) <= 256:
        return im.copy_file(vol, raw)
    idx = im.alloc()
    ptrs = []
    for i, c in enumerate(chunks):
        if i and not any(c):
            ptrs.append(0)                   # a hole, as on the master
            continue
        n = im.alloc()
        im.put(n, c)
        ptrs.append(n)
    b = bytearray(512)
    for i, n in enumerate(ptrs):
        b[i], b[256 + i] = n & 0xFF, n >> 8
    im.put(idx, b)
    return 2, idx, sum(1 for n in ptrs if n) + 1, eof


def floppy(host=None):
    """COED.po: 280 blocks, bootable. -> bytes. Raises ProdosError."""
    donor = _donor()
    if not donor:
        raise prodos.ProdosError("no prodos")
    im = compil.Image("COED", 280)
    with prodos.Volume(donor) as bv:
        im.put(0, bv.block(0))
        im.put(1, bv.block(1))
        root = {compil.ent_name(r).upper(): r for r in compil.raw_entries(bv, 2)}
        r = root.get("PRODOS")
        im.root_add(r, *_prodos_like_master(im, bv, r))
    im.root_add(_file_raw("COED.SYSTEM", 0xFF, 0x2000, 0x21), *im.fork(program()))
    cfg = ("HOST=%s\r" % (host or host_guess())).encode("ascii")
    im.root_add(_file_raw("COED.CFG", 0x04, 0), *im.fork(cfg))
    pics = []
    try:
        pics = demo_pictures(280 - im.used() - len(DEMO_VARIANTS) * (DEMO_MAX // 512 + 2))
    except Exception:
        import traceback
        traceback.print_exc()
    for name, data in pics:
        im.root_add(_file_raw(name, 0x06, 0x2000), *im.fork(data))
    for name, lang, wid in DEMO_VARIANTS:
        try:
            im.root_add(_file_raw("DEMO" + name, 0x04, 0), *im.fork(demo_file(lang, wid)))
        except Exception:
            import traceback
            traceback.print_exc()           # no demo is better than no floppy
    return bytes(im.img)


def _bin_sha():
    try:
        return hashlib.sha256(program()).hexdigest()[:16]
    except OSError:
        return ""


def keep_in_library():
    """One copy of the floppy in the library root, so the card's menu can
    start it. Made once; remade when COED.SYSTEM changes; never remade if
    you delete it."""
    L = C.lib()
    if not L:
        return
    path = os.path.join(L.root, LIB_NAME)
    sha = _bin_sha()
    if not sha:
        return
    if STATE.get("made") and not os.path.exists(path):
        return                               # you deleted it: fine
    if os.path.exists(path) and STATE.get("sha") == sha and STATE.get("host") == host_guess():
        return
    try:
        data = floppy()
    except prodos.ProdosError:
        return                               # no ProDOS 2.4 in the library yet
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    try:
        C.own(path)
    except Exception:
        pass
    with LOCK:
        STATE.update({"made": time.time(), "sha": sha, "host": host_guess()})
        _save()
    C.rescan("Apple II floppy")


def loop():
    time.sleep(40)
    while True:
        try:
            keep_in_library()
        except Exception:
            import traceback
            traceback.print_exc()
        time.sleep(600)


def view(user):
    return {"pin": bool(user and has_pin(user)), "accounts": C.ACCOUNTS.enabled,
            "donor": bool(_donor(fetch=False)), "prodos_error": P243["error"], "file": LIB_NAME, "host": host_guess(),
            "in_library": os.path.exists(os.path.join(C.lib().root, LIB_NAME)) if C.lib() else False}

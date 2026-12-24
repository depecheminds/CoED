# -*- coding: utf-8 -*-
"""Real floppies, from the Apple II (1.26) and the IIGS (1.29): the NAS side
of a2/disk.c and gs/floppy.c.

COED.SYSTEM writes a disk of the library to a real floppy, or reads a real
floppy and sends it here, through the CoGS card. This module makes its
pages (/a2/fd/...), hands out blocks and takes them in:

  /a2/fd/             the menu
  /a2/fd/list         disks that fit a floppy: 140 KB (5.25") or 800 KB
                      (3.5"), ProDOS images and DOS 3.3 .dsk files, which
                      the card cannot start but a real drive can
  /a2/fd/w?i=         "W|key|blocks|name": the Apple writes that disk
  /a2/fd/blk?i=&b=    up to 56 blocks from block b, in ProDOS order; after
                      every 8 blocks (and the last) two checksum bytes
  /a2/fd/wd           how the writing ended
  /a2/fd/a?n=         "A|id|name": the Apple reads a floppy
  POST /a2/fd/up      ?i=id&t=blocks&b=first&c=checksum&x=unread: one or
                      two blocks; 200, or 422 when damaged on the way
  /a2/fd/ad           the end: the floppy joins the library, in the
                      Disquettes folder

A card command holds 2048 bytes in all, hence two blocks at a time.
Only a program that says it can (X-CoED-F) is shown these pages.

The IIGS has the same pages in Super Hi-Res under /gs/fd/ (gs_page). Its
blocks go through /a2/fd/blk and /a2/fd/up like the others.
"""
import os
import re
import secrets
import threading
import time

import prodos

A = None             # the a2 module
C = None             # the coed module
X = None             # extras
LOCK = threading.Lock()
UP = {}              # id -> an archive being received
UP_MAX = 6
UP_AGE = 6 * 3600
FOLDER = "Disquettes"
SIZES = (280, 1600)
HELD = 56            # 28 KB: a card keeps at most 32 KB of an answer
DIR = None
GREY, RED, PURPLE = 4, 9, 10              # colors of gs.py


def init(a2_module, coed_module, extras_module, data_dir):
    global A, C, X, DIR
    A, C, X = a2_module, coed_module, extras_module
    DIR = os.path.join(data_dir, "a2-floppies")
    try:                                 # leftovers of a stopped CoED
        for f in os.listdir(DIR):
            if f.endswith(".part"):
                os.remove(os.path.join(DIR, f))
    except OSError:
        pass


def checksum(data):
    """a += byte, b += a + carry: what a2/drive.s keeps. -> (a, b)"""
    a = b = 0
    for c in data:
        a += c
        b = (b + (a & 0xFF) + (a >> 8)) & 0xFF
        a &= 0xFF
    return a, b


# ------------------------------------------------------------ to a floppy

class Src(object):
    """A disk of the library that fits a floppy."""
    def __init__(self, path, rel, name, blocks, kind):
        self.path, self.rel, self.name, self.blocks, self.kind = path, rel, name, blocks, kind


def _2mg(path):
    """(offset, blocks, format) of a 2IMG file, or None."""
    with open(path, "rb") as f:
        h = f.read(64)
    if len(h) < 64 or h[:4] != b"2IMG":
        return None
    le = lambda o: int.from_bytes(h[o:o + 4], "little")
    size = os.path.getsize(path)
    off = le(0x18) if 64 <= le(0x18) < size else 64
    n = le(0x1C) or size - off
    return off, min(n, size - off) // 512, le(0x0C)


def sources():
    out = []
    for i in A._images():
        blocks = i.blocks
        if i.path.lower().endswith(".2mg"):
            try:
                m = _2mg(i.path)
            except OSError:
                continue
            blocks = m[1] if m else blocks
        if blocks in SIZES:
            out.append(Src(i.path, i.rel_path(), i.display, blocks, ""))
    L = C.lib()
    with L.lock:
        files = [f for f in getattr(L, "all_files", []) if f.ext() in ("dsk", "do")]
    for f in files:
        try:
            if os.path.getsize(f.path) == X.SIZE_525 and X.verdict(f.path)["kind"] in ("dos33", "unknown"):
                out.append(Src(f.path, f.rel_path(), C.cim.clean_name(f.name), 280,
                               "DOS 3.3" if X.verdict(f.path)["kind"] == "dos33" else "?"))
        except OSError:
            pass
    return sorted(out, key=lambda s: C.covers.norm(s.name))


def source(key):
    return next((s for s in sources() if A._key(s.rel) == key), None)


def blocks(src, first, count):
    """Blocks in ProDOS order, whatever the file's own order."""
    if src.path.lower().endswith((".dsk", ".do")):
        with open(src.path, "rb") as f:
            data = X.dos_to_prodos_order(f.read(X.SIZE_525))
        return data[first * 512:(first + count) * 512]
    m = _2mg(src.path)
    off, fmt = (m[0], m[2]) if m else (0, 1)
    with open(src.path, "rb") as f:
        f.seek(off)
        if fmt == 0 and src.blocks == 280:          # a 2MG in DOS order
            data = X.dos_to_prodos_order(f.read(X.SIZE_525))
            return data[first * 512:(first + count) * 512]
        f.seek(off + first * 512)
        return f.read(count * 512)


def block_reply(q):
    """-> (status, body) for /a2/fd/blk"""
    s = source(q.get("i", ""))
    try:
        b = int(q.get("b", ""))
    except ValueError:
        return 400, b""
    if not s or not 0 <= b < s.blocks:
        return 404, b""
    data = blocks(s, b, min(HELD, s.blocks - b))
    if len(data) != min(HELD, s.blocks - b) * 512:
        return 404, b""
    out = b""
    for k in range(0, len(data), 4096):
        out += data[k:k + 4096] + bytes(checksum(data[k:k + 4096]))
    return 200, out


# ------------------------------------------------------------ from a floppy

def _drop(uid):
    u = UP.pop(uid, None)
    if u:
        try:
            os.remove(u["path"])
        except OSError:
            pass


def start(name, user, home):
    now = time.time()
    with LOCK:
        for k in [k for k, u in UP.items() if now - u["last"] > UP_AGE]:
            _drop(k)
        while len(UP) >= UP_MAX:
            _drop(min(UP, key=lambda k: UP[k]["last"]))
        uid = secrets.token_hex(5)
        os.makedirs(DIR, exist_ok=True)
        UP[uid] = {"name": name, "user": user, "home": home, "last": now, "total": 0,
                   "got": set(), "bad": set(), "path": os.path.join(DIR, uid + ".part"), "done": None}
    return uid


def receive(q, data, user):
    """One POST. -> the HTTP status."""
    try:
        total, b, x = int(q.get("t", "")), int(q.get("b", "")), int(q.get("x") or 0)
        want = bytes.fromhex(q.get("c", ""))
    except ValueError:
        return 400
    n = len(data) // 512
    with LOCK:
        u = UP.get(q.get("i", ""))
        if not u or u["user"] != user or u["done"]:
            return 410
        if n not in (1, 2) or len(data) % 512 or not 280 <= total <= 1600 or b < 0 or b + n > total \
                or (u["total"] and u["total"] != total):
            return 400
        if bytes(checksum(data)) != want:
            return 422
        with open(u["path"], "r+b" if os.path.exists(u["path"]) else "w+b") as f:
            f.seek(b * 512)
            f.write(data)
        u["total"] = total
        u["last"] = time.time()
        for k in range(n):
            u["got"].add(b + k)
            (u["bad"].add if x >> k & 1 else u["bad"].discard)(b + k)
    return 200


def _file_name(s):
    s = re.sub(r'[\x00-\x1f/\\:*?"<>|]', " ", s or "")
    return re.sub(r"\s+", " ", s).strip(" .")[:60]


def finish(uid, user):
    """All blocks in: file the floppy. -> the record, or None."""
    with LOCK:
        u = UP.get(uid)
        if not u or u["user"] != user:
            return None
        if u["done"]:
            return u                     # asked twice: same answer
        if not u["total"] or len(u["got"]) != u["total"]:
            return None
        with open(u["path"], "rb") as f:
            data = f.read()
        data = data.ljust(u["total"] * 512, b"\0")
        ext, vol, kind = ".po", X.prodos_volume_name(data), "ProDOS"
        if not vol:
            kind = "?"
            if u["total"] == 280:
                do = X.prodos_to_dos_order(data)
                if X.is_dos33(do):       # DOS disks live in .dsk files
                    data, ext, kind = do, ".dsk", "DOS 3.3"
        name = _file_name(u["name"]) or _file_name(vol) or "Disquette " + C.stamp()
        root = C.lib().root
        folder = os.path.join(root, *([s for s in u["home"].split("/") if s] + [FOLDER]))
        made = not os.path.isdir(folder)
        os.makedirs(folder, exist_ok=True)
        if made:
            C.own(folder)
        path = C.unique(os.path.join(folder, name + ext))
        tmp = os.path.join(folder, "." + os.path.basename(path) + ".part")
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        C.own(path)
        try:
            os.remove(u["path"])
        except OSError:
            pass
        rel = C.rel_of(path)
        u["done"] = {"rel": rel, "kind": kind, "vol": vol or "", "ext": ext}
    note = "Archivée depuis une vraie disquette le %s." % time.strftime("%d/%m/%Y")
    if u["bad"]:
        l = sorted(u["bad"])
        note += " Blocs illisibles, remplis de zéros : %s%s." % (
            ", ".join(str(n) for n in l[:40]), "..." if len(l) > 40 else "")
    try:
        X.set_note(rel, note, user)
    except Exception:
        pass
    C.lib().log("CoED: Apple II archived a floppy: %s (%d blocks, %d unreadable, %s)"
                % (rel, u["total"], len(u["bad"]), user or "-"))
    C.rescan("web: floppy archived")
    return u


# ------------------------------------------------------------ the pages

def _back(p):
    return p.item(p.T("Retour", "Back"), "!back")


def page(p, path, q, user, role, home):
    can = C.ROLE_RANK.get(role, 0) >= 1
    if not p.fd:
        p.h("?")
        p.wrap(p.T("Cette disquette CoED est trop ancienne : refaites-la depuis la console web.",
                   "This CoED floppy is too old: make a new one from the web console."))
        return _back(p)
    if path == "/a2/fd/list":
        return page_list(p, q)
    if path == "/a2/fd/w":
        s = source(q.get("i", ""))
        if not s:
            p.h(p.T("DISQUETTE", "FLOPPY"))
            p.t(p.T("Ce disque n'est plus sur le NAS.", "That disk is no longer on the NAS."))
            return _back(p)
        C.lib().log("CoED: Apple II writes %s to a floppy (%s)" % (s.rel, user or "-"))
        return p.add("W", A._key(s.rel), str(s.blocks), A.ascii(s.name, 30).translate(A._PLAIN))
    if path == "/a2/fd/wd":
        return page_written(p, q)
    if path == "/a2/fd/a" and can:
        name = _file_name(q.get("n", ""))
        return p.add("A", start(name, user, home), A.ascii(name, 30).translate(A._PLAIN))
    if path == "/a2/fd/ad":
        return page_archived(p, q, user)
    p.h(p.T("VRAIES DISQUETTES", "REAL FLOPPIES"))
    p.wrap(p.T("Ecrire un disque du NAS sur une vraie disquette, ou garder une vraie disquette sur le NAS.",
               "Write a disk of the NAS to a real floppy, or keep a real floppy on the NAS."))
    p.t()
    n5 = sum(1 for s in sources() if s.blocks == 280)
    n3 = sum(1 for s in sources() if s.blocks == 1600)
    p.item(p.T("Ecrire une 5,25 pouces (%d)" % n5, "Write a 5.25-inch (%d)" % n5), "/a2/fd/list?s=280")
    p.item(p.T("Ecrire une 3,5 pouces (%d)" % n3, "Write a 3.5-inch (%d)" % n3), "/a2/fd/list?s=1600")
    if can:
        p.t()
        p.prompt(p.T("Archiver, nom", "Archive, name"), "/a2/fd/a?n=")
        p.item(p.T("Archiver, nom du volume", "Archive, volume name"), "/a2/fd/a?n=")
        p.t()
        p.wrap(p.T("Les disquettes archivées vont dans le dossier Disquettes.",
                   "Archived floppies go to the Disquettes folder."))
    return _back(p)


def page_list(p, q):
    size = 1600 if q.get("s") == "1600" else 280
    rows = [s for s in sources() if s.blocks == size]
    pages = max(1, (len(rows) + A.PER_PAGE - 1) // A.PER_PAGE)
    try:
        n = min(max(0, int(q.get("p") or 0)), pages - 1)
    except ValueError:
        n = 0
    p.h("%s  %d/%d" % (p.T("ECRIRE", "WRITE"), n + 1, pages))
    p.t(p.T("%d disque(s) de %s", "%d disk(s) of %s") % (
        len(rows), p.T("800 Ko", "800 KB") if size == 1600 else p.T("140 Ko", "140 KB")))
    if not rows:
        p.t()
        p.t(p.T("Rien ici.", "Nothing here."))
    for s in rows[n * A.PER_PAGE:(n + 1) * A.PER_PAGE]:
        p.item(A.ascii(s.name, p.w - 13).ljust(p.w - 12) + s.kind, "/a2/fd/w?i=" + A._key(s.rel))
    base = "=/a2/fd/list?s=%d&p=" % size
    if n + 1 < pages:
        p.item(p.T("> Page suivante", "> Next page"), base + str(n + 1))
        p.key("N", base + str(n + 1))
    if n > 0:
        p.item(p.T("< Page précédente", "< Previous page"), base + str(n - 1))
        p.key("P", base + str(n - 1))
    p.foot(p.T(" Return:Ecrire N/P:Pages Esc:Retour", " Return:Write N/P:Pages Esc:Back"))
    return p


def page_written(p, q):
    e = q.get("e")
    s = source(q.get("i", ""))
    p.h(p.T("DISQUETTE", "FLOPPY"))
    if s:
        p.u(s.name)
        p.t()
    if e == "0":
        p.wrap(p.T("La disquette est écrite, puis relue et comparée : tout est bon.",
                   "The floppy is written, then read back and compared: all good."))
        if s:
            C.lib().log("CoED: floppy written: %s" % s.rel)
    elif e == "2":
        p.wrap(p.T("L'écriture a échoué au bloc %s. Essayez une autre disquette, ou F pour la formater d'abord.",
                   "Writing failed at block %s. Try another floppy, or F to format it first.") % A.ascii(q.get("b", "?"), 5))
    elif e == "4":
        p.wrap(p.T("La disquette est protégée en écriture, rien n'a changé.",
                   "The floppy is write protected: nothing changed."))
    elif e == "3":
        p.wrap(p.T("La liaison avec le NAS s'est coupée : la disquette est incomplète.",
                   "The link to the NAS was lost: the floppy is incomplete."))
    else:
        p.t(p.T("Pas de disquette écrite.", "No floppy written."))
    p.t()
    if s:
        p.item(p.T("En écrire une autre", "Write another copy") if e == "0" else p.T("Recommencer", "Try again"),
               "=/a2/fd/w?i=" + A._key(s.rel))
    return _back(p)


def page_archived(p, q, user):
    uid = q.get("i", "")
    p.h(p.T("ARCHIVE", "ARCHIVED"))
    if q.get("e") != "0":
        with LOCK:
            u = UP.get(uid)
            if u and u["user"] == user and not u["done"]:
                _drop(uid)
        p.t(p.T("Rien n'a été gardé.", "Nothing was kept."))
    else:
        u = finish(uid, user)
        if not u:
            p.wrap(p.T("Il manque des blocs : rien n'a été gardé. Recommencez.",
                       "Some blocks are missing: nothing was kept. Try again."))
        else:
            d = u["done"]
            p.u(os.path.basename(d["rel"]))
            p.t("/" + os.path.dirname(d["rel"]))
            p.t("%d %s  %s" % (u["total"] // 2, p.T("Ko", "KB"),
                               d["kind"] if d["kind"] != "?" else p.T("format inconnu", "unknown format")))
            p.t()
            if u["bad"]:
                p.wrap(p.T("%d bloc(s) illisible(s), remplis de zéros. Leur liste est dans la note du disque.",
                           "%d unreadable block(s), filled with zeros. The disk's note lists them.") % len(u["bad"]))
            else:
                p.t(p.T("Tous les blocs ont été lus.", "Every block was read."))
            if d["ext"] == ".dsk":
                p.wrap(p.T("La carte ne démarre pas DOS 3.3 : écrivez-le sur une vraie disquette, ou Essayer dans la console.",
                           "The card does not start DOS 3.3: write it to a real floppy, or Try it in the console."))
            else:
                p.item(p.T("Voir la fiche", "Open the sheet"), "/a2/disk?i=" + A._key(d["rel"]))
    p.item(p.T("Archiver une autre", "Archive another"), "=/a2/fd/")
    return _back(p)


# ------------------------------------------------------------ the IIGS's pages

def _gs_window(p, title, x=20, y=24, w=280, h=148):
    return p.desktop("fd").window(x, y, w, h, title)


def _gs_say(p, y, text, c=0, most=4):
    import gs
    for l in gs.wrap(text, 42, most):
        p.text(32, y, l, c)
        y += 10
    return y


def gs_page(p, path, q, user, role, home):
    can = C.ROLE_RANK.get(role, 0) >= 1
    back = p.T("Retour", "Back")
    if not p.fd:
        _gs_window(p, p.T("Vraies disquettes", "Real floppies"))
        _gs_say(p, 50, p.T("Ce disque CoED IIGS est trop ancien : redémarrez depuis celui de la bibliothèque, ou "
                           "refaites-le depuis la console web.",
                           "This CoED IIGS disk is too old: start from the one in the library, or make a new one "
                           "from the web console."))
        return p.button(32, 150, 70, back, "!back", default=True, first=True)
    if path == "/gs/fd/list":
        return gs_list(p, q)
    if path == "/gs/fd/w":
        s = source(q.get("i", ""))
        if not s:
            _gs_window(p, p.T("Disquette", "Floppy"))
            p.text(32, 50, p.T("Ce disque n'est plus sur le NAS.", "That disk is no longer on the NAS."))
            return p.button(32, 150, 70, back, "!back", default=True, first=True)
        C.lib().log("CoED: the IIGS writes %s to a floppy (%s)" % (s.rel, user or "-"))
        return p.add("W", A._key(s.rel), s.blocks, _latin(s.name))
    if path == "/gs/fd/wd":
        return gs_written(p, q)
    if path == "/gs/fd/a" and can:
        name = _file_name(q.get("n", ""))
        return p.add("A", start(name, user, home), _latin(name))
    if path == "/gs/fd/ad":
        return gs_archived(p, q, user)
    _gs_window(p, p.T("Vraies disquettes", "Real floppies"))
    y = _gs_say(p, 42, p.T("Écrire un disque du NAS sur une vraie disquette, ou garder une vraie disquette sur le NAS.",
                           "Write a disk of the NAS to a real floppy, or keep a real floppy on the NAS."))
    src = sources()
    p.text(32, y + 4, p.T("Écrire", "Write"), PURPLE)
    n5, n3 = (sum(1 for s in src if s.blocks == n) for n in SIZES)
    p.row(30, y + 15, 256, p.T("Une 5,25 pouces, 140 Ko (%d disques)", "A 5.25-inch, 140 KB (%d disks)") % n5,
          "/gs/fd/list?s=280", first=True)
    p.row(30, y + 26, 256, p.T("Une 3,5 pouces, 800 Ko (%d disques)", "A 3.5-inch, 800 KB (%d disks)") % n3,
          "/gs/fd/list?s=1600")
    if can:
        p.text(32, y + 43, p.T("Archiver, dans le dossier Disquettes", "Archive, to the Disquettes folder"), PURPLE)
        p.ask(30, y + 54, 256, 10, 0, p.T("En lui donnant un nom", "Give it a name"), "/gs/fd/a?n=",
              p.T("Nom de la disquette", "Name of the floppy"))
        p.row(30, y + 65, 256, p.T("Sous le nom de son volume", "Under its volume name"), "/gs/fd/a?n=")
    p.button(32, 152, 70, back, "!back")
    p.foot(p.T("Flèches ou souris, Return : ouvrir", "Arrows or mouse, Return: open"))
    return p


def _latin(s, n=40):
    import gs
    return gs.latin(s, n)


def gs_list(p, q):
    import gs
    size = 1600 if q.get("s") == "1600" else 280
    rows = [s for s in sources() if s.blocks == size]
    pages = max(1, (len(rows) + gs.PER_PAGE - 1) // gs.PER_PAGE)
    try:
        n = min(max(0, int(q.get("p") or 0)), pages - 1)
    except ValueError:
        n = 0
    _gs_window(p, p.T("Écrire une 3,5 pouces", "Write a 3.5-inch") if size == 1600
               else p.T("Écrire une 5,25 pouces", "Write a 5.25-inch"), 4, 16, 308, 166)
    if not rows:
        p.text(16, 60, p.T("Aucun disque de cette taille.", "No disk of that size."), GREY)
        return p.button(16, 80, 70, p.T("Retour", "Back"), "!back", default=True, first=True)
    p.box(212, 29, 1, 152, 0)
    p.add("D", 216, 32)
    for y, s in enumerate(rows[n * gs.PER_PAGE:(n + 1) * gs.PER_PAGE]):
        k = A._key(s.rel)
        # DOS 3.3 disks are not in the card's library: no picture for them
        p.row(5, 30 + 10 * y, 207, " " + gs.latin(s.name, 24).ljust(25) + s.kind, "/gs/fd/w?i=" + k,
              "" if s.kind else "/gs/pic?s=s&i=" + k, first=(y == 0))
    p.box(5, 170, 207, 1, GREY)
    p.text(82, 173, "%d / %d" % (n + 1, pages), GREY)
    p.text(142, 173, p.T("%d disques", "%d disks") % len(rows) if len(rows) > 1 else p.T("1 disque", "1 disk"), GREY, 11)
    base = "=/gs/fd/list?s=%d&p=" % size
    if n > 0:
        p.item(8, 171, 30, 10, 3, " " + gs.LEFT + " ", base + str(n - 1))
        p.key("<", base + str(n - 1)).key("P", base + str(n - 1))
    if n + 1 < pages:
        p.item(42, 171, 30, 10, 3, " " + gs.RIGHT + " ", base + str(n + 1))
        p.key(">", base + str(n + 1)).key("S" if p.fr else "N", base + str(n + 1))
    return p.foot(p.T("Return : écrire  Flèches %s %s : pages  Esc : retour" % (gs.LEFT, gs.RIGHT),
                      "Return: write   Arrows %s %s: pages   Esc: back" % (gs.LEFT, gs.RIGHT)))


def gs_written(p, q):
    e = q.get("e")
    s = source(q.get("i", ""))
    _gs_window(p, p.T("Disquette", "Floppy"))
    if s:
        p.text(32, 42, _latin(s.name), PURPLE)
    if e == "0":
        _gs_say(p, 62, p.T("La disquette est écrite, puis relue et comparée : tout est bon.",
                           "The floppy is written, then read back and compared: all good."))
        if s:
            C.lib().log("CoED: floppy written: %s" % s.rel)
    elif e == "2":
        _gs_say(p, 62, p.T("L'écriture a échoué au bloc %s. Essayez une autre disquette, ou formatez-la d'abord.",
                           "Writing failed at block %s. Try another floppy, or format it first.") % A.ascii(q.get("b", "?"), 5), RED)
    elif e == "4":
        _gs_say(p, 62, p.T("La disquette est protégée en écriture, rien n'a changé.",
                           "The floppy is write protected: nothing changed."), RED)
    elif e == "3":
        _gs_say(p, 62, p.T("La liaison avec le NAS s'est coupée : la disquette est incomplète.",
                           "The link to the NAS was lost: the floppy is incomplete."), RED)
    else:
        _gs_say(p, 62, p.T("Pas de disquette écrite.", "No floppy written."))
    p.button(32, 150, 70, p.T("Retour", "Back"), "!back", default=True, first=True)
    if s:
        p.button(116, 150, 130, p.T("En écrire une autre", "Write another") if e == "0" else p.T("Recommencer", "Try again"),
                 "=/gs/fd/w?i=" + A._key(s.rel))
    return p


def gs_archived(p, q, user):
    uid = q.get("i", "")
    _gs_window(p, p.T("Archive", "Archived"))
    sheet = None
    if q.get("e") != "0":
        with LOCK:
            u = UP.get(uid)
            if u and u["user"] == user and not u["done"]:
                _drop(uid)
        p.text(32, 62, p.T("Rien n'a été gardé.", "Nothing was kept."))
    else:
        u = finish(uid, user)
        if not u:
            _gs_say(p, 62, p.T("Il manque des blocs : rien n'a été gardé. Recommencez.",
                               "Some blocks are missing: nothing was kept. Try again."), RED)
        else:
            d = u["done"]
            p.text(32, 42, _latin(os.path.basename(d["rel"])), PURPLE)
            p.text(32, 52, "/" + _latin(os.path.dirname(d["rel"])), GREY)
            p.text(32, 62, "%d %s, %s" % (u["total"] // 2, p.T("Ko", "KB"),
                                          d["kind"] if d["kind"] != "?" else p.T("format inconnu", "unknown format")), GREY)
            if u["bad"]:
                y = _gs_say(p, 80, p.T("%d bloc(s) illisible(s), remplis de zéros. Leur liste est dans la note du disque.",
                                       "%d unreadable block(s), filled with zeros. The disk's note lists them.") % len(u["bad"]), RED)
            else:
                y = _gs_say(p, 80, p.T("Tous les blocs ont été lus.", "Every block was read."))
            if d["ext"] == ".dsk":
                _gs_say(p, y + 6, p.T("La carte ne démarre pas DOS 3.3 : écrivez-le sur une vraie disquette, ou Essayer "
                                      "dans la console.",
                                      "The card does not start DOS 3.3: write it to a real floppy, or Try it in the "
                                      "console."), GREY)
            else:
                sheet = "/gs/disk?i=" + A._key(d["rel"])
    p.button(32, 150, 70, p.T("Retour", "Back"), "!back", default=True, first=True)
    p.button(112, 150, 100, p.T("Une autre", "Another"), "=/gs/fd/")
    if sheet:
        p.button(222, 150, 66, p.T("Fiche", "Sheet"), sheet)
    return p


# ------------------------------------------------------------ the wire

def raw(handler, path, q):
    """/a2/fd/blk, the one GET that is not a page."""
    code, body = block_reply(q)
    handler.send_response(code)
    handler.send_header("Content-Type", "application/octet-stream")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(body)


def post(handler):
    """POST on ACIM's port: only /a2/fd/up, from the LAN, and from someone
    the pages would let in."""
    code = 404
    try:
        n = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if not 0 <= n <= 1024:
        handler.close_connection = True      # the body is left unread
        data, code = b"", 413
    else:
        data = handler.rfile.read(n)
        if handler.path.split("?")[0] == "/a2/fd/up":
            ok, user, role, _ = A.who(handler)
            code = receive(A._q(handler), data, user) if ok and C.ROLE_RANK.get(role, 0) >= 1 else 403
    handler.send_response(code)
    handler.send_header("Content-Length", "0")
    handler.end_headers()

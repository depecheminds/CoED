# -*- coding: utf-8 -*-
"""CoED: a web control panel for ACIM (cim.py), in the same process.

cim.py stays untouched. run.py imports it, starts this panel in a
thread, then hands over to cim.main(). Every action goes through ACIM's own
objects (Library, HubConfig, LocalCatalog), so the share, its settings file
(.cim-text.cfg), its log and its Catalog Local jobs stay the single truth.
"""
import base64
import collections
import hmac
import json
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import auth
import activity
import settings
import checks
import viewer
import prodosw
import extras
import watch
import asimov
import covers
import prodos
import compil
import backup
import dupes
import wishes
import bulletin
import more
import pictures
import bdx
import selfupdate
import everywhere
import a2
import realdisk
import gs
import sources
import sos
import mame

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
EMU_DIR = next((d for d in (os.environ.get("COED_EMU_DIR", ""), "/opt/emu", os.path.join(HERE, "emu"))
                if d and os.path.isfile(os.path.join(d, "apple2jse.html"))), "")
TRASH = ".coed-trash"            # hidden from ACIM (dot folder), inside the library
VERSION = "1.32.0"
APP_NAME = os.environ.get("COED_NAME") or "CoED"

cim = None                            # the imported cim module
DATA_DIR = "/cache/coed"
OWNER = os.environ.get("COED_OWNER", "")
ACCOUNTS = None
REQ = threading.local()      # "uid:gid" for files we create
LOG = collections.deque(maxlen=1000)  # (seq, line)
LOG_SEQ = [0]
LOG_LOCK = threading.Lock()
CARDS = {}                            # ip -> dict (user agent, last request, counts)
CARDS_LOCK = threading.Lock()
SIZES = [("140K (5,25\")", 280), ("800K (3,5\")", 1600), ("5 Mo", 10240),
         ("10 Mo", 20480), ("16 Mo", 32768), ("32 Mo (max)", 65535)]


def lib():
    return cim.LIB


# ------------------------------------------------------------------ hooks

def _note(line):
    with LOG_LOCK:
        LOG_SEQ[0] += 1
        LOG.append((LOG_SEQ[0], line))


def hook_library(L):
    """Mirror ACIM's log into a ring with sequence numbers so the page can
    tail it. ACIM keeps its own 300 lines untouched."""
    for line in list(L.log_lines):
        _note(line)
    orig = L.log

    def log(line):
        orig(line)
        try:
            _note(L.log_lines[-1])
        except Exception:
            _note(line)
    L.log = log
    L.local.log = log


def hook_handler():
    """Remember which cards talk to the share (IP, User-Agent, last request)."""
    H = cim.Handler

    def wrap(name):
        orig = getattr(H, name)

        def method(self):
            try:
                checks.note("PUT" if name == "do_PUT" else "GET", self.path, self.headers)
            except Exception:
                pass
            try:
                ip = self.client_address[0].replace("::ffff:", "")
                path = self.path.split("?")[0]
                with CARDS_LOCK:
                    c = CARDS.setdefault(ip, {"ip": ip, "first": time.time(), "requests": 0,
                                              "reads": 0, "writes": 0})
                    c["ua"] = self.headers.get("User-Agent") or ""
                    watch.card_seen(ip, c["ua"])
                    c["last"] = time.time()
                    c["requests"] += 1
                    c["path"] = urllib.parse.unquote(path)
                    if name == "do_PUT":
                        c["writes"] += 1
                    elif self.headers.get("Range"):
                        c["reads"] += 1
                        pu = watch.parse_ua(c["ua"])
                        more.saw(urllib.parse.unquote(path).strip("/"), pu and pu[2] or ip)
            except Exception:
                pass
            if name in ("do_GET", "do_HEAD"):
                try:
                    if a2.reply(self) or gs.reply(self):
                        return
                except Exception:
                    traceback.print_exc()
            if name == "do_GET":
                try:
                    if more.stations_reply(self):
                        return
                except Exception:
                    traceback.print_exc()
            if name == "do_PUT":
                extras.before_card_write(self)
            rng = self.headers.get("Range") if name == "do_GET" else None
            if not rng and name != "do_PUT":
                return orig(self)
            t0 = time.time()
            try:
                return orig(self)
            finally:
                try:
                    nb = activity.range_bytes(rng) if rng else int(self.headers.get("Content-Length") or 0)
                    activity.note(self.client_address[0].replace("::ffff:", ""),
                                  urllib.parse.unquote(self.path.split("?")[0]).strip("/"),
                                  nb, time.time() - t0, "w" if name == "do_PUT" else "r")
                except Exception:
                    pass
        setattr(H, name, method)
    wrap("do_GET")
    wrap("do_PUT")
    if not hasattr(H, "do_POST"):        # ACIM takes none; COED.SYSTEM sends floppies
        H.do_POST = realdisk.post


# ------------------------------------------------------------------ paths

EN = [
    ("pas un fichier .zip", "not a .zip file"),
    ("ce .zip ne vient pas de CoED", "this .zip does not come from CoED (no coed-settings.json)"),
    ("fichier inattendu dans le .zip", "unexpected file in the .zip"), ("fichier trop gros dans le .zip", "file too big in the .zip"),
    (".zip trop gros", ".zip too big"), ("coed-settings.json illisible", "coed-settings.json unreadable"),
    ("image 2MG qui n'est pas en ordre ProDOS", "2MG image not in ProDOS order"), ("disque plein", "disk full"),
    ("le dossier racine est plein", "the top folder is full (51 entries): put things in a folder"),
    ("fichier trop gros pour ProDOS", "file too big for ProDOS (16 MB)"),
    ("pas assez de place sur le disque", "not enough room on the disk"), ("nom ProDOS invalide", "invalid ProDOS name"),
    ("un fichier porte déjà ce nom sur le disque", "a file with that name is already on the disk"),
    ("le dossier n'est pas vide", "the folder is not empty"),
    ("la carte se sert de ce disque en ce moment", "the card is using this disk right now"),
    ("conversion de l'image échouée", "picture conversion failed"), ("16 Mo au plus dans un fichier ProDOS", "16 MB at most in a ProDOS file"),
    ("code : 4 à 8 chiffres", "code: 4 to 8 digits"),
    ("ProDOS 2.4 introuvable, et son téléchargement a échoué : réessayez dans 10 minutes", "ProDOS 2.4 not found, and downloading it failed: try again in 10 minutes"),
    ("GitHub ne répond pas", "GitHub does not answer"),
    ("cette version demande une reconstruction", "this version needs the Docker image rebuilt"),
    ("déjà à jour", "already up to date"), ("rien à annuler", "nothing to undo"),
    ("titre trop court", "title too short"),
    ("le service météo ne répond pas", "the weather service does not answer"), ("ville invalide", "invalid town"),
    ("sources : 6 au maximum", "sources: 6 at most"), ("ce n'est pas un flux RSS", "this is not an RSS feed"),
    ("source illisible", "cannot read this source"), ("ce flux est vide", "this feed is empty"), ("message vide", "empty message"),
    ("adresse du réseau local, ou site introuvable", "a local network address, or a site that cannot be found"),
    ("le dossier de sauvegarde ne peut pas", "the backup folder cannot be inside the library"),
    ("trop gros pour 32 Mo", "too big for 32 MB: take some games out"), ("trop de jeux", "too many games"),
    ("choisissez au moins un jeu", "pick at least one game"), ("le disque de démarrage n'a pas ProDOS 2.4", "the start-up disk has no ProDOS 2.4"),
    ("pas un disque de jeu ProDOS", "not a ProDOS game disk"),
    ("invalide", "invalid"), ("chemin vide", "empty path"),
    ("le dossier files se gère", "the files folder is managed in the Files tab"),
    ("chemin hors de la bibliothèque", "path outside the library"), ("introuvable", "not found"),
    ("dossier introuvable", "folder not found"), ("format inconnu", "unknown format"),
    ("Nom de volume ProDOS", "ProDOS volume name: 1 to 15 characters, a letter first, then letters, digits or periods."),
    ("Un fichier porte déjà ce nom", "A file with that name already exists."), ("nom réservé", "reserved name"),
    ("existe déjà", "already exists"), ("on ne range pas", "a folder cannot go inside itself"),
    ("Ce dossier contient déjà", "That folder already holds a file with this name."),
    ("dossier : confirmation", "folder: confirmation missing"), ("pas un fichier", "not a file"),
    ("pas un dossier", "not a folder"), ("image introuvable ou déjà", "picture not found, or already SHR"),
    ("conversion échouée", "conversion failed"), ("déjà en cours", "already running"),
    ("Image ajoutée par vous", "An image you added: there is no a2cogs copy to reset it to."),
    ("image inconnue", "unknown image"), ("confirmation manquante", "confirmation missing"),
    ("occupé", "busy"), ("action inconnue", "unknown action"), ("Lecture ProDOS impossible", "Cannot read ProDOS"),
    ("trop gros", "too big"), ("taille inconnue", "unknown size"), ("4 Mo maximum", "4 MB maximum in files"),
    ("Catalogue Local absent", "Catalog Local not downloaded"), (".po, .hdv ou .2mg", ".po, .hdv or .2mg only"),
    ("existe", "exists"), ("envoi interrompu", "upload cut short"), ("réservé au réseau local", "LAN only"),
    ("connexion requise", "login required"), ("droits insuffisants", "not allowed for your account"),
    ("identifiants incorrects", "wrong name or password"), ("trop d'essais", "too many tries, wait 5 minutes"),
    ("nom de compte", "account name: up to 32 characters, no spaces"), ("mot de passe : 6", "password: 6 characters minimum"),
    ("rôle", "role"), ("dernier admin", "the last admin account cannot be removed or demoted"),
    ("requête refusée", "request refused"), ("ACIM démarre", "ACIM is starting"),
    ("pas un volume ProDOS : conversion", "not a ProDOS volume: cannot convert"),
    ("adresse http", "http:// or https:// addresses only"), ("adresse du réseau local", "local network addresses are refused"),
    ("redirection refusée", "redirect refused"), ("c'est une page web", "this is a web page, not a file"),
    ("image introuvable sur le disque", "picture not found on the disk"),
    ("aucune jaquette trouvée", "no box cover found for this name in the a2cogs catalog"), ("pas de jaquette", "no box cover for this disk"), ("aucune image trouvée", "no picture found for this name"),
    ("archive ShrinkIt", "ShrinkIt archive: open it with CiderPress II, then import the .po"),
    ("type de fichier non pris en charge", "file type not supported"), ("fichier trop gros", "file too big"),
    ("archive .gz sans", "a .gz archive without a disk image"), ("aucune image disque dans ce zip", "no disk image in this zip"),
    ("version introuvable", "version not found"), ("versions désactivées", "versions are turned off (COED_VERSIONS=0)"),
    ("hors de votre dossier", "outside your folder"), ("image trop grosse", "picture too big"),
    ("image illisible", "unreadable picture"), ("PNG seulement", "PNG only"), ("pas de capture", "no screenshot"),
]


def english(msg):
    for fr, en in EN:
        if msg.startswith(fr):
            rest = msg[len(fr):]
            return en + (rest if rest.startswith((" :", ":", " (")) else "")
    return msg


class Bad(Exception):
    def __init__(self, msg, code=400):
        Exception.__init__(self, msg)
        self.code = code


def clean_segment(s, what="nom"):
    s = (s or "").strip()
    if not s or s in (".", "..") or s.startswith(".") or "/" in s or "\\" in s:
        raise Bad("%s invalide : %r" % (what, s))
    if any(ord(c) < 32 for c in s) or len(s) > 200:
        raise Bad("%s invalide" % what)
    return s


def rel_segments(rel):
    segs = [s for s in (rel or "").replace("\\", "/").split("/") if s]
    for s in segs:
        clean_segment(s, "chemin")
    return segs


def lib_path(rel, must_exist=True, allow_root=False, allow_files=False):
    L = lib()
    segs = rel_segments(rel)
    if not segs and not allow_root:
        raise Bad("chemin vide")
    if segs and segs[0] == cim.FILES_SUB and not allow_files:
        raise Bad("le dossier files se gère dans l'onglet Fichiers")
    p = os.path.join(L.root, *segs) if segs else L.root
    root_real = os.path.realpath(L.root)
    real = os.path.realpath(p)
    if not (real == root_real or real.startswith(root_real + os.sep)):
        raise Bad("chemin hors de la bibliothèque")
    if must_exist and not os.path.exists(p):
        raise Bad("introuvable : %s" % "/".join(segs), 404)
    return p


def rel_of(path):
    return os.path.relpath(path, lib().root).replace(os.sep, "/")


def own(path):
    if OWNER and os.geteuid() == 0:
        try:
            u, g = OWNER.split(":")
            os.chown(path, int(u), int(g))
        except Exception:
            pass


def stamp():
    return time.strftime("%Y-%m-%d %H.%M.%S")


def rescan(reason):
    try:
        lib().rescan(reason)
    except Exception:
        _note("CoED: rescan failed: %s" % sys.exc_info()[1])


def weblog(line):
    who = getattr(REQ, "user", None)
    lib().log("web%s: %s" % (who and (" " + who) or "", line))


# ------------------------------------------------------------------ views

def recent(d, key, secs):
    t = d.get(key)
    return bool(t and time.time() - t < secs)


# ------------------------------------------------------------ updates
# Once a day CoED asks GitHub two small questions: is there a newer ACIM than
# the one pinned in this image (ACIM_REF), and a newer CoED (coed/VERSION on
# the main branch)? Nothing is downloaded or installed: the console only
# shows a discreet note to admins. COED_UPDATE_CHECK=0 turns it off.
ACIM_REPO = "rperissi/acim"
RESTART = None                        # set by run.py: start the process again
CODE_DIR = None                       # set by run.py: where this code runs from
COED_REPO = "depecheminds/CoED"
UPDATES = {"checked": 0, "acim_pinned": os.environ.get("ACIM_REF", ""), "acim_latest": "",
           "acim_changed": False, "acim_latest_version": "", "coed_latest": ""}


def _fetch(url, accept=None, limit=4096):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/" + VERSION})
    if accept:
        req.add_header("Accept", accept)
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read(limit).decode("utf-8", "replace").strip()


def check_updates():
    try:
        sha = _fetch("https://api.github.com/repos/%s/commits/main" % ACIM_REPO, "application/vnd.github.sha")
        if re.fullmatch(r"[0-9a-f]{40}", sha):
            UPDATES["acim_latest"] = sha
    except Exception:
        pass
    # Second opinion that needs no GitHub API: fetch cim.py from main and
    # compare its fingerprint with the one pinned in the Dockerfile.
    pinned = os.environ.get("ACIM_CIM_SHA256", "")
    if pinned:
        try:
            import hashlib
            src = _fetch("https://raw.githubusercontent.com/%s/main/cim.py" % ACIM_REPO, limit=8 << 20)
            if "VERSION" in src:
                UPDATES["acim_changed"] = hashlib.sha256((src + "\n").encode()).hexdigest() != pinned and \
                    hashlib.sha256(src.encode()).hexdigest() != pinned
                m = re.search(r'^VERSION = "([^"]+)"', src, re.M)
                UPDATES["acim_latest_version"] = m.group(1) if m else ""
        except Exception:
            pass
    try:
        v = _fetch("https://raw.githubusercontent.com/%s/main/coed/VERSION" % COED_REPO)
        if re.fullmatch(r"[0-9][0-9.]{0,15}", v):
            UPDATES["coed_latest"] = v
    except Exception:
        pass
    UPDATES["checked"] = int(time.time())
    try:
        selfupdate.check()
    except Exception:
        pass


def _vtuple(v):
    return tuple(int(x) for x in re.findall(r"[0-9]+", v))


def updates_view():
    u = dict(UPDATES)
    pin, last = u["acim_pinned"], u["acim_latest"]
    u["acim_newer"] = bool(pin and last and re.fullmatch(r"[0-9a-f]{7,40}", pin) and not last.startswith(pin)) \
        or bool(u["acim_changed"])
    u["coed_current"] = VERSION
    u["coed_newer"] = bool(u["coed_latest"] and _vtuple(u["coed_latest"]) > _vtuple(VERSION))
    return u


def update_loop():
    time.sleep(30)
    while True:
        check_updates()
        time.sleep(24 * 3600)


def status():
    L = lib()
    loc = L.local
    with L.lock:
        images = L.disks.images
        nb = len([i for i in images if i.bootable])
        st = {
            "version": cim.VERSION, "web": VERSION,
            "url": L.base_url_guess(), "name": L.share_name, "root": L.root,
            "sharing": L.sharing, "sharing_state": L.sharing_state(),
            "advertise": L.advertise, "bonjour": L.bonjour_state,
            "writable": L.writable,
            "disks": len(images), "bootable": nb,
            "disks_bytes": sum((i.bytes or 0) for i in images),
            "tracks": len(L.audio.tracks), "pictures": len(L.pictures.tracks),
            "files": len(L.files), "rejected": L.rejected,
            "pending_audio": len(L.audio.pending), "pending_pictures": len(L.pictures.pending),
            "converting": L.converting,
            "audio_how": L.conv.audio_how(), "picture_how": L.conv.picture_how(),
            "requests": L.requests, "served": L.bytes_served,
            "categories": len(L.hub.cats), "prefix": L.hub.prefix_subfolder,
        }
    try:
        du = shutil.disk_usage(L.root)
        st["disk_free"], st["disk_total"] = du.free, du.total
    except OSError:
        pass
    st["local"] = local_summary()
    st["trash"] = len(trash_list())
    st["app"] = APP_NAME
    st["updates"] = updates_view()
    st["watch"] = watch.view()
    st["backup"] = backup.view()
    with L.lock:
        lr = max(L.last_read.items(), key=lambda kv: kv[1], default=None)
    st["lastread"] = {"rel": lr[0], "at": lr[1]} if lr and not lr[0].startswith("files/") else None
    st["wishes"] = wishes.view()["alerts"]
    try:
        st["self"] = selfupdate.view()
    except Exception:
        st["self"] = {}
    st["next"] = len(more.next_view())
    st["played"] = sum(1 for m in extras.META.values() if m.get("plays"))
    return st


def local_summary():
    loc = lib().local
    s = {"enabled": loc.enabled, "busy": loc.busy(), "job": loc.job_line(), "dir": loc.dir,
         "synced": loc.synced, "auto": lib().auto_sync_on}
    if loc.job:
        j = dict(loc.job)
        s["progress"] = j
    if loc.enabled or loc.images:
        t, i, b, y, n = loc.counts()
        s.update({"titles": t, "images": i, "bytes": b, "yours": y, "newer": n,
                  "added": len(loc.added)})
    return s


VOLCACHE = {}


def volume_name(path, mtime):
    k = (path, mtime)
    if k not in VOLCACHE:
        try:
            with prodos.Volume(path) as v:
                VOLCACHE[k] = v.header()["name"]
        except Exception:
            VOLCACHE[k] = None
    return VOLCACHE[k]


def library_view():
    L = lib()
    now = time.time()
    with L.lock:
        disks = []
        for i in L.disks.images:
            rel = i.rel_path()
            try:
                mt = os.path.getmtime(i.path)
            except OSError:
                mt = 0
            disks.append({"rel": rel, "folder": i.folder, "file": i.file_name, "name": i.display,
                          "bytes": i.bytes, "blocks": i.blocks, "boot": i.bootable,
                          "volume": i.volume or volume_name(i.path, mt), "mtime": mt,
                          "ext": os.path.splitext(i.file_name)[1][1:].lower(),
                          "read": now - L.last_read.get(rel, 0), "write": now - L.last_write.get(rel, 0),
                          "flags": extras.flags(rel, REQ.user), "cov": bool(covers.STATE.get(rel, {}).get("file")),
                          "pic": (pictures.STATE.get(rel) or {}).get("file") and pictures.STATE[rel]["at"] or 0,
                          "plays": extras.META.get(rel, {}).get("plays", 0),
                          "played": extras.META.get(rel, {}).get("played", 0),
                          "mach": extras.machine(i.path),
                          # some IIGS games start from a plain ProDOS 8 disk: Asimov's folder tells
                          "gsrc": "/images/gs/" in extras.META.get(rel, {}).get("src", ""),
                          "emu": extras.META.get(rel, {}).get("emu", "")})
        tracks = []
        for kind, cat in (("audio", L.audio), ("picture", L.pictures)):
            for t in cat.tracks:
                tracks.append({"kind": kind, "served": t.served, "folder": t.folder,
                               "name": t.display, "bytes": t.bytes,
                               "secs": kind == "audio" and t.secs() or 0,
                               "source": rel_of(t.source) if t.source.startswith(L.root) else None,
                               "native": t.source == t.blob})
        folders = []
        for f in L.folders:
            if f == cim.FILES_SUB or f.startswith(cim.FILES_SUB + "/"):
                continue
            d, a, p = L.counts_under(f)
            folders.append({"path": f, "cat": L.hub.contains(f), "label": L.hub.label(f),
                            "disks": d, "audio": a, "pictures": p})
        pending = {"audio": list(L.audio.pending), "pictures": list(L.pictures.pending),
                   "converting": L.converting}
        all_files = getattr(L, "all_files", [])
    # every other file in the library: sources, rejected images, strays
    served_src = set()
    for t in tracks:
        if t["source"]:
            served_src.add(t["source"])
    disk_rels = set(d["rel"] for d in disks)
    others = []
    for f in all_files:
        rel = f.rel_path()
        if rel in disk_rels or rel in served_src:
            continue
        ext = f.ext()
        why = ""
        if ext in cim.REJECTED_EXT:
            why = "DOS 3.3 / nibble : la carte ne monte que l'ordre ProDOS"
        elif ext in cim.AUDIO_SRC_EXT:
            why = "son en attente de conversion (ou échec)"
        elif ext in cim.PICTURE_SRC_EXT:
            why = "image en attente de conversion (ou échec)"
        elif ext in cim.DISK_EXT:
            why = "image disque illisible (trop petite ?)"
        else:
            why = "ignoré par ACIM"
        try:
            sz = os.path.getsize(f.path)
        except OSError:
            sz = 0
        others.append({"rel": rel, "folder": f.folder, "file": f.name, "bytes": sz, "why": why,
                       "mach": extras.machine(f.path) if ext in (".dsk", ".do", "dsk", "do") else "",
                       "emu": extras.META.get(rel, {}).get("emu", ""),
                       "code": extras.why_code(f.path, ext), "detail": extras.why_detail(f.path, ext)})
    # empty folders too (ACIM only lists folders with something in them)
    known = set(x["path"] for x in folders)
    for dirpath, dirnames, filenames in os.walk(L.root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        rel = os.path.relpath(dirpath, L.root).replace(os.sep, "/")
        if rel == "." or rel == cim.FILES_SUB or rel.startswith(cim.FILES_SUB + "/"):
            if rel == ".":
                dirnames[:] = [d for d in dirnames if d != cim.FILES_SUB]
            continue
        if rel not in known:
            folders.append({"path": rel, "cat": L.hub.contains(rel), "label": L.hub.label(rel),
                            "disks": 0, "audio": 0, "pictures": 0, "empty": True})
    folders.sort(key=lambda x: x["path"].lower())
    return {"disks": disks, "tracks": tracks, "folders": folders, "others": others,
            "pending": pending, "prefix": L.hub.prefix_subfolder}


def live(since):
    L = lib()
    now = time.time()
    with LOG_LOCK:
        lines = [{"n": n, "t": t} for n, t in LOG if n > since]
        seq = LOG_SEQ[0]
    leds = {}
    for k, t in list(L.last_read.items()):
        if now - t < 2.5:
            leds[k] = "r"
    for k, t in list(L.last_write.items()):
        if now - t < 2.5:
            leds[k] = "w"
    with CARDS_LOCK:
        cards = [dict(c, ago=now - c["last"]) for c in CARDS.values()]
    cards.sort(key=lambda c: c["ago"])
    return {"seq": seq, "lines": lines[-400:], "leds": leds, "cards": cards,
            "sharing": L.sharing, "writable": L.writable, "requests": L.requests,
            "served": L.bytes_served, "converting": L.converting, "local": local_summary(),
            "now": extras.now_view(),
            "jobs": [dict(j, error=english(j["error"]) if REQ.lang == "en" else j["error"]) for j in extras.jobs_view()]}


# ------------------------------------------------------------------ trash

def trash_dir():
    return os.path.join(lib().root, TRASH)


def trash_list():
    out = []
    td = trash_dir()
    try:
        names = sorted(os.listdir(td), reverse=True)
    except OSError:
        return out
    for n in names:
        meta = os.path.join(td, n, ".origine")
        try:
            with open(meta, encoding="utf-8") as f:
                orig = f.read().strip()
        except OSError:
            continue
        p = os.path.join(td, n, os.path.basename(orig))
        size = 0
        if os.path.isdir(p):
            for dp, dn, fn in os.walk(p):
                for x in fn:
                    try:
                        size += os.path.getsize(os.path.join(dp, x))
                    except OSError:
                        pass
        elif os.path.exists(p):
            size = os.path.getsize(p)
        out.append({"id": n, "rel": orig, "bytes": size, "dir": os.path.isdir(p)})
    return out


def to_trash(p):
    rel = rel_of(p)
    slot = os.path.join(trash_dir(), "%s %06d" % (stamp(), int(time.time() * 1000) % 1000000))
    os.makedirs(slot, exist_ok=True)
    with open(os.path.join(slot, ".origine"), "w", encoding="utf-8") as f:
        f.write(rel)
    shutil.move(p, os.path.join(slot, os.path.basename(p)))
    return rel


# ------------------------------------------------------------------ actions

def unique(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists("%s %d%s" % (base, n, ext)):
        n += 1
    return "%s %d%s" % (base, n, ext)


def _may_edit_disk(p):
    """Admins change any disk; a User only the disks in their personal folder."""
    if REQ.role == "admin":
        return
    if not getattr(REQ, "home", ""):
        raise Bad("droits insuffisants", 403)
    home_check(p)


DISK_LOCK = threading.Lock()


def disk_edit(rel, fn, what):
    """Change a ProDOS disk image in place: refused while the card uses it,
    a version kept first, written back atomically with a new date."""
    p = lib_path(rel)
    if not os.path.isfile(p) or os.path.splitext(p)[1][1:].lower() not in cim.DISK_EXT:
        raise Bad(".po, .hdv ou .2mg seulement")
    _may_edit_disk(p)
    L = lib()
    r = rel_of(p)
    t = time.time()
    if t - L.last_write.get(r, 0) < 120 or t - L.last_read.get(r, 0) < 30:
        raise Bad("la carte se sert de ce disque en ce moment : réessayez dans deux minutes")
    with DISK_LOCK:
        try:
            d = prodosw.Disk(p)
            res = fn(d)
        except prodos.ProdosError as e:
            raise Bad(str(e))
        extras.save_version(p, r, force=True)
        old = os.path.getmtime(p)
        tmp = os.path.join(os.path.dirname(p), "." + os.path.basename(p) + ".edit")
        with open(tmp, "wb") as f:
            f.write(d.bytes())
        shutil.copymode(p, tmp)
        os.replace(tmp, p)
        own(p)
        fresh_mtime(p, old)
    weblog("disk %s: %s (by %s; previous state kept as a version)" % (r, what, REQ.user or "admin"))
    return res


def act_disk_check(a):
    p = lib_path(a.get("rel"))
    try:
        d = prodosw.Disk(p)
        return d.check()
    except prodos.ProdosError as e:
        raise Bad(str(e))


def act_disk_repair(a):
    r = disk_edit(a.get("rel"), lambda d: d.repair(), "repaired (bitmap, counts)")
    return {"before": r, "after": prodosw.Disk(lib_path(a.get("rel"))).check()}


def act_disk_mkdir(a):
    name = str(a.get("name") or "").strip()
    return {"name": disk_edit(a.get("rel"), lambda d: d.mkdir(a.get("dir") or "", name), "folder %s made in /%s" % (name.upper(), a.get("dir") or ""))}


def act_disk_delete(a):
    path = str(a.get("path") or "")
    return {"name": disk_edit(a.get("rel"), lambda d: d.delete(path), "%s deleted" % path)}


def disk_add(rel, folder, fname, data):
    """An uploaded file onto a ProDOS disk, its type from NAME#TTAAAA or the extension."""
    stem, ftype, aux, kind = prodosw.file_type_for(fname)
    if kind == "text":
        import unicodedata
        try:
            t = data.decode("utf-8")
        except UnicodeDecodeError:
            t = data.decode("latin-1")
        t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
        data = t.replace("\r\n", "\r").replace("\n", "\r").encode("ascii")
    elif kind == "image":
        script = os.path.join(os.path.dirname(os.path.abspath(cim.__file__)), "img2shr.py")
        work = os.path.join(DATA_DIR, "tmp")
        os.makedirs(work, exist_ok=True)
        src = os.path.join(work, "in" + os.path.splitext(fname)[1].lower())
        out = os.path.join(work, "out.shr")
        with open(src, "wb") as f:
            f.write(data)
        r = subprocess.run([sys.executable, script, src, out], capture_output=True, timeout=180)
        if r.returncode != 0 or not os.path.isfile(out):
            raise Bad("conversion de l'image échouée : %s" % r.stderr.decode("utf-8", "replace")[-200:])
        with open(out, "rb") as f:
            blob = f.read()
        for x in (src, out, os.path.splitext(out)[0] + "_preview.png"):
            try:
                os.remove(x)
            except OSError:
                pass
        data = blob[:32200] + bytes(56) + blob[32200:32712] if len(blob) == 32712 else blob[:32768]
    rsrc = None
    if kind == "rsrc":
        rsrc, data = data, b""
    def go(d):
        key = d.find_dir(folder)
        name = prodosw.prodos_name(stem, {e["name"].upper() for _o, e in d.entries(key)})
        return d.add_file(folder, name, ftype, aux, data, rsrc)
    return disk_edit(rel, go, "file %s added in /%s (%d bytes)" % (os.path.basename(fname), folder, len(data)))


def act_checks_reset(a):
    checks.reset()
    weblog("card checks cleared by %s" % (REQ.user or "admin"))
    return checks.view()


def fresh_mtime(path, old):
    """A disk replaced in place (upload over it, version restored) must not
    keep the old file's Last-Modified second: the card keys its flash cache
    on that header, and a same-size file with the same date would be served
    from the old blocks (Technical Reference, flash warm cache)."""
    t = time.time()
    if old is not None and int(t) <= int(old):
        t = int(old) + 1
    os.utime(path, (t, t))


def act_mycopy(a):
    """A writable copy of a disk for this account: a library disk, or a
    title of the CoGS Catalog Local. It lands in the personal folder (or in
    "Copies" for an account without one); saves and high scores written
    there by the card belong to that copy only."""
    L = lib()
    if a.get("local"):
        if not L.local.enabled:
            raise Bad("Catalogue Local absent")
        src = L.local.find_file(clean_segment(a.get("local"), "nom de fichier"))
        if not src or not os.path.isfile(src):
            raise Bad("introuvable", 404)
        label = "CoGS Catalog Local/" + os.path.basename(src)
    else:
        src = lib_path(a.get("rel"))
        if not os.path.isfile(src):
            raise Bad("pas un fichier")
        if os.path.splitext(src)[1][1:].lower() not in cim.DISK_EXT:
            raise Bad(".po, .hdv ou .2mg seulement")
        label = rel_of(src)
    folder = getattr(REQ, "home", "") or "Copies"
    d = lib_path(folder, must_exist=False)
    home_check(d)
    if not os.path.isdir(d):
        os.makedirs(d)
        own(d)
    dest = unique(os.path.join(d, os.path.basename(src)))
    tmp = os.path.join(d, "." + os.path.basename(dest) + ".copie")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dest)
    own(dest)
    fresh_mtime(dest, None)
    rel = rel_of(dest)
    try:
        extras.set_src(rel, "copie de " + label)
    except Exception:
        pass
    weblog("own copy for %s: %s -> %s" % (getattr(REQ, "user", None) or "admin", label, rel))
    rescan("web: own copy")
    return {"rel": rel, "folder": rel_of(d), "writable": bool(L.writable)}


def home_check(path):
    """An account with a personal folder ("home") writes only inside it."""
    home = getattr(REQ, "home", "")
    if not home:
        return
    h = lib_path(home, must_exist=False)
    if not (path == h or path.startswith(h + os.sep)):
        raise Bad("hors de votre dossier", 403)


def act_new_disk(a):
    folder = lib_path(a.get("folder", ""), allow_root=True)
    home_check(folder)
    if not os.path.isdir(folder):
        raise Bad("dossier introuvable")
    fmt = a.get("format", "po")
    if fmt not in ("po", "2mg", "hdv"):
        raise Bad("format inconnu")
    blocks = int(a.get("blocks") or 0)
    vol = (a.get("volume") or "").strip().upper()
    name = (a.get("file") or "").strip() or vol.title()
    if not os.path.splitext(name)[1].lower() in (".po", ".2mg", ".hdv"):
        name += "." + fmt
    name = clean_segment(name, "nom de fichier")
    if not vol:
        vol = prodos.clean_volume_name(os.path.splitext(name)[0])
    if not prodos.valid_name(vol):
        raise Bad("Nom de volume ProDOS : 1 à 15 caractères, une lettre d'abord, puis lettres, chiffres ou points.")
    path = os.path.join(folder, name)
    if os.path.exists(path):
        raise Bad("Un fichier porte déjà ce nom.")
    try:
        prodos.write_blank(path, vol, blocks, "2mg" if fmt == "2mg" else "po")
    except prodos.ProdosError as e:
        raise Bad(str(e))
    own(path)
    weblog("new blank ProDOS volume /%s, %d blocks: %s" % (vol, blocks, rel_of(path)))
    rescan("web: new disk")
    return {"rel": rel_of(path)}


def act_mkdir(a):
    parent = lib_path(a.get("folder", ""), allow_root=True)
    home_check(parent)
    name = clean_segment(a.get("name"), "nom de dossier")
    if not parent.startswith(lib().root) or (parent == lib().root and name == cim.FILES_SUB):
        raise Bad("nom réservé")
    p = os.path.join(parent, name)
    if os.path.exists(p):
        raise Bad("existe déjà")
    os.makedirs(p)
    own(p)
    weblog("new folder %s" % rel_of(p))
    return {"rel": rel_of(p)}


def act_rename(a):
    p = lib_path(a.get("rel"))
    new = clean_segment(a.get("name"), "nouveau nom")
    if os.path.isfile(p):
        old_ext = os.path.splitext(p)[1].lower()
        if not os.path.splitext(new)[1]:
            new += old_ext
    dest = os.path.join(os.path.dirname(p), new)
    if os.path.exists(dest) and os.path.normcase(dest) != os.path.normcase(p):
        raise Bad("Un fichier porte déjà ce nom.")
    old = rel_of(p)
    os.rename(p, dest)
    extras.moved(old, rel_of(dest))
    if os.path.isdir(dest):
        fix_categories(old, rel_of(dest))
    weblog("renamed %s -> %s" % (old, rel_of(dest)))
    rescan("web: rename")
    return {"rel": rel_of(dest)}


def act_move(a):
    p = lib_path(a.get("rel"))
    folder = lib_path(a.get("folder", ""), allow_root=True)
    if not os.path.isdir(folder):
        raise Bad("dossier introuvable")
    if os.path.isdir(p) and (folder + os.sep).startswith(p + os.sep):
        raise Bad("on ne range pas un dossier dans lui-même")
    dest = os.path.join(folder, os.path.basename(p))
    if os.path.exists(dest):
        raise Bad("Ce dossier contient déjà un fichier de ce nom.")
    old = rel_of(p)
    shutil.move(p, dest)
    extras.moved(old, rel_of(dest))
    if os.path.isdir(dest):
        fix_categories(old, rel_of(dest))
    weblog("moved %s -> %s" % (old, rel_of(dest)))
    rescan("web: move")
    return {"rel": rel_of(dest)}


def fix_categories(old, new):
    L = lib()
    if not L.hub.explicit:
        return                      # defaults follow the folders by themselves
    changed = False
    for c in L.hub.cats:
        if c[0] == old or c[0].startswith(old + "/"):
            c[0] = new + c[0][len(old):]
            changed = True
    if changed:
        L.hub.explicit = True
        L.save_cfg()


def act_delete(a):
    p = lib_path(a.get("rel"))
    if os.path.isdir(p) and a.get("folder_ok") is not True:
        raise Bad("dossier : confirmation manquante")
    rel = to_trash(p)
    weblog("moved to trash: %s" % rel)
    rescan("web: delete")
    return {"rel": rel}


def act_snapshot(a):
    p = lib_path(a.get("rel"))
    home_check(p)
    if not os.path.isfile(p):
        raise Bad("pas un fichier")
    base, ext = os.path.splitext(os.path.basename(p))
    dest = unique(os.path.join(os.path.dirname(p), "%s %s%s" % (base, stamp(), ext)))
    tmp = os.path.join(os.path.dirname(p), "." + os.path.basename(dest) + ".copie")
    shutil.copy2(p, tmp)
    os.replace(tmp, dest)
    own(dest)
    weblog("snapshot %s -> %s" % (rel_of(p), os.path.basename(dest)))
    rescan("web: snapshot")
    return {"rel": rel_of(dest)}


def act_trash_restore(a):
    tid = clean_segment(a.get("id"), "élément")
    slot = os.path.join(trash_dir(), tid)
    with open(os.path.join(slot, ".origine"), encoding="utf-8") as f:
        orig = f.read().strip()
    src = os.path.join(slot, os.path.basename(orig))
    dest = lib_path(orig, must_exist=False, allow_files=True)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    dest = unique(dest)
    shutil.move(src, dest)
    shutil.rmtree(slot, ignore_errors=True)
    weblog("restored from trash: %s" % rel_of(dest))
    rescan("web: restore")
    return {"rel": rel_of(dest)}


def act_trash_empty(a):
    ids = a.get("ids")
    td = trash_dir()
    n = 0
    for t in trash_list():
        if ids and t["id"] not in ids:
            continue
        shutil.rmtree(os.path.join(td, t["id"]), ignore_errors=True)
        n += 1
    weblog("trash: %d item(s) deleted for good" % n)
    return {"deleted": n}


def act_rmdir(a):
    p = lib_path(a.get("rel"))
    if not os.path.isdir(p):
        raise Bad("pas un dossier")
    rel = to_trash(p)
    fix_cats_removed(rel)
    weblog("folder moved to trash: %s" % rel)
    rescan("web: folder deleted")
    return {"rel": rel}


def fix_cats_removed(rel):
    L = lib()
    if not L.hub.explicit:
        return
    before = len(L.hub.cats)
    L.hub.cats = [c for c in L.hub.cats if not (c[0] == rel or c[0].startswith(rel + "/"))]
    if len(L.hub.cats) != before:
        L.hub.explicit = True
        L.save_cfg()


def act_sharing(a):
    L = lib()
    on = bool(a.get("on"))
    if on != L.sharing:
        L.start_sharing() if on else L.stop_sharing()
    return {"sharing": L.sharing}


def act_writable(a):
    lib().set_writable(bool(a.get("on")))
    return {"writable": lib().writable}


def act_rescan(a):
    rescan("rescan (web)")
    return {}


def act_category_toggle(a):
    L = lib()
    path = "/".join(rel_segments(a.get("path")))
    if not path:
        raise Bad("dossier ?")
    L.hub.toggle(path)
    L.save_cfg()
    weblog("category %s: %s" % (L.hub.contains(path) and "on" or "off", path))
    return {"cat": L.hub.contains(path)}


def act_categories(a):
    L = lib()
    cats = []
    for c in a.get("cats") or []:
        path = "/".join(rel_segments(c.get("path")))
        if not path:
            continue
        label = (c.get("label") or "").strip().replace("|", " ").replace("\n", " ")
        if label == cim.last_component(path):
            label = ""
        cats.append([path, label[:cim.HUB_LABEL_MAX] or None])
    with L.lock:
        L.hub.cats = cats
        L.hub.explicit = True
        L.hub.prefix_subfolder = bool(a.get("prefix"))
    L.save_cfg()
    weblog("Apple II categories saved (%d)" % len(cats))
    return {}


def act_categories_reset(a):
    L = lib()
    with L.lock:
        L.hub.explicit = False
        L.hub.prefix_subfolder = False
        L.hub.defaults_from(L.folders)
    L.save_cfg()
    weblog("Apple II categories reset to the top-level folders")
    return {}


def act_reconvert(a):
    L = lib()
    t = L.pictures.find(a.get("served") or "")
    if t is None or t.source == t.blob:
        raise Bad("image introuvable ou déjà au format SHR")
    script = os.path.join(os.path.dirname(os.path.abspath(cim.__file__)), "img2shr.py")
    out = L.conv.shr_path(t.source)
    tmp = out + ".web.shr"
    args = [sys.executable, script, t.source, tmp]
    for k in ("sat", "con", "smooth", "sharp", "gamma"):
        if a.get(k) not in (None, ""):
            args += ["--" + k, "%g" % float(a[k])]
    if a.get("dither"):
        args.append("--dither")
    r = subprocess.run(args, capture_output=True, timeout=180)
    if r.returncode != 0 or not os.path.exists(tmp):
        raise Bad("conversion échouée : %s" % r.stderr.decode("utf-8", "replace")[-300:])
    os.replace(tmp, out)
    try:
        os.remove(os.path.splitext(tmp)[0] + "_preview.png")
    except OSError:
        pass
    weblog("picture reconverted: %s (%s)" % (t.display, " ".join(args[4:]) or "defaults"))
    rescan("web: reconvert")
    return {}


def act_local(a):
    L = lib()
    loc = L.local
    what = a.get("what")
    if what in ("download", "sync"):
        if not loc.start(loc.enabled and "sync" or "download"):
            raise Bad("déjà en cours : %s" % loc.job_line())
    elif what == "stop":
        loc.stop()
    elif what == "reset":
        target = a.get("file")
        if target == "yours":
            ok = loc.start("reset", "yours")
        else:
            if target in loc.added:
                raise Bad("Image ajoutée par vous : aucune copie a2cogs pour la remettre à zéro.")
            if target not in loc.images:
                raise Bad("image inconnue")
            ok = loc.start("reset", [target])
        if not ok:
            raise Bad("déjà en cours : %s" % loc.job_line())
    elif what == "remove":
        if a.get("confirm") != "SUPPRIMER":
            raise Bad("confirmation manquante")
        n = loc.remove()
        if n is None:
            raise Bad("occupé : %s" % loc.job_line())
        return {"deleted": n}
    elif what == "autosync":
        L.auto_sync_on = bool(a.get("on"))
        weblog("Catalog Local auto sync %s (until ACIM restarts)" % (L.auto_sync_on and "on" or "off"))
    else:
        raise Bad("action inconnue")
    return {"job": loc.job_line()}


def local_view():
    loc = lib().local
    if not loc.busy() and not loc.reload_if_changed() and loc.enabled:
        try:
            loc.mark_written()
        except Exception:
            pass
    rows = []
    for t in loc.listed():
        st = loc.status_of(t.file)
        im = loc.images.get(t.file)
        rows.append({"name": t.name, "file": t.file, "cat": t.cat, "host": t.host or "gs",
                     "bytes": t.bytes or (im and im.bytes) or 0, "blocks": t.blocks, "boot": t.boot,
                     "status": st, "featured": t.featured is not None, "need": t.need,
                     "retired": t.retired, "gsalso": t.gsalso})
    s = local_summary()
    s["rows"] = rows
    s["cats"] = [{"k": k, "name": n} for k, n in cim.LOCAL_CATS]
    s["warning"] = (loc.enabled or loc.images) and loc.remove_warning(getattr(REQ, "lang", "fr") == "en" and "the NAS" or "le NAS") or ""
    return s


def files_view():
    L = lib()
    out = []
    for f in cim.files_list(L.root):
        out.append({"alias": f.alias, "name": f.name, "bytes": f.bytes, "mtime": f.mtime})
    return {"files": out, "writable": L.writable, "max": cim.FILES_MAX_BYTES}


def act_files_delete(a):
    L = lib()
    name = clean_segment(a.get("name"))
    f = cim.files_find(L.root, name)
    if not f:
        raise Bad("introuvable", 404)
    rel = to_trash(f.path)
    weblog("files: %s moved to trash" % name)
    with L.lock:
        L.files = cim.files_list(L.root)
    return {"rel": rel}


def hub_preview(kind):
    L = lib()
    if kind == "local":
        return json.loads(L.local.hub_json())
    return json.loads(L.hub_json(kind))


def prodos_catalog(rel, sub):
    p = lib_path(rel)
    try:
        with prodos.Volume(p) as v:
            h = v.header()
            free = v.free_blocks(h)
            ents = v.list_dir(sub)
    except (prodos.ProdosError, OSError, IndexError, struct.error) as e:
        raise Bad("Lecture ProDOS impossible : %s" % e)
    return {"volume": h["name"], "total": h["total"], "free": free, "created": h["created"],
            "path": "/" + h["name"] + ("/" + sub.strip("/") if sub.strip("/") else ""),
            "entries": ents}


def act_convert(a):
    p = lib_path(a.get("rel"))
    v = extras.analyze(p)
    if v["kind"] != "prodos":
        raise Bad("pas un volume ProDOS : conversion impossible")
    dest = extras.convert(p)
    rescan("web: convert")
    return {"rel": rel_of(dest)}


def act_import(a):
    if (a.get("folder") or "").strip("/").lower() == sos.FOLDER:
        a = dict(a, folder=rel_of(sos.ensure_folder()))      # Apple /// disks: the iii folder, made if needed
    folder = lib_path(a.get("folder", ""), allow_root=True)
    if not os.path.isdir(folder):
        raise Bad("dossier introuvable")
    home_check(folder)
    return {"job": extras.start_import(str(a.get("url") or ""), folder, REQ.user)}


def act_import_peek(a):
    return {"peek": extras.peek(str(a.get("url") or ""))}


def disk_rel(a):
    p = lib_path(a.get("rel"))
    if not os.path.isfile(p):
        raise Bad("pas un fichier")
    return p, rel_of(p)


def act_note(a):
    p, rel = disk_rel(a)
    extras.set_note(rel, a.get("note"), REQ.user)
    return {"saved": True}


def act_emu_set(a):
    m = a.get("machine") or ""
    if m not in ("", "a2") and m not in mame.FILES:
        raise Bad("introuvable")
    rel = rel_of(lib_path(a.get("rel", "")))
    extras.set_emu(rel, m)
    return {"rel": rel, "emu": m}


def act_fav(a):
    p, rel = disk_rel(a)
    return {"fav": extras.toggle_fav(rel, REQ.user)}


def act_title(a):
    p, rel = disk_rel(a)
    f = str(a.get("file") or "")
    if f and f not in [t["file"] for t in extras.find_titles(p)]:
        raise Bad("image introuvable sur le disque")
    extras.set_title(rel, f)
    if f:
        try:
            pictures.keep_from_disk(rel, p, f)       # the mosaic and the IIGS show it too
        except Exception:
            pass
    return {"picked": f}


def act_tidy_plan(a):
    """Disks at the top level (or in a given folder) with a suggested folder."""
    L = lib()
    src = str(a.get("folder") or "")
    en = REQ.lang == "en"
    out = []
    with L.lock:
        imgs = [(i.rel_path(), i.display, i.folder) for i in L.disks.images]
    have = {d for d in os.listdir(L.root) if os.path.isdir(os.path.join(L.root, d)) and not d.startswith(".")}
    low = {d.lower(): d for d in have}
    alias = {}                      # "Jeux" -> "Games" when a Games folder is already there
    for fr, eng, _rx in extras.CATS:
        found = low.get(fr.lower()) or low.get(eng.lower())
        alias[fr] = alias[eng] = found or (eng if en else fr)
    for rel, name, folder in imgs:
        if (folder or "") != src:
            continue
        g = extras.guess_category(rel, en)
        g = alias.get(g, g) if g else ""
        if g == src:
            g = ""
        out.append({"rel": rel, "name": name, "guess": g})
    folders = sorted({f for _r, _n, f in imgs if f} | have | set(alias.values()), key=str.lower)
    return {"items": out, "folders": folders}


def act_tidy(a):
    """Move disks into folders (made when missing): [{rel, folder}]."""
    done, errs = 0, []
    for it in (a.get("moves") or [])[:500]:
        try:
            f = str(it.get("folder") or "").strip().strip("/")
            if not f or ".." in f.split("/"):
                continue
            d = os.path.join(lib().root, f)
            home_check(d)
            os.makedirs(d, exist_ok=True)
            act_move({"rel": it.get("rel"), "folder": f})
            done += 1
        except Exception as e:
            errs.append("%s: %s" % (it.get("rel"), e.args[0] if isinstance(e, Bad) else e))
    return {"moved": done, "errors": errs}


def act_watch_check(a):
    watch.check_now()
    return watch.view()


def archive(key):
    """The Archives tab's sources, by the key the page sends."""
    return {"bdx": bdx, "w2gs": sources.W2GS_S, "a2doc": sources.A2DOC_S, "a3": sources.A3_S, "all": everywhere}.get(key or "", asimov)


def act_asimov_build(a):
    src = archive(a.get("src"))
    if src is everywhere:
        raise Bad("choisissez une archive / pick one archive")
    src.start()
    return {"job": dict(src.JOB)}


def act_cover_w2gs(a):
    """The box scan from What is the 2gs? becomes the disk card's picture."""
    _, rel = disk_rel(a)
    it = more.w2gs_item(rel)
    if not it or not it.get("cov") or not it["cov"].startswith(sources.W2GS_S.root):
        raise Bad("introuvable")
    try:
        data = more._fetch(it["cov"])
    except Exception as e:
        raise Bad("What is the 2gs? ne répond pas : %s" % e)
    extras.set_shot(rel, data)
    return {}


def _disk_names(p, rel):
    L = lib()
    with L.lock:
        im = next((i for i in L.disks.images if i.rel_path() == rel), None)
    names = [im.display, im.volume] if im else []
    return names + [os.path.splitext(os.path.basename(p))[0]]


def act_cover_find(a):
    p, rel = disk_rel(a)
    covers.forget(rel)
    found = covers.find(rel, _disk_names(p, rel))
    if not found:
        raise Bad("aucune jaquette trouvée pour ce nom dans le catalogue a2cogs")
    return covers.info(rel)


def act_pic_find(a):
    """Look again, everywhere: the cover, then the other sources."""
    p, rel = disk_rel(a)
    covers.forget(rel)
    pictures.forget(rel)
    if not pictures.look(rel, p, _disk_names(p, rel)):
        raise Bad("aucune image trouvée pour ce nom")
    return dict(covers.info(rel), **pictures.info(rel))


def act_pic_search(a):
    p, rel = disk_rel(a)
    return pictures.search(rel, p, _disk_names(p, rel), str(a.get("q") or "").strip()[:80])


def act_pic_choose(a):
    p, rel = disk_rel(a)
    try:
        data = pictures.candidate(str(a.get("id") or ""))
    except Exception as e:
        raise Bad("image illisible : %s" % e)
    if not data:
        raise Bad("introuvable")
    extras.set_shot(rel, data)
    return {}


def act_cover_iigs(a):
    p, rel = disk_rel(a)
    L = lib()
    with L.lock:
        im = next((i for i in L.disks.images if i.rel_path() == rel), None)
    home_check(os.path.join(L.root, covers.FOLDER))
    dest = covers.put_on_iigs(rel, im.display if im else os.path.splitext(os.path.basename(p))[0], L.root)
    rescan("web: cover")
    return {"rel": dest}


def act_shot_clear(a):
    p, rel = disk_rel(a)
    extras.clear_shot(rel)
    return {"cleared": True}


def act_version_keep(a):
    p, rel = disk_rel(a)
    home_check(p)
    d = extras.save_version(p, rel, force=True)
    if not d:
        raise Bad("versions désactivées")
    weblog("version kept by hand: %s" % rel)
    return {"versions": extras.list_versions(rel)}


def act_version_restore(a):
    p, rel = disk_rel(a)
    extras.restore_version(rel, str(a.get("id") or ""), p)
    rescan("web: restore")
    return {"versions": extras.list_versions(rel)}


def card_view(rel_in):
    p = lib_path(rel_in)
    rel = rel_of(p)
    out = extras.card(rel, REQ.user)
    out["rel"] = rel
    out["versions"] = extras.list_versions(rel)
    out.update(covers.info(rel))
    out.update(pictures.info(rel))
    out["keep"] = extras.keep_versions()
    out["info"] = more.info(rel)
    out["caps"] = more.captures(rel)
    out["manuals"] = more.manuals_for(rel)
    out["manual_kept"] = bool(more.manual_path(rel))
    out["docs"] = {"built": more.DOCS.get("built", 0), "on": more.DOCS_JOB["on"], "n": len(more.DOCS.get("items") or [])}
    out["next"] = any(n["rel"] == rel for n in more.D["next"])
    w = more.w2gs_item(rel)
    out["w2gs"] = {"page": w["page"], "cov": bool(w.get("cov"))} if w else None
    is_disk = os.path.splitext(p)[1][1:].lower() in cim.DISK_EXT
    out["titles"] = extras.find_titles(p) if is_disk else []
    out["title"] = extras.find_title(p, rel) if is_disk else None
    try:
        with prodos.Volume(p) as v:
            h = v.header()
            out["volume"] = h.get("name")
            out["total"] = h.get("total")
            out["free"] = v.free_blocks(h)
    except Exception:
        pass
    return out


# ------------------------------------------------------------------ compilations

INSPECT = {}                         # rel -> (mtime, size, info)


def _inspect(path, rel):
    try:
        st = os.stat(path)
    except OSError:
        return None
    k = (st.st_mtime, st.st_size)
    hit = INSPECT.get(rel)
    if hit and hit[0] == k:
        return hit[1]
    info = compil.inspect(path)
    INSPECT[rel] = (k, info)
    return info


def act_compile_plan(a):
    """Every disk of the library with what it brings to a compilation."""
    L = lib()
    with L.lock:
        imgs = [(i.rel_path(), i.display, i.path, i.folder) for i in L.disks.images]
    games, boots = [], []
    for rel, name, path, folder in imgs:
        if os.path.splitext(path)[1].lower() not in (".po", ".2mg", ".hdv"):
            continue
        info = _inspect(path, rel)
        if not info:
            continue
        if info["prodos24"]:
            boots.append({"rel": rel, "name": name, "version": info["prodos24"],
                          "best": (info["quit"], not info["ok"], "prodos" in name.lower())})
        games.append({"rel": rel, "name": name, "folder": folder or "", "ok": info["ok"], "why": info["why"],
                      "blocks": info["used"], "volume": info["volume"],
                      "start": (info["system"] or [""])[0]})
    games.sort(key=lambda g: (not g["ok"], g["name"].lower()))
    boots.sort(key=lambda b: (b.pop("best"), b["version"]), reverse=True)
    return {"games": games, "boots": boots, "max": compil.MAX_BLOCKS, "slots": compil.ROOT_SLOTS - 2,
            "home": getattr(REQ, "home", "") or ""}


def act_compile(a):
    L = lib()
    vol = prodos.clean_volume_name(str(a.get("volume") or "COMPIL")).upper()
    if not prodos.valid_name(vol):
        raise Bad("Nom de volume ProDOS : 1 à 15 caractères, une lettre d'abord, puis lettres, chiffres ou points.")
    rels = [str(r) for r in (a.get("games") or [])][:compil.ROOT_SLOTS]
    if not rels:
        raise Bad("choisissez au moins un jeu")
    boot_p, _br = disk_rel({"rel": a.get("boot")})
    games = []
    with L.lock:
        names = {i.rel_path(): i.display for i in L.disks.images}
    for r in rels:
        p, rel = disk_rel({"rel": r})
        games.append((p, names.get(rel, os.path.basename(p))))
    folder = getattr(REQ, "home", "") or "Compilations"
    d = lib_path(folder, must_exist=False)
    home_check(d)
    name = clean_segment(str(a.get("file") or vol.title()).strip() + ".hdv", "nom de fichier")
    path = os.path.join(d, name)
    if os.path.exists(path):
        raise Bad("Un fichier porte déjà ce nom.")
    try:
        data, rep = compil.build(vol, boot_p, games, 65535 if a.get("full") else None)
    except prodos.ProdosError as e:
        msg = str(e).replace("not a ProDOS game disk", "pas un disque de jeu ProDOS")
        raise Bad({"too many": "trop de jeux (%d au plus)" % (compil.ROOT_SLOTS - 2),
                   "too big": "trop gros pour 32 Mo : retirez des jeux",
                   "full": "trop gros pour 32 Mo : retirez des jeux",
                   "boot disk has no ProDOS 2.4": "le disque de démarrage n'a pas ProDOS 2.4"}.get(msg, msg))
    if not os.path.isdir(d):
        os.makedirs(d)
        own(d)
    tmp = os.path.join(d, "." + name + ".new")
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    own(path)
    weblog("compilation /%s, %d game(s), %d blocks: %s" % (vol, len(games), rep["blocks"], rel_of(path)))
    rescan("web: compilation")
    rep["rel"] = rel_of(path)
    return rep


# ------------------------------------------------------------------ backup

def act_backup_config(a):
    try:
        backup.configure(on=a.get("on"), d=a.get("dir"), scope=a.get("scope"))
    except ValueError:
        raise Bad("le dossier de sauvegarde ne peut pas être dans la bibliothèque")
    return backup.view()


def act_backup_run(a):
    if backup.check_dir(backup.CFG["dir"]):
        raise Bad("le dossier de sauvegarde ne peut pas être dans la bibliothèque")
    threading.Thread(target=backup.run, kwargs={"force": True}, daemon=True).start()
    time.sleep(0.5)
    return backup.view()


def act_dupes(a):
    return dupes.scan()


def act_wish_list(a):
    return wishes.view()


def act_wish_add(a):
    try:
        w = wishes.add(str(a.get("title") or ""), REQ.user, str(a.get("src") or ""))
    except ValueError:
        raise Bad("titre trop court")
    return {"id": w["id"]}


def act_wish_del(a):
    wishes.remove(str(a.get("id") or ""))
    return wishes.view()


def act_wish_seen(a):
    wishes.mark_seen(str(a.get("id") or ""))
    return wishes.view()


# ------------------------------------------------------------------ 1.11: more.py

def act_daily(a):
    return {"daily": more.daily()}


def act_daily_next(a):
    return {"daily": more.daily_next()}


def act_info_set(a):
    _, rel = disk_rel(a)
    return {"info": more.set_info(rel, a.get("info") or {})}


def act_manuals(a):
    _, rel = disk_rel(a)
    if a.get("build"):
        more.docs_start()
    return {"manuals": more.manuals_for(rel), "docs": dict(more.DOCS_JOB, built=more.DOCS.get("built", 0),
                                                           n=len(more.DOCS.get("items") or []))}


def act_manual_keep(a):
    _, rel = disk_rel(a)
    try:
        more.manual_keep(rel, str(a.get("url") or ""))
    except ValueError as e:
        raise Bad({"too big": "manuel trop gros (64 Mo max)"}.get(str(e), "adresse refusée"))
    except Exception as e:
        raise Bad("Asimov ne répond pas : %s" % e)
    weblog("manual kept for %s" % rel)
    return {"info": more.info(rel)}


def act_manual_forget(a):
    _, rel = disk_rel(a)
    p = more.manual_path(rel)
    if p:
        to_trash(p)
    return {"info": more.set_info(rel, {"manual": ""})}


def act_capture_del(a):
    _, rel = disk_rel(a)
    more.capture_delete(rel, str(a.get("name") or ""))
    return {"caps": more.captures(rel)}


def act_capture_use(a):
    _, rel = disk_rel(a)
    try:
        more.capture_promote(rel, str(a.get("name") or ""))
    except ValueError:
        raise Bad("introuvable")
    return {}


def act_next_list(a):
    return {"next": more.next_view(), "max": more.NEXT_MAX}


def act_next_add(a):
    _, rel = disk_rel(a)
    if os.path.splitext(rel)[1][1:].lower() not in cim.DISK_EXT:
        raise Bad("pas une image disque")
    weblog("play next: %s (%s)" % (rel, REQ.user or "-"))
    return {"next": more.next_add(rel, REQ.user), "max": more.NEXT_MAX}


def act_next_del(a):
    return {"next": more.next_remove(str(a.get("rel") or "")), "max": more.NEXT_MAX}


def act_music(a):
    L = lib()
    with L.lock:
        tracks = [{"served": t.served, "name": t.display, "folder": t.folder, "secs": t.secs()} for t in L.audio.tracks]
    return {"playlists": more.playlists_view(), "stations": more.D["stations"], "tracks": tracks}


def act_playlist_save(a):
    return {"playlists": more.playlist_save(str(a.get("id") or ""), a.get("name"), a.get("tracks") or [])}


def act_playlist_del(a):
    return {"playlists": more.playlist_delete(str(a.get("id") or ""))}


def act_stations_save(a):
    return {"stations": more.stations_save(a.get("stations") or [])}


def act_wall(a):
    try:
        days = max(1, min(120, int(a.get("days") or 7)))
    except ValueError:
        days = 7
    return {"wall": more.wall(days)}


def act_card_name(a):
    more.name_card(str(a.get("card") or ""), a.get("name"))
    return {"wall": more.wall(int(a.get("days") or 7))}


# ------------------------------------------------------------------ 1.12: update from the console

UPD_ERR = {"no manifest": "GitHub ne répond pas", "blocked": "cette version demande une reconstruction de l'image Docker",
           "up to date": "déjà à jour", "nothing to undo": "rien à annuler"}


def act_update_check(a):
    return {"self": selfupdate.check()}


def act_update_install(a):
    try:
        selfupdate.install()
    except ValueError as e:
        raise Bad(next((v for k, v in UPD_ERR.items() if str(e).startswith(k)), str(e)))
    weblog("update to CoED %s asked by %s" % ((selfupdate.INFO.get("manifest") or {}).get("version", "?"), REQ.user or "-"))
    return {"self": selfupdate.view()}


def act_update_rollback(a):
    try:
        selfupdate.rollback()
    except ValueError as e:
        raise Bad(UPD_ERR.get(str(e), str(e)))
    return {"self": selfupdate.view()}


# ------------------------------------------------------------------ HTTP

ROLE_RANK = {"guest": 0, "user": 1, "admin": 2}
ACTION_ROLE = {"newdisk": "user", "snapshot": "user", "mycopy": "user", "disk/check": "guest", "disk/repair": "user", "disk/mkdir": "user", "disk/delete": "user", "mkdir": "user", "convert": "user", "import": "user", "import/peek": "user",
               "note": "user", "fav": "guest", "shot/clear": "user", "title": "user", "cover/find": "user", "pic/find": "user", "pic/search": "user", "pic/choose": "user", "cover/iigs": "user", "cover/w2gs": "user", "tidy/plan": "user", "tidy": "user", "compile/plan": "user", "dupes": "user", "wish/list": "guest", "wish/add": "user", "wish/del": "user", "wish/seen": "user", "compile": "user", "version/keep": "user",
               "daily": "guest", "daily/next": "guest", "info/set": "user", "manuals": "guest", "manual/keep": "user",
               "manual/forget": "user", "capture/del": "user", "capture/use": "user", "next/list": "guest",
               "next/add": "user", "next/del": "user", "music": "guest", "playlist/save": "user",
               "playlist/del": "user", "stations/save": "user", "wall": "guest", "bul": "guest", "bul/msg/add": "user", "bul/msg/del": "user", "iii": "guest", "iii/setup": "user", "iii/gather": "user", "emu/mame": "guest", "emu/set": "user"}   # everything else: admin

ACTIONS = {
    "sharing": act_sharing, "writable": act_writable, "rescan": act_rescan,
    "newdisk": act_new_disk, "mkdir": act_mkdir, "rename": act_rename, "move": act_move,
    "delete": act_delete, "rmdir": act_rmdir, "snapshot": act_snapshot, "mycopy": act_mycopy,
    "trash/restore": act_trash_restore, "trash/empty": act_trash_empty,
    "category": act_category_toggle, "categories": act_categories,
    "categories/reset": act_categories_reset, "reconvert": act_reconvert,
    "local": act_local, "files/delete": act_files_delete,
    "convert": act_convert, "import": act_import, "import/peek": act_import_peek, "note": act_note, "fav": act_fav,
    "shot/clear": act_shot_clear, "title": act_title, "tidy/plan": act_tidy_plan, "tidy": act_tidy, "wish/list": act_wish_list, "wish/add": act_wish_add, "wish/del": act_wish_del, "wish/seen": act_wish_seen, "dupes": act_dupes, "backup/config": act_backup_config, "backup/run": act_backup_run, "compile/plan": act_compile_plan, "compile": act_compile, "watch/check": act_watch_check, "asimov/build": act_asimov_build, "cover/find": act_cover_find, "pic/find": act_pic_find, "pic/search": act_pic_search, "pic/choose": act_pic_choose, "cover/iigs": act_cover_iigs, "version/keep": act_version_keep, "version/restore": act_version_restore,
    "daily": act_daily, "daily/next": act_daily_next, "info/set": act_info_set, "manuals": act_manuals,
    "manual/keep": act_manual_keep, "manual/forget": act_manual_forget, "capture/del": act_capture_del,
    "capture/use": act_capture_use, "next/list": act_next_list, "next/add": act_next_add, "next/del": act_next_del,
    "music": act_music, "playlist/save": act_playlist_save, "playlist/del": act_playlist_del,
    "stations/save": act_stations_save, "wall": act_wall, "checks/reset": act_checks_reset,
    "disk/check": act_disk_check, "disk/repair": act_disk_repair, "disk/mkdir": act_disk_mkdir, "disk/delete": act_disk_delete, "card/name": act_card_name,
    "cover/w2gs": act_cover_w2gs, "update/check": act_update_check, "update/install": act_update_install, "update/rollback": act_update_rollback,
    "bul": bulletin.act_view, "bul/find": bulletin.act_find, "bul/set": bulletin.act_set,
    "bul/feed/add": bulletin.act_feed_add, "bul/feed/del": bulletin.act_feed_del,
    "bul/msg/add": bulletin.act_msg_add, "bul/msg/del": bulletin.act_msg_del,
    "iii": lambda a: {"iii": sos.view()}, "iii/setup": sos.act_setup, "iii/gather": sos.act_gather,
    "emu/mame": lambda a: {"mame": mame.view()}, "emu/get": mame.act_get, "emu/set": act_emu_set,
}


class Web(BaseHTTPRequestHandler):
    server_version = "CoED/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # -- plumbing
    def send(self, code, body, ctype="application/json; charset=utf-8", extra=()):
        if isinstance(body, dict) and "error" in body and getattr(REQ, "lang", "fr") == "en":
            body = dict(body, error=english(body["error"]))
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return None

    def client_ip(self):
        """The browser's address. Behind a reverse proxy (DSM, nginx,
        Caddy) the peer is the proxy, so the forwarded address counts."""
        peer = self.client_address[0].replace("::ffff:", "")
        fwd = self.headers.get("X-Forwarded-For") or self.headers.get("X-Real-IP") or ""
        if not fwd:
            m = re.search(r'for="?\[?([0-9a-fA-F.:]+)', self.headers.get("Forwarded") or "")
            fwd = m and m.group(1) or ""
        fwd = fwd.split(",")[0].strip().replace("::ffff:", "")
        if fwd and (cim.is_private_ipv4(peer) or peer in ("::1",) or peer.startswith("fe80")):
            return fwd
        return peer

    def guard(self, public=False):
        """Who is asking. Sets REQ.user / REQ.role. public: the page and
        the font load before login."""
        lang = self.cookie("coedlang")
        if lang not in ("fr", "en"):
            al = (self.headers.get("Accept-Language") or "").lower()
            lang = al.startswith("fr") and "fr" or "en"
        REQ.lang = lang
        REQ.user, REQ.role, REQ.home = None, None, ""
        ip = self.client_ip()
        lan = cim.is_private_ipv4(ip) or ip == "::1" or ip.startswith("fe80")
        if not ACCOUNTS.enabled:
            if not lan:
                self.send(403, {"error": "réservé au réseau local"})
                return False
            REQ.role = "admin"
        else:
            name, u = ACCOUNTS.from_token(self.cookie("coed") or "")
            if u:
                REQ.user, REQ.role = name, u.get("role", "guest")
                REQ.home = u.get("home", "") if REQ.role == "user" else ""
            elif not public:
                self.send(401, {"error": "connexion requise"})
                return False
        if self.command in ("POST", "PUT") and self.headers.get("X-CoED") != "1":
            self.send(403, {"error": "requête refusée"})
            return False
        if cim.LIB is None and not public:
            self.send(503, {"error": "ACIM démarre…"}, extra=[("Retry-After", "2")])
            return False
        return True

    def need(self, role):
        if ROLE_RANK.get(REQ.role or "", -1) < ROLE_RANK[role]:
            raise Bad("droits insuffisants", 403)

    def session_cookie(self, value, age):
        secure = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
        return ("Set-Cookie", "coed=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Strict%s" % (
            value, age, secure and "; Secure" or ""))

    def query(self):
        u = urllib.parse.urlsplit(self.path)
        return urllib.parse.unquote(u.path), dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))

    def body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 1 << 20:
            raise Bad("trop gros")
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def send_file(self, path, name, ctype="application/octet-stream", inline=False):
        size = os.path.getsize(path)
        disp = "%s; filename*=UTF-8''%s" % (inline and "inline" or "attachment", urllib.parse.quote(name))
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", disp)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile, 256 * 1024)

    def static(self, path):
        name = path.strip("/") or "index.html"
        if "/" in name.replace("fonts/", "", 1) or name.startswith("."):
            return self.send(404, {"error": "?"})
        p = os.path.join(STATIC, name)
        if not os.path.isfile(p):
            return self.send(404, {"error": "?"})
        ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
        if p.endswith(".ttf"):
            ctype = "font/ttf"
        elif p.endswith(".webmanifest"):
            ctype = "application/manifest+json"
        with open(p, "rb") as f:
            data = f.read()
        if ctype.startswith("text/"):
            ctype += "; charset=utf-8"
        self.send(200, data, ctype)

    def emu(self, name):
        """The Apple //e emulator (apple2js, MIT), built into the Docker image."""
        name = urllib.parse.unquote(name) or "apple2jse.html"
        parts = name.split("/")
        if any(x in ("", ".", "..") or x.startswith(".") for x in parts) or not EMU_DIR:
            return self.send(404, {"error": "?"})
        p = os.path.join(EMU_DIR, *parts)
        if not os.path.isfile(p):
            return self.send(404, {"error": "?"})
        ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        with open(p, "rb") as f:
            data = f.read()
        if name.endswith(".html") and b"</body>" in data:
            # CoED's capture button (coed/static/coed-emu.js), apple2js untouched on disk
            data = data.replace(b"</body>", b'<script src="/coed-emu.js"></script></body>', 1)
        self.send(200, data, ctype)

    def mame_file(self, name):
        """A file of the IIGS or Apple /// emulator (mame.py). After login
        only: the machine's ROM is among them. The browser may keep them:
        they are pinned, and mame.html asks by version."""
        p = mame.path_of(name)
        if not p:
            return self.send(404, {"error": "introuvable"})
        with open(p, "rb") as f:
            data = f.read()
        self.send_response(200)
        if name.endswith(".gz"):
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Type", "text/javascript; charset=utf-8" if name.endswith(".js.gz") else
                         "application/wasm" if name.endswith(".wasm.gz") else "application/zip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=2592000")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    # -- verbs
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path, q = self.query()
        public = not path.startswith("/api/") and not path.startswith("/dl/") or path == "/api/whoami"
        if not self.guard(public):
            return
        try:
            if path == "/api/whoami":
                return self.send(200, {"user": REQ.user, "role": REQ.role, "accounts": ACCOUNTS.enabled,
                                       "app": APP_NAME, "lang": REQ.lang, "home": getattr(REQ, "home", ""),
                                       "version": VERSION, "emu": bool(EMU_DIR),
                                       "mame": {m: mame.ready(m) for m in mame.FILES}})
            if path.startswith("/emu/"):
                return self.emu(path[len("/emu/"):])
            if not path.startswith("/api/") and not path.startswith("/dl/"):
                return self.static(path)
            if path == "/api/users":
                self.need("admin")
                return self.send(200, ACCOUNTS.listing())
            if path == "/api/status":
                return self.send(200, status())
            if path == "/api/library":
                return self.send(200, library_view())
            if path == "/api/live":
                return self.send(200, live(int(q.get("since") or 0)))
            if path == "/api/a2":
                return self.send(200, dict(a2.view(REQ.user), gs=gs.view()))
            if path in ("/dl/a2/COED.po", "/dl/gs/COEDGS.po"):
                try:
                    data = gs.floppy() if path == "/dl/gs/COEDGS.po" else a2.floppy()
                except prodos.ProdosError:
                    raise Bad("ProDOS 2.4 introuvable, et son téléchargement a échoué : réessayez dans 10 minutes")
                return self.send(200, data, "application/octet-stream",
                                 [("Content-Disposition", "attachment; filename=" + path.rsplit("/", 1)[1])])
            if path == "/api/activity":
                return self.send(200, activity.view())
            if path == "/api/checks":
                return self.send(200, checks.view())
            if path == "/dl/settings":
                self.need("admin")
                data, _info = settings.build()
                weblog("settings downloaded by %s" % (REQ.user or "admin"))
                return self.send(200, data, "application/zip",
                                 [("Content-Disposition", "attachment; filename=coed-settings-%s.zip" % time.strftime("%Y-%m-%d"))])
            if path == "/api/sizes":
                return self.send(200, [{"label": l, "blocks": b} for l, b in SIZES])
            if path == "/api/hub":
                return self.send(200, hub_preview(q.get("kind", "disks")))
            if path == "/api/categories":
                L = lib()
                return self.send(200, [{"path": p, "label": l or ""} for p, l in L.hub.cats])
            if path == "/api/local":
                return self.send(200, local_view())
            if path == "/api/files":
                return self.send(200, files_view())
            if path == "/api/trash":
                return self.send(200, trash_list())
            if path == "/api/catalog":
                return self.send(200, prodos_catalog(q.get("rel", ""), q.get("dir", "")))
            if path == "/api/asimov":
                src = archive(q.get("src"))
                return self.send(200, src.view(q.get("q", ""), q.get("cat", ""), q.get("m", ""), q.get("fit", ""), q.get("page") or 0))
            if path == "/api/cover":
                p = covers.cached(rel_of(lib_path(q.get("rel", ""))))
                if not p:
                    raise Bad("introuvable")
                with open(p, "rb") as f:
                    return self.send(200, f.read(), "application/octet-stream")
            if path == "/api/pic":
                p = pictures.cached(rel_of(lib_path(q.get("rel", ""))))
                if not p:
                    raise Bad("introuvable")
                with open(p, "rb") as f:
                    return self.send(200, f.read(), "image/png")
            if path in ("/api/pic/disk", "/api/pic/candidate"):
                try:
                    if path == "/api/pic/disk":
                        p = lib_path(q.get("rel", ""))
                        t = next(t for t in extras.find_titles(p) if t["file"] == q.get("file", ""))
                        data = pictures.png(pictures.draw(t["kind"], pictures.read_on_disk(p, t["file"])))
                    else:
                        data = pictures.candidate(q.get("id", ""))
                except Exception:
                    data = None
                if not data:
                    raise Bad("introuvable")
                return self.send(200, data, "image/png")
            if path == "/api/card":
                return self.send(200, card_view(q.get("rel", "")))
            if path == "/api/capture":
                p = more.capture_path(q.get("name", ""))
                if not p:
                    raise Bad("introuvable")
                with open(p, "rb") as f:
                    return self.send(200, f.read(), "image/png")
            if path == "/api/manual":
                rel = rel_of(lib_path(q.get("rel", "")))
                p = more.manual_path(rel)
                if not p:
                    raise Bad("introuvable")
                ct = p.endswith(".pdf") and "application/pdf" or "text/plain; charset=utf-8"
                return self.send_file(p, os.path.splitext(os.path.basename(rel))[0] + os.path.splitext(p)[1], ct, inline=True)
            if path == "/api/shot":
                p = lib_path(q.get("rel", ""))
                with open(extras.shot_file(rel_of(p)), "rb") as f:
                    return self.send(200, f.read(), "image/png")
            if path.startswith("/dl/mame/"):
                return self.mame_file(path[len("/dl/mame/"):])
            if path.startswith("/dl/emu/"):
                p = lib_path(urllib.parse.unquote(path[len("/dl/emu/"):]))
                if not os.path.isfile(p):
                    raise Bad("introuvable")
                img = None if q.get("raw") else extras.emu_image(p)      # raw: for MAME, which takes every size
                if img:
                    return self.send(200, img, "application/octet-stream")
                return self.send_file(p, os.path.basename(p))
            if path == "/dl/version":
                p = lib_path(q.get("rel", ""))
                vp = extras.version_file(rel_of(p), q.get("id", ""))
                base, ext = os.path.splitext(os.path.basename(p))
                return self.send(200, open(vp, "rb").read(), "application/octet-stream",
                                 [("Content-Disposition", "attachment; filename*=UTF-8''%s" % urllib.parse.quote(
                                     "%s %s%s" % (base, os.path.splitext(q.get("id", ""))[0], ext)))])
            if path in ("/api/view", "/api/view/raw"):
                p = lib_path(q.get("rel", ""))
                try:
                    with prodos.Volume(p) as v:
                        e, data = v.read_file(q.get("file", ""))
                except prodos.ProdosError as x:
                    raise Bad(str(x))
                if path == "/api/view/raw":
                    pic = viewer.picture(e, data)
                    if not pic:
                        raise Bad("pas une image")
                    return self.send(200, pic[1], "application/octet-stream")
                r = viewer.view(e, data)
                r.update(name=e["name"], type=e["type_name"], aux=e["aux"], eof=len(data))
                return self.send(200, r)
            if path == "/api/extract":
                p = lib_path(q.get("rel", ""))
                with prodos.Volume(p) as v:
                    e, data = v.read_file(q.get("file", ""))
                tmp_name = "%s#%02X%04X" % (e["name"], e["type"], e["aux"])
                self.send(200, data, "application/octet-stream",
                          [("Content-Disposition", "attachment; filename*=UTF-8''%s" % urllib.parse.quote(tmp_name))])
                return
            if path == "/api/blob":
                L = lib()
                cat = q.get("kind") == "audio" and L.audio or L.pictures
                t = cat.find(q.get("served", ""))
                if t is None:
                    raise Bad("introuvable", 404)
                return self.send_file(t.blob, os.path.basename(t.served), inline=True)
            if path.startswith("/dl/files/"):
                f = cim.files_find(lib().root, clean_segment(path[len("/dl/files/"):]))
                if not f:
                    raise Bad("introuvable", 404)
                return self.send_file(f.path, f.name)
            if path.startswith("/dl/local/"):
                p = lib().local.find_file(path[len("/dl/local/"):])
                if not p:
                    raise Bad("introuvable", 404)
                return self.send_file(p, os.path.basename(p))
            if path.startswith("/dl/"):
                p = lib_path(path[len("/dl/"):])
                if not os.path.isfile(p):
                    raise Bad("pas un fichier")
                return self.send_file(p, os.path.basename(p))
            self.send(404, {"error": "?"})
        except Bad as e:
            self.send(e.code, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self.send(500, {"error": "%s: %s" % (e.__class__.__name__, e)})

    def do_POST(self):
        path, q = self.query()
        if not self.guard(public=path in ("/api/login", "/api/logout", "/api/lang")):
            return
        try:
            name = path[len("/api/"):] if path.startswith("/api/") else ""
            if name == "lang":
                lang = self.body_json().get("lang") == "fr" and "fr" or "en"
                return self.send(200, {"ok": True}, extra=[("Set-Cookie", "coedlang=%s; Path=/; Max-Age=31536000; SameSite=Strict" % lang)])
            if name == "login":
                a = self.body_json()
                u, why = ACCOUNTS.check(str(a.get("user") or "").strip(), str(a.get("password") or ""), self.client_ip())
                if not u:
                    raise Bad(why == "locked" and "trop d'essais" or "identifiants incorrects", 401)
                n = str(a.get("user")).strip()
                lib() and lib().log("CoED: %s logged in from %s" % (n, self.client_ip()))
                return self.send(200, {"ok": True, "user": n, "role": u.get("role")},
                                 extra=[self.session_cookie(ACCOUNTS.token(n), auth.SESSION_DAYS * 86400)])
            if name == "logout":
                return self.send(200, {"ok": True}, extra=[self.session_cookie("", 0)])
            if name in ("users/set", "users/delete"):
                self.need("admin")
                a = self.body_json()
                who = str(a.get("name") or "").strip()
                admins = ACCOUNTS.admins()
                if name == "users/delete":
                    if who in admins and len(admins) == 1:
                        raise Bad("dernier admin")
                    ACCOUNTS.delete(who)
                    weblog("account removed: %s" % who)
                else:
                    role = a.get("role") or None
                    if who in admins and len(admins) == 1 and role and role != "admin":
                        raise Bad("dernier admin")
                    home = a.get("home")
                    if home is not None:
                        home = str(home).strip().strip("/")
                        if home:
                            hp = lib_path(home, must_exist=False)
                            os.makedirs(hp, exist_ok=True)
                            own(hp)
                            home = rel_of(hp)
                            rescan("web: personal folder")
                    try:
                        ACCOUNTS.set(who, a.get("password") or None, role, home)
                    except ValueError as e:
                        raise Bad({"name": "nom de compte", "password": "mot de passe : 6 caractères minimum",
                                   "role": "rôle"}[str(e)])
                    weblog("account %s saved (%s)" % (who, ACCOUNTS.users[who]["role"]))
                extra = []
                if REQ.user == who and name == "users/set" and a.get("password"):
                    extra = [self.session_cookie(ACCOUNTS.token(who), auth.SESSION_DAYS * 86400)]
                return self.send(200, {"ok": True, "users": ACCOUNTS.listing()}, extra=extra)
            if name == "a2/pin":
                if not REQ.user:
                    raise Bad("connexion requise", 401)
                try:
                    a2.set_pin(REQ.user, self.body_json().get("pin"))
                except ValueError:
                    raise Bad("code : 4 à 8 chiffres")
                weblog("Apple II code set for %s" % REQ.user)
                return self.send(200, {"ok": True, "a2": dict(a2.view(REQ.user), gs=gs.view())})
            fn = ACTIONS.get(name)
            if fn is None:
                return self.send(404, {"error": "?"})
            self.need(ACTION_ROLE.get(name, "admin"))
            res = fn(self.body_json())
            self.send(200, dict(ok=True, **(res or {})))
        except Bad as e:
            self.send(e.code, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self.send(500, {"error": "%s: %s" % (e.__class__.__name__, e)})

    def do_PUT(self):
        """Uploads: PUT /api/upload?folder=X&name=Y (library) or ?to=files."""
        if not self.guard():
            return
        try:
            path, q = self.query()
            if path != "/api/upload":
                return self.send(404, {"error": "?"})
            n = int(self.headers.get("Content-Length") or -1)
            if n < 0:
                raise Bad("taille inconnue", 411)
            if q.get("to") == "shot":
                self.need("user")
                if n > 12 * 1024 * 1024:
                    raise Bad("image trop grosse")
                p = lib_path(q.get("rel", ""))
                extras.set_shot(rel_of(p), self.rfile.read(n))
                return self.send(200, {"ok": True})
            if q.get("to") == "disk":
                self.need("user")
                if n > 16 * 1024 * 1024:
                    raise Bad("16 Mo au plus dans un fichier ProDOS")
                fname = clean_segment(q.get("name"), "nom de fichier")
                res = disk_add(q.get("rel", ""), q.get("dir", ""), fname, self.rfile.read(n))
                return self.send(200, {"ok": True, "name": res})
            if q.get("to") == "settings":
                self.need("admin")
                if n > settings.MAX_TOTAL:
                    raise Bad(".zip trop gros")
                try:
                    r = settings.restore(self.rfile.read(n), REQ.user)
                except ValueError as e:
                    raise Bad(str(e))
                return self.send(200, dict(r, ok=True))
            if q.get("to") == "capture":
                self.need("user")
                if n > 4 * 1024 * 1024:
                    raise Bad("image trop grosse")
                rel = rel_of(lib_path(q.get("rel", "")))
                try:
                    name = more.add_capture(rel, self.rfile.read(n))
                except ValueError:
                    raise Bad("PNG seulement")
                # the disk's first picture goes on its card at once; one that is
                # already there is only replaced when the user says so
                pic = q.get("auto") == "1" and not extras.META.get(rel, {}).get("shot")
                if pic:
                    more.capture_promote(rel, name)
                weblog("emulator capture for %s" % rel)
                return self.send(200, {"ok": True, "name": name, "pic": bool(pic), "caps": more.captures(rel)})
            name = clean_segment(q.get("name"), "nom de fichier")
            self.need(q.get("to") == "local" or q.get("replace") == "1" and "admin" or "user")
            L = lib()
            if q.get("to") == "files":
                if n > cim.FILES_MAX_BYTES:
                    raise Bad("4 Mo maximum dans files")
                folder = os.path.join(L.root, cim.FILES_SUB)
                os.makedirs(folder, exist_ok=True)
            elif q.get("to") == "local":
                if not L.local.enabled:
                    raise Bad("Catalogue Local absent")
                folder = L.local.disks_dir
                if os.path.splitext(name)[1][1:].lower() not in cim.DISK_EXT:
                    raise Bad(".po, .hdv ou .2mg seulement")
            else:
                folder = lib_path(q.get("folder", ""), allow_root=True)
                home_check(folder)
            dest = os.path.join(folder, name)
            if os.path.exists(dest) and q.get("replace") != "1":
                raise Bad("existe", 409)
            old_mtime = os.path.getmtime(dest) if os.path.exists(dest) else None
            tmp = os.path.join(folder, ".%s.envoi" % name)
            left = n
            with open(tmp, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(left, 256 * 1024))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            if left:
                os.remove(tmp)
                raise Bad("envoi interrompu")
            if os.path.exists(dest):
                to_trash(dest)
            os.replace(tmp, dest)
            fresh_mtime(dest, old_mtime)
            own(dest)
            weblog("uploaded %s (%d bytes)" % (dest[len(L.root) + 1:] if dest.startswith(L.root) else name, n))
            if q.get("to") == "files":
                with L.lock:
                    L.files = cim.files_list(L.root)
            elif q.get("to") != "local":
                rescan("web: upload")
            self.send(200, {"ok": True, "name": name})
        except Bad as e:
            self.close_connection = True
            self.send(e.code, {"error": str(e)})
        except Exception as e:
            traceback.print_exc()
            self.close_connection = True
            self.send(500, {"error": "%s: %s" % (e.__class__.__name__, e)})


def serve(port):
    while cim.LIB is None:
        time.sleep(0.2)
    hook_library(cim.LIB)
    more.hook_acim()
    if ACCOUNTS.enabled:
        cim.LIB.log("CoED: %d account(s), login required" % len(ACCOUNTS.users))
    else:
        cim.LIB.log("CoED: no account yet, open on the LAN only (create one in the Accounts tab)")
    try:
        srv = ThreadingHTTPServer(("", port), Web)
    except OSError as e:
        cim.LIB.log("CoED: cannot listen on port %d: %s" % (port, e))
        return
    srv.daemon_threads = True
    cim.LIB.log("CoED %s: control panel on http://%s:%d/" % (VERSION, cim.lan_ip(), port))
    try:
        selfupdate.started()
    except Exception:
        traceback.print_exc()
    srv.serve_forever()


def start(module, port, data_dir):
    global cim, ACCOUNTS, DATA_DIR
    cim = module
    DATA_DIR = data_dir
    ACCOUNTS = auth.Accounts(data_dir)
    boot = os.environ.get("COED_ADMIN", "")
    if boot and ":" in boot and not ACCOUNTS.enabled:
        n, pw = boot.split(":", 1)
        ACCOUNTS.set(n, pw, "admin")
    extras.init(sys.modules[__name__])
    extras.load_meta(data_dir)
    threading.Thread(target=extras.loop, daemon=True).start()
    watch.init(sys.modules[__name__], data_dir)
    asimov.init(sys.modules[__name__], extras, data_dir)
    covers.init(sys.modules[__name__], data_dir)
    pictures.init(sys.modules[__name__], extras, data_dir)
    backup.init(sys.modules[__name__], data_dir)
    settings.init(sys.modules[__name__], data_dir)
    checks.init(sys.modules[__name__], data_dir)
    dupes.init(sys.modules[__name__], asimov)
    wishes.init(sys.modules[__name__], asimov, data_dir)
    threading.Thread(target=wishes.loop, daemon=True).start()
    more.init(sys.modules[__name__], extras, asimov, data_dir)
    threading.Thread(target=more.loop, daemon=True).start()
    bdx.init(sys.modules[__name__], data_dir)
    selfupdate.init(sys.modules[__name__], data_dir)
    sources.init(sys.modules[__name__], data_dir)
    sos.init(sys.modules[__name__])
    mame.init(sys.modules[__name__], data_dir)
    everywhere.init(sys.modules[__name__])
    bulletin.init(sys.modules[__name__], extras, data_dir)
    a2.init(sys.modules[__name__], extras, more, data_dir)
    threading.Thread(target=a2.loop, daemon=True).start()
    gs.init(sys.modules[__name__], extras, more, data_dir)
    threading.Thread(target=gs.loop, daemon=True).start()
    threading.Thread(target=sources.loop, daemon=True).start()
    threading.Thread(target=bdx.loop, daemon=True).start()
    threading.Thread(target=backup.loop, daemon=True).start()
    threading.Thread(target=asimov.loop, daemon=True).start()
    threading.Thread(target=watch.loop, daemon=True).start()
    hook_handler()
    if os.environ.get("COED_UPDATE_CHECK", "1") != "0":
        threading.Thread(target=update_loop, daemon=True).start()
    t = threading.Thread(target=serve, args=(port,), daemon=True)
    t.start()
    return t

# -*- coding: utf-8 -*-
"""The day the card arrives: which CoED features the real card has used.

Several features were built before any card existed (stations, playlists,
"Play next", the hub, writes, the Apple II client). Each one is ticked the
first time a request from a real card (User-Agent "CoGS/...") uses it, and
the tick stays (cache/coed/checks.json), with the first and last time and a
count. Nothing to do but use the card normally; the Card tab lists what is
left and how to try it.
"""
import json
import os
import threading
import time
import urllib.parse

C = None
PATH = None
LOCK = threading.Lock()
SEEN = {}
NEXT_CAT = "~coed-next"
PL_CAT = "~coed-pl-"

# key, what the card did (FR, EN)
ITEMS = [
    ("seen", "La carte parle au NAS", "The card talks to the NAS"),
    ("hub", "Catégories des disques (Browse Disks, Y)", "Disk categories (Browse Disks, Y)"),
    ("boot", "Lecture d'un disque (démarrage ou montage)", "A disk read (boot or mount)"),
    ("write", "Écriture sur un disque (sauvegarde, score)", "A write to a disk (save, high score)"),
    ("next", "La catégorie « > A JOUER »", "The “> A JOUER” category"),
    ("audio_hub", "Catégories des sons (Browse Audio, Y)", "Sound categories (Browse Audio, Y)"),
    ("playlist", "Une playlist « PL … »", "A “PL …” playlist"),
    ("audio", "Un morceau joué", "A track played"),
    ("stations", "Les radios de CoED (Browse Audio, R)", "CoED's stations (Browse Audio, R)"),
    ("pictures", "Une image affichée (Browse Pictures)", "A picture shown (Browse Pictures)"),
    ("local", "Le CoGS Catalog Local (Browse Disks, C)", "The CoGS Catalog Local (Browse Disks, C)"),
    ("files", "Le dossier files", "The files folder"),
    ("a2", "COED.SYSTEM, CoED sur l'Apple II", "COED.SYSTEM, CoED on the Apple II"),
    ("gs", "CoED sur le IIGS, en Super Hi-Res", "CoED on the IIGS, in Super Hi-Res"),
]
KEYS = [k for k, _f, _e in ITEMS]


def init(coed_module, data_dir):
    global C, PATH
    C = coed_module
    PATH = os.path.join(data_dir, "checks.json")
    try:
        with open(PATH) as f:
            SEEN.update(json.load(f))
    except Exception:
        pass


def _save():
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(SEEN, f)
    os.replace(tmp, PATH)


def classify(method, raw_path, headers):
    """-> the feature keys a card request uses."""
    u = urllib.parse.urlparse(raw_path)
    path = urllib.parse.unquote(u.path)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    out = ["seen"]
    if path.startswith("/a2/") or path == "/a2":
        out.append("a2")
    elif path.startswith("/gs/"):
        out.append("gs")
    elif path == "/cogs-your-hub.json":
        out.append({"a": "audio_hub", "p": "pictures"}.get(q.get("i"), "hub"))
    elif path == "/cogs-stations.json":
        out.append("stations")
    elif path == "/search":
        cat = q.get("cat") or ""
        if q.get("i") == "s":
            out.append("stations")
        elif q.get("i") == "a" and cat.startswith(PL_CAT):
            out.append("playlist")
        elif cat == NEXT_CAT:
            out.append("next")
    elif path.startswith("/audio/"):
        out.append("audio")
    elif path.startswith("/pictures/"):
        out.append("pictures")
    elif path.startswith("/cogs-local"):
        out.append("local")
    elif path == "/files" or path.startswith("/files/"):
        out.append("files")
    elif method == "PUT":
        out.append("write")
    elif headers.get("Range") and not path.endswith(".json"):
        out.append("boot")
    return out


def note(method, raw_path, headers):
    if not (headers.get("User-Agent") or "").startswith("CoGS"):
        return
    keys = classify(method, raw_path, headers)
    t = int(time.time())
    new = []
    with LOCK:
        for k in keys:
            s = SEEN.get(k)
            if s is None:
                SEEN[k] = {"first": t, "last": t, "n": 1}
                new.append(k)
            else:
                s["last"] = t
                s["n"] = s.get("n", 0) + 1
        if new or t % 60 == 0:
            try:
                _save()
            except OSError:
                pass
    for k in new:
        try:
            C.weblog("check: first time the card used %s" % dict((i[0], i[2]) for i in ITEMS)[k])
        except Exception:
            pass


def view():
    with LOCK:
        return {"items": [dict(SEEN.get(k, {}), key=k, done=k in SEEN) for k in KEYS],
                "done": sum(1 for k in KEYS if k in SEEN), "total": len(KEYS)}


def reset():
    with LOCK:
        SEEN.clear()
        _save()

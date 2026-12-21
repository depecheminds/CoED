# -*- coding: utf-8 -*-
"""CoED's own settings in one file, to keep or to bring back.

What CoED knows that is not in the disk images: accounts (users.json, with
their password hashes), disk cards and favourites (disks.json), game sheets,
playlists, radio stations, "Play next" and the wall (more.json), wishes,
backup settings, the cards seen, the Apple II client's state, title screens
and emulator captures, and ACIM's own settings for the library (categories,
labels: .cim-text.cfg at the library root).

Export: one .zip, built in memory. Restore: the zip is checked (known names
only, sizes capped), the current settings are kept first as
settings-before-restore.zip in CoED's data folder, the files are put in
place, and CoED starts again so every part reads them.

Every backup pass (backup.py) also leaves coed-settings.zip in the backup
folder when something changed, so Hyper Backup keeps them with the disks.
Caches that rebuild themselves (archive lists, covers, manuals) stay out.
"""
import hashlib
import io
import json
import os
import re
import threading
import time
import zipfile

C = None
DATA = None
FILES = ("users.json", "disks.json", "more.json", "wishes.json", "backup.json", "cards.json", "a2.json", "gs.json", "bulletin.json")
DIRS = ("shots", "captures")
LIBCFG = ".cim-text.cfg"
MAX_FILE = 16 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
LOCK = threading.Lock()
LAST = {"hash": ""}


def init(coed_module, data_dir):
    global C, DATA
    C = coed_module
    DATA = data_dir


def _members():
    """-> [(name in the zip, path on disk)]"""
    out = []
    for n in FILES:
        p = os.path.join(DATA, n)
        if os.path.isfile(p):
            out.append((n, p))
    for d in DIRS:
        base = os.path.join(DATA, d)
        if not os.path.isdir(base):
            continue
        for n in sorted(os.listdir(base)):
            p = os.path.join(base, n)
            if os.path.isfile(p) and not n.startswith(".") and _ok_name(n):
                out.append(("%s/%s" % (d, n), p))
    L = C.lib()
    if L is not None:
        p = os.path.join(L.root, LIBCFG)
        if os.path.isfile(p):
            out.append(("library/" + LIBCFG, p))
    return out


def _ok_name(n):
    return bool(re.fullmatch(r"[\w.\- ()%+,=@&#]{1,200}", n)) and n not in (".", "..")


def build():
    """-> (zip bytes, summary)"""
    buf = io.BytesIO()
    names = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, p in _members():
            try:
                z.write(p, name)
                names.append(name)
            except OSError:
                pass
        info = {"coed": C.VERSION, "made": int(time.time()), "files": names}
        z.writestr("coed-settings.json", json.dumps(info, indent=1))
    return buf.getvalue(), info


def _allowed(name):
    if name in FILES or name == "coed-settings.json" or name == "library/" + LIBCFG:
        return True
    d, _, n = name.partition("/")
    return d in DIRS and "/" not in n and _ok_name(n)


def check(data):
    """The zip's summary, or ValueError with what is wrong."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("pas un fichier .zip")
    names = [i.filename for i in z.infolist() if not i.is_dir()]
    if "coed-settings.json" not in names:
        raise ValueError("ce .zip ne vient pas de CoED (coed-settings.json absent)")
    bad = [n for n in names if not _allowed(n)]
    if bad:
        raise ValueError("fichier inattendu dans le .zip : %s" % bad[0])
    total = 0
    for i in z.infolist():
        if i.file_size > MAX_FILE:
            raise ValueError("fichier trop gros dans le .zip : %s" % i.filename)
        total += i.file_size
    if total > MAX_TOTAL:
        raise ValueError(".zip trop gros")
    try:
        info = json.loads(z.read("coed-settings.json"))
    except ValueError:
        raise ValueError("coed-settings.json illisible")
    for n in FILES:
        if n in names:
            try:
                json.loads(z.read(n))
            except ValueError:
                raise ValueError("%s illisible dans le .zip" % n)
    info["present"] = names
    return info


def restore(data, user):
    """Put the zip's settings in place, then restart CoED."""
    info = check(data)
    with LOCK:
        before, _ = build()
        with open(os.path.join(DATA, "settings-before-restore.zip.tmp"), "wb") as f:
            f.write(before)
        os.replace(os.path.join(DATA, "settings-before-restore.zip.tmp"), os.path.join(DATA, "settings-before-restore.zip"))
        z = zipfile.ZipFile(io.BytesIO(data))
        L = C.lib()
        n = 0
        for name in info["present"]:
            if name == "coed-settings.json":
                continue
            if name.startswith("library/"):
                if L is None:
                    continue
                dest = os.path.join(L.root, LIBCFG)
            else:
                dest = os.path.join(DATA, *name.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = dest + ".restore-tmp"
            with open(tmp, "wb") as f:
                f.write(z.read(name))
            os.replace(tmp, dest)
            C.own(dest)
            n += 1
    C.weblog("settings restored from a CoED %s file made %s (%d file(s)) by %s; CoED restarts"
             % (info.get("coed", "?"), time.strftime("%Y-%m-%d %H:%M", time.localtime(info.get("made", 0))), n, user or "admin"))
    fn = getattr(C, "RESTART", None)
    if fn:
        threading.Timer(1.5, fn).start()
    return {"files": n, "coed": info.get("coed", ""), "made": info.get("made", 0), "restart": bool(fn)}


def to_backup(folder):
    """Leave coed-settings.zip in the backup folder when something changed."""
    h = hashlib.sha256()
    for name, p in _members():
        try:
            st = os.stat(p)
        except OSError:
            continue
        h.update(("%s|%d|%d\n" % (name, st.st_size, int(st.st_mtime))).encode())
    digest = h.hexdigest()
    out = os.path.join(folder, "coed-settings.zip")
    if digest == LAST["hash"] and os.path.isfile(out):
        return False
    data, _ = build()
    os.makedirs(folder, exist_ok=True)
    tmp = out + ".coed-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, out)
    C.own(out)
    LAST["hash"] = digest
    return True

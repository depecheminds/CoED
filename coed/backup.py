"""Automatic backup of the disks the card changes (saves, high scores).

Every 10 minutes, each disk image that the card wrote to (or, in "all" mode,
every disk image of the library) is copied to the backup folder when it
changed since its last copy and the card has left it alone for 5 minutes.
The backup folder mirrors the library: plain files, same folders, same
names. That is what Synology Hyper Backup (or any backup tool) wants: point
it at that folder and it keeps the history.

Default folder: coed-backup next to CoED's data, i.e. inside the /cache
mount (on the NAS: docker/coed/cache/coed-backup). Mount another NAS folder
on /backup and it is offered too.
"""
import json
import os
import shutil
import threading
import time

C = None
CFG = {"on": False, "dir": "", "scope": "written", "written": {}, "last": 0, "copied": [], "error": ""}
PATH = None
DEFAULT = ""
LOCK = threading.Lock()
RUN = {"on": False}
QUIET = 300                # seconds without a card write before a copy
EVERY = 600


def init(coed_module, data_dir):
    global C, PATH, DEFAULT
    C = coed_module
    PATH = os.path.join(data_dir, "backup.json")
    DEFAULT = os.path.join(os.path.dirname(os.path.abspath(data_dir)), "coed-backup")
    try:
        with open(PATH) as f:
            CFG.update(json.load(f))
    except Exception:
        pass
    if not CFG["dir"]:
        CFG["dir"] = DEFAULT


def _save():
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(CFG, f)
    os.replace(tmp, PATH)


def choices():
    out = [DEFAULT]
    if os.path.isdir("/backup"):
        out.insert(0, "/backup")
    if CFG["dir"] not in out:
        out.append(CFG["dir"])
    return out


def check_dir(d):
    """None when d is fine for backups, else why not."""
    d = os.path.abspath(d or "")
    L = C.lib()
    root = os.path.realpath(L.root)
    real = os.path.realpath(d)
    if real == root or real.startswith(root + os.sep) or root.startswith(real + os.sep):
        return "inside"
    return None


def view():
    with LOCK:
        v = {k: CFG[k] for k in ("on", "dir", "scope", "last", "error")}
        v["copied"] = CFG["copied"][-12:]
        v["watched"] = len(CFG["written"])
    v["running"] = RUN["on"]
    v["choices"] = choices()
    v["default"] = DEFAULT
    v["exists"] = os.path.isdir(v["dir"])
    try:
        du = shutil.disk_usage(v["dir"] if v["exists"] else os.path.dirname(v["dir"]))
        v["free"] = du.free
    except OSError:
        v["free"] = 0
    return v


def configure(on=None, d=None, scope=None):
    with LOCK:
        if d is not None:
            d = os.path.abspath(str(d).strip())
            if check_dir(d):
                raise ValueError("inside")
            CFG["dir"] = d
        if scope in ("written", "all"):
            CFG["scope"] = scope
        if on is not None:
            CFG["on"] = bool(on)
        _save()


def note_writes():
    """Remember every disk the card wrote to (ACIM keeps only the last time)."""
    L = C.lib()
    if L is None:
        return
    changed = False
    with L.lock:
        items = list(L.last_write.items())
    with LOCK:
        for rel, t in items:
            if rel.startswith("files/"):
                continue
            if CFG["written"].get(rel, 0) < t:
                CFG["written"][rel] = t
                changed = True
        if changed:
            _save()


def run(force=False):
    """One pass. -> number of disks copied."""
    if RUN["on"]:
        return 0
    RUN["on"] = True
    n = 0
    try:
        note_writes()
        L = C.lib()
        with L.lock:
            imgs = [(i.rel_path(), i.path) for i in L.disks.images]
        with LOCK:
            dest, scope, written = CFG["dir"], CFG["scope"], dict(CFG["written"])
        if check_dir(dest):
            raise ValueError("inside")
        now = time.time()
        for rel, src in imgs:
            if scope == "written" and rel not in written:
                continue
            if not force and now - written.get(rel, 0) < QUIET:
                continue
            try:
                st = os.stat(src)
            except OSError:
                continue
            out = os.path.join(dest, *rel.split("/"))
            try:
                ot = os.stat(out)
                if ot.st_size == st.st_size and abs(ot.st_mtime - st.st_mtime) < 1:
                    continue
            except OSError:
                pass
            os.makedirs(os.path.dirname(out), exist_ok=True)
            tmp = os.path.join(os.path.dirname(out), "." + os.path.basename(out) + ".coed-tmp")
            shutil.copyfile(src, tmp)
            shutil.copystat(src, tmp)
            os.replace(tmp, out)
            n += 1
            with LOCK:
                CFG["copied"] = (CFG["copied"] + [[rel, time.time()]])[-50:]
        try:
            import settings
            if settings.to_backup(dest):
                C.weblog("backup: CoED settings saved as coed-settings.zip in %s" % dest)
        except Exception as e:
            C.weblog("backup: settings not saved: %s" % e)
        with LOCK:
            CFG["last"] = time.time()
            CFG["error"] = ""
            _save()
        if n:
            C.weblog("backup: %d disk(s) copied to %s" % (n, dest))
    except Exception as e:
        with LOCK:
            CFG["error"] = str(e)
            CFG["last"] = time.time()
            _save()
        C.weblog("backup: %s" % e)
    finally:
        RUN["on"] = False
    return n


def loop():
    time.sleep(30)
    while True:
        try:
            note_writes()
            if CFG["on"] and time.time() - CFG.get("last", 0) >= EVERY - 5:
                run()
        except Exception:
            pass
        time.sleep(30)

"""CoED: the IIGS and Apple /// of "▶ Run here"  (1.31)

apple2js stops at the //e. For the two other machines CoED uses MAME
(GPL-2.0-or-later, https://www.mamedev.org), compiled for the browser by the
Internet Archive, one small program per machine. Nothing of it is in the
Docker image or in this repository: an admin asks for a machine once, and
CoED downloads it from archive.org into its data folder:

    <data>/mame/mameapple2gs.js.gz    the program, about 6 MB with the next one
    <data>/mame/mameapple2gs.wasm.gz
    <data>/mame/apple2gs.zip          the machine's ROM (Apple's, not free software)
    <data>/mame/a2cffa02.zip          the ROM of its hard disk card (CFFA)

Every file is pinned by its SHA-256: another file under the same name is
refused. After that it works without internet. The browser does the
emulation (coed/static/mame.html); the NAS only sends files.
"""

import hashlib
import os
import threading
import urllib.request

C = None
DIR = ""
LOCK = threading.Lock()
JOBS = {}                 # machine -> {"done": bytes, "total": bytes, "error": str, "on": bool}

ENGINE = "https://archive.org/download/emularity_engine_v1/"
BIOS = "https://archive.org/download/emularity_bios_v1/"
# machine -> [(where, name, bytes, sha256)]
FILES = {
    "apple2gs": [
        (ENGINE, "mameapple2gs.js.gz", 269204,
         "c625d83e45f01bd150a4a13cb4f28d989564698b036bb47b01c45a721f80c182"),
        (ENGINE, "mameapple2gs.wasm.gz", 5960658,
         "ef78d3bd5054c798ad47f30a17aa54e2bcc26e1758fba95925259026c2ed21d4"),
        (BIOS, "apple2gs.zip", 834576,
         "e6d803c09d6fef8606597dd19356027844a16d011feb948056992cf69b3963c5"),
        (BIOS, "a2cffa02.zip", 2371,
         "94c0e830ca881760361cabdbb5f8b195a72a2ea98d5ef4d186eeeca54a1a738e"),
    ],
    "apple3": [
        (ENGINE, "mameapple3.js.gz", 269206,
         "67aef4be5836655f3eea1eb332693bf554eb429edc119a9851d252c562c660a4"),
        (ENGINE, "mameapple3.wasm.gz", 5817508,
         "3ddc2ad99279d0149186f2f9e73ca9aa50afa1c1a58bdd858237ece5bbef8726"),
        (BIOS, "apple3.zip", 16426,
         "2c6ffef408029f89317bc38dab386be8dd0b071a3e6197ea3b28615a15d547c4"),
    ],
}
NAMES = {"apple2gs": "IIGS", "apple3": "Apple ///"}


def init(coed_module, data_dir):
    global C, DIR
    C = coed_module
    DIR = os.path.join(data_dir, "mame")


def ready(machine):
    try:
        return all(os.path.getsize(os.path.join(DIR, n)) == size for _u, n, size, _h in FILES[machine])
    except OSError:
        return False


def view():
    out = {}
    for m, files in FILES.items():
        j = JOBS.get(m) or {}
        out[m] = {"ready": ready(m), "on": bool(j.get("on")), "done": j.get("done", 0),
                  "total": sum(f[2] for f in files), "error": j.get("error", "")}
    return out


def path_of(name):
    """The file of a machine that is there, or None. Only names from FILES."""
    for files in FILES.values():
        for _u, n, _s, _h in files:
            if n == name:
                p = os.path.join(DIR, n)
                return p if os.path.isfile(p) else None
    return None


def _fetch(url, dest, size, sha, job):
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (emulator)" % C.VERSION})
    h, n, tmp = hashlib.sha256(), 0, dest + ".tmp"
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            while n <= size:
                b = r.read(65536)
                if not b:
                    break
                f.write(b)
                h.update(b)
                n += len(b)
                job["done"] += len(b)
        if n != size or h.hexdigest() != sha:
            raise ValueError("changed")
        os.replace(tmp, dest)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _install(machine, job):
    try:
        os.makedirs(DIR, exist_ok=True)
        for base, name, size, sha in FILES[machine]:
            dest = os.path.join(DIR, name)
            if os.path.isfile(dest) and os.path.getsize(dest) == size:
                job["done"] += size
                continue
            _fetch(base + name, dest, size, sha, job)
        C.weblog("emulator ready: %s (MAME, from the Internet Archive)" % NAMES[machine])
    except ValueError:
        job["error"] = "changed"
        C.weblog("emulator %s: the file on archive.org is not the expected one, refused" % NAMES[machine])
    except Exception as e:
        job["error"] = "net"
        C.weblog("emulator %s: download failed (%s)" % (NAMES[machine], e))
    finally:
        job["on"] = False


def act_get(a):
    """Download a machine, in the background; view() tells how far it is."""
    m = a.get("machine")
    if m not in FILES:
        raise C.Bad("introuvable")
    with LOCK:
        if not ready(m) and not (JOBS.get(m) or {}).get("on"):
            job = JOBS[m] = {"on": True, "done": 0, "error": ""}
            threading.Thread(target=_install, args=(m, job), daemon=True).start()
    return {"mame": view()}

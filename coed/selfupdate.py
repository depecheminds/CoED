"""CoED: "Update now" from the console  (1.12)

The NAS fetches the new CoED itself, from GitHub, over HTTPS (an outbound
request, like the daily update check: nothing is opened on the NAS). What
it fetches is described by coed/MANIFEST.json on the main branch: the
version, the git tag to fetch from, and a SHA-256 for every file. Each
file is checked against it before anything is switched; one mismatch and
nothing changes.

The checked copy goes to <data>/app/<version>/, run.py (the one in the
Docker image, never replaced) runs it after a restart of the process, and
rolls back by itself if it does not start. No Docker socket, no rebuild:
only CoED's own Python and page files change. A version that needs a new
image (Dockerfile or ACIM changed: "image_rev" or "acim_ref" in the
manifest) cannot be installed this way; the console says so and the
manual method (README, section 10) still applies.
"""

import hashlib
import json
import os
import re
import shutil
import threading
import time
import urllib.request

C = None
REPO = os.environ.get("COED_UPDATE_REPO") or "depecheminds/CoED"
RAW = os.environ.get("COED_UPDATE_RAW") or "https://raw.githubusercontent.com/"
APP = None
STATE = None
LOCK = threading.Lock()
INFO = {"checked": 0, "manifest": None, "error": ""}
JOB = {"on": False, "step": "", "done": 0, "total": 0, "error": "", "ok": False}
KEEP = 3
SAFE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]*(/[A-Za-z0-9_][A-Za-z0-9_.\-]*)*$")
EXT = (".py", ".js", ".css", ".html", ".ttf", ".png", ".svg", ".ico", ".json", ".webmanifest", ".txt", "VERSION")


def init(coed_module, data_dir):
    global C, APP, STATE
    C = coed_module
    APP = os.path.join(data_dir, "app")
    STATE = os.path.join(APP, "state.json")


def image_rev():
    return int(os.environ.get("COED_IMAGE_REV") or 0)


def enabled():
    return os.environ.get("COED_SELFUPDATE", "1") != "0" and image_rev() > 0


def _state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save(st):
    os.makedirs(APP, exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def _get(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (update)" % C.VERSION, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("too big")
    return data


def started():
    """coed.serve() calls this once the console listens: the trial is over."""
    st = _state()
    if st.get("current") == C.VERSION and st.get("trial"):
        st["trial"], st["tries"] = False, 0
        st["good_at"] = int(time.time())
        _save(st)
        C.weblog("CoED %s started fine after the update" % C.VERSION)


def blockers(man):
    """Why this version cannot be installed from the console ([] = it can)."""
    out = []
    if not enabled():
        out.append("image")
    if int(man.get("image_rev", 0)) > image_rev():
        out.append("rebuild")
    if man.get("acim_ref") and os.environ.get("ACIM_REF") and man["acim_ref"] != os.environ["ACIM_REF"]:
        out.append("acim")
    return out


def check():
    try:
        raw = _get("%s%s/main/coed/MANIFEST.json" % (RAW, REPO), 1 << 20)
        man = json.loads(raw.decode("utf-8"))
        if not re.fullmatch(r"[0-9]+(\.[0-9]+){1,3}", str(man.get("version", ""))) or not isinstance(man.get("files"), dict):
            raise ValueError("manifest")
        INFO.update(manifest=man, error="")
    except Exception as e:
        INFO["error"] = str(e)
    INFO["checked"] = int(time.time())
    return view()


def view():
    st = _state()
    man = INFO.get("manifest") or {}
    latest = man.get("version", "")
    newer = bool(latest and C._vtuple(latest) > C._vtuple(C.VERSION))
    prev = st.get("previous")
    return {"current": C.VERSION, "from": "download" if os.path.abspath(getattr(C, "CODE_DIR", C.HERE)).startswith(os.path.abspath(APP)) else "image",
            "latest": latest, "newer": newer, "checked": INFO["checked"], "error": INFO["error"],
            "notes_fr": man.get("notes_fr", ""), "notes_en": man.get("notes_en", ""),
            "blockers": blockers(man) if man else ([] if enabled() else ["image"]),
            "previous": prev if prev and os.path.isdir(os.path.join(APP, prev)) else ("image" if st.get("current") else ""),
            "rolled_back": st.get("rolled_back"), "job": dict(JOB), "enabled": enabled(), "image_rev": image_rev()}


def _install(man):
    v = man["version"]
    tag = man.get("tag") or ("v" + v)
    files = man["files"]
    tmp = os.path.join(APP, ".new-" + v)
    try:
        if os.path.isdir(tmp):
            shutil.rmtree(tmp)
        os.makedirs(tmp)
        JOB.update(step="download", done=0, total=len(files))
        for path, sha in sorted(files.items()):
            if not SAFE.match(path) or ".." in path or not path.endswith(EXT):
                raise ValueError("refused path: %s" % path)
            data = _get("%s%s/%s/coed/%s" % (RAW, REPO, tag, path), 16 << 20)
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError("checksum mismatch: %s" % path)
            dest = os.path.join(tmp, *path.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)
            JOB["done"] += 1
        with open(os.path.join(tmp, "MANIFEST.json"), "w") as f:
            json.dump(man, f)
        with open(os.path.join(tmp, "VERSION")) as f:
            if f.read().strip() != v:
                raise ValueError("VERSION does not match")
        for must in ("coed.py", "run.py", "static/index.html", "static/app.js"):
            if not os.path.isfile(os.path.join(tmp, must)):
                raise ValueError("missing: %s" % must)
        JOB["step"] = "switch"
        final = os.path.join(APP, v)
        if os.path.isdir(final):
            shutil.rmtree(final)
        os.rename(tmp, final)
        st = _state()
        st["previous"] = st.get("current")            # None = the image
        st["current"], st["trial"], st["tries"] = v, True, 0
        st["bad"] = [b for b in st.get("bad", []) if b != v]
        st["installed_at"] = int(time.time())
        _save(st)
        _tidy(st)
        JOB.update(step="restart", ok=True)
        C.weblog("CoED %s downloaded and checked (%d files): restarting" % (v, len(files)))
        _restart_soon()
    except Exception as e:
        JOB["error"] = str(e)
        C.weblog("CoED update to %s stopped: %s (nothing changed)" % (v, e))
        shutil.rmtree(tmp, ignore_errors=True)
    finally:
        JOB["on"] = False


def _tidy(st):
    keep = {st.get("current"), st.get("previous")}
    vs = sorted((d for d in os.listdir(APP) if re.fullmatch(r"[0-9.]+", d)), key=C._vtuple, reverse=True)
    for d in vs[KEEP:]:
        if d not in keep:
            shutil.rmtree(os.path.join(APP, d), ignore_errors=True)


def _restart_soon():
    fn = getattr(C, "RESTART", None)
    if fn:
        threading.Timer(1.5, fn).start()


def install():
    with LOCK:
        if JOB["on"]:
            return
        man = INFO.get("manifest")
        if not man:
            check()
            man = INFO.get("manifest")
        if not man:
            raise ValueError("no manifest: %s" % INFO["error"])
        b = blockers(man)
        if b:
            raise ValueError("blocked: " + ",".join(b))
        if C._vtuple(man["version"]) <= C._vtuple(C.VERSION):
            raise ValueError("up to date")
        JOB.update(on=True, step="start", done=0, total=0, error="", ok=False)
        threading.Thread(target=_install, args=(man,), daemon=True).start()


def rollback():
    st = _state()
    if not st.get("current"):
        raise ValueError("nothing to undo")
    prev = st.get("previous")
    st.setdefault("bad", []).append(st["current"])
    st["current"], st["previous"], st["trial"], st["tries"] = prev, None, False, 0
    _save(st)
    C.weblog("CoED: back to %s at the admin's request" % (prev or "the version in the Docker image"))
    _restart_soon()

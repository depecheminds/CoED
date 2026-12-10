#!/usr/bin/env python3
# CoED: starts ACIM (cim.py, unchanged) with the CoED web console beside it.
#   python3 run.py [cim.py options] FOLDER
# Environment:
#   COED_PORT       web console port (default 8272, 0 = no console)
#   COED_DATA       where accounts and the session key live (default /cache/coed)
#   COED_ADMIN      "name:password" creates a first admin account if none exists
#   COED_NAME       display name (default CoED)
#   ACIM_DIR        where cim.py is (default /opt/acim)
#   COED_SELFUPDATE 0 = never run a CoED downloaded by "Update now" (1.12)
#
# Updates from the console (1.12). "Update now" puts a checked copy of the
# new CoED in <COED_DATA>/app/<version>/ and restarts this script. This
# script stays the one from the Docker image and picks the code to run:
#   - the downloaded version named in app/state.json, if it is complete,
#     newer than the one in the image and made for this image;
#   - otherwise the CoED inside the image.
# A new version is "on trial" until its console answers. If it fails to
# start (an error at import, or no console after 2 minutes), it is marked
# bad and the previous one runs again: one failed start, then rollback.
import json
import os
import re
import signal
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("COED_DATA") or "/cache/coed"
APP = os.path.join(DATA, "app")
STATE = os.path.join(APP, "state.json")
IMAGE_REV = int(os.environ.get("COED_IMAGE_REV") or 0)


def _vt(v):
    return tuple(int(x) for x in re.findall(r"[0-9]+", v or ""))


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(st):
    os.makedirs(APP, exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def usable(v):
    """A downloaded version we may run: complete, made for this image."""
    d = os.path.join(APP, v)
    if not all(os.path.isfile(os.path.join(d, f)) for f in ("coed.py", "VERSION", "static/index.html")):
        return False
    try:
        man = json.load(open(os.path.join(d, "MANIFEST.json")))
        if int(man.get("image_rev", 0)) > IMAGE_REV:
            return False
        if man.get("acim_ref") and os.environ.get("ACIM_REF") and man["acim_ref"] != os.environ["ACIM_REF"]:
            return False
    except Exception:
        return False
    return _read(os.path.join(d, "VERSION")) == v


def choose():
    """-> (code folder, version on trial or None)"""
    if os.environ.get("COED_SELFUPDATE", "1") == "0":
        return HERE, None
    st = load_state()
    image_v = _read(os.path.join(HERE, "VERSION"))
    while True:
        v = st.get("current")
        if not v or v in st.get("bad", []) or not usable(v) or _vt(v) <= _vt(image_v):
            if v and st.get("current"):
                st["current"] = None
                save_state(st)
            return HERE, None
        if st.get("trial"):
            if st.get("tries", 0) >= 1:
                # second start of a version that never answered: roll back
                st.setdefault("bad", []).append(v)
                st["current"], st["previous"] = st.get("previous"), None
                st["trial"], st["tries"] = False, 0
                st["rolled_back"] = {"from": v, "at": int(time.time())}
                save_state(st)
                print("CoED %s did not start: back to the previous version" % v, flush=True)
                continue
            st["tries"] = st.get("tries", 0) + 1
            save_state(st)
            return os.path.join(APP, v), v
        return os.path.join(APP, v), None


def restart():
    """Start this script again in the same process (the Docker container
    keeps running). Child processes of ACIM (the Bonjour announcer) go first."""
    me = os.getpid()
    for pid in os.listdir("/proc") if os.path.isdir("/proc") else []:
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % pid) as f:
                ppid = int(f.read().rsplit(")", 1)[1].split()[1])
            if ppid == me:
                os.kill(int(pid), signal.SIGTERM)
        except Exception:
            pass
    time.sleep(0.5)
    sys.stdout.flush()
    os.execv(sys.executable, [sys.executable] + sys.argv)


def watchdog(v):
    """A version on trial must answer within 2 minutes."""
    time.sleep(120)
    st = load_state()
    if st.get("current") == v and st.get("trial"):
        print("CoED %s: no console after 2 minutes, restarting" % v, flush=True)
        restart()


code, trial = choose()
sys.path.insert(0, os.environ.get("ACIM_DIR", "/opt/acim"))
sys.path.insert(1, code)

import cim    # noqa: E402  (the official ACIM, github.com/rperissi/acim)

try:
    import coed   # noqa: E402
except Exception:
    if code == HERE:
        raise
    import traceback
    traceback.print_exc()
    print("CoED from %s failed to load" % code, flush=True)
    restart()          # choose() rolls back on the next start

coed.RESTART = restart
coed.CODE_DIR = code
if trial:
    threading.Thread(target=watchdog, args=(trial,), daemon=True).start()

port = int(os.environ.get("COED_PORT") or 8272)
if port:
    coed.start(cim, port, DATA)
sys.exit(cim.main(["cim.py"] + sys.argv[1:]))

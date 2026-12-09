"""CoED: is everything up to date?  (1.5)

Two outbound-only checks, shown as a discreet ★ to admins, like the ACIM and
CoED update note. Nothing is downloaded into the library and nothing is
installed. COED_UPDATE_CHECK=0 turns both off.

1. The CoGS card's firmware. Every request the card makes carries a
   User-Agent "CoGS/<version> <board> id/<card ID>" (techref, chapter 4,
   HTTP). CoED keeps the last version it saw per card (cards.json, so it
   survives a restart) and compares it with the latest published firmware.
   The latest version is read from the card's own technical reference on
   a2cogs.com ("Describes firmware 1.51 (11/29/2026)"), found through
   a2cogs.com/llms.txt. The card updates itself from its About / Update
   page (key U); CoED only says that a newer one exists.

2. CoGS Catalog Local R/W. Every 6 hours CoED fetches catalog-all.json from
   a2cogs.com (the same file ACIM's sync reads) and compares it with the
   copy on the NAS: new titles, new or changed images, titles dropped. The
   Sync button in the Catalog Local tab fetches them.
"""

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

C = None
DATA = None
LOCK = threading.Lock()
SEEN = {}            # card id (or ip) -> {"fw", "board", "ip", "seen"}
FW = {"latest": "", "date": "", "source": "", "checked": 0, "error": ""}
LOCALCHK = {"checked": 0, "error": ""}

# The newest firmware this CoED knows from the documentation shipped with it,
# used until a2cogs.com has answered once.
FW_KNOWN = ("1.51", "11/29/2026")
LLMS = "https://a2cogs.com/llms.txt"
UA_RX = re.compile(r"CoGS/([0-9][0-9.]*)(?:\s+(\S+))?(?:.*?\bid/([0-9A-Fa-f]{6,16}))?")


def init(coed_module, data_dir):
    global C, DATA
    C = coed_module
    DATA = data_dir
    try:
        with open(os.path.join(DATA, "cards.json")) as f:
            SEEN.update(json.load(f))
    except Exception:
        pass


def _save():
    try:
        tmp = os.path.join(DATA, "cards.json.tmp")
        with open(tmp, "w") as f:
            json.dump(SEEN, f, indent=1)
        os.replace(tmp, os.path.join(DATA, "cards.json"))
    except Exception:
        pass


def vt(v):
    return tuple(int(x) for x in re.findall(r"[0-9]+", v or ""))


def parse_ua(ua):
    """'CoGS/1.51 a2pico id/1a2b3c4d' -> ("1.51", "a2pico", "1a2b3c4d")."""
    m = UA_RX.search(ua or "")
    if not m:
        return None
    return m.group(1), m.group(2) or "", (m.group(3) or "").lower()


def card_seen(ip, ua):
    """Called on every card request (cheap: only writes when something changed)."""
    p = parse_ua(ua)
    if not p:
        return
    fw, board, cid = p
    key = cid or ip
    with LOCK:
        old = SEEN.get(key)
        now = int(time.time())
        if old and old.get("fw") == fw and old.get("ip") == ip and now - old.get("seen", 0) < 3600:
            return
        SEEN[key] = {"fw": fw, "board": board, "ip": ip, "seen": now, "id": cid}
        _save()


def _get(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/%s (update check)" % C.VERSION})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit)


def check_firmware():
    try:
        idx = _get(LLMS, 1 << 20).decode("utf-8", "replace")
        urls = re.findall(r"https?://[^\s)\]>\"']+", idx)
        cands = [u for u in urls if "techref" in u.lower() and u.lower().endswith((".md", ".txt"))] + \
                [u for u in urls if u.lower().endswith(".md") and "techref" not in u.lower()]
        for u in cands[:6]:
            head = _get(u, 16384).decode("utf-8", "replace")
            m = re.search(r"[Dd]escribes firmware ([0-9]+\.[0-9]+)(?:\s*\(([^)]*)\))?", head)
            if m:
                FW.update(latest=m.group(1), date=m.group(2) or "", source=u, error="")
                break
        else:
            FW["error"] = "no firmware version found in a2cogs.com/llms.txt"
    except Exception as e:
        FW["error"] = str(e)[:200]
    FW["checked"] = int(time.time())


def check_local():
    L = C.lib()
    loc = getattr(L, "local", None)
    if loc is None or not loc.enabled or loc.busy():
        return
    try:
        raw = _get(os.environ.get("COED_A2COGS_CATALOG") or loc.catalog_url, 64 << 20)   # env: tests only
        remote = loc.parse_catalog(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
        with loc.lock:
            here = [t for t in loc.titles if not getattr(t, "retired", False)]
            have = set(loc.have)
        rnames = {t.name for t in remote}
        hnames = {t.name for t in here}
        want = loc.wanted(remote)
        missing = sorted(f for f in want if f not in have)
        new_titles = sorted(rnames - hnames, key=str.lower)
        LOCALCHK.update(checked=int(time.time()), error="",
                        remote_titles=len(remote), local_titles=len(here),
                        new_titles=len(new_titles), new_names=new_titles[:12],
                        dropped=len(hnames - rnames), missing_images=len(missing),
                        uptodate=not new_titles and not missing)
    except Exception as e:
        LOCALCHK.update(checked=int(time.time()), error=str(e)[:200])


RECHECK = {"on": False, "at": 0}


def _recheck():
    try:
        check_local()
    finally:
        RECHECK["on"] = False


def check_now():
    check_firmware()
    check_local()


def view():
    """What the page shows: per card firmware, the latest, and the local check."""
    latest = FW["latest"] or FW_KNOWN[0]
    with LOCK:
        cards = [dict(v, key=k) for k, v in SEEN.items()]
    for c in cards:
        c["old"] = bool(c.get("fw") and vt(c["fw"]) < vt(latest))
    cards.sort(key=lambda c: -c.get("seen", 0))
    lc = dict(LOCALCHK)
    L = C.lib()
    if L is not None and getattr(L.local, "synced", 0) > lc.get("checked", 0) and lc.get("checked"):
        lc["stale"] = True          # synced since the check: look again, in the background
        if not RECHECK["on"] and time.time() - RECHECK["at"] > 120:
            RECHECK.update(on=True, at=time.time())
            threading.Thread(target=_recheck, daemon=True).start()
    return {"fw_latest": latest, "fw_date": FW["date"] or (not FW["latest"] and FW_KNOWN[1]) or "",
            "fw_from_web": bool(FW["latest"]), "fw_checked": FW["checked"], "fw_error": FW["error"],
            "cards": cards, "fw_old": any(c["old"] for c in cards), "local": lc}


def loop():
    if os.environ.get("COED_UPDATE_CHECK", "1") == "0":
        return
    time.sleep(45)
    last_fw = 0
    while True:
        if time.time() - last_fw > 24 * 3600:
            check_firmware()
            last_fw = time.time()
        check_local()
        time.sleep(6 * 3600)

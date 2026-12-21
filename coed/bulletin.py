# -*- coding: utf-8 -*-
"""Weather, news and messages, for the Apple II and the IIGS (1.25).

The NAS does what an Apple II cannot: it asks the outside world over HTTPS,
keeps the answer for a while, and hands the machine a few lines of text. The
pages are drawn by the same two terminals as the rest of CoED, COED.SYSTEM
(coed/a2.py) and COEDGS.SYSTEM (coed/gs.py), so they need no new floppy.

Nothing leaves the NAS until an admin fills in the settings (console, Card
tab): a town for the weather, and the news sources, one RSS or Atom address
each. After that CoED only asks when somebody opens a page here, and at most
once per half hour and per source.

  weather   Open-Meteo.com: free, no key, no account. It receives the
            coordinates of the town, rounded to about a kilometer.
  news      the titles and summaries that the sites put in their feeds.
            Local network addresses are refused, as for imports.
  messages  a small shared board, written in the console or on the Apple.
            It stays on the NAS, and never goes on a demo floppy.

Settings and messages: bulletin.json in CoED's data folder.
"""
import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

C = None             # the coed module
X = None             # extras
PATH = None
LOCK = threading.RLock()
B = {"place": None, "unit": "c", "feeds": [], "messages": []}
CACHE = {}           # "wx" or a feed address -> {"at", "tried", "error", "data", "busy"}

METEO = "https://api.open-meteo.com/v1/forecast"
GEO = "https://geocoding-api.open-meteo.com/v1/search"
KEEP = 1800          # seconds an answer is good for
RETRY = 120          # seconds before asking again after a failure
WAIT = 5             # seconds an Apple II page waits for a fresh answer
FEEDS_MAX = 6
ITEMS_MAX = 40
MSG_MAX = 40
MSG_LEN = 200
FEED_BYTES = 3 << 20

PRESETS = [
    {"name": "franceinfo", "url": "https://www.francetvinfo.fr/titres.rss"},
    {"name": "Le Monde", "url": "https://www.lemonde.fr/rss/une.xml"},
    {"name": "Le Monde (English)", "url": "https://www.lemonde.fr/en/rss/une.xml"},
    {"name": "A2Central (Apple II)", "url": "https://a2central.com/feed/"},
]

# WMO weather codes, as Open-Meteo gives them: French, English, drawing
WMO = {
    0: ("Ciel clair", "Clear sky", "sun"), 1: ("Peu nuageux", "Mainly clear", "sun"),
    2: ("Éclaircies", "Partly cloudy", "part"), 3: ("Couvert", "Overcast", "cloud"),
    45: ("Brouillard", "Fog", "fog"), 48: ("Brouillard givrant", "Freezing fog", "fog"),
    51: ("Bruine légère", "Light drizzle", "rain"), 53: ("Bruine", "Drizzle", "rain"),
    55: ("Forte bruine", "Heavy drizzle", "rain"), 56: ("Bruine verglaçante", "Icy drizzle", "rain"),
    57: ("Bruine verglaçante", "Icy drizzle", "rain"), 61: ("Pluie faible", "Light rain", "rain"),
    63: ("Pluie", "Rain", "rain"), 65: ("Forte pluie", "Heavy rain", "rain"),
    66: ("Pluie verglaçante", "Freezing rain", "rain"), 67: ("Pluie verglaçante", "Freezing rain", "rain"),
    71: ("Neige faible", "Light snow", "snow"), 73: ("Neige", "Snow", "snow"),
    75: ("Forte neige", "Heavy snow", "snow"), 77: ("Neige en grains", "Snow grains", "snow"),
    80: ("Averses faibles", "Light showers", "rain"), 81: ("Averses", "Showers", "rain"),
    82: ("Fortes averses", "Heavy showers", "rain"), 85: ("Averses de neige", "Snow showers", "snow"),
    86: ("Averses de neige", "Snow showers", "snow"), 95: ("Orage", "Thunderstorm", "storm"),
    96: ("Orage et grêle", "Storm with hail", "storm"), 97: ("Fort orage", "Heavy storm", "storm"),
    99: ("Orage et grêle", "Storm with hail", "storm"),
}
DAYS = (("Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"), ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))


def init(coed_module, extras_module, data_dir):
    global C, X, PATH
    C, X = coed_module, extras_module
    PATH = os.path.join(data_dir, "bulletin.json")
    try:
        with open(PATH, encoding="utf-8") as f:
            got = json.load(f)
        B.update({k: got[k] for k in B if k in got})
    except (OSError, ValueError, AttributeError, TypeError):
        pass


def _save():
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(B, f, ensure_ascii=False)
    os.replace(tmp, PATH)


# ------------------------------------------------------------ the outside

def _get(url, limit, check=False):
    """check: an address somebody typed, never one of the local network."""
    req = urllib.request.Request(url, headers={"User-Agent": "CoED/" + C.VERSION})
    if check:
        u = urllib.parse.urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise C.Bad("adresse http ou https seulement")
        if X._private(u.hostname):
            raise C.Bad("adresse du réseau local, ou site introuvable")
        opener = urllib.request.build_opener(X._Redirects())
    else:
        opener = urllib.request.build_opener()
    with opener.open(req, timeout=15) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("trop gros")
    return data


def _entry(key, fetch, wait=0):
    """What is kept under key, asked for again when it is older than KEEP.
    The asking is done by a thread; wait: seconds to let it answer."""
    now = time.time()
    with LOCK:
        e = CACHE.setdefault(key, {"at": 0, "tried": 0, "error": "", "data": None, "busy": None})
        if e["busy"] is None and now - e["at"] > KEEP and now - e["tried"] > RETRY:
            e["tried"] = now
            e["busy"] = threading.Event()
            threading.Thread(target=_ask, args=(e, fetch), daemon=True).start()
        busy = e["busy"]
    if busy is not None and wait:
        busy.wait(wait)
    return e


def _ask(e, fetch):
    try:
        data = fetch()
        with LOCK:
            e.update(data=data, at=time.time(), error="")
    except Exception as x:
        e["error"] = (str(x) or x.__class__.__name__)[:120]
    finally:
        with LOCK:
            busy, e["busy"] = e["busy"], None
        busy.set()


# ------------------------------------------------------------ weather

def find_place(name):
    """Towns with that name. -> [{"name", "area", "lat", "lon"}]"""
    name = str(name or "").strip()[:80]
    if len(name) < 2:
        raise C.Bad("titre trop court")
    try:
        got = json.loads(_get(GEO + "?" + urllib.parse.urlencode(
            {"name": name, "count": 8, "language": "fr", "format": "json"}), 1 << 20))
    except (OSError, ValueError) as e:
        raise C.Bad("le service météo ne répond pas : %s" % e)
    return [{"name": r["name"], "area": ", ".join(x for x in (r.get("admin1"), r.get("country")) if x),
             "lat": round(r["latitude"], 2), "lon": round(r["longitude"], 2)} for r in got.get("results") or []]


def set_place(a):
    """a: one of find_place()'s towns, or nothing to stop the weather."""
    with LOCK:
        if a.get("name"):
            try:
                lat, lon = round(float(a["lat"]), 2), round(float(a["lon"]), 2)
            except (KeyError, TypeError, ValueError):
                raise C.Bad("ville invalide")
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise C.Bad("ville invalide")
            B["place"] = {"name": str(a["name"])[:60], "area": str(a.get("area") or "")[:80], "lat": lat, "lon": lon}
        else:
            B["place"] = None
        CACHE.pop("wx", None)
        _save()


def set_unit(u):
    with LOCK:
        B["unit"] = "f" if u == "f" else "c"
        CACHE.pop("wx", None)
        _save()


def _fetch_weather():
    pl = B["place"]
    q = {"latitude": pl["lat"], "longitude": pl["lon"], "timezone": "auto", "forecast_days": 7,
         "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
         "hourly": "temperature_2m,weather_code,precipitation_probability",
         "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset"}
    if B["unit"] == "f":
        q.update(temperature_unit="fahrenheit", wind_speed_unit="mph")
    d = json.loads(_get(METEO + "?" + urllib.parse.urlencode(q), 1 << 20))
    d["current"]["weather_code"], d["daily"]["time"][0], d["hourly"]["time"][0]     # the shape we count on
    return d


def weather(wait=0):
    """-> the kept entry, or None when no town is set."""
    return _entry("wx", _fetch_weather, wait) if B["place"] else None


def _n(v):
    return "--" if v is None else "%d" % round(v)


def _wmo(code, fr):
    w = WMO.get(code)
    return (w[0 if fr else 1], w[2]) if w else ("?", "cloud")


def now_line(fr, deg=" "):
    """"Paris 8 C, Pluie faible" for the menus, or "". Never waits."""
    e = weather()
    if not e or not e["data"] or time.time() - e["at"] > 6 * 3600:
        return ""
    c = e["data"]["current"]
    return "%s %s%s%s, %s" % (B["place"]["name"], _n(c["temperature_2m"]), deg, B["unit"].upper(), _wmo(c["weather_code"], fr)[0])


def _days(d, fr):
    """-> [(day, min, max, rain %, words, drawing)]"""
    out, k = [], d["daily"]
    for n, t in enumerate(k["time"]):
        day = datetime.date.fromisoformat(t)
        words, art = _wmo(k["weather_code"][n], fr)
        out.append(("%s %d" % (DAYS[0 if fr else 1][day.weekday()], day.day), _n(k["temperature_2m_min"][n]),
                    _n(k["temperature_2m_max"][n]), _n(k["precipitation_probability_max"][n]), words, art))
    return out


def _hours(d, fr, count=12, step=2):
    """The next 24 hours, every other hour. -> [(hour, temperature, rain %, words, drawing)]"""
    k = d["hourly"]
    there = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=d.get("utc_offset_seconds") or 0)
    first = there.strftime("%Y-%m-%dT%H:00")
    at = next((n for n, t in enumerate(k["time"]) if t >= first), len(k["time"]))
    out = []
    for n in range(at, min(len(k["time"]), at + count * step), step):
        words, art = _wmo(k["weather_code"][n], fr)
        out.append((k["time"][n][11:13] + ("h" if fr else ":00"), _n(k["temperature_2m"][n]),
                    _n(k["precipitation_probability"][n]), words, art))
    return out


def _facts(d, fr):
    """The two lines under the current weather."""
    c, k = d["current"], d["daily"]
    wind = "%s %s" % (_n(c.get("wind_speed_10m")), "mph" if B["unit"] == "f" else "km/h")
    feel = "%s %s" % (_n(c.get("apparent_temperature")), B["unit"].upper())
    up, down = (k["sunrise"][0] or "")[11:16], (k["sunset"][0] or "")[11:16]
    return ("Ressenti %s, vent %s" % (feel, wind) if fr else "Feels like %s, wind %s" % (feel, wind),
            "Soleil de %s à %s" % (up, down) if fr else "Sun from %s to %s" % (up, down))


# ------------------------------------------------------------ news

def _plain(s):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", s or "")
    s = html.unescape(re.sub(r"<[^>]*>", " ", s))
    return " ".join(re.sub(r"<[^>]*>", " ", s).split())


def _when(s):
    s = (s or "").strip()
    try:
        return email.utils.parsedate_to_datetime(s).timestamp()
    except (TypeError, ValueError, IndexError, OverflowError):
        pass
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (ValueError, OverflowError):
        return 0


def parse_feed(data):
    """RSS 2.0, RSS 1.0 or Atom. -> (title, [{"k", "t", "d", "at"}])"""
    if b"<!ENTITY" in data.replace(b"\0", b""):
        raise ValueError("flux refusé")
    root = ET.fromstring(data)

    def tag(e):
        return e.tag.rsplit("}", 1)[-1].lower() if isinstance(e.tag, str) else ""

    def text(e):
        return "".join(e.itertext())
    if tag(root) not in ("rss", "rdf", "feed"):
        raise ValueError("ce n'est pas un flux RSS")
    chan = root if tag(root) == "feed" else next((c for c in root if tag(c) == "channel"), root)
    title = next((_plain(text(c)) for c in chan if tag(c) == "title"), "")
    out, seen = [], set()
    for it in root.iter():
        if tag(it) not in ("item", "entry"):
            continue
        f = {}
        for c in it:
            f.setdefault(tag(c), c)

        def first(*names):
            return next((text(f[n]) for n in names if n in f and text(f[n]).strip()), "")
        t = _plain(first("title"))
        link = first("guid", "id", "link") or t
        k = hashlib.sha1(link.encode("utf-8", "replace")).hexdigest()[:8]
        if not t or k in seen:
            continue
        seen.add(k)
        out.append({"k": k, "t": t[:300], "d": _plain(first("description", "summary", "encoded", "content"))[:1500],
                    "at": _when(first("pubdate", "published", "updated", "date"))})
        if len(out) >= ITEMS_MAX:
            break
    return title, out


def feed(url, wait=0):
    return _entry(url, lambda: parse_feed(_get(url, FEED_BYTES, check=True))[1], wait)


def add_feed(name, url):
    url = str(url or "").strip()
    if len(url) > 400 or not re.match(r"^https?://[^\s/]", url):
        raise C.Bad("adresse http ou https seulement")
    with LOCK:
        if any(f["url"] == url for f in B["feeds"]):
            return
        if len(B["feeds"]) >= FEEDS_MAX:
            raise C.Bad("sources : 6 au maximum")
    try:
        title, items = parse_feed(_get(url, FEED_BYTES, check=True))
    except C.Bad:
        raise
    except ET.ParseError:
        raise C.Bad("ce n'est pas un flux RSS")
    except Exception as e:
        raise C.Bad("source illisible : %s" % (str(e) or e.__class__.__name__)[:120])
    if not items:
        raise C.Bad("ce flux est vide")
    with LOCK:
        if len(B["feeds"]) >= FEEDS_MAX or any(f["url"] == url for f in B["feeds"]):
            return
        now = time.time()
        CACHE[url] = {"at": now, "tried": now, "error": "", "data": items, "busy": None}
        B["feeds"].append({"name": (_plain(name) or title or urllib.parse.urlparse(url).hostname)[:28], "url": url})
        _save()


def del_feed(url):
    with LOCK:
        B["feeds"] = [f for f in B["feeds"] if f["url"] != url]
        CACHE.pop(url, None)
        _save()


# ------------------------------------------------------------ messages

def say(text, user, where):
    """where: "web" or "apple"."""
    text = " ".join(str(text or "").split())[:MSG_LEN]
    if not text:
        return False
    now = time.time()
    with LOCK:
        for m in B["messages"][:3]:
            if m["text"] == text and m["by"] == (user or "") and now - m["at"] < 60:
                return True                  # the card asked twice
        B["messages"].insert(0, {"id": "%x" % int(now * 1000), "at": now, "by": user or "", "text": text, "from": where})
        del B["messages"][MSG_MAX:]
        _save()
    return True


def unsay(mid, user, role):
    """Your own messages; any of them for an admin."""
    with LOCK:
        m = next((m for m in B["messages"] if m["id"] == mid), None)
        if m and role != "admin" and (not user or m["by"] != user):
            raise C.Bad("droits insuffisants", 403)
        B["messages"] = [x for x in B["messages"] if x["id"] != mid]
        _save()


def _who(m, fr):
    return m["by"] or ("Apple II" if m.get("from") == "apple" else ("Console web" if fr else "Web console"))


def _date(t, fr):
    if not t:
        return ""
    d = time.localtime(t)
    day = "%02d/%02d" % ((d.tm_mday, d.tm_mon) if fr else (d.tm_mon, d.tm_mday))
    return "%s %02d:%02d" % (day, d.tm_hour, d.tm_min)


# ------------------------------------------------------------ the console

def view():
    e = weather()
    feeds = []
    for f in B["feeds"]:
        c = feed(f["url"])
        feeds.append({"name": f["name"], "url": f["url"], "at": c["at"], "error": c["error"], "count": len(c["data"] or [])})
    return {"place": B["place"], "unit": B["unit"], "now": now_line(True, " °"), "now_en": now_line(False, " °"),
            "wx_at": e["at"] if e else 0, "wx_error": e["error"] if e else "", "feeds": feeds,
            "presets": PRESETS, "feeds_max": FEEDS_MAX, "messages": B["messages"], "msg_len": MSG_LEN}


def act_view(a):
    return {"bul": view()}


def act_find(a):
    return {"places": find_place(a.get("name"))}


def act_set(a):
    if "place" in a:
        set_place(a["place"] if isinstance(a["place"], dict) else {})
        weather(WAIT)
    if "unit" in a:
        set_unit(a["unit"])
        weather(WAIT)
    return {"bul": view()}


def act_feed_add(a):
    add_feed(a.get("name"), a.get("url"))
    return {"bul": view()}


def act_feed_del(a):
    del_feed(str(a.get("url") or ""))
    return {"bul": view()}


def act_msg_add(a):
    if not say(a.get("text"), C.REQ.user, "web"):
        raise C.Bad("message vide")
    return {"bul": view()}


def act_msg_del(a):
    A = C.ACCOUNTS
    unsay(str(a.get("id") or ""), C.REQ.user, A.users.get(C.REQ.user, {}).get("role") if A.enabled else "admin")
    return {"bul": view()}


# ------------------------------------------------------------ helpers for the pages

def _num(q, k):
    try:
        return max(0, int(q.get(k) or 0))
    except ValueError:
        return 0


def _source(q):
    """The feed a page is about: f is the start of a hash of its address."""
    return next((f for f in B["feeds"] if _fk(f) == q.get("f")), None)


def _fk(f):
    return hashlib.sha1(f["url"].encode("utf-8")).hexdigest()[:6]


def _clip(lines, most):
    """At most so many lines, the last one with "..." when some are missing."""
    if len(lines) > most:
        lines = lines[:most]
        lines[-1] = lines[-1][:-3].rstrip() + "..." if len(lines[-1]) > 34 else lines[-1] + "..."
    return lines


def _why(p, e):
    """Why there is nothing to show."""
    if e["error"]:
        return p.T("Pas de réponse : ", "No answer: ") + e["error"]
    return p.T("Réponse en route : réessayez dans quelques secondes.", "The answer is on its way: try again in a few seconds.")


# ------------------------------------------------------------ COED.SYSTEM (text, 40 or 80 columns)

A2_PATHS = ("/a2/infos", "/a2/meteo", "/a2/hours", "/a2/news", "/a2/msgs", "/a2/say")


def a2_page(p, path, q, user, role):
    return {"/a2/infos": _a2_hub, "/a2/meteo": _a2_weather, "/a2/hours": _a2_hours, "/a2/news": _a2_news,
            "/a2/msgs": _a2_messages, "/a2/say": _a2_say}[path](p, q, user, role)


def _a2_hub(p, q, user, role):
    p.h(p.T("MÉTÉO ET ACTUS", "WEATHER AND NEWS"))
    if B["place"]:
        weather(WAIT)
        p.t(now_line(p.fr) or B["place"]["name"])
    p.t()
    if B["place"]:
        p.item(p.T("Météo", "Weather"), "/a2/meteo")
    for f in B["feeds"]:
        p.item(f["name"], "/a2/news?f=" + _fk(f))
    p.item(p.T("Messages", "Messages") if p.demo else "Messages (%d)" % len(B["messages"]), "/a2/msgs")
    if not B["place"] or not B["feeds"]:
        p.t()
        p.wrap(p.T("La ville et les sources d'actus se choisissent dans la console web, onglet Carte.",
                   "Choose the town and the news sources in the web console, Card tab."))
    p.t()
    p.item(p.T("Retour", "Back"), "!back")
    return p


def _a2_weather(p, q, user, role):
    p.h(p.T("MÉTÉO", "WEATHER"))
    e = weather(WAIT)
    if not e or not e["data"]:
        p.t()
        p.wrap(_why(p, e) if e else p.T("Choisissez une ville dans la console web, onglet Carte.",
                                        "Choose a town in the web console, Card tab."))
        p.item(p.T("Retour", "Back"), "!back")
        return p
    d, pl, u = e["data"], B["place"], B["unit"].upper()
    full = "%s (%s)" % (pl["name"], pl["area"])
    p.u(full if pl["area"] and len(full) <= p.w else pl["name"])
    c = d["current"]
    p.t("%s %s, %s" % (_n(c["temperature_2m"]), u, _wmo(c["weather_code"], p.fr)[0]))
    for l in _facts(d, p.fr):
        p.t(l)
    p.t()
    p.t(p.T("Jour    Mini Maxi Pluie", "Day      Low High  Rain"))
    for day, lo, hi, rain, words, _ in _days(d, p.fr):
        p.t("%-7s %4s %4s %4s%% %s" % (day, lo, hi, rain, words))
    p.item(p.T("Heure par heure", "Hour by hour"), "/a2/hours")
    p.key("H", "/a2/hours")
    p.item(p.T("Retour", "Back"), "!back")
    p.foot(p.T(" H:Heures  Esc:Retour  Open-Meteo.com", " H:Hours   Esc:Back    Open-Meteo.com"))
    return p


def _a2_hours(p, q, user, role):
    p.h(p.T("HEURE PAR HEURE", "HOUR BY HOUR"))
    e = weather(WAIT)
    if not e or not e["data"]:
        return _a2_weather(p, q, user, role)
    p.u(B["place"]["name"])
    p.t(p.T("Heure  Temp. Pluie", "Hour   Temp.  Rain"))
    for h, t, rain, words, _ in _hours(e["data"], p.fr):
        p.t("%-6s %3s %s  %3s%%  %s" % (h, t, B["unit"].upper(), rain, words))
    p.t()
    p.item(p.T("Retour", "Back"), "!back")
    p.foot(p.T(" Esc:Retour            Open-Meteo.com", " Esc:Back              Open-Meteo.com"))
    return p


def _a2_news(p, q, user, role):
    import a2
    f = _source(q)
    if not f:
        p.h(p.T("ACTUS", "NEWS"))
        p.t(p.T("Cette source n'est plus suivie.", "That source is no longer followed."))
        p.item(p.T("Retour", "Back"), "!back")
        return p
    e = feed(f["url"], WAIT)
    rows = (e["data"] or [])[:5 if p.demo else ITEMS_MAX]      # a demo floppy is small
    base = "/a2/news?f=%s&" % _fk(f)
    at = next((n for n, r in enumerate(rows) if r["k"] == q.get("i")), None)
    if at is not None:
        r = rows[at]
        p.h("%s  %d/%d" % (f["name"][:22], at + 1, len(rows)))
        title = _clip(a2.wrap(r["t"], p.w, 99), 5)
        for l in title:
            p.u(l)
        p.t(_date(r["at"], p.fr))
        p.t()
        for l in _clip(a2.wrap(r["d"], p.w, 99), 12 - len(title)):
            p.t(l)
        p.t()
        if at + 1 < len(rows):
            p.item(p.T("Article suivant", "Next article"), "=%si=%s" % (base, rows[at + 1]["k"]))
            p.key("N", "=%si=%s" % (base, rows[at + 1]["k"]))
        if at:
            p.key("P", "=%si=%s" % (base, rows[at - 1]["k"]))
        p.item(p.T("Retour", "Back"), "!back")
        p.foot(p.T(" N:Suivant  P:Précédent  Esc:Retour", " N:Next  P:Previous  Esc:Back"))
        return p
    # 40 columns: a title takes two lines, 80 columns: one
    wide = p.cols == 80
    per = 12 if wide else 7
    pages = max(1, (len(rows) + per - 1) // per)
    n = min(_num(q, "p"), pages - 1)
    p.h("%s  %d/%d" % (f["name"][:22], n + 1, pages))
    if not rows:
        p.t()
        p.wrap(_why(p, e))
    for r in rows[n * per:(n + 1) * per]:
        w = p.w - 4
        lines = _clip(a2.wrap(r["t"], w, 99), 1 if wide else 2)
        p.item(lines[0] if lines else "...", "%si=%s" % (base, r["k"]))
        if not wide:
            p.t(" " + lines[1] if len(lines) > 1 else "")
    if n + 1 < pages:
        p.item(p.T("> Page suivante", "> Next page"), "=%sp=%d" % (base, n + 1))
        p.key("N", "=%sp=%d" % (base, n + 1))
    if n:
        p.item(p.T("< Page précédente", "< Previous page"), "=%sp=%d" % (base, n - 1))
        p.key("P", "=%sp=%d" % (base, n - 1))
    if pages == 1:
        p.item(p.T("Retour", "Back"), "!back")
    p.foot(p.T(" Return:Lire N/P:Pages Esc:Retour", " Return:Read N/P:Pages Esc:Back"))
    return p


def _a2_messages(p, q, user, role):
    import a2
    p.h("MESSAGES")
    if p.demo:
        # a floppy can change hands: what people wrote stays on the NAS
        p.t()
        p.wrap(p.T("Les messages écrits dans la console web ou sur un autre Apple II arrivent ici, par la carte.",
                   "Messages written in the web console or on another Apple II show here, through the card."))
        p.t()
        p.item(p.T("Retour", "Back"), "!back")
        return p
    msgs = list(B["messages"])
    room, shown, at = 13, 0, _num(q, "p")
    if not msgs:
        p.t()
        p.t(p.T("Aucun message pour l'instant.", "No message yet."))
    for m in msgs[at:]:
        lines = a2.wrap(m["text"], p.w, 6)
        if len(lines) + 1 > room:
            break
        p.u("%s  %s" % (_date(m["at"], p.fr), _who(m, p.fr)))
        for l in lines:
            p.t(l)
        room -= len(lines) + 1
        shown += 1
    p.t()
    if C.ROLE_RANK.get(role, 0) >= 1:
        p.prompt(p.T("Ecrire", "Write"), "=/a2/say?t=")
    if at + shown < len(msgs):
        p.item(p.T("> Plus anciens", "> Older"), "/a2/msgs?p=%d" % (at + shown))
        p.key("N", "/a2/msgs?p=%d" % (at + shown))
    p.item(p.T("Retour", "Back"), "!back")
    return p


def _a2_say(p, q, user, role):
    if C.ROLE_RANK.get(role, 0) >= 1 and not p.demo and say(q.get("t"), user, "apple"):
        p.msg(p.T("Message envoyé.", "Message sent."))
    p.add("R", "/a2/msgs")
    return p


# ------------------------------------------------------------ COEDGS.SYSTEM (Super Hi-Res)

GS_PATHS = ("/gs/infos", "/gs/meteo", "/gs/hours", "/gs/news", "/gs/msgs", "/gs/say")


def gs_page(p, path, q, user, role):
    return {"/gs/infos": _gs_hub, "/gs/meteo": _gs_weather, "/gs/hours": _gs_hours, "/gs/news": _gs_news,
            "/gs/msgs": _gs_messages, "/gs/say": _gs_say}[path](p, q, user, role)


def _gs_icon(p, x, y, art):
    """A 16 x 11 drawing in a few boxes (x even)."""
    import gs
    if art in ("sun", "part"):
        p.box(x + 4, y + 2, 8, 6, gs.GOLD)
        p.box(x + 6, y + 1, 4, 8, gs.GOLD)
    if art == "part":
        p.box(x + 6, y + 6, 10, 4, gs.GREY)
    if art in ("cloud", "rain", "snow", "storm"):
        p.box(x + 4, y + 1, 8, 3, gs.GREY)
        p.box(x + 2, y + 3, 12, 3, gs.GREY)
    if art == "rain":
        for k in (4, 8, 12):
            p.box(x + k, y + 7, 2, 3, gs.BLUE)
    if art == "snow":
        for k in (4, 8, 12):
            p.box(x + k, y + 8, 2, 1, gs.BLUE)
    if art == "storm":
        p.box(x + 8, y + 6, 2, 3, gs.ORANGE)
        p.box(x + 6, y + 8, 2, 3, gs.ORANGE)
    if art == "fog":
        for k in (2, 5, 8):
            p.box(x + 2, y + k, 12, 1, gs.GREY)


def _gs_frame(p, title):
    return p.desktop("infos").window(4, 16, 308, 166, title)


def _gs_back(p, first=True):
    p.button(14, 164, 62, p.T("Retour", "Back"), "!back", default=first, first=first)


def _gs_lines(p, x, y, text, n, most, c=0, step=9):
    import gs
    for l in gs.wrap(text, n, most):
        p.text(x, y, l, c)
        y += step
    return y


def _gs_hub(p, q, user, role):
    import gs
    _gs_frame(p, p.T("Météo et actus", "Weather and news"))
    y, first = 36, True
    if B["place"]:
        weather(WAIT)
        p.text(16, y, now_line(p.fr, "°") or B["place"]["name"], gs.PURPLE, 48)
        y += 14
    rows = [(p.T("Météo", "Weather"), "/gs/meteo")] if B["place"] else []
    rows += [(f["name"], "/gs/news?f=" + _fk(f)) for f in B["feeds"]]
    rows.append(("Messages (%d)" % len(B["messages"]), "/gs/msgs"))
    for lab, target in rows:
        p.row(14, y, 288, lab, target, first=first)
        first = False
        y += 11
    if not B["place"] or not B["feeds"]:
        _gs_lines(p, 16, y + 8, p.T("La ville et les sources d'actus se choisissent dans la console web, onglet Carte CoGS.",
                                    "Choose the town and the news sources in the web console, CoGS card tab."), 47, 3, gs.GREY)
    _gs_back(p, False)
    return p


def _gs_nothing(p, e, title):
    import gs
    _gs_frame(p, title)
    _gs_lines(p, 16, 50, _why(p, e) if e else p.T("Rien à afficher : voyez les réglages dans la console web, onglet Carte CoGS.",
                                                 "Nothing to show: see the settings in the web console, CoGS card tab."), 47, 4, gs.GREY)
    _gs_back(p)
    return p


def _gs_weather(p, q, user, role):
    import gs
    e = weather(WAIT)
    if not e or not e["data"]:
        return _gs_nothing(p, e, p.T("Météo", "Weather"))
    d, pl, u = e["data"], B["place"], "°" + B["unit"].upper()
    _gs_frame(p, pl["name"])
    c = d["current"]
    p.big(16, 34, _n(c["temperature_2m"]) + u)
    p.text(82, 34, _wmo(c["weather_code"], p.fr)[0], gs.PURPLE)
    for n, l in enumerate(_facts(d, p.fr)):
        p.text(82, 44 + 10 * n, l, gs.GREY)
    p.box(5, 66, 306, 1, gs.GREY)
    p.text(16, 70, p.T("Jour         Mini Maxi  Pluie", "Day           Low High   Rain"), gs.GREY)
    y = 81
    for day, lo, hi, rain, words, art in _days(d, p.fr):
        p.text(16, y + 2, day)
        _gs_icon(p, 64, y, art)
        p.text(94, y + 2, "%4s %4s  %4s%%" % (lo, hi, rain))
        p.text(196, y + 2, words, n=18)
        y += 11
    _gs_back(p)
    p.button(84, 164, 100, p.T("Heure par heure", "Hour by hour"), "/gs/hours")
    p.key("H", "/gs/hours")
    p.foot(p.T("H : heures   Données : Open-Meteo.com", "H: hours   Data: Open-Meteo.com"))
    return p


def _gs_hours(p, q, user, role):
    import gs
    e = weather(WAIT)
    if not e or not e["data"]:
        return _gs_nothing(p, e, p.T("Météo", "Weather"))
    _gs_frame(p, B["place"]["name"] + p.T(" : 24 heures", ": 24 hours"))
    u = "°" + B["unit"].upper()
    y = 31
    for h, t, rain, words, art in _hours(e["data"], p.fr):
        p.text(16, y + 2, h)
        _gs_icon(p, 56, y, art)
        p.text(82, y + 2, "%4s%s  %4s%%" % (t, u, rain))
        p.text(172, y + 2, words, n=22)
        y += 11
    _gs_back(p)
    p.foot(p.T("Données : Open-Meteo.com", "Data: Open-Meteo.com"))
    return p


def _gs_news(p, q, user, role):
    import gs
    f = _source(q)
    e = feed(f["url"], WAIT) if f else None
    rows = (e["data"] or []) if e else []
    if not rows:
        return _gs_nothing(p, e, f["name"] if f else p.T("Actus", "News"))
    base = "/gs/news?f=%s&" % _fk(f)
    at = next((n for n, r in enumerate(rows) if r["k"] == q.get("i")), None)
    if at is not None:
        r = rows[at]
        _gs_frame(p, "%s  %d/%d" % (f["name"], at + 1, len(rows)))
        y = _gs_lines(p, 16, 34, r["t"], 48, 4)
        p.text(16, y + 2, _date(r["at"], p.fr), gs.PURPLE)
        y += 15
        _gs_lines(p, 16, y, r["d"], 48, (160 - y) // 9, gs.GREY)
        last = at + 1 >= len(rows)
        _gs_back(p, last)
        if at:
            t = "=%si=%s" % (base, rows[at - 1]["k"])
            p.button(84, 164, 74, p.T("Précédent", "Previous"), t).key("<", t)
        if not last:
            t = "=%si=%s" % (base, rows[at + 1]["k"])
            p.button(166, 164, 62, p.T("Suivant", "Next"), t, default=True, first=True).key(">", t)
        p.foot(p.T("Flèches %s %s : articles   Esc : retour", "Arrows %s %s: articles   Esc: back") % (gs.LEFT, gs.RIGHT))
        return p
    per = 13
    pages = (len(rows) + per - 1) // per
    n = min(_num(q, "p"), pages - 1)
    _gs_frame(p, f["name"])
    for y, r in enumerate(rows[n * per:(n + 1) * per]):
        lab = r["t"] if len(gs.latin(r["t"], 400)) <= 49 else gs.latin(r["t"], 46).rstrip() + "..."
        p.row(5, 30 + 10 * y, 306, " " + lab, "%si=%s" % (base, r["k"]), first=(y == 0))
    p.box(5, 170, 306, 1, gs.GREY)
    p.text(82, 173, "%d / %d" % (n + 1, pages), gs.GREY)
    if n:
        p.item(8, 171, 30, 10, 3, " " + gs.LEFT + " ", "=%sp=%d" % (base, n - 1)).key("<", "=%sp=%d" % (base, n - 1))
    if n + 1 < pages:
        p.item(42, 171, 30, 10, 3, " " + gs.RIGHT + " ", "=%sp=%d" % (base, n + 1)).key(">", "=%sp=%d" % (base, n + 1))
    p.foot(p.T("Return : lire  Flèches %s %s : pages", "Return: read   Arrows %s %s: pages") % (gs.LEFT, gs.RIGHT))
    return p


def _gs_messages(p, q, user, role):
    import gs
    _gs_frame(p, "Messages")
    msgs = list(B["messages"])
    y, shown, at = 32, 0, _num(q, "p")
    if not msgs:
        p.text(16, 50, p.T("Aucun message pour l'instant.", "No message yet."), gs.GREY)
    for m in msgs[at:]:
        lines = gs.wrap(m["text"], 48, 5)
        if y + 9 * (len(lines) + 1) > 160:
            break
        p.text(16, y, "%s  %s" % (_date(m["at"], p.fr), _who(m, p.fr)), gs.PURPLE)
        for l in lines:
            y += 9
            p.text(16, y, l)
        y += 13
        shown += 1
    _gs_back(p)
    if C.ROLE_RANK.get(role, 0) >= 1:
        p.ask(84, 164, 62, 14, 1, p.T("Écrire", "Write"), "=/gs/say?t=", p.T("Votre message", "Your message"))
    if at + shown < len(msgs):
        p.button(154, 164, 100, p.T("Plus anciens", "Older"), "/gs/msgs?p=%d" % (at + shown))
    return p


def _gs_say(p, q, user, role):
    if C.ROLE_RANK.get(role, 0) >= 1 and say(q.get("t"), user, "apple"):
        p.msg(p.T("Message envoyé.", "Message sent."))
    return p.add("R", "/gs/msgs")

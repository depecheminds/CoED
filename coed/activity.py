# -*- coding: utf-8 -*-
"""Live activity: what the card asks of the share, second by second.

CoED wraps ACIM's request handler (coed.hook_handler) and notes, for each
block read (a ranged GET) and each block write (PUT), when it came, how many
bytes, and how long the NAS took to answer. That is the NAS side only: CoED
cannot see the card's Wi-Fi signal, but it can tell a slow NAS (disks waking
up, a busy volume) from a NAS that answers at once while the card is slow to
ask, which points at the network or the Apple II.

Pure Python 3 standard library, memory only (a few thousand events).
"""
import collections
import threading
import time

RING = collections.deque(maxlen=6000)     # (t, ip, path, bytes, seconds, "r"|"w")
SLOW = collections.deque(maxlen=50)       # (t, seconds, path): answers over SLOW_S
SLOW_S = 2.0
LOCK = threading.Lock()


def range_bytes(header):
    """'bytes=a-b' -> b - a + 1 (0 when it cannot say)."""
    try:
        spec = (header or "").split("=", 1)[1].split(",")[0].strip()
        a, b = spec.split("-", 1)
        if a and b:
            return max(0, int(b) - int(a) + 1)
    except (IndexError, ValueError):
        pass
    return 0


def note(ip, path, nbytes, seconds, kind):
    t = time.time()
    with LOCK:
        RING.append((t, ip, path, nbytes, seconds, kind))
        if seconds >= SLOW_S:
            SLOW.append((t, seconds, path))


def _pct(sorted_vals, p):
    if not sorted_vals:
        return None
    i = min(len(sorted_vals) - 1, max(0, int(round(p * (len(sorted_vals) - 1)))))
    return sorted_vals[i]


def view(window=60):
    now = time.time()
    with LOCK:
        ev = [e for e in RING if now - e[0] < window]
        slow = [s for s in SLOW if now - s[0] < 600]
    secs = [{"b": 0, "n": 0} for _ in range(window)]
    for t, _ip, _p, nb, _d, _k in ev:
        i = window - 1 - int(now - t)
        if 0 <= i < window:
            secs[i]["b"] += nb
            secs[i]["n"] += 1
    durs = sorted(e[4] for e in ev)
    gaps, last = [], {}
    for t, ip, _p, _nb, d, k in ev:
        if k != "r":
            continue
        prev = last.get(ip)
        if prev is not None and 0 <= t - prev < 5:
            gaps.append(t - prev)
        last[ip] = t + d
    gaps.sort()
    recent = [e for e in ev if now - e[0] < 5]
    return {
        "window": window,
        "secs": secs,
        "rate": sum(e[3] for e in recent) / 5.0,
        "reqs": len(recent) / 5.0,
        "count": len(ev),
        "bytes": sum(e[3] for e in ev),
        "reads": sum(1 for e in ev if e[5] == "r"),
        "writes": sum(1 for e in ev if e[5] == "w"),
        "ms": {"p50": _ms(_pct(durs, 0.5)), "p95": _ms(_pct(durs, 0.95)), "max": _ms(durs[-1] if durs else None)},
        "gap_ms": _ms(_pct(gaps, 0.5)),
        "slow": [{"ago": now - t, "ms": _ms(d), "path": p} for t, d, p in slow[-5:]][::-1],
        "slow_count": len(slow),
        "last": [{"ago": now - t, "ip": ip, "path": p, "bytes": nb, "ms": _ms(d), "kind": k}
                 for t, ip, p, nb, d, k in ev[-10:]][::-1],
        "idle": now - RING[-1][0] if RING else None,
    }


def _ms(s):
    return None if s is None else round(s * 1000, 1)

#!/usr/bin/env python3
"""Write coed/titles.json: which games Total Replay has a picture of.

    git clone --depth 1 https://github.com/a2-4am/4cade
    git clone --depth 1 https://github.com/a2-4am/4sports
    python3 tools/mktitles.py 4cade 4sports

Only names go in the file, never a picture: CoED fetches a picture from the
project's own GitHub, at the exact commit noted here, for a disk you have.
One line per game: [name, year, folder name, project number, pictures], where
pictures are "t" (title screen, HGR), "T" (title screen, DHGR), "b" (box),
"a:NAME" and "A:NAME" (in the game, HGR and DHGR).
"""
import json
import os
import re
import subprocess
import sys

out = {"projects": [], "games": []}
for n, d in enumerate(sys.argv[1:]):
    d = os.path.abspath(d)
    ref = subprocess.check_output(["git", "-C", d, "rev-parse", "HEAD"], text=True).strip()
    out["projects"].append({"repo": "a2-4am/" + os.path.basename(d), "ref": ref})
    res = os.path.join(d, "res")
    has = {k: set(os.listdir(os.path.join(res, f))) for k, f in (
        ("t", "TITLE.HGR.UNPACKED"), ("T", "TITLE.DHGR.UNPACKED"), ("b", "ARTWORK.SHR.UNCOMPRESSED"),
        ("a", "ACTION.HGR.UNCOMPRESSED"), ("A", "ACTION.DHGR.UNCOMPRESSED"))}
    for line in open(os.path.join(res, "GAMES.CONF"), encoding="ascii"):
        m = re.match(r"[0-9]{7},([^=]+)=(.+)/([0-9]{4})\s*$", line)
        if not m:
            continue
        key, name, year = m.groups()
        pics = [k for k in "Ttb" if key in has[k]]
        for k in "Aa":
            pics += ["%s:%s" % (k, f) for f in sorted(has[k]) if re.fullmatch(re.escape(key) + "[2-9]?", f)]
        if pics:
            out["games"].append([name, int(year), key, n, pics])
dest = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "coed", "titles.json")
with open(dest, "w") as f:
    f.write('{"projects": %s,\n "games": [\n' % json.dumps(out["projects"]))
    f.write(",\n".join(json.dumps(g, separators=(",", ":")) for g in out["games"]) + "\n]}\n")
print("%d games" % len(out["games"]))

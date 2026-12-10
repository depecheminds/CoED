#!/usr/bin/env python3
"""Write coed/MANIFEST.json, what "Update now" in the console downloads.

Run it before each release commit, then tag that commit v<VERSION>:
    python3 tools/mkmanifest.py --fr "Ce qui change" --en "What changes"
    git commit ... && git tag v1.12.0 && git push origin main v1.12.0

The manifest names every file of coed/ with its SHA-256, the tag to fetch
them from, and what the Docker image must have: image_rev (COED_IMAGE_REV
in the Dockerfile, raised whenever the Dockerfile changes in a way the
running code depends on) and acim_ref (the pinned ACIM commit). A console
whose image is older says "rebuild" instead of offering the update.
"""
import argparse
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "coed")

ap = argparse.ArgumentParser()
ap.add_argument("--fr", default="")
ap.add_argument("--en", default="")
a = ap.parse_args()

docker = open(os.path.join(ROOT, "Dockerfile")).read()
image_rev = int(re.search(r"COED_IMAGE_REV=([0-9]+)", docker).group(1))
acim_ref = re.search(r"ARG ACIM_REF=([0-9a-f]{40})", docker).group(1)
version = open(os.path.join(SRC, "VERSION")).read().strip()

files = {}
for root, dirs, names in os.walk(SRC):
    dirs[:] = sorted(d for d in dirs if d != "__pycache__" and not d.startswith("."))
    for n in sorted(names):
        if n == "MANIFEST.json" or n.startswith(".") or n.endswith(".pyc"):
            continue
        p = os.path.join(root, n)
        rel = os.path.relpath(p, SRC).replace(os.sep, "/")
        with open(p, "rb") as f:
            files[rel] = hashlib.sha256(f.read()).hexdigest()

man = {"version": version, "tag": "v" + version, "image_rev": image_rev, "acim_ref": acim_ref,
       "notes_fr": a.fr, "notes_en": a.en, "files": files}
with open(os.path.join(SRC, "MANIFEST.json"), "w") as f:
    json.dump(man, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("coed/MANIFEST.json: CoED %s, %d files, image_rev %d" % (version, len(files), image_rev))

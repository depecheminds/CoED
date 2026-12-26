#!/usr/bin/env python3
"""Write coed/MANIFEST.json, what "Update now" in the console downloads.

Release in two commits, so that the files are fetched from one exact commit:
    git commit ...                         # the release itself
    python3 tools/mkmanifest.py --ref $(git rev-parse HEAD) --fr "Ce qui change" --en "What changes"
    git commit -m "manifest" coed/MANIFEST.json && git push origin main
The console reads the manifest from main and downloads every file from the
commit named in "tag", checking its SHA-256 (a git tag name works too).

The manifest names every file of coed/ with its SHA-256, the tag to fetch
them from, and what the Docker image must have: image_rev (COED_IMAGE_REV
in the Dockerfile, raised whenever the Dockerfile changes in a way the
running code depends on) and acim_ref (the pinned ACIM commit). A console
whose image is older says "rebuild" instead of offering the update.
--any-acim leaves acim_ref out: this version was tested with the older
pinned ACIM too, so images built before the pin moved can still install it.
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
ap.add_argument("--ref", default="", help="commit (or tag) the files are fetched from")
ap.add_argument("--any-acim", action="store_true", help="do not tie this version to the pinned ACIM")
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

man = {"version": version, "tag": a.ref or ("v" + version), "image_rev": image_rev,
       **({} if a.any_acim else {"acim_ref": acim_ref}),
       "notes_fr": a.fr, "notes_en": a.en, "files": files}
with open(os.path.join(SRC, "MANIFEST.json"), "w") as f:
    json.dump(man, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("coed/MANIFEST.json: CoED %s, %d files, image_rev %d" % (version, len(files), image_rev))

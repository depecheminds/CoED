#!/bin/sh
# Pin CoED's Dockerfile to the latest ACIM on GitHub (or to the commit you name).
#
#   sh tools/bump-acim.sh            # latest commit of rperissi/acim main
#   sh tools/bump-acim.sh 1a2b3c4... # a commit of your choice (full 40-char SHA)
#
# It downloads cim.py and img2shr.py at that commit, computes their SHA-256
# and rewrites the three ARG lines of the Dockerfile. Read the ACIM changes
# first (https://github.com/rperissi/acim/commits/main), then rebuild.
set -eu
cd "$(dirname "$0")/.."
REF="${1:-$(git ls-remote https://github.com/rperissi/acim.git refs/heads/main | cut -f1)}"
case "$REF" in *[!0-9a-f]*|"") echo "not a commit SHA: $REF" >&2; exit 1;; esac
[ ${#REF} -eq 40 ] || { echo "give the full 40-character SHA" >&2; exit 1; }
TMP=$(mktemp -d)
for f in cim.py img2shr.py; do
  curl -fsSL -o "$TMP/$f" "https://raw.githubusercontent.com/rperissi/acim/$REF/$f"
done
CIM=$(sha256sum "$TMP/cim.py" | cut -d' ' -f1)
IMG=$(sha256sum "$TMP/img2shr.py" | cut -d' ' -f1)
VER=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$TMP/cim.py" | head -1)
sed -i.bak -e "s/^ARG ACIM_REF=.*/ARG ACIM_REF=$REF/" \
           -e "s/^ARG ACIM_CIM_SHA256=.*/ARG ACIM_CIM_SHA256=$CIM/" \
           -e "s/^ARG ACIM_IMG_SHA256=.*/ARG ACIM_IMG_SHA256=$IMG/" Dockerfile
rm -f Dockerfile.bak "$TMP/cim.py" "$TMP/img2shr.py"; rmdir "$TMP"
echo "Dockerfile now pins ACIM $VER at $REF"
echo "Rebuild: docker compose build --pull && docker compose up -d"

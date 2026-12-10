# CoED = ACIM (CoGS Image Manager, text edition) + its web console.

# ---- Stage 1: the Apple //e emulator for "▶ Try" (apple2js, MIT,
# https://github.com/whscullin/apple2js), built from one pinned commit.
# If this stage fails (no network, npm trouble), CoED still builds: the
# "Try" button simply does not show. COED_EMU=0 skips it.
FROM node:22-slim AS emu
ARG COED_EMU=1
ARG EMU_REF=ee0aed25f73c69d0245e86a2a5fccb3324c3056c
RUN mkdir -p /out && if [ "$COED_EMU" = "1" ]; then ( set -e \
 && apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
 && git clone -q https://github.com/whscullin/apple2js /src && cd /src \
 && git checkout -q "$EMU_REF" && git submodule update -q --init \
 && npm ci --no-audit --no-fund && npx webpack --mode=production \
 && cp -r dist css img json apple2jse.html apple2js.html LICENSE /out/ \
 ) || (echo "emulator build failed: CoED goes on without it" && rm -rf /out && mkdir -p /out); fi

# ---- Stage 2: CoED
FROM python:3.12-slim

# ffmpeg: audio (MP3, FLAC...) -> PCM for the IIGS player
# Pillow + numpy: pictures -> Super Hi-Res (img2shr.py)
# zeroconf: Bonjour announce (_cogs-share._tcp) without avahi-daemon or D-Bus
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates curl \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir pillow numpy zeroconf

# The official ACIM, unchanged (MIT, https://github.com/rperissi/acim)
# Pinned: one exact commit of rperissi/acim, checked by SHA-256. A new ACIM
# on GitHub changes nothing here until these three lines change
# (tools/bump-acim.sh does it; see README, "Updating").
ARG ACIM_REF=ebe96023262c73649b93e97ae5755b6272945894
ARG ACIM_CIM_SHA256=cac802ad94fa5df7348b250b4a9a4f5da5edf1ba3b81abd750c4d3e613a8a7b8
ARG ACIM_IMG_SHA256=fb2e8ac5ea3f605dab486e2db17c570264067d58dea4625f6af6442afbefcd38
WORKDIR /opt/acim
RUN curl -fsSL -o cim.py     https://raw.githubusercontent.com/rperissi/acim/${ACIM_REF}/cim.py \
 && curl -fsSL -o img2shr.py https://raw.githubusercontent.com/rperissi/acim/${ACIM_REF}/img2shr.py \
 && echo "${ACIM_CIM_SHA256}  cim.py" | sha256sum -c - \
 && echo "${ACIM_IMG_SHA256}  img2shr.py" | sha256sum -c - \
 && chmod 755 cim.py img2shr.py
ENV ACIM_REF=${ACIM_REF} \
    ACIM_CIM_SHA256=${ACIM_CIM_SHA256}

# cim.py looks for "avahi-publish" on the PATH to announce itself:
# a small python-zeroconf stand-in.
COPY avahi-publish /usr/local/bin/avahi-publish
RUN chmod 755 /usr/local/bin/avahi-publish

# The emulator (may be empty, see stage 1)
COPY --from=emu /out /opt/emu

# CoED itself
COPY coed /opt/coed

# COED_IMAGE_REV: raised when this Dockerfile changes in a way CoED's code
# depends on. "Update now" in the console only installs versions made for
# this image (coed/MANIFEST.json, "image_rev"); others ask for a rebuild.
ENV COED_IMAGE_REV=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/cache \
    XDG_CACHE_HOME=/cache \
    ACIM_DIR=/opt/acim \
    COED_DATA=/cache/coed \
    COED_PORT=8272 \
    COGS_NAME="CoGS NAS" \
    COGS_PORT=8271

EXPOSE 8271 8272
ENTRYPOINT ["sh", "-c", "exec python3 /opt/coed/run.py --headless --name \"$COGS_NAME\" --port \"$COGS_PORT\" --local-dir /local $COGS_EXTRA /disks"]

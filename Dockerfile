# CoED = ACIM (CoGS Image Manager, text edition) + its web console.
FROM python:3.12-slim

# ffmpeg: audio (MP3, FLAC...) -> PCM for the IIGS player
# Pillow + numpy: pictures -> Super Hi-Res (img2shr.py)
# zeroconf: Bonjour announce (_cogs-share._tcp) without avahi-daemon or D-Bus
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates curl \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir pillow numpy zeroconf

# The official ACIM, unchanged (MIT, https://github.com/rperissi/acim)
ARG ACIM_REF=main
WORKDIR /opt/acim
RUN curl -fsSL -o cim.py     https://raw.githubusercontent.com/rperissi/acim/${ACIM_REF}/cim.py \
 && curl -fsSL -o img2shr.py https://raw.githubusercontent.com/rperissi/acim/${ACIM_REF}/img2shr.py \
 && chmod 755 cim.py img2shr.py

# cim.py looks for "avahi-publish" on the PATH to announce itself:
# a small python-zeroconf stand-in.
COPY avahi-publish /usr/local/bin/avahi-publish
RUN chmod 755 /usr/local/bin/avahi-publish

# CoED itself
COPY coed /opt/coed

ENV PYTHONUNBUFFERED=1 \
    HOME=/cache \
    XDG_CACHE_HOME=/cache \
    ACIM_DIR=/opt/acim \
    COED_DATA=/cache/coed \
    COED_PORT=8272 \
    COGS_NAME="CoGS NAS" \
    COGS_PORT=8271

EXPOSE 8271 8272
ENTRYPOINT ["sh", "-c", "exec python3 /opt/coed/run.py --headless --name \"$COGS_NAME\" --port \"$COGS_PORT\" --local-dir /local $COGS_EXTRA /disks"]

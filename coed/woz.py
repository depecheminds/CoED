# -*- coding: utf-8 -*-
"""5.25" disk images at the bit or nibble level (.woz, .nib) -> .po.

The card mounts blocks; WOZ (Applesauce) and NIB files keep the raw
track. When the disk is a plain, unprotected 16-sector ProDOS disk, every
sector can be read back from the track: find the address field (D5 AA 96),
then the data field (D5 AA AD), undo the 6-and-2 encoding, check the
checksums, and put the 256-byte sectors in ProDOS order.

Anything else is said plainly instead: a copy-protected disk (sectors
missing, odd marks), a DOS 3.3 disk (the card cannot boot DOS 3.3), a
3.5" WOZ, a 13-sector disk. Pure Python 3, read-only.
"""
import struct
import zlib

TRACKS = 35
NIB_TRACK = 6656
PRODOS_PHYS = [0, 2, 4, 6, 8, 10, 12, 14, 1, 3, 5, 7, 9, 11, 13, 15]     # ProDOS sector -> physical
WRITE62 = bytes((
    0x96, 0x97, 0x9A, 0x9B, 0x9D, 0x9E, 0x9F, 0xA6, 0xA7, 0xAB, 0xAC, 0xAD, 0xAE, 0xAF, 0xB2, 0xB3,
    0xB4, 0xB5, 0xB6, 0xB7, 0xB9, 0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xCB, 0xCD, 0xCE, 0xCF, 0xD3,
    0xD6, 0xD7, 0xD9, 0xDA, 0xDB, 0xDC, 0xDD, 0xDE, 0xDF, 0xE5, 0xE6, 0xE7, 0xE9, 0xEA, 0xEB, 0xEC,
    0xED, 0xEE, 0xEF, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF9, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE, 0xFF))
READ62 = {b: i for i, b in enumerate(WRITE62)}
BITREV = (0, 2, 1, 3)


class WozError(Exception):
    pass


# ------------------------------------------------------------ tracks

def bits_to_nibbles(bits, nbits):
    """A circular bit stream (MSB first) -> nibbles, read twice around so a
    sector that spans the index is not lost."""
    out = bytearray()
    val = 0
    total = nbits * 2
    for i in range(total):
        j = i % nbits
        bit = (bits[j >> 3] >> (7 - (j & 7))) & 1
        val = ((val << 1) | bit) & 0xFF
        if val & 0x80:
            out.append(val)
            val = 0
    return bytes(out)


def woz_tracks(data):
    """-> list of 35 nibble streams (or None for a missing track), from WOZ1/WOZ2."""
    if data[:4] not in (b"WOZ1", b"WOZ2") or data[4:8] != b"\xFF\x0A\x0D\x0A":
        raise WozError("pas un fichier WOZ")
    v2 = data[:4] == b"WOZ2"
    stored = struct.unpack_from("<I", data, 8)[0]
    if stored and zlib.crc32(data[12:]) & 0xFFFFFFFF != stored:
        raise WozError("fichier WOZ abîmé (CRC)")
    chunks = {}
    pos = 12
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack_from("<I", data, pos + 4)[0]
        chunks[cid] = (pos + 8, size)
        pos += 8 + size
    if b"INFO" not in chunks or b"TMAP" not in chunks or b"TRKS" not in chunks:
        raise WozError("fichier WOZ incomplet")
    ip = chunks[b"INFO"][0]
    if data[ip + 1] != 1:
        raise WozError("WOZ 3,5 pouces : seuls les disques 5,25 pouces sont convertis")
    tp = chunks[b"TMAP"][0]
    tmap = data[tp:tp + 160]
    kp = chunks[b"TRKS"][0]
    out = []
    for t in range(TRACKS):
        idx = tmap[t * 4]
        if idx == 0xFF:
            out.append(None)
            continue
        if v2:
            start, count, nbits = struct.unpack_from("<HHI", data, kp + idx * 8)
            bits = data[start * 512:start * 512 + count * 512]
        else:
            base = kp + idx * 6656
            bits = data[base:base + 6646]
            nbits = struct.unpack_from("<H", data, base + 6648)[0]
        if not nbits or len(bits) * 8 < nbits:
            out.append(None)
            continue
        out.append(bits_to_nibbles(bits, nbits))
    return out


def nib_tracks(data):
    if len(data) != TRACKS * NIB_TRACK:
        raise WozError("fichier .nib de taille inattendue")
    return [data[t * NIB_TRACK:(t + 1) * NIB_TRACK] * 2 for t in range(TRACKS)]


# ------------------------------------------------------------ sectors

def _odd_even(a, b):
    return ((a << 1) | 1) & b


def decode_62(nibs):
    """342 data nibbles + checksum -> 256 bytes, or None on a bad checksum."""
    vals = []
    for x in nibs[:343]:
        v = READ62.get(x)
        if v is None:
            return None
        vals.append(v)
    if len(vals) < 343:
        return None
    acc = 0
    dec = []
    for v in vals[:342]:
        acc ^= v
        dec.append(acc)
    if acc ^ vals[342]:
        return None
    twos, six = dec[:86], dec[86:]
    out = bytearray(256)
    for i in range(256):
        two = (twos[i % 86] >> (2 * (i // 86))) & 3
        out[i] = ((six[i] << 2) | BITREV[two]) & 0xFF
    return bytes(out)


def read_track(nibs, want_track):
    """-> {physical sector: 256 bytes}, sectors 13-sector marks counted apart."""
    found = {}
    n = len(nibs)
    i = 0
    d513 = 0
    while i < n - 20:
        if nibs[i] == 0xD5 and nibs[i + 1] == 0xAA and nibs[i + 2] in (0x96, 0xB5):
            if nibs[i + 2] == 0xB5:
                d513 += 1
                i += 3
                continue
            f = nibs[i + 3:i + 11]
            vol, trk, sec, chk = (_odd_even(f[0], f[1]), _odd_even(f[2], f[3]),
                                  _odd_even(f[4], f[5]), _odd_even(f[6], f[7]))
            i += 11
            if vol ^ trk ^ sec ^ chk or trk != want_track or sec > 15 or sec in found:
                continue
            j = i
            lim = min(n - 350, i + 60)
            while j < lim and not (nibs[j] == 0xD5 and nibs[j + 1] == 0xAA and nibs[j + 2] == 0xAD):
                j += 1
            if j >= lim:
                continue
            data = decode_62(nibs[j + 3:j + 3 + 343])
            if data is not None:
                found[sec] = data
                i = j + 346
        else:
            i += 1
    return found, d513


def to_po(tracks):
    """35 nibble tracks -> (ProDOS-order bytes, None) or (None, why)."""
    po = bytearray()
    missing = 0
    d13 = 0
    for t in range(TRACKS):
        nibs = tracks[t]
        if nibs is None:
            missing += 16
            po += bytes(16 * 256)
            continue
        secs, d513 = read_track(nibs, t)
        d13 += d513
        missing += 16 - len(secs)
        for s in range(16):
            po += secs.get(PRODOS_PHYS[s], bytes(256))
    if missing == TRACKS * 16 and d13:
        return None, "d13"
    if missing:
        return bytes(po), "missing:%d" % missing
    return bytes(po), None


def convert(data, kind):
    """-> {"po": bytes or None, "why": code, "missing": n}

    why: None (a ProDOS disk, all 560 sectors read), "dos33", "notprodos",
    "protected" (sectors could not be read: copy protection or damage),
    "d13", or the WozError text."""
    try:
        tracks = woz_tracks(data) if kind == "woz" else nib_tracks(data)
    except WozError as e:
        return {"po": None, "why": str(e)}
    po, why = to_po(tracks)
    if why == "d13":
        return {"po": None, "why": "d13"}
    missing = int(why.split(":")[1]) if why else 0
    return {"po": po, "why": "protected" if missing else None, "missing": missing}

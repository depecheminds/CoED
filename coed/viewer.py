# -*- coding: utf-8 -*-
"""Look inside a file on a ProDOS disk, in the browser (the Catalog dialog).

* Applesoft BASIC (BAS, $FC): listed like LIST does, tokens spelled out;
* text (TXT $04, SRC $B0, or any file that is plain ASCII): shown as text;
* pictures: hi-res (8 KB at $2000 or $4000, BIN or FOT), Super Hi-Res
  (PIC $C1, or a 32 KB BIN) and packed Super Hi-Res (PNT $C0/$0001,
  Apple's PackBytes), unpacked here, drawn by the page;
* anything else: a hex dump of its first 4 KB.

Pure Python 3, read-only.
"""

TOKENS = (
    "END", "FOR", "NEXT", "DATA", "INPUT", "DEL", "DIM", "READ", "GR", "TEXT", "PR#", "IN#", "CALL", "PLOT",
    "HLIN", "VLIN", "HGR2", "HGR", "HCOLOR=", "HPLOT", "DRAW", "XDRAW", "HTAB", "HOME", "ROT=", "SCALE=",
    "SHLOAD", "TRACE", "NOTRACE", "NORMAL", "INVERSE", "FLASH", "COLOR=", "POP", "VTAB", "HIMEM:", "LOMEM:",
    "ONERR", "RESUME", "RECALL", "STORE", "SPEED=", "LET", "GOTO", "RUN", "IF", "RESTORE", "&", "GOSUB",
    "RETURN", "REM", "STOP", "ON", "WAIT", "LOAD", "SAVE", "DEF", "POKE", "PRINT", "CONT", "LIST", "CLEAR",
    "GET", "NEW", "TAB(", "TO", "FN", "SPC(", "THEN", "AT", "NOT", "STEP", "+", "-", "*", "/", "^", "AND",
    "OR", ">", "=", "<", "SGN", "INT", "ABS", "USR", "FRE", "SCRN(", "PDL", "POS", "SQR", "RND", "LOG", "EXP",
    "COS", "SIN", "TAN", "ATN", "PEEK", "LEN", "STR$", "VAL", "ASC", "CHR$", "LEFT$", "RIGHT$", "MID$",
)
assert len(TOKENS) == 0xEB - 0x80
MAX_TEXT = 256 * 1024


def applesoft(data):
    out = []
    i = 0
    n = len(data)
    while i + 4 <= n and len(out) < 20000:
        link = data[i] | (data[i + 1] << 8)
        if link == 0:
            break
        line = data[i + 2] | (data[i + 3] << 8)
        i += 4
        s = []
        quoted = False
        while i < n and data[i] != 0:
            b = data[i]
            i += 1
            if b >= 0x80 and not quoted and b - 0x80 < len(TOKENS):
                s.append(" %s " % TOKENS[b - 0x80])
            else:
                c = chr(b & 0x7F)
                if c == '"':
                    quoted = not quoted
                s.append(c if 32 <= ord(c) < 127 else "^" + chr((ord(c) + 64) & 0x7F))
        i += 1
        out.append("%d %s" % (line, _squeeze("".join(s))))
    return "\n".join(out)


def _squeeze(s):
    """Collapse runs of spaces outside quotes and REM text, like LIST."""
    out, quoted, prev = [], False, ""
    rem = s.find(" REM ")
    head, tail = (s[:rem + 5], s[rem + 5:]) if rem >= 0 else (s, "")
    for c in head:
        if c == '"':
            quoted = not quoted
        if c == " " and not quoted and prev == " ":
            continue
        out.append(c)
        prev = c
    return ("".join(out) + tail).strip()


def text(data):
    t = bytes(b & 0x7F for b in data[:MAX_TEXT]).decode("ascii", "replace")
    t = t.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    return "".join(c if c in "\n\t" or 32 <= ord(c) < 127 else "·" for c in t)


def looks_text(data):
    sample = data[:4096]
    if not sample:
        return False
    ok = sum(1 for b in sample if 32 <= (b & 0x7F) < 127 or (b & 0x7F) in (9, 10, 13))
    return ok >= 0.95 * len(sample)


def hexdump(data, limit=4096):
    lines = []
    for o in range(0, min(len(data), limit), 16):
        row = data[o:o + 16]
        lines.append("%04X: %-48s %s" % (o, " ".join("%02X" % b for b in row),
                                          "".join(chr(b & 0x7F) if 32 <= (b & 0x7F) < 127 else "." for b in row)))
    if len(data) > limit:
        lines.append("… (%d bytes)" % len(data))
    return "\n".join(lines)


def unpackbytes(data, want=32768):
    """Apple's PackBytes (UnPackBytes in the IIGS toolbox)."""
    out = bytearray()
    i = 0
    while i < len(data) and len(out) < want:
        flag = data[i]
        i += 1
        cnt = (flag & 0x3F) + 1
        kind = flag >> 6
        if kind == 0:
            out += data[i:i + cnt]
            i += cnt
        elif kind == 1:
            out += bytes((data[i],)) * cnt if i < len(data) else b""
            i += 1
        elif kind == 2:
            out += data[i:i + 4] * cnt
            i += 4
        else:
            out += bytes((data[i],)) * (cnt * 4) if i < len(data) else b""
            i += 1
    return bytes(out[:want])


def picture(entry, data):
    """-> ("hgr" | "shr", bytes) or None"""
    t, aux, n = entry["type"], entry["aux"], len(data)
    if t in (0x06, 0x08) and 8184 <= n <= 8192 and (aux in (0x2000, 0x4000) or t == 0x08):
        return "hgr", data
    if (t == 0xC1 and n >= 32768) or (t == 0x06 and n == 32768):
        return "shr", data[:32768]
    if t == 0xC0 and aux == 1:
        u = unpackbytes(data)
        if len(u) == 32768:
            return "shr", u
    return None


def view(entry, data):
    t = entry["type"]
    pic = picture(entry, data)
    if pic:
        return {"kind": pic[0]}
    if t == 0xFC:
        try:
            return {"kind": "basic", "text": applesoft(data)}
        except Exception:
            pass
    if t in (0x04, 0xB0) or looks_text(data):
        return {"kind": "text", "text": text(data)}
    return {"kind": "hex", "text": hexdump(data)}

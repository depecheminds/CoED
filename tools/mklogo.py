#!/usr/bin/env python3
"""The "ED family" logo generator.

Every app of the family shares one mark: an Applesoft prompt "]", a short
prefix in plain pixels, the two letters "ED" (same size) filled with the
six period stripes, and a block cursor. Only the prefix changes:

    ]CoED█      ]XyED█      ]PrintED█

    python3 tools/mklogo.py                 # CoED, writes docs/brand/
    python3 tools/mklogo.py --prefix Mu     # MuED
    python3 tools/mklogo.py --prefix Mu --out /tmp/mued

Outputs (SVG and PNG): logo-dark, logo-light, logo-phosphor, logo-amber,
icon (square, for favicons and app icons), icon-phosphor, favicon.svg,
banner (README header), mark.svg / mark-signed.svg (unstyled, class per
color, for the web UI: copy them to the app's static folder together with
favicon.svg). Pixel art only: every shape is a square on a grid.

Glyphs: the classic 5x7 font of the Adafruit GFX Library (BSD licence),
the same table as the console's font (tools/mkfont.py).
"""
import argparse
import os
import re
import sys

# --------------------------------------------------------------- palette
STRIPES = ["#5EBD3E", "#FFB900", "#F78200", "#E23838", "#973999", "#009CDF"]
PHOSPHOR = "#33FF33"
AMBER = "#FFB000"
INK = "#000000"
PAPER = "#FFFFFF"
DESK = "#5B6AC9"

HERE = os.path.dirname(os.path.abspath(__file__))


def load_glyphs(path):
    src = open(path).read()
    body = src[src.index("{", src.index("font[]")) + 1:src.rindex("}")]
    vals = [int(x, 16) for x in re.findall(r"0x([0-9A-Fa-f]{2})", body)]
    return [vals[i * 5:i * 5 + 5] for i in range(256)]


def text_pixels(glyphs, s, scale=1):
    """[(x, y)] for string s, 6 px per character (5 + 1 gap), 7 rows."""
    out = []
    for i, ch in enumerate(s):
        cols = glyphs[ord(ch)]
        for cx, col in enumerate(cols):
            for row in range(7):
                if col >> row & 1:
                    for dx in range(scale):
                        for dy in range(scale):
                            out.append(((i * 6 + cx) * scale + dx, row * scale + dy))
    width = max(0, len(s) * 6 - 1) * scale
    return out, width


def layout(glyphs, prefix, style="even"):
    """The mark as colored cells on a grid, every character at 2x (14 rows).
    style "even" (the family style): the six stripes run across ED in
    horizontal bands. "cursor": ED plain, stripes in the cursor only.
    "big": ED at 4x (28 rows). Returns cells, w, h."""
    cells = []
    small, big = 2, (4 if style == "big" else 2)
    h = 7 * big
    top = h - 7 * small
    x = 0
    p, pw = text_pixels(glyphs, "]", small)
    cells += [(x + a, top + b, "fg") for a, b in p]
    x += pw + small * 2
    p, pw = text_pixels(glyphs, prefix, small)
    cells += [(x + a, top + b, "fg") for a, b in p]
    x += pw + small * 2
    p, pw = text_pixels(glyphs, "ED", big)
    for a, b in p:
        cells.append((x + a, b, "fg" if style == "cursor" else "s%d" % min(5, b * 6 // h)))
    x += pw + small * (2 if style == "big" else 1)
    # block cursor, the size of a 2x character cell, bottom aligned
    for a in range(5 * small):
        for b in range(7 * small):
            cells.append((x + a, top + b, "s%d" % (b * 6 // (7 * small)) if style == "cursor" else "cur"))
    x += 5 * small
    return cells, x, h


SIGNATURE = "by Emmanuel D."


def signed(glyphs, cells, w, h, text=SIGNATURE):
    """The author's mark, small and discreet: 1x pixels, under the right
    end of the logo. ED is the author's initials; the signature says so."""
    p, pw = text_pixels(glyphs, text)
    x0 = max(0, w - pw)
    out = list(cells) + [(x0 + a, h + 4 + b, "sig") for a, b in p]
    return out, max(w, pw), h + 4 + 7


def icon_layout(glyphs):
    """Square icon on a 32x32 grid: ED at 2x in the six stripes, and a
    cursor bar under it."""
    cells = []
    p, pw = text_pixels(glyphs, "ED", 2)
    ox, oy = (32 - pw) // 2, 6
    for a, b in p:
        cells.append((ox + a, oy + b, "s%d" % min(5, b * 6 // 14)))
    for a in range(ox, ox + 10):
        for b in range(23, 27):
            cells.append((a, b, "cur"))
    return cells, 32, 32


def colors(theme):
    stripes = {"s%d" % i: c for i, c in enumerate(STRIPES)}
    if theme == "dark":
        return dict(stripes, fg=PAPER, cur=PHOSPHOR, bg=INK, sig="#8C8C8C")
    if theme == "light":
        return dict(stripes, fg=INK, cur=INK, bg=None, sig="#6E6E6E")
    if theme == "phosphor":
        return dict({k: PHOSPHOR for k in stripes}, fg=PHOSPHOR, cur=PHOSPHOR, bg=INK, sig="#1D8F1D")
    if theme == "amber":
        return dict({k: AMBER for k in stripes}, fg=AMBER, cur=AMBER, bg=INK, sig="#8F6200")
    if theme == "desk":
        return dict(stripes, fg=PAPER, cur=PAPER, bg=DESK, sig="#D8DCF4")
    raise ValueError(theme)


def svg(cells, w, h, theme, pad=2, unit=10, title="", glow=False, rounded=False):
    col = colors(theme)
    W, H = (w + 2 * pad) * unit, (h + 2 * pad) * unit
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" shape-rendering="crispEdges">' % (W, H, W, H)]
    if title:
        out.append("<title>%s</title>" % title)
    if glow:
        out.append('<defs><filter id="g" x="-10%%" y="-10%%" width="120%%" height="120%%"><feGaussianBlur stdDeviation="%g" result="b"/>'
                   '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>' % (unit * 0.35))
    if col["bg"]:
        r = rounded and ' rx="%d"' % (unit * 5) or ""
        out.append('<rect width="%d" height="%d" fill="%s"%s/>' % (W, H, col["bg"], r))
    out.append(glow and '<g filter="url(#g)">' or "<g>")
    # one path per color, rows merged into runs
    by = {}
    for x, y, k in cells:
        by.setdefault(col[k], set()).add((x, y))
    for c, pts in sorted(by.items()):
        d = []
        for y in sorted(set(p[1] for p in pts)):
            xs = sorted(p[0] for p in pts if p[1] == y)
            i = 0
            while i < len(xs):
                j = i
                while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
                    j += 1
                d.append("M%d %dh%dv%dh-%dz" % ((xs[i] + pad) * unit, (y + pad) * unit,
                                                (xs[j] - xs[i] + 1) * unit, unit, (xs[j] - xs[i] + 1) * unit))
                i = j + 1
        out.append('<path fill="%s" d="%s"/>' % (c, "".join(d)))
    out.append("</g>")
    if theme == "phosphor" or theme == "amber":     # scanlines
        out.append('<g fill="#000" fill-opacity=".14">%s</g>' % "".join(
            '<rect y="%d" width="%d" height="%g"/>' % (y, W, unit / 3.0) for y in range(0, H, unit // 2 or 1)))
    out.append("</svg>")
    return "\n".join(out)


def mark(cells, w, h, title=""):
    """Unstyled SVG for web pages: one path per color key, with class
    names fg, cur, s0..s5 and sig, so a stylesheet can paint the mark in
    the current phosphor (8-bit look) or in stripes (IIGS look)."""
    by = {}
    for x, y, k in cells:
        by.setdefault(k, set()).add((x, y))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" shape-rendering="crispEdges" role="img">' % (w, h, w, h)]
    if title:
        out.append("<title>%s</title>" % title)
    for k, pts in sorted(by.items()):
        d = "".join("M%d %dh1v1h-1z" % p for p in sorted(pts, key=lambda q: (q[1], q[0])))
        out.append('<path class="%s" d="%s"/>' % (k, d))
    out.append("</svg>")
    return "\n".join(out)


def png(cells, w, h, theme, path, pad=2, unit=10, rounded=False):
    from PIL import Image, ImageDraw, ImageFilter
    col = colors(theme)
    W, H = (w + 2 * pad) * unit, (h + 2 * pad) * unit
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if col["bg"]:
        if rounded:
            d.rounded_rectangle([0, 0, W - 1, H - 1], radius=unit * 5, fill=col["bg"])
        else:
            d.rectangle([0, 0, W, H], fill=col["bg"])
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for x, y, k in cells:
        ld.rectangle([(x + pad) * unit, (y + pad) * unit, (x + pad + 1) * unit - 1, (y + pad + 1) * unit - 1], fill=col[k])
    if theme in ("phosphor", "amber"):
        im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(unit * 0.4)))
    im.alpha_composite(layer)
    if theme in ("phosphor", "amber"):
        sl = ImageDraw.Draw(im)
        step = max(2, unit // 2)
        for y in range(0, H, step):
            sl.rectangle([0, y, W, y + max(1, step // 3) - 1], fill=(0, 0, 0, 38))
    im.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="Co")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "docs", "brand"))
    ap.add_argument("--style", default="even", choices=("even", "cursor", "big"),
                    help="even: one size, ED in stripes; cursor: stripes on the cursor only; big: ED twice as tall")
    ap.add_argument("--glyphs", default=os.path.join(HERE, "glcdfont.c"))
    a = ap.parse_args()
    glyphs = load_glyphs(a.glyphs)
    os.makedirs(a.out, exist_ok=True)
    name = a.prefix + "ED"
    cells, w, h = layout(glyphs, a.prefix, a.style)
    for theme in ("dark", "light", "phosphor", "amber"):
        base = os.path.join(a.out, "logo-%s" % theme)
        open(base + ".svg", "w").write(svg(cells, w, h, theme, unit=5, title=name, glow=theme in ("phosphor", "amber")))
        png(cells, w, h, theme, base + ".png", unit=6)
    ic, iw, ih = icon_layout(glyphs)
    for theme, fn in (("dark", "icon"), ("phosphor", "icon-phosphor"), ("desk", "icon-gs")):
        open(os.path.join(a.out, fn + ".svg"), "w").write(svg(ic, iw, ih, theme, pad=0, unit=4, title=name, rounded=True))
        png(ic, iw, ih, theme, os.path.join(a.out, fn + "-512.png"), pad=0, unit=16, rounded=True)
    png(ic, iw, ih, "dark", os.path.join(a.out, "favicon-32.png"), pad=0, unit=1)
    # home-screen icons (iPhone/iPad, Android): square, the system rounds them
    png(ic, iw, ih, "dark", os.path.join(a.out, "apple-touch-icon.png"), pad=2, unit=5)
    png(ic, iw, ih, "dark", os.path.join(a.out, "icon-192.png"), pad=0, unit=6)
    png(ic, iw, ih, "dark", os.path.join(a.out, "icon-square-512.png"), pad=0, unit=16)
    open(os.path.join(a.out, "favicon.svg"), "w").write(svg(ic, iw, ih, "dark", pad=0, unit=1, title=name))
    # signed variants, and the README banner (signed, on black)
    sc, sw, sh = signed(glyphs, cells, w, h)
    for theme in ("dark", "light", "phosphor"):
        base = os.path.join(a.out, "logo-signed-%s" % theme)
        open(base + ".svg", "w").write(svg(sc, sw, sh, theme, unit=5, title=name + " " + SIGNATURE, glow=theme == "phosphor"))
        png(sc, sw, sh, theme, base + ".png", unit=6)
    open(os.path.join(a.out, "banner.svg"), "w").write(svg(sc, sw, sh, "dark", pad=8, unit=5, title=name + " " + SIGNATURE))
    png(sc, sw, sh, "dark", os.path.join(a.out, "banner.png"), pad=8, unit=5)
    open(os.path.join(a.out, "mark.svg"), "w").write(mark(cells, w, h, name))
    open(os.path.join(a.out, "mark-signed.svg"), "w").write(mark(sc, sw, sh, name + " " + SIGNATURE))
    print("%s: %d x %d cells -> %s" % (name, w, h, os.path.abspath(a.out)))


if __name__ == "__main__":
    sys.exit(main())

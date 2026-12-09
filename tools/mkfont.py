# Build "CoGS 5x7", a pixel TrueType font from the Adafruit GFX classic 5x7
# glyph table (BSD licence), with CP437 mapping and French fallbacks.
import re, sys, unicodedata
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

src = open(sys.argv[1]).read()
body = src[src.index('{', src.index('font[]')) + 1: src.rindex('}')]
vals = [int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]{2})', body)]
glyphs = [vals[i*5:i*5+5] for i in range(256)]
P = 128; ADV = 7*P
low = {0x01:'☺',0x02:'☻',0x03:'♥',0x04:'♦',0x05:'♣',0x06:'♠',0x07:'•',0x08:'◘',0x09:'○',0x0A:'◙',0x0B:'♂',0x0C:'♀',0x0D:'♪',0x0E:'♫',0x0F:'☼',0x10:'►',0x11:'◄',0x12:'↕',0x13:'‼',0x14:'¶',0x15:'§',0x16:'▬',0x17:'↨',0x18:'↑',0x19:'↓',0x1A:'→',0x1B:'←',0x1C:'∟',0x1D:'↔',0x1E:'▲',0x1F:'▼',0x7F:'⌂'}
cmap = {}
order = ['.notdef']
pens = {}
def draw(cols):
    pen = TTGlyphPen(None)
    for row in range(8):
        y0 = (6 - row) * P
        c = 0
        while c < 5:
            if cols[c] >> row & 1:
                s = c
                while c < 5 and cols[c] >> row & 1: c += 1
                x0, x1 = (s + 1) * P, (c + 1) * P
                pen.moveTo((x0, y0)); pen.lineTo((x0, y0 + P)); pen.lineTo((x1, y0 + P)); pen.lineTo((x1, y0)); pen.closePath()
            else:
                c += 1
    return pen.glyph()
blank = TTGlyphPen(None).glyph()
glyf = {'.notdef': draw([0x7F,0x41,0x41,0x41,0x7F])}
for code in range(1, 256):
    if code < 32 or code == 0x7F:
        ch = low.get(code)
    elif code < 127:
        ch = chr(code)
    else:
        ch = bytes([code]).decode('cp437')
    if not ch or ord(ch) in cmap: continue
    name = 'g%02X' % code
    glyf[name] = draw(glyphs[code]); order.append(name); cmap[ord(ch)] = name
glyf['space'] = blank; order.append('space'); cmap[32] = 'space'; cmap[0xA0] = 'space'
# fallbacks: accented letters without a glyph use their base letter
for cp in list(range(0xC0, 0x250)) + [0x152, 0x153]:
    if cp in cmap: continue
    base = unicodedata.normalize('NFD', chr(cp))[0]
    if base != chr(cp) and ord(base) in cmap:
        cmap[cp] = cmap[ord(base)]
cmap[0x152] = cmap[ord('O')]; cmap[0x153] = cmap[ord('o')]
for cp, b in {0x2019:"'",0x2018:"'",0x201C:'"',0x201D:'"',0x2013:'-',0x2014:'-',0x2026:'.',0x2022:'•',0x00D7:'x'}.items():
    if cp not in cmap: cmap[cp] = cmap[ord(b)] if ord(b) in cmap else cmap.get(ord(b))
cmap = {k: v for k, v in cmap.items() if v}
fb = FontBuilder(1024, isTTF=True)
fb.setupGlyphOrder(order)
fb.setupCharacterMap(cmap)
fb.setupGlyf(glyf)
fb.setupHorizontalMetrics({n: (ADV, 0) for n in order})
fb.setupHorizontalHeader(ascent=896, descent=-128)
fb.setupNameTable({'familyName': 'CoGS5x7', 'styleName': 'Regular',
    'copyright': 'Glyphs: Adafruit GFX classic 5x7 font, (c) 2012 Adafruit Industries, BSD licence'})
fb.setupOS2(sTypoAscender=896, sTypoDescender=-128, usWinAscent=896, usWinDescent=128)
fb.setupPost(isFixedPitch=1)
fb.save(sys.argv[2])
print(len(order), 'glyphs', len(cmap), 'chars')

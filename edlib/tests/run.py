#!/usr/bin/env python3
"""Run the ED card library and COGSTEST.SYSTEM in a 6502 emulator (py65)
against a software model of the CoGS card.

    pip install py65 ; make ; python3 tests/run.py [--show] [--nas HOST:PORT]

--show prints the screens; --nas sends the requests for the NAS to a real
CoED. The model follows the CoGS Technical Reference (registers, frames,
errors) and is strict: a pop of an empty FIFO or a badly built frame stops
the test. It knows nothing of bus timing, so it does not replace a card.
"""
import hashlib
import os
import random
import struct
import subprocess
import sys
import urllib.error
import urllib.request

from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
SHOW = "--show" in sys.argv
NAS = sys.argv[sys.argv.index("--nas") + 1] if "--nas" in sys.argv else None


class Broken(Exception):
    pass


class Card(object):
    """The sixteen registers and the commands the library uses."""

    def __init__(self, **o):
        self.o = dict(link=2, web=0, tls=0, nas=0, coed=True, fw=(1, 51), caps=0xFF, ssid=b"MaisonWifi",
                      sha=True, radio=False, junk=False, mute=False, cat=b"http://192.168.1.50:8271/", rver=5)
        self.o.update(o)
        self.rx, self.tx, self.gate = bytearray(), bytearray(), 0
        self.ready = 0
        self.latch = 0
        self.sync = 7
        self.usel = 0
        self.kept, self.cur = b"", 0
        self.idle = 0
        self.ops = []
        self.rng = random.Random(4)
        if o.get("junk"):                       # half a frame from a program before
            self.push(b"\xD1\x06")

    def push(self, b, wait=0):
        self.rx += b
        self.gate = max(self.gate, wait)

    def frame(self, op, p=b"", wait=3):
        self.push(struct.pack("<BH", op, len(p)) + p, wait)

    def avail(self):
        """Bytes reach the FIFO in lumps of any size."""
        if self.ready == 0 and self.rx:
            if self.gate:
                self.gate -= 1
            else:
                self.ready = min(len(self.rx), self.rng.choice((1, 2, 3, 7, 40, 255, 256, 257, 900)))
        return self.ready

    def read(self, r):
        if r == 0:
            if not self.ready:
                raise Broken("pop of an empty FIFO")
            self.ready -= 1
            return self.rx.pop(0)
        if r == 1:
            a = self.avail()
            self.idle = 0 if a else self.idle + 1
            return 0x40 | (0x80 if a else 0) | (0x10 if self.o["link"] == 2 else 0)
        if r == 2:
            self.latch = self.ready >> 8
            return self.ready & 255
        if r == 3:
            return self.latch
        if r == 5:
            return 0xA2
        if r == 6:
            return self.o["rver"]
        if r == 10:
            return self.sync
        if r == 15:
            return 0x80 if self.usel == 8 and self.o["radio"] else 0
        return 0

    def write(self, r, v):
        if r == 0:
            self.idle = 0
            self.tx.append(v)
            self.parse()
        elif r == 4:
            if v & 1:
                raise Broken("soft reset")
            if v & 8:
                self.tx = bytearray()
                self.sync = (self.sync + 1) & 255
            if v & 4:
                self.rx, self.ready, self.gate = bytearray(), 0, 0
        elif r == 13:
            self.usel = v

    def parse(self):
        if len(self.tx) < 3:
            return
        op, n = struct.unpack_from("<BH", self.tx)
        if n > 2048:
            raise Broken("frame of %d bytes" % n)
        if len(self.tx) < 3 + n:
            return
        p = bytes(self.tx[3:3 + n])
        self.tx = bytearray()
        self.ops.append(op)
        if not self.o["mute"]:
            self.command(op, p)

    def error(self, sock, code):
        self.frame(0x93, bytes([sock, code, 4]) + b"oops")

    def command(self, op, p):
        o = self.o
        up = o["link"] == 2
        if op == 0x00:
            self.frame(0x80, bytes([o["fw"][0], o["fw"][1], 5, o["caps"]]))
        elif op == 0x01:
            self.frame(0x81, bytes([o["link"], 192, 168, 1, 60, 200]) + struct.pack("<HBhHI", 120, 0, 423, 5020, 99))
        elif op == 0x08:
            ip = bytes([192, 168, 1, 60]) if up else bytes(4)
            s = o["ssid"] if up else b""
            self.frame(0x88, bytes([o["link"]]) + ip + bytes(16) + bytes(6) + bytes([200, len(s)]) + s + bytes(6))
        elif op == 0x30:
            if p[0] != 0 or struct.unpack_from("<H", p, 1)[0] != len(p) - 3:
                raise Broken("HASH frame")
            d = hashlib.sha256(p[3:]).digest()
            self.frame(0xB0, d if o["sha"] else d[::-1])
        elif op == 0x31:
            self.frame(0xB1, bytes(self.rng.randrange(256) for _ in range(p[0])))
        elif op in (0x54, 0x5A):
            u = o["cat"] if op == 0x5A else b""
            self.frame(op | 0x80, bytes([len(u)]) + u)
        elif op == 0x0C:
            port, host = struct.unpack_from("<H", p)[0], p[2:].decode()
            if host == "events":                    # everything that may come first
                self.frame(0x94, b"\x02")
                self.error(1, 9)
                self.frame(0x91, b"\x03" + bytes(700))
            if host == "a2cogs.com":
                c = o["web"]
                if port != 443:
                    raise Broken("port %d" % port)
            elif host == "events":
                c = 0 if port == 80 else 4
            else:
                c = o["nas"]
                if port != 8271:
                    raise Broken("port %d" % port)
            c = c if up else 1
            self.frame(0x8C, struct.pack("<BH", c, 0 if c else 34) + bytes(4), wait=200)
        elif op == 0x0D:
            pass                                    # never answers
        elif op == 0x20:
            self.http(p)
        elif op == 0x71:
            h, m = struct.unpack("<BH", p)
            if h != 2:
                raise Broken("handle %d" % h)
            d = self.kept[self.cur:self.cur + min(m, 4096)]
            self.cur += len(d)
            self.frame(0xF1, struct.pack("<BBBBH", 2, 0, 2 if self.cur >= len(self.kept) else 1, 0, len(d)) + d)
        else:
            self.error(0xFF, 11)

    def http(self, p):
        i = 2
        n = p[i]; meth = p[i + 1:i + 1 + n].decode(); i += 1 + n
        n = p[i]; url = p[i + 1:i + 1 + n].decode(); i += 1 + n
        n = struct.unpack_from("<H", p, i)[0]; hdrs = p[i + 2:i + 2 + n]; i += 2 + n
        n = struct.unpack_from("<H", p, i)[0]; body = p[i + 2:i + 2 + n]; i += 2 + n
        if p[0] != 0 or p[1] != 4 or i != len(p):
            raise Broken("HTTP frame")
        o = self.o
        self.frame(0x94, b"\x02")
        err, st, d = 0, 404, b"not here"
        if url.startswith("https://a2cogs.com/"):
            err, st, d = o["tls"], 200, b"# CoGS"
        elif url.endswith("/a2/"):
            st, d = (200, b"COED1\nH|MENU\n") if o["coed"] else (404, b"")
            if NAS:
                try:
                    with urllib.request.urlopen("http://%s/a2/" % NAS, timeout=10) as f:
                        st, d = f.status, f.read()
                except urllib.error.HTTPError as e:
                    st, d = e.code, e.read()
        elif url.endswith("/big"):
            if hdrs != b"X-A: 1\nX-B: 2\n":
                raise Broken("header lines")
            st, d = 200, bytes((k * 7) & 255 if k & 1 else 5 for k in range(5000))
            self.big = sum(d) & 0xFFFF
        elif url.endswith("/put"):
            if meth == "PUT" and body != bytes(k & 255 for k in range(len(body))):
                raise Broken("PUT body")
            st = 201
        elif url.endswith("/refused"):
            err = 4
        if err:
            return self.error(0, err)
        self.kept, self.cur = d, 0
        self.frame(0x95, struct.pack("<BHI", 0, st, len(d)), wait=300)


class Apple(object):
    IDS = {"2p": {0xB3: 0xEA, 0x1E: 0xAD}, "2e": {0xB3: 0x06, 0xC0: 0xEA},
           "2ee": {0xB3: 0x06, 0xC0: 0xE0}, "2c": {0xB3: 0x06, 0xC0: 0x00, 0xBF: 0x00}}

    def __init__(self, program, card, slot=5, machine="2ee", keys="", files=None, labels=None):
        with open(program, "rb") as f:
            d = f.read()
        if d[:4] == b"\x00\x05\x16\x00":
            for k in range(struct.unpack(">H", d[24:26])[0]):
                eid, off, ln = struct.unpack(">III", d[26 + 12 * k:38 + 12 * k])
                if eid == 1:
                    code = d[off:off + ln]
        else:
            code = d
        self.card, self.slot = card, slot
        self.keys = list(keys)
        self.files = files or {}
        self.open = {}
        self.ram = bytearray(0x10000)
        self.ram[0x2000:0x2000 + len(code)] = code
        self.rom = bytearray(0x3000)
        for k, v in self.IDS[machine].items():
            self.rom[0x2B00 + k] = v
        self.ram[0xBF00] = 0x4C
        self.ram[0xBF6F] = 1
        self.ram[0x20:0x24] = bytes([0, 40, 0, 24])
        self.ram[0x32] = 0xFF
        self.lcr, self.lcw = False, False
        for a in range(0x400, 0x800):
            self.ram[a] = 0xA0
        m = ObservableMemory(subject=self.ram)
        m.subscribe_to_read(range(0xC000, 0xC800), self.io_read)
        m.subscribe_to_write(range(0xC000, 0xC800), self.io_write)
        m.subscribe_to_read(range(0xD000, 0x10000), lambda a: None if self.lcr else self.rom[a - 0xD000])
        m.subscribe_to_write(range(0xD000, 0x10000), lambda a, v: None if self.lcw else self.ram[a])
        self.cpu = MPU(memory=m, pc=0x2000)
        self.quit = False
        self.ticks = None
        if labels:
            with open(labels) as f:
                for l in f:
                    w = l.split()
                    if w[2] == ".ticks":
                        self.ticks = int(w[1], 16)
        self.waiting = 0

    def io_read(self, a):
        if a == 0xC000:
            self.waiting += 1
            return (0x80 | ord(self.keys[0])) if self.keys else 0
        if a == 0xC010:
            if self.keys:
                self.keys.pop(0)
            return 0
        if 0xC080 <= a < 0xC090:
            self.lcr = (a & 3) in (0, 3)
            self.lcw = bool(a & 1)
            return 0
        if 0xC090 <= a < 0xC100:
            s, r = (a >> 4 & 15) - 8, a & 15
            if s == 6:
                raise Broken("the Disk II was touched: %04X" % a)
            if self.card and s == self.slot:
                return self.card.read(r)
            return 0xFF
        if 0xC600 <= a < 0xC700:
            return {1: 0x20, 3: 0x00, 5: 0x03, 7: 0x3C}.get(a & 255, 0)
        return 0 if a < 0xC100 else 0xFF

    def io_write(self, a, v):
        if 0xC090 <= a < 0xC100 and self.card and (a >> 4 & 15) - 8 == self.slot:
            self.card.write(a & 15, v)
        elif 0xC080 <= a < 0xC100:
            raise Broken("write to %04X" % a)

    def rts(self, carry=None, a=None):
        c = self.cpu
        c.pc = (c.stPopWord() + 1) & 0xFFFF
        if carry is not None:
            c.p = c.p & ~1 | carry
        if a is not None:
            c.a = a
            c.p = c.p & ~0x82 | (0x80 if a & 0x80 else 0) | (0 if a else 2)

    def vtab(self, r):
        b = 0x400 + (r % 8) * 0x80 + (r // 8) * 0x28 + self.ram[0x20]
        self.ram[0x28], self.ram[0x29] = b & 255, b >> 8

    def cout(self, ch):
        R = self.ram
        if ch == 0x8D or R[0x24] >= 40:
            R[0x24] = 0
            R[0x25] = min(R[0x25] + 1, 23)
        if ch != 0x8D:
            self.vtab(R[0x25])
            R[R[0x28] + 256 * R[0x29] + R[0x24]] = ch
            R[0x24] += 1

    def mon(self, pc):
        R, c = self.ram, self.cpu
        if pc == 0xFC24:                            # VTABZ
            self.vtab(c.a)
        elif pc == 0xFC22:                          # VTAB
            self.vtab(R[0x25])
        elif pc == 0xFC58:                          # HOME
            for a in range(0x400, 0x800):
                if a & 0x7F < 0x78:
                    R[a] = 0xA0
            R[0x24] = R[0x25] = 0
            self.vtab(0)
        elif pc == 0xFE1F:                          # IDROUTINE: not a IIGS
            return self.rts(carry=1)
        elif pc == 0xFDED:
            self.cout(c.a)
        elif pc == 0xFDDA:
            for ch in "%02X" % c.a:
                self.cout(0x80 | ord(ch))
        elif pc == 0xD39A:                          # BLTU2
            s, e, d = (R[k] | R[k + 1] << 8 for k in (0x9B, 0x96, 0x94))
            n = e - s
            if n:
                R[d - n:d] = R[s:e]
        else:
            raise Broken("ROM call %04X" % pc)
        self.rts()

    def mli(self):
        R, c = self.ram, self.cpu
        p = (c.stPopWord() + 1) & 0xFFFF
        call, q = R[p], R[p + 1] | R[p + 2] << 8
        c.stPushWord(p + 2)
        w = lambda a: R[a] | R[a + 1] << 8          # noqa: E731
        e = 0
        if call == 0x65:
            self.quit = True
        elif call == 0xC8:
            n = w(q + 1)
            name = bytes(R[n + 1:n + 1 + R[n]]).decode()
            name = name.rsplit("/", 1)[-1]
            if name in self.files:
                R[q + 5] = 1
                self.open[1] = [self.files[name], 0]
            else:
                e = 0x46
        elif call == 0xCA:
            f = self.open[R[q + 1]]
            d = f[0][f[1]:f[1] + w(q + 4)]
            f[1] += len(d)
            b = w(q + 2)
            R[b:b + len(d)] = d
            R[q + 6], R[q + 7] = len(d) & 255, len(d) >> 8
            if not d:
                e = 0x4C
        elif call == 0xC5:                          # ON_LINE: the boot volume
            b = w(q + 2)
            R[b:b + 6] = b"\x65TESTS"
        elif call == 0xC7:
            b = w(q + 1)
            R[b:b + 8] = b"\x07/TESTS/"
        elif call not in (0xC6, 0xCC):
            raise Broken("MLI %02X" % call)
        self.rts(carry=1 if e else 0, a=e)

    def run(self, most=30000000):
        """Until the program quits, or wants a key that nobody will type."""
        c = self.cpu
        for _ in range(most):
            pc = c.pc
            if pc >= 0xD000 and not self.lcr:
                self.mon(pc)
            elif pc == 0xBF00:
                self.mli()
                if self.quit:
                    return "quit"
            else:
                c.step()
            if self.waiting > 200:
                if not self.keys:
                    return "key"
                self.waiting = 0
            if self.card and self.card.idle > 3000 and self.ticks:
                self.ram[self.ticks + 1] = 1        # a silent card: hurry the clock
                self.ram[self.ticks + 2] = 1
        raise Broken("never ends, pc=%04X" % c.pc)

    def screen(self):
        out = []
        for r in range(24):
            b = 0x400 + (r % 8) * 0x80 + (r // 8) * 0x28
            s = ""
            for v in self.ram[b:b + 40]:
                if 0x40 <= v < 0x60:                # MouseText
                    s += {0x53: "=", 0x5C: "<", 0x5F: ">"}[v]
                    continue
                v &= 0x7F
                s += chr(v + 0x40 if v < 0x20 else v)
            out.append(s.rstrip())
        return "\n".join(out)


def build():
    if subprocess.call(["cl65", "-t", "apple2", "-C", "apple2-system.cfg", "-O", "-g", "-Ln", "tests/lib.lbl",
                        "-o", "tests/LIB.SYSTEM", "tests/libtest.c", "edcogs.s", "edcogs_c.s", "edcogs.c"], cwd=TOP):
        sys.exit("libtest does not build")
    for s in ("example.s", "edcogs.s"):
        subprocess.check_call(["ca65", "-o", "tests/%s.o" % s[:-2], s], cwd=TOP)
    subprocess.check_call(["ld65", "-t", "none", "-S", "0x2000", "-o", "tests/EX.SYSTEM",
                           "tests/example.o", "tests/edcogs.o"], cwd=TOP)
    for s in os.listdir(HERE) + ["../" + f for f in os.listdir(TOP)]:
        if s.endswith(".o"):
            os.remove(os.path.join(HERE, s))


CFG = {"COED.CFG": b"HOST=192.168.1.50:8271\rLANG=fr\r"}
#   name, card (None = none), other options, what the screen must show
CASES = [
    ("the floppy's address first", dict(cat=b"http://10.0.0.1:8271/"), {}, ["192.168.1.50:8271"]),
    ("all well", {}, {}, ["TOUT VA BIEN", "firmware 1.51", "192.168.1.60", "MaisonWifi -56 dBm bon", "5,02 V, 42 C",
                          "repond en 34 ms", "page chiffree recue", "(c) Emmanuel D.", " ]CoED  : Test de la carte", "=" * 40]),
    ("French character set", {}, dict(files={"COED.CFG": CFG["COED.CFG"] + b"ACC=1\r"}),
     ["<>CoED  : Test", "R{seau", "page chiffr{e re\\ue", "CoED      pret", "Accents : oui"]),
    ("A turns accents on", {}, dict(keys="A"), ["<>CoED", "r{pond en 34 ms", "TOUT VA BIEN"]),
    ("IIc, French set", {}, dict(machine="2c", files={"COED.CFG": b"ACC=1\r"}), ["dans un II+,"]),
    ("plain //e: no MouseText", {}, dict(machine="2e"), ["-" * 40, " ]CoED"]),
    ("English", {}, dict(files={"COED.CFG": b"LANG=en\r"}), ["ALL IS WELL", "MaisonWifi -56 dBm good", "5.02 V"]),
    ("no COED.CFG, NAS from the card", {}, dict(files={}), ["TOUT VA BIEN", "192.168.1.50:8271"]),
    ("NAS unknown", dict(cat=b"https://a2cogs.com/disks/"), dict(files={}), ["NAS non teste", "adresse inconnue"]),
    ("N types an address", dict(cat=b""), dict(files={}, keys="N10.0.0.9:8271\r"), ["TOUT VA BIEN", "10.0.0.9:8271"]),
    ("no card", None, {}, ["Aucune carte CoGS"]),
    ("no card, ][+", None, dict(machine="2p"), ["AUCUNE CARTE COGS", "(C) EMMANUEL D."]),
    ("IIc", {}, dict(machine="2c"), ["Cet Apple IIc n'a pas de slot"]),
    ("radio", dict(radio=True), {}, ["La carte joue la radio", "slot 5"]),
    ("mute card", dict(mute=True), {}, ["repond mal", "carte muette"]),
    ("leftover bytes", dict(junk=True), {}, ["TOUT VA BIEN"]),
    ("wrong SHA-256", dict(sha=False), {}, ["se trompe", "reponse incoherente", "CoED      pret"]),
    ("no Wi-Fi", dict(link=0), {}, ["sans reseau", "pas de reseau"]),
    ("joining", dict(link=1), {}, ["connexion en cours"]),
    ("cable", dict(ssid=b""), {}, ["cable reseau", "TOUT VA BIEN"]),
    ("32-letter Wi-Fi name", dict(ssid=b"ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"), {}, ["ABCDEFGHIJK -56 dBm bon"]),
    ("no internet", dict(web=2, tls=2), {}, ["internet non", "nom introuvable", "CoED      pret"]),
    ("no TLS", dict(tls=6), {}, ["certificat refuse", "pages"]),
    ("huge page", dict(tls=9), {}, ["TOUT VA BIEN"]),
    ("no NAS", dict(nas=3), {}, ["le NAS ne repond pas", "pas de reponse"]),
    ("neither", dict(nas=3, web=3), {}, ["ni"]),
    ("no CoED", dict(coed=False), {}, ["pas CoED", "pas de page CoED (404)"]),
    ("old firmware", dict(fw=(1, 20), caps=0x7F, rver=4), {}, ["firmware 1.20", "firmware trop ancien"]),
    ("L then Q", {}, dict(keys="LQ"), None),
]


def main():
    build()
    bad = 0

    def one(name, prog, labels, card, kw, want, end):
        nonlocal bad
        kw = dict(dict(files=CFG), **kw)
        a = Apple(os.path.join(TOP, prog), card, labels=labels and os.path.join(TOP, labels), **kw)
        why = ""
        try:
            got = a.run()
            if got != end:
                why = "ended by %s" % got
        except Broken as e:
            why = str(e)
        s = a.screen()
        miss = [w for w in want or [] if w not in s]
        if any(len(l) > 40 for l in s.split("\n")):
            why = "line too long"
        writes = [o for o in (card.ops if card else []) if o in (3, 4, 7, 0x53, 0x55, 0x59, 0x5C, 0x64, 0x67)]
        if writes:
            why = "changes the card: %s" % writes
        ok = not why and not miss
        bad += not ok
        print("%s %s%s" % ("ok " if ok else "BAD", name, "" if ok else ": %s, missing %s" % (why, miss)))
        if SHOW or not ok:
            print("\n".join("    |%-40s|" % l for l in s.split("\n")))

    one("library", "tests/LIB.SYSTEM", "tests/lib.lbl", Card(), {}, ["PASSED"], "key")
    one("assembly example", "tests/EX.SYSTEM", None, Card(), {}, ["COED1", "H|"], "key")
    for name, o, kw, want in CASES:
        one(name, "COGSTEST.SYSTEM", "build.lbl", None if o is None else Card(**o), kw, want,
            "key" if want else "quit")
    print("%d failed" % bad if bad else "all passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Make a bootable 140 KB ProDOS floppy with one system program, the way
CoED makes its own (PRODOS laid out as on the ProDOS 2.4.3 master, which a
real Disk II needs).

    python3 mkdisk.py COGSTEST.SYSTEM ProDOS_2_4_3.po COGSTEST.po [HOST [ACC=1]]

HOST (192.168.1.50:8271) is written in COED.CFG, where the ED programs look
for the NAS. ACC=1 is for an Apple with the French character set: accents.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "coed"))
import a2          # noqa: E402
import compil      # noqa: E402
import prodos      # noqa: E402


def plain(data):
    """A program without cc65's AppleSingle header."""
    if data[:4] == b"\x00\x05\x16\x00":
        for k in range(struct.unpack(">H", data[24:26])[0]):
            eid, off, ln = struct.unpack(">III", data[26 + 12 * k:38 + 12 * k])
            if eid == 1:
                return data[off:off + ln]
    return data


def make(program, donor, host="", *more):
    name = os.path.basename(program).upper()
    with open(program, "rb") as f:
        code = plain(f.read())
    im = compil.Image(name.split(".")[0], 280)
    with prodos.Volume(donor) as v:
        im.put(0, v.block(0))
        im.put(1, v.block(1))
        root = {compil.ent_name(r).upper(): r for r in compil.raw_entries(v, 2)}
        im.root_add(root["PRODOS"], *a2._prodos_like_master(im, v, root["PRODOS"]))
    im.root_add(a2._file_raw(name, 0xFF, 0x2000, 0x21), *im.fork(code))
    if host:
        im.root_add(a2._file_raw("COED.CFG", 0x04, 0), *im.fork(("HOST=%s\r" % host + "".join(m + "\r" for m in more)).encode("ascii")))
    return bytes(im.img)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    img = make(sys.argv[1], sys.argv[2], *sys.argv[4:])
    with open(sys.argv[3], "wb") as f:
        f.write(img)
    print("%s: %d bytes" % (sys.argv[3], len(img)))

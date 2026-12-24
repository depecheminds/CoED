# COEDGS.SYSTEM, CoED for the Apple IIGS (ProDOS 8, Super Hi-Res, cc65).
#   make            builds COEDGS.SYSTEM and packs it into ../coed/gsbin.py
#                   (what CoED ships: "Update now" only fetches .py and friends)
#   make data       remakes data.s (font, pointer) from tools/mkgsdata.py
# Needs cc65 2.19 or later (https://cc65.github.io/), cl65 in the PATH.

OUT = ../coed/gsbin.py
SRC = gs.c floppy.c gfx.s card.s data.s ../a2/drive.s

$(OUT): COEDGS.SYSTEM ../tools/mkgsbin.py
	python3 ../tools/mkgsbin.py COEDGS.SYSTEM

COEDGS.SYSTEM: $(SRC) gs.h
	cl65 -t apple2 -C apple2-system.cfg -O --asm-define COEDGS -Wl -D,__STACKSIZE__=0x600 -m coedgs.map -o $@ $(SRC) apple2-iobuf-0800.o
	rm -f *.o ../a2/drive.o

data:
	python3 ../tools/mkgsdata.py > data.s

.PHONY: data

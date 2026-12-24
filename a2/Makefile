# COED.SYSTEM, the CoED browser for the Apple II (ProDOS 8, cc65).
#   make            builds COED.SYSTEM and packs it into ../coed/a2bin.py
#                   (what CoED ships: "Update now" only fetches .py and friends)
#   make logo       remakes logo.h from the ED family glyphs
# Needs cc65 2.19 or later (https://cc65.github.io/), cl65 in the PATH.

OUT = ../coed/a2bin.py

$(OUT): COED.SYSTEM
	python3 ../tools/mka2bin.py COED.SYSTEM

COED.SYSTEM: coed.c disk.c cogs.s drive.s screen.s pic.s coed.h logo.h
	cl65 -t apple2 -C apple2-system.cfg -O -o $@ coed.c disk.c cogs.s drive.s screen.s pic.s
	rm -f coed.o disk.o cogs.o drive.o screen.o pic.o

logo:
	python3 ../tools/mka2logo.py > logo.h

.PHONY: logo

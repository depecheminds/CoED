# COED.SYSTEM, the CoED browser for the Apple II (ProDOS 8, cc65).
#   make            builds ../coed/a2/COED.SYSTEM (what CoED ships)
#   make logo       remakes logo.h from the ED family glyphs
# Needs cc65 2.19 or later (https://cc65.github.io/), cl65 in the PATH.

OUT = ../coed/a2/COED.SYSTEM

$(OUT): coed.c cogs.s screen.s logo.h
	cl65 -t apple2 -C apple2-system.cfg -O -o $@ coed.c cogs.s screen.s
	rm -f coed.o cogs.o screen.o

logo:
	python3 ../tools/mka2logo.py > logo.h

.PHONY: logo

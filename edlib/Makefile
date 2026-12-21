# The ED card library and the card test (cc65 2.19 or later, cl65 in the PATH).
#   make            COGSTEST.SYSTEM
#   make lib        edcogs.lib, to link with another cc65 program
#   make disk       COGSTEST.po, a bootable 140 KB floppy
#                   (PRODOS=a ProDOS 2.4.3 disk image, HOST=the NAS address)
#   make test       run COGSTEST.SYSTEM in a 6502 emulator against a software
#                   model of the card (needs: pip install py65)

LIB = edcogs.s edcogs_c.s edglyph.s edcogs.c edscreen.c
SRC = cogstest.c cardtest.c $(LIB)
OBJ = edcogs.o edcogs_c.o edglyph.o edcogs_h.o edscreen.o
PRODOS = ProDOS_2_4_3.po
HOST =

COGSTEST.SYSTEM: $(SRC) edcogs.h edcogs.inc edscreen.h cardtest.h
	cl65 -t apple2 -C apple2-system.cfg -O -g -Ln build.lbl -m build.map -o $@ $(SRC)
	rm -f cogstest.o cardtest.o $(OBJ)

lib: edcogs.lib
edcogs.lib: $(LIB) edcogs.h edcogs.inc
	ca65 -o edcogs.o edcogs.s
	ca65 -o edcogs_c.o edcogs_c.s
	cl65 -t apple2 -c -o edglyph.o edglyph.s
	cl65 -t apple2 -O -c -o edcogs_h.o edcogs.c
	cl65 -t apple2 -O -c -o edscreen.o edscreen.c
	rm -f $@
	ar65 a $@ $(OBJ)
	rm -f $(OBJ)

disk: COGSTEST.SYSTEM
	python3 mkdisk.py COGSTEST.SYSTEM $(PRODOS) COGSTEST.po $(HOST)

test: COGSTEST.SYSTEM
	python3 tests/run.py

.PHONY: lib disk test

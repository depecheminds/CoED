# The ED card library and the card test (cc65 2.19 or later, cl65 in the PATH).
#   make            COGSTEST.SYSTEM
#   make lib        edcogs.lib, to link with another cc65 program
#   make disk       COGSTEST.po, a bootable 140 KB floppy
#                   (PRODOS=a ProDOS 2.4.3 disk image, HOST=the NAS address)
#   make test       run COGSTEST.SYSTEM in a 6502 emulator against a software
#                   model of the card (needs: pip install py65)

LIB = edcogs.s edcogs_c.s edcogs.c
SRC = cogstest.c cardtest.c $(LIB)
OBJ = edcogs.o edcogs_c.o edcogs_h.o
PRODOS = ProDOS_2_4_3.po
HOST =

COGSTEST.SYSTEM: $(SRC) edcogs.h edcogs.inc cardtest.h
	cl65 -t apple2 -C apple2-system.cfg -O -g -Ln build.lbl -m build.map -o $@ $(SRC)
	rm -f cogstest.o cardtest.o edcogs.o edcogs_c.o

lib: edcogs.lib
edcogs.lib: $(LIB) edcogs.h edcogs.inc
	ca65 -o edcogs.o edcogs.s
	ca65 -o edcogs_c.o edcogs_c.s
	cl65 -t apple2 -O -c -o edcogs_h.o edcogs.c
	rm -f $@
	ar65 a $@ $(OBJ)
	rm -f $(OBJ)

disk: COGSTEST.SYSTEM
	python3 mkdisk.py COGSTEST.SYSTEM $(PRODOS) COGSTEST.po $(HOST)

test: COGSTEST.SYSTEM
	python3 tests/run.py

.PHONY: lib disk test

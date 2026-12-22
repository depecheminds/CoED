# COED.SYSTEM: CoED on the Apple II

🇫🇷 Le navigateur CoED pour l'Apple II lui-même. Ce dossier contient ses sources ; le programme compilé est `a2/COED.SYSTEM`, livré avec CoED dans `coed/a2bin.py`, et CoED en fait une disquette de 140 Ko (voir la section 5.23 du [LISEZMOI](../LISEZMOI.md)).

A ProDOS 8 program for the ][+, the //e and the IIGS that browses CoED from the machine and boots the disk you pick, through the CoGS card. User guide: section 5.23 of the [README](../README.md).

| File | What it is |
|:--|:--|
| `coed.c` | the program: title screen, page display, selection bar, typed input, history, boot |
| `disk.c` | real floppies: pick a drive, write a disk of the library, read a floppy and send it |
| `drive.s` | ProDOS block calls, checksum, and the Disk II formatter (cycle-counted) |
| `coed.h` | what `coed.c` and `disk.c` share |
| `screen.s` | one raw screen code at the cursor (MouseText frames in 80 columns) |
| `cogs.s` | the card's registers (slot scan, one byte in, one byte out), ca65 |
| `logo.h` | the `]CoED` mark in lo-res, made by `tools/mka2logo.py` |
| `Makefile` | `make` builds `COED.SYSTEM` with cc65 and packs it into `../coed/a2bin.py` (base64: "Update now" only fetches source-like files) |

**Thin client.** Every page is made by `coed/a2.py` on the NAS and sent as a few lines of ASCII (`kind|fields`, described at the top of `coed.c`). The Apple shows them, moves the bar, asks for text and boots. So the menus grow with CoED, and the floppy stays the same.

**Card protocol used** (CoGS Technical Reference): HTTP `$20` with RETAIN, then STREAM_READ `$71` on handle 2 to pull the page (the way that also works from a disk the card itself serves); CAT_URL_GET `$5A` and VOL_URL_GET `$54` to find the NAS; VOL_URL_SET `$53` then `JMP $Cn00` to boot. The slot scan only probes slots whose ROM looks like a SmartPort device, so a Disk II is never touched.

**Real floppies.** `coed/realdisk.py` is the NAS side. To the floppy: GET `/a2/fd/blk` with RETAIN, 56 blocks at a time, pulled a track at a time through handle 2. From the floppy: POST `/a2/fd/up`, two blocks at a time, since a card command holds 2048 bytes in all. Both carry a two-byte checksum. The page text at `$0800` doubles as the track buffer, and the formatter's timed code runs at `$1E80`.

**Testing without a card.** The sources were tested in a 6502 emulator (py65) with a software model of the card answering from a real CoED. Not yet on real hardware.

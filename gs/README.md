# COEDGS.SYSTEM: CoED on the Apple IIGS

🇫🇷 CoED en Super Hi-Res sur le IIGS, à la souris ou au clavier. Ce dossier contient les sources ; CoED livre le programme compilé dans `coed/gsbin.py` et en fait un disque de 800 Ko (section 5.27 du [LISEZMOI](../LISEZMOI.md)).

A ProDOS 8 system program for the IIGS that browses CoED in Super Hi-Res, with the mouse, through the CoGS card. User guide: section 5.27 of the [README](../README.md).

| File | What it is |
|:--|:--|
| `gs.c` | the program: page drawing, pointer and selection, typed text, history, pictures, boot. The page format is described at the top |
| `floppy.c` | real floppies: drives, progress, writing, archiving. The Disk II formatter and the ProDOS block calls are `../a2/drive.s`, built here with `COEDGS` defined |
| `gfx.s` | 65816: boxes, text, block copies to bank `$E1`, the pointer, the ADB mouse |
| `card.s` | the CoGS card's registers |
| `data.s` | font, pointer shapes and pixel masks, made by `tools/mkgsdata.py` |
| `Makefile` | `make` builds `COEDGS.SYSTEM` with cc65 and packs it into `../coed/gsbin.py` |

**Why ProDOS 8 and not a GS/OS application.** A GS/OS program needs a disk with Apple's System on it, which CoED cannot give away. This one boots by itself from an 800 KB disk, and also starts from the Finder. The logic is C compiled by cc65 and runs in emulation mode; everything that draws switches the 65816 to native mode, with 16-bit registers and long addresses. It uses no toolbox call, and memory outside bank 0 and the Super Hi-Res screen is left alone.

**Memory.** Bank 0 is nearly full: part of `floppy.c` runs in the language card, ProDOS's file buffer sits over the page at `$0800` (the configuration file is only touched between two pages), and the page's memory holds the track being copied.

**Thin client.** Every screen is laid out by `coed/gs.py` on the NAS and sent as drawing orders. Pictures arrive cut to size, with a palette of their own every few lines.

**The card.** HTTP `$20` with RETAIN, then STREAM_READ `$71` on handle 2; VOL_URL_SET `$53` then `JMP $Cn00` to boot, with the monitor ROM switched back in. Detection, the background player check and the recovery after a lost byte follow the [CoGS SDK](https://github.com/rperissi/cogs-sdk). Needs firmware 1.32 or later. The mouse is read straight from the ADB chip, so the card can sit in slot 4.

**Testing without a card.** Tested on the 65816 core of bsnes with a software model of the IIGS screen, keyboard, mouse, ProDOS calls, floppy drives and the card, talking to a real CoED. Not yet on a real IIGS.

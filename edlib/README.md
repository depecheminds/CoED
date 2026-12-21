# edlib: the CoGS card for the "ED" Apple II programs

🇫🇷 La petite bibliothèque commune des applis « ED » de l'Apple II : elle trouve la carte CoGS, lui parle, demande une page web ou une page de CoED. Avec elle, un test de la carte prêt à l'emploi, `COGSTEST.SYSTEM`, et le même test sans écran (`cardtest.c`) pour l'intégrer à une autre appli, comme DiagED-II.

A small library that lets an Apple II program talk to the CoGS card and to CoED, and a card test built on it.

| File | What it is |
|:--|:--|
| `edcogs.s`, `edcogs.inc` | the card, in plain 6502 (ca65): no zero page, no ROM, DOS or ProDOS call, so it fits any program. Must run from RAM. |
| `edcogs_c.s`, `edcogs.c`, `edcogs.h` | the same for cc65 C, plus: the NAS address, `COED.CFG`, errors in words (French and English) |
| `edscreen.c`, `edscreen.h`, `edglyph.s` | the look the ED programs share: the `]CoED` header with its block, solid lines, French accents (as COED.SYSTEM) |
| `cardtest.c`, `cardtest.h` | the card test, without a screen: a program runs it and shows the results its own way |
| `cogstest.c` | `COGSTEST.SYSTEM`, that test with a 40-column screen, for the ][+, the //e and the IIGS |
| `example.s` | a complete assembly program that prints a CoED page |
| `mkdisk.py` | a bootable 140 KB floppy with one program |
| `tests/run.py` | all of it in a 6502 emulator, against a software model of the card |

## From C (cc65)

```c
#include "edcogs.h"

if (ed_open() == 0 && ed_nas(host)) {          /* the card, then CoED's address */
    sprintf(url, "http://%s/a2/", host);
    if (ed_get(url, 0) == 0)                   /* ed_status is the HTTP status */
        while (ed_body(buf, sizeof buf, &n) == 0 && n)
            show(buf, n);
}
```

`cl65 -t apple2 -C apple2-system.cfg -O myapp.c edcogs.s edcogs_c.s edcogs.c` (and `edscreen.c edglyph.s` for the look), or `make lib` and link `edcogs.lib`. `ed_request("PUT", url, headers, data, length)` sends data: the whole request (URL, headers, data) must fit 2048 bytes. `ed_call` sends any other command of the card that answers with one frame.

To act for a CoED account, add the header line `X-CoED-A2: <token>\n`, with the `TOKEN=` value of `COED.CFG` (COED.SYSTEM writes it there after the sign-in): `ed_cfg("TOKEN", buf, sizeof buf)`.

## From assembly

See the top of `edcogs.s` and `example.s`. Fill the variables, `jsr`, then test the carry: set = error, code in A.

## Rules

* Nothing in the library or in the test changes the card's settings. A program that does so with `ed_call` (Wi-Fi, boot disk, catalog address) must show what will change and ask first.
* One user of the card at a time. On a IIGS, call it in emulation mode, or with 8-bit registers.
* The body of a page is kept on the card (32 KB at most) and pulled in pieces, which also works from a disk that the card itself serves. It needs firmware 1.32 or later.
* `ed_find` must not be called on an Apple IIc, which has no slot (`ed_open` checks this).

## The card test

Slot, dialog and firmware, chips (a SHA-256 whose result is known, two random draws), supply voltage and temperature, network and signal, internet, an HTTPS page, the NAS, CoED; then a verdict and what to do. `R` runs it again, `N` changes the NAS address (until you quit), `L` switches between French and English, `A` turns the accents on or off (`ACC=1` in `COED.CFG` starts with them), `Q` quits. For internet it contacts a2cogs.com, the card's own catalog site.

In another program: `ct_run(english, show)`, where `show(step)` draws `ct[step]`, then `ct_verdict(...)`. `cogstest.c` is the example.

**Tested** in the 6502 emulator (`make test`), including against a real CoED. On a real Apple IIc, the first version of the floppy booted and gave its "no slot" verdict. Not yet with a real card: the model knows the card's protocol, not its bus timing.

The card's rules follow the official [CoGS SDK](https://github.com/rperissi/cogs-sdk) (MIT, © 2026 Rob Perissi).

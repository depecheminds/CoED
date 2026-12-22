/*
 * disk.c - real floppies (COED.SYSTEM 1.1): write a disk of the library to
 * a real drive, or read a real floppy and send it to the NAS.
 *
 * Everything goes by ProDOS blocks (READ_BLOCK, WRITE_BLOCK), eight at a
 * time: one track of a 5.25" disk. ProDOS blocks cover every sector of a
 * 16-sector disk, so DOS 3.3 and Pascal floppies copy as well as ProDOS
 * ones; copy-protected ones do not. A blank 5.25" disk is formatted first
 * (drive.s), a 3.5" one by its own drive.
 *
 * To the floppy: GET /a2/fd/blk?i=key&b=n with RETAIN; the card keeps up
 * to 56 blocks (28 KB) and we pull a track at a time, write it, and read
 * it back to compare. From the floppy: POST /a2/fd/up, two blocks a time
 * (a card command holds 2048 bytes, its URL and headers included).
 * Every eight blocks, and every POST, carry a two-byte checksum.
 */
#include <conio.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "coed.h"

extern unsigned char cogs_slot;

#define TRACK 8                         /* blocks at a time */
#define HELD 56                         /* blocks in one GET */
#define NDRV 8
#define buf ((unsigned char *)page)     /* the page is gone while we copy */

#pragma bss-name (push, "LOWBSS")       /* $0800, below the program */
static unsigned char back[512];
#pragma bss-name (pop)

struct drive {
    unsigned char unit;
    unsigned char ii;                   /* a Disk II, no driver in ROM */
    unsigned int blocks;                /* 0: no disk in it now */
};
static struct drive drv[NDRV];
static unsigned char ndrv;
static struct drive *d;
static unsigned int total;
static unsigned int nbad;
static char s[81];

/* ------------------------------------------------------------ drives */

/* The drives a floppy can be in, from ProDOS's device list. A hard disk,
   a RAM disk and the CoGS card's own disks never appear here: a Disk II is
   known by its ROM, and any other drive must say 280 to 1600 blocks. */
static void find_drives(void)
{
    unsigned char i, u, slot;
    unsigned int a;
    unsigned char *rom;
    ndrv = 0;
    for (i = *(unsigned char *)0xBF31 + 1; i-- && ndrv < NDRV; ) {
        u = ((unsigned char *)0xBF32)[i] & 0xF0;
        slot = (u >> 4) & 7;
        if (!slot || slot == cogs_slot)
            continue;
        a = *(unsigned int *)(0xBF10 + ((u >> 3) & 0x1E));
        rom = (unsigned char *)(0xC000u | ((unsigned int)slot << 8));
        d = &drv[ndrv];
        d->unit = u;
        d->ii = 0;
        if (rom[1] != 0x20 || rom[3] != 0x00 || rom[5] != 0x03)
            continue;                   /* no disk controller there */
        if (rom[0xFF] == 0) {
            d->ii = 1;
            d->blocks = 280;
        } else {
            if ((unsigned char)(a >> 8) < 0xC1 || (unsigned char)(a >> 8) > 0xC7 ||
                (unsigned char)(a >> 8) == (0xC0 | cogs_slot))
                continue;
            blk_unit = u;
            blk_buf = back;
            d->blocks = dev_blocks();
            if (dev_result == 0x2F)
                d->blocks = 0;          /* empty: asked again later */
            else if ((dev_result && dev_result != 0x2B) || d->blocks < 280 || d->blocks > 1600)
                continue;
        }
        ++ndrv;
    }
}

static void head(const char *title)
{
    clrscr();
    bar(0, title, 0);
}

static unsigned char key(void)
{
    unsigned char c = cgetc();
    return c >= 'a' && c <= 'z' ? c - 32 : c;
}

/* Pick a drive that takes `blocks` (0: any). 0 when Esc or none. */
static unsigned char pick_drive(unsigned int blocks)
{
    unsigned char i, c, n = 0;
    static unsigned char ok[NDRV];
    find_drives();
    for (i = 0; i < ndrv; ++i)
        if (!blocks || drv[i].blocks == blocks || (!drv[i].blocks && blocks != 280))
            ok[n++] = i;
    if (!n) {
        row(5, blocks == 1600 ? W(" Aucun lecteur 3,5 pouces (800 Ko).", " No 3.5-inch (800K) drive found.")
                              : W(" Aucun lecteur de disquettes trouve.", " No floppy drive found."));
        row(7, W(" Une touche pour revenir.", " Press a key to go back."));
        cgetc();
        return 0;
    }
    row(5, W(" Quel lecteur ?", " Which drive?"));
    for (i = 0; i < n; ++i) {
        d = &drv[ok[i]];
        sprintf(s, W("  %u  Slot %u, lecteur %u  (%s)", "  %u  Slot %u, drive %u  (%s)"), i + 1,
                (d->unit >> 4) & 7, (d->unit >> 7) + 1, d->ii || d->blocks == 280 ? "5.25" : "3.5");
        row(7 + i, s);
    }
    row(22, W(" Tapez son numero.  Esc : retour", " Type its number.  Esc: back"));
    for (;;) {
        c = key();
        if (c == 0x1B)
            return 0;
        if (c >= '1' && c < '1' + n) {
            d = &drv[ok[c - '1']];
            blk_unit = d->unit;
            row(22, "");
            return 1;
        }
    }
}

static unsigned char rd(unsigned int b, unsigned char *p)
{
    blk_num = b;
    blk_buf = p;
    return blk_io(0x80);
}

/* What the floppy in the drive holds, in words, on row y.
   -> 1 when it can be read. */
static unsigned char what_disk(unsigned char y)
{
    unsigned char n;
    row(y, W(" Lecture...", " Reading..."));
    if (rd(0, back) || rd(2, back)) {
        row(y, W(" Elle est vierge ou illisible.", " It is blank, or cannot be read."));
        return 0;
    }
    n = back[4] & 15;
    if ((back[4] & 0xF0) == 0xF0 && n && back[0] == 0 && back[1] == 0) {
        strcpy(s, W(" Elle contient : /", " It holds: /"));
        y |= 0x80;
        back[5 + n] = 0;
        strcat(s, (char *)back + 5);
    } else if (!rd(136, back) && back[1] == 17 && back[3] == 3 && back[0x27] == 122) {
        strcpy(s, W(" Elle contient un disque DOS 3.3.", " It holds a DOS 3.3 disk."));
    } else {
        strcpy(s, W(" Elle contient un autre format.", " It holds some other format."));
    }
    row(y & 0x7F, s);
    return 1;
}

/* ------------------------------------------------------------ progress */

static unsigned char cell;              /* tracks per mark on the screen */

static void progress_open(void)
{
    unsigned char i, n;
    cell = (unsigned char)((total + 319) / 320);
    n = (unsigned char)((total + cell * TRACK - 1) / (cell * TRACK));
    gotoxy(0, 12);
    for (i = 0; i < n; ++i)
        cputc('.');
    row(22, W(" Esc : arreter", " Esc: stop"));
}

static void progress(unsigned int b, unsigned char bad)
{
    gotoxy((unsigned char)(b / TRACK / cell), 12);
    if (bad) {
        cputc('X');
    } else {
        revers(1);
        cputc(' ');
        revers(0);
    }
}

static void step(const char *fr, const char *eng, unsigned int b)
{
    if (total == 280)
        sprintf(s, W(" %s : piste %u sur 35", " %s: track %u of 35"), W(fr, eng), b / 8 + 1);
    else
        sprintf(s, W(" %s : bloc %u sur %u", " %s: block %u of %u"), W(fr, eng), b, total);
    row(10, s);
}

static unsigned char stop_asked(void)
{
    return kbhit() && cgetc() == 0x1B;
}

/* ------------------------------------------------------------ to the floppy */

static char id[12];
static unsigned int held;               /* blocks the card still holds for us */

/* n bytes of the retained body into p. 0 when fine. */
static unsigned char pull(unsigned char *p, unsigned int n)
{
    unsigned int k;
    unsigned char idle = 0;
    while (n) {
        k = stream_head(n);
        if (timed_out || k > n)
            return 1;
        if (k) {
            take(p, k);
            p += k;
            n -= k;
        } else if (rbuf[1] || (rbuf[2] & 2) || ++idle > 50) {
            return 1;
        }
    }
    return timed_out;
}

/* Blocks b to b + n - 1 into buf[], checked. */
static unsigned char get_track(unsigned int b, unsigned char n)
{
    unsigned char tries, a, c;
    unsigned int len = (unsigned int)n * 512;
    for (tries = 0; tries < 4; ++tries) {
        if (!held) {
            sprintf(url, "http://%s/a2/fd/blk?i=%s&b=%u", host, id, b);
            if (http("GET", url, 0x04, 0, 0) || http_status != 200)
                continue;
            held = total - b < HELD ? total - b : HELD;
        }
        sum_a = sum_b = 0;
        if (!pull(buf, len)) {
            a = sum_a;
            c = sum_b;
            if (!pull(back, 2) && back[0] == a && back[1] == c) {
                held -= n;
                return 0;
            }
        }
        held = 0;                       /* ask again from this track */
    }
    return 1;
}

/* Write buf[] and read it back. -> 0, or the ProDOS error; blk_num says
   where. */
static unsigned char put_track(unsigned int b, unsigned char n)
{
    unsigned char i, tries, e;
    for (tries = 0; tries < 3; ++tries) {
        e = 0;
        for (i = 0; i < n && !e; ++i) {
            blk_num = b + i;
            blk_buf = buf + (unsigned int)i * 512;
            e = blk_io(0x81);
        }
        if (e == 0x2B)
            return e;                   /* write protected */
        for (i = 0; i < n && !e; ++i) {
            e = rd(b + i, back);
            if (!e && mem_diff(back, buf + (unsigned int)i * 512))
                e = 0x27;
        }
        if (!e)
            return 0;
    }
    return e;
}

static unsigned char do_format(void)
{
    unsigned char e = 0;
    if (!d->ii) {
        row(10, W(" Formatage...", " Formatting..."));
        dev_command(3);
        return dev_result;
    }
    fmt_open();
    for (fmt_track = 0; fmt_track < 35 && !e; ++fmt_track) {
        step("Formatage", "Formatting", (unsigned int)fmt_track * 8);
        e = disk_format();
    }
    fmt_close();
    return e;
}

/* The end of a job: s[] holds the news, any key goes on. */
static void pause(void)
{
    row(14, s);
    row(22, W(" Une touche pour continuer.", " Press a key to go on."));
    while (kbhit())
        cgetc();
    cgetc();
}

void floppy_write(char *args, char *next)
{
    static char name[31];
    char *p = strchr(args, '|');
    unsigned int b;
    unsigned char e, c, n, fmt, readable;

    *p++ = 0;
    strncpy(id, args, sizeof id - 1);
    total = atoi(p);
    p = strchr(p, '|');
    strncpy(name, p ? p + 1 : "", 30);
    held = 0;
    sprintf(next, "/a2/fd/wd?i=%s&e=1", id);        /* stopped, for now */

    head(W(" ]CoED\177 : ECRIRE", " ]CoED\177 : WRITE"));
    sprintf(s, " %s", name);
    row(3, s);
    if (!pick_drive(total))
        return;
    for (n = 5; n < 16; ++n)
        row(n, "");
    row(5, W(" Mettez la disquette a remplacer dans", " Put the floppy to overwrite in"));
    row(6, W(" ce lecteur, puis tapez Return.", " that drive, then press Return."));
    do {
        c = key();
        if (c == 0x1B)
            return;
    } while (c != 0x0D);
    if (!d->ii && dev_blocks() != total && dev_result != 0x27) {
        strcpy(s, W(" Cette disquette n'a pas la bonne taille.", " That floppy is not the right size."));
        pause();
        return;
    }
    readable = what_disk(8);
    row(10, W(" TOUT CE QU'ELLE CONTIENT SERA EFFACE.", " EVERYTHING ON IT WILL BE ERASED."));
    if (readable)
        row(12, W("  O : oui, ecrire dessus", "  Y: yes, write over it"));
    row(13, W("  F : formater d'abord, puis ecrire", "  F: format it first, then write"));
    row(14, W("  Esc : ne rien faire", "  Esc: do nothing"));
    for (;;) {
        c = key();
        if (c == 0x1B)
            return;
        fmt = c == 'F';
        if (fmt || (readable && c == (en ? 'Y' : 'O')))
            break;
    }
    for (n = 10; n < 15; ++n)
        row(n, "");
    e = fmt ? do_format() : 0;
    if (!e)
        progress_open();
    for (b = 0; b < total && !e; b += n) {
        n = total - b < TRACK ? (unsigned char)(total - b) : TRACK;
        if (stop_asked()) {
            strcpy(s, W(" Arrete : la disquette est incomplete.", " Stopped: the floppy is incomplete."));
            pause();
            return;
        }
        step("Ecriture", "Writing", b);
        if (get_track(b, n)) {
            strcpy(s, W(" Le NAS ne repond plus. Recommencez.", " The NAS stopped answering. Try again."));
            pause();
            sprintf(next, "/a2/fd/wd?i=%s&e=3", id);
            return;
        }
        e = put_track(b, n);
        if (!e)
            progress(b, 0);
    }
    if (e) {
        if (e == 0x2B)      /* e.g. no notch, or a tab on it */
            strcpy(s, W(" Disquette protegee en ecriture.", " The floppy is write protected."));
        else if (b)
            sprintf(s, W(" Echec au bloc %u : disquette usee ?", " Failed at block %u: a worn floppy?"), blk_num);
        else
            strcpy(s, W(" Echec. Essayez F : formater.", " Failed. Try F: format first."));
        pause();
        sprintf(next, "/a2/fd/wd?i=%s&e=%u&b=%u", id, e == 0x2B ? 4 : 2, blk_num);
        return;
    }
    sprintf(next, "/a2/fd/wd?i=%s&e=0", id);
}

/* ------------------------------------------------------------ from the floppy */

/* Send blocks b and b + 1 (or b alone, the last of an odd disk). `bad`:
   bit 0 and bit 1 mark the ones that could not be read. */
static unsigned char send_blocks(unsigned int b, unsigned char *p, unsigned int len, unsigned char bad)
{
    unsigned char tries;
    for (tries = 0; tries < 4; ++tries) {
        sum_a = sum_b = 0;
        sum_add(p, len);
        sprintf(url, "http://%s/a2/fd/up?i=%s&t=%u&b=%u&c=%02x%02x&x=%u", host, id, total, b, sum_a, sum_b, bad);
        if (!http("POST", url, 0x10, p, len)) { /* DISCARD: the status is the answer */
            if (http_status == 200)
                return 0;
            if (http_status != 422)
                return 1;               /* 422: damaged on the way */
        }
    }
    return 1;
}

void floppy_read(char *args, char *next)
{
    char *p = strchr(args, '|');
    unsigned int b, len;
    unsigned char c, i, n, t, bad;

    *p++ = 0;
    strncpy(id, args, sizeof id - 1);
    head(W(" ]CoED\177 : ARCHIVER", " ]CoED\177 : ARCHIVE"));
    if (*p) {
        sprintf(s, W(" Nom : %.30s", " Name: %.30s"), p);
        row(3, s);
    }
    sprintf(next, "/a2/fd/ad?i=%s&e=1", id);
    if (!pick_drive(0))
        return;
    for (n = 5; n < 16; ++n)
        row(n, "");
    row(5, W(" Mettez la disquette a archiver dans", " Put the floppy to archive in that"));
    row(6, W(" ce lecteur, puis tapez Return.", " drive, then press Return."));
    row(7, W(" Elle est seulement lue.", " It is only read, never written."));
    do {
        c = key();
        if (c == 0x1B)
            return;
    } while (c != 0x0D);
    total = d->ii ? 280 : dev_blocks();
    if (total < 280 || total > 1600) {
        strcpy(s, W(" Pas de disquette dans ce lecteur.", " No floppy in that drive."));
        pause();
        return;
    }
    what_disk(8);
    progress_open();
    nbad = 0;
    for (b = 0; b < total; b += n) {
        n = total - b < TRACK ? (unsigned char)(total - b) : TRACK;
        if (stop_asked())
            return;
        step("Lecture", "Reading", b);
        bad = 0;
        for (i = 0; i < n; ++i) {
            unsigned char *q = buf + (unsigned int)i * 512;
            for (t = 0; t < 3 && rd(b + i, q); ++t)
                ;
            if (t == 3) {
                memset(q, 0, 512);
                bad |= 1 << i;
                ++nbad;
            }
        }
        if (b == TRACK && nbad == 2 * TRACK) {
            strcpy(s, W(" Illisible : vierge, usee ou protegee.", " Unreadable: blank, worn or protected."));
            pause();
            return;
        }
        for (i = 0; i < n; i += 2) {
            len = n - i > 1 ? 1024 : 512;
            if (send_blocks(b + i, buf + (unsigned int)i * 512, len, (bad >> i) & 3)) {
                strcpy(s, W(" Le NAS n'a pas tout recu. Recommencez.", " The NAS did not get it all. Try again."));
                pause();
                return;
            }
        }
        progress(b, bad);
    }
    sprintf(next, "/a2/fd/ad?i=%s&e=0", id);
}

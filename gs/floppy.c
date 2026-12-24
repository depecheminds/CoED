/*
 * floppy.c - real floppies (CoED 1.29): write a disk of the library
 * to a real drive, or read a real floppy and send it to the NAS.
 *
 * The same work as ../a2/disk.c, in windows and with the mouse. Everything
 * goes by ProDOS blocks, eight at a time: one track of a 5.25" disk. ProDOS
 * blocks cover every sector of a 16-sector disk, so DOS 3.3 and Pascal
 * floppies copy as well as ProDOS ones; copy-protected ones do not. A blank
 * 5.25" disk is formatted by ../a2/drive.s, a 3.5" one by its own drive.
 *
 * To the floppy: GET /a2/fd/blk?i=key&b=n with RETAIN; the card keeps up to
 * 56 blocks, we take a track at a time, write it, and read it back to
 * compare. From the floppy: POST /a2/fd/up, two blocks a time. Every eight
 * blocks, and every POST, carry a two-byte checksum (coed/realdisk.py).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "gs.h"

#define TRACK 8                         /* blocks at a time */
#define HELD 56                         /* blocks in one GET */
#define NDRV 8
#define buf page                        /* the page is gone while we copy */
#define back (page + TRACK * 512)
#define labels ((char (*)[40])(page + (TRACK + 1) * 512))   /* used before the copy only */

#define WX 20                           /* the window */
#define WY 24
#define WW 280
#define WH 148
#define TX (WX + 12)                    /* text in it */

struct drive {
    unsigned char unit;
    unsigned char ii;                   /* a 5.25" drive, formatted by drive.s */
    unsigned int blocks;                /* 0: no disk in it now */
};
static struct drive drv[NDRV];
static unsigned char ndrv;
static struct drive *d;
static unsigned int total;
static char id[12];
static char s[54];

/* ------------------------------------------------------------ windows */

static void window(const char *title, const char *name)
{
    unsigned char k;
    unsigned int w = strlen(title) * 6 + 10, x = (WX + (WW - w) / 2) & 0xFFFE;
    cur_hide();
    plain_lines();
    fill(0, 13, 320, 175, 0x22, 0x32);
    solid(0, 0, 320, 12, 1);
    solid(0, 12, 320, 1, 0);
    mark(4, 2, 1, 0);
    solid(0, 188, 320, 1, 0);
    solid(0, 189, 320, 11, 1);
    solid(WX + 4, WY + 4, WW, WH, 0);
    solid(WX, WY, WW, WH, 1);
    outline(WX, WY, WW, WH, 0);
    for (k = 3; k < 11; k += 2)
        solid(WX + 4, WY + k, WW - 8, 1, 0);
    solid(WX, WY + 12, WW, 1, 0);
    solid(x, WY + 1, w, 11, 1);
    text(x + 6, WY + 3, 0, title);
    text(TX, WY + 18, 10, name);
    nitems = 0;
    sel = NONE;
    msg[0] = 0;
    mclick = mrel = 0;
}

static void foot(const char *t)
{
    cur_hide();
    solid(0, 189, 320, 11, 1);
    text(4, 191, 4, t);
}

/* line n of the window, in color c */
static void say(unsigned char n, unsigned char c, const char *t)
{
    cur_hide();
    solid(TX, WY + 32 + n * 10, WW - 14, 9, 1);
    text(TX, WY + 32 + n * 10, c, t);
    cur_show();
}

static void add(unsigned int x, unsigned int y, unsigned int w, unsigned char style, const char *label)
{
    struct item *t = &items[nitems];
    t->kind = 'I';
    t->x = x;
    t->y = (unsigned char)y;
    t->w = w;
    t->h = style ? 14 : 10;
    t->style = style;
    t->label = (char *)label;
    t->target = t->extra = "";
    draw_item(nitems++, 0);
}

/* a button on the bottom row of the window */
static void button(unsigned int x, unsigned int w, const char *label)
{
    add(x, WY + WH - 22, w, 1, label);
}

/* Wait for a choice among the items; the selection starts on `first`.
   -> its number, or NONE for Esc */
static unsigned char choose(unsigned char first)
{
    unsigned char c, i, armed = NONE;
    foot(W("Fl\xE8" "ches ou souris, Return : choisir   Esc : annuler", "Arrows or mouse, Return: choose   Esc: cancel"));
    cur_hide();
    cur_set(0);
    sel = first;
    draw_item(sel, 1);
    cur_show();
    for (;;) {
        poll();
        if (mclick) {
            mclick = 0;
            armed = under_pointer();
            if (armed != NONE)
                select(armed);
        }
        if (mrel) {
            mrel = 0;
            if (armed != NONE && armed == under_pointer())
                return armed;
            armed = NONE;
        }
        c = key();
        if (c == 0x1B)
            return NONE;
        if (c == 0x0D)
            return sel;
        i = c == 0x0B ? 0 : (c == 0x0A ? 1 : (c == 0x08 ? 2 : (c == 0x15 ? 3 : NONE)));
        if (i != NONE && (i = toward(i)) != NONE)
            select(i);
    }
}

/* s[] is the news; one button to go on */
static void pause(void)
{
    cur_hide();
    solid(TX, WY + 32, WW - 14, WH - 34, 1);
    say(3, 9, s);
    cur_hide();
    nitems = 0;
    button(TX, 80, W("Continuer", "Continue"));
    choose(0);
}

/* ------------------------------------------------------------ drives */

/* The drives a floppy can be in, from ProDOS's device list. A hard disk,
   a RAM disk and the CoGS card's own disks never appear here: a Disk II is
   known by its ROM, and any other drive must say 280 to 1600 blocks. */
static void find_drives(void)
{
    unsigned char i, u, slot, hi;
    unsigned char *rom;
    ndrv = 0;
    for (i = *(unsigned char *)0xBF31 + 1; i-- && ndrv < NDRV; ) {
        u = ((unsigned char *)0xBF32)[i] & 0xF0;
        slot = (u >> 4) & 7;
        if (!slot || slot == card_slot)
            continue;
        rom = (unsigned char *)(0xC000u | ((unsigned int)slot << 8));
        if (rom[1] != 0x20 || rom[3] != 0x00 || rom[5] != 0x03)
            continue;                   /* no disk controller there */
        d = &drv[ndrv];
        d->unit = u;
        d->ii = 0;
        if (rom[0xFF] == 0) {
            d->ii = 1;
            d->blocks = 280;
        } else {
            hi = *(unsigned char *)(0xBF11 + ((u >> 3) & 0x1E));
            if (hi < 0xC1 || hi > 0xC7 || hi == (0xC0 | card_slot))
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

/* ProDOS's unit number is DSSS0000 */
static unsigned char order(unsigned char unit)
{
    return (unit << 1) | (unit >> 7);
}

/* Pick a drive that takes `blocks` (0: any). 0 when cancelled or none. */
static unsigned char pick_drive(unsigned int blocks)
{
    static unsigned char ok[NDRV];
    unsigned char i, k, n = 0;
    find_drives();
    for (i = 0; i < ndrv; ++i)
        if (!blocks || drv[i].blocks == blocks || (!drv[i].blocks && blocks != 280)) {
            /* in order: slot 5 drive 1, drive 2, slot 6 drive 1... */
            for (k = n++; k && order(drv[ok[k - 1]].unit) > order(drv[i].unit); --k)
                ok[k] = ok[k - 1];
            ok[k] = i;
        }
    if (!n) {
        strcpy(s, blocks == 1600 ? W("Aucun lecteur 3,5 pouces (800 Ko).", "No 3.5-inch (800K) drive found.")
                                 : W("Aucun lecteur de disquettes trouv\xE9.", "No floppy drive found."));
        pause();
        return 0;
    }
    say(0, 0, W("Quel lecteur ?", "Which drive?"));
    cur_hide();
    for (i = 0; i < n; ++i) {
        d = &drv[ok[i]];
        sprintf(labels[i], W(" Slot %u, lecteur %u   %s", " Slot %u, drive %u   %s"), (d->unit >> 4) & 7, (d->unit >> 7) + 1,
                d->blocks == 280 ? W("5,25 pouces", "5.25-inch")
                                 : (d->blocks ? W("3,5 pouces", "3.5-inch") : W("3,5 pouces, vide", "3.5-inch, empty")));
        add(TX, WY + 44 + i * 10, WW - 24, 0, labels[i]);
    }
    button(TX, 70, W("Annuler", "Cancel"));
    for (i = 0; i < n - 1 && !drv[ok[i]].blocks; ++i)
        ;                               /* start on a drive that has a disk */
    i = choose(i);
    if (i >= n)
        return 0;
    d = &drv[ok[i]];
    blk_unit = d->unit;
    return 1;
}

static unsigned char rd(unsigned int b, unsigned char *p)
{
    unsigned char e;
    blk_num = b;
    blk_buf = p;
    e = blk_io(0x80);
    poll();                             /* the pointer stays alive */
    return e;
}

/* What the floppy in the drive holds, in words, in s[].
   -> 1 when it can be read. */
static unsigned char what_disk(void)
{
    unsigned char n;
    if (rd(0, back) || rd(2, back)) {
        strcpy(s, W("Elle est vierge ou illisible.", "It is blank, or cannot be read."));
        return 0;
    }
    n = back[4] & 15;
    if ((back[4] & 0xF0) == 0xF0 && n && back[0] == 0 && back[1] == 0) {
        back[5 + n] = 0;
        strcpy(s, W("Elle contient : /", "It holds: /"));
        strcat(s, (char *)back + 5);
    } else if (!rd(136, back) && back[1] == 17 && back[3] == 3 && back[0x27] == 122) {
        strcpy(s, W("Elle contient un disque DOS 3.3.", "It holds a DOS 3.3 disk."));
    } else {
        strcpy(s, W("Elle contient un autre format.", "It holds some other format."));
    }
    return 1;
}

/* How many blocks the floppy in the drive has, 0 when there is none. The
   first answer after a swap may only say that the disk changed. */
static unsigned int disk_size(void)
{
    unsigned int n;
    if (d->ii)
        return 280;
    blk_buf = back;
    n = dev_blocks();
    if (dev_result && dev_result != 0x2B)
        n = dev_blocks();
    return dev_result == 0x2F || dev_result == 0x28 ? 0 : n;
}

/* Ask for the floppy until one is there. 0 when cancelled. */
static unsigned char insert(const char *title, const char *name, const char *l1, const char *l2)
{
    unsigned char again = 0;
    for (;;) {
        window(title, name);
        sprintf(s, W("Slot %u, lecteur %u", "Slot %u, drive %u"), (d->unit >> 4) & 7, (d->unit >> 7) + 1);
        say(0, 4, s);
        say(2, 0, l1);
        say(3, 0, l2);
        if (again)
            say(6, 9, W("Pas de disquette dans ce lecteur.", "No floppy in that drive."));
        cur_hide();
        button(TX, 90, W("Elle y est", "It is in"));
        button(TX + 104, 70, W("Annuler", "Cancel"));
        if (choose(0) != 0)
            return 0;
        if (disk_size())
            return 1;
        again = 1;
    }
}

/* From here on the code runs in the language card, the last 3 KB there are:
   the rest of bank 0 is full. */
#pragma code-name (push, "LC")

/* ------------------------------------------------------------ progress */

/* One mark for eight blocks: 35 in a row for a 5.25", 50 a row for others. */
static void cell(unsigned int b, unsigned char c)
{
    unsigned char k = (unsigned char)(b / TRACK);
    if (cur_hits(WY + 60, 50))
        cur_hide();
    if (total == 280)
        solid(TX + 4 + k * 7, WY + 66, 6, 18, c);
    else
        solid(TX + 2 + (k % 50) * 5, WY + 62 + (k / 50) * 10, 4, 8, c);
    cur_show();
}

static void progress_open(const char *title, const char *name)
{
    unsigned int b;
    window(title, name);
    for (b = 0; b < total; b += TRACK)
        cell(b, 12);
    cur_hide();
    button(TX, 80, W("Arr\xEAter", "Stop"));
    foot(W("Esc ou clic : arr\xEAter", "Esc or click: stop"));
    cur_set(1);
    cur_show();
}

static void step(const char *what, unsigned int b)
{
    if (total == 280)
        sprintf(s, W("%s : piste %u sur 35", "%s: track %u of 35"), what, b / TRACK + 1);
    else
        sprintf(s, W("%s : bloc %u sur %u", "%s: block %u of %u"), what, b, total);
    say(1, 0, s);
}

static unsigned char stop_asked(void)
{
    unsigned char r;
    poll();
    r = key() == 0x1B || (mclick && under_pointer() == 0);
    mclick = mrel = 0;
    return r;
}

/* ------------------------------------------------------------ to the floppy */

static unsigned int held;               /* blocks the card still holds for us */

/* Blocks b to b + n - 1 into buf[], checked. */
static unsigned char get_track(unsigned int b, unsigned char n)
{
    static char url[64];
    unsigned char tries;
    unsigned int len = (unsigned int)n * 512;
    for (tries = 0; tries < 4; ++tries) {
        if (!held) {
            sprintf(url, "/a2/fd/blk?i=%s&b=%u", id, b);
            if (http("GET", url, 0x04, 0, 0) || http_status != 200)
                continue;
            held = total - b < HELD ? total - b : HELD;
        }
        if (body(buf, len) && body(back, 2)) {
            sum_a = sum_b = 0;
            sum_add(buf, len);
            if (back[0] == sum_a && back[1] == sum_b) {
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
            poll();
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
    unsigned char e = 0, speed;
    if (!d->ii) {
        say(1, 0, W("Formatage, un moment...", "Formatting, one moment..."));
        blk_buf = back;
        dev_command(3);
        return dev_result;
    }
    /* drive.s counts its waits at 1 MHz */
    speed = IO(0xC036);
    IO(0xC036) = speed & 0x7F;
    fmt_open();
    for (fmt_track = 0; fmt_track < 35 && !e; ++fmt_track) {
        step(W("Formatage", "Formatting"), (unsigned int)fmt_track * TRACK);
        e = disk_format();
        if (!e)
            cell((unsigned int)fmt_track * TRACK, 6);
    }
    fmt_close();
    IO(0xC036) = speed;
    return e;
}

static void floppy_write(const char *name, char *next)
{
    const char *title = W("\xC9" "crire une disquette", "Write a floppy");
    unsigned int b;
    unsigned char e, n, c, readable;

    held = 0;
    window(title, name);
    if (!pick_drive(total))
        return;
    if (!insert(title, name, W("Mettez la disquette \xE0 remplacer", "Put the floppy to overwrite"),
                W("dans ce lecteur.", "in that drive.")))
        return;
    window(title, name);
    if (disk_size() != total && dev_result != 0x27) {
        strcpy(s, W("Cette disquette n'a pas la bonne taille.", "That floppy is not the right size."));
        pause();
        return;
    }
    readable = what_disk();
    say(1, 0, s);
    say(3, 9, W("Tout ce qu'elle contient sera effac\xE9.", "Everything on it will be erased."));
    if (!readable)
        say(5, 4, W("Il faut donc la formater.", "So it must be formatted."));
    cur_hide();
    button(TX, 60, W("Annuler", "Cancel"));
    button(TX + 66, 108, W("Formater, \xE9" "crire", "Format, write"));
    if (readable)
        button(TX + 180, 76, W("\xC9" "crire", "Write"));
    c = choose(0);                      /* erasing is never the first choice */
    if (c == 0 || c == NONE)
        return;
    progress_open(title, name);
    e = c == 1 ? do_format() : 0;
    for (b = 0; b < total && !e; b += n) {
        n = total - b < TRACK ? (unsigned char)(total - b) : TRACK;
        if (stop_asked()) {
            strcpy(s, W("Arr\xEAt\xE9 : la disquette est incompl\xE8te.", "Stopped: the floppy is incomplete."));
            pause();
            return;
        }
        step(W("\xC9" "criture", "Writing"), b);
        if (get_track(b, n)) {
            sprintf(next, "/gs/fd/wd?i=%s&e=3", id);
            return;
        }
        e = put_track(b, n);
        if (!e)
            cell(b, 7);
    }
    sprintf(next, "/gs/fd/wd?i=%s&e=%u&b=%u", id, e ? (e == 0x2B ? 4 : 2) : 0, blk_num);
}

/* ------------------------------------------------------------ from the floppy */

/* Send blocks b and b + 1 (or b alone, the last of an odd disk). `bad`:
   bit 0 and bit 1 mark the ones that could not be read. */
static unsigned char send_blocks(unsigned int b, const unsigned char *p, unsigned int len, unsigned char bad)
{
    static char url[80];
    unsigned char tries;
    sum_a = sum_b = 0;
    sum_add(p, len);
    sprintf(url, "/a2/fd/up?i=%s&t=%u&b=%u&c=%02x%02x&x=%u", id, total, b, sum_a, sum_b, bad);
    for (tries = 0; tries < 4; ++tries) {
        if (!http("POST", url, 0x10, p, len)) { /* DISCARD: the status is the answer */
            if (http_status == 200)
                return 0;
            if (http_status != 422)
                return 1;               /* 422: damaged on the way */
        }
    }
    return 1;
}

static void floppy_read(const char *name, char *next)
{
    const char *title = W("Archiver une disquette", "Archive a floppy");
    unsigned int b, nbad = 0;
    unsigned char i, n, t, bad;
    unsigned char *q;

    window(title, name);
    if (!pick_drive(0))
        return;
    if (!insert(title, name, W("Mettez la disquette \xE0 archiver dans ce", "Put the floppy to archive in that"),
                W("lecteur. Elle est seulement lue.", "drive. It is only read, never written.")))
        return;
    total = disk_size();
    if (total < 280 || total > 1600) {
        window(title, name);
        strcpy(s, W("Cette disquette n'a pas la bonne taille.", "That floppy is not the right size."));
        pause();
        return;
    }
    progress_open(title, name);
    what_disk();
    say(0, 4, s);
    for (b = 0; b < total; b += n) {
        n = total - b < TRACK ? (unsigned char)(total - b) : TRACK;
        if (stop_asked())
            return;
        step(W("Lecture", "Reading"), b);
        bad = 0;
        for (i = 0; i < n; ++i) {
            q = buf + (unsigned int)i * 512;
            for (t = 0; t < 3 && rd(b + i, q); ++t)
                ;
            if (t == 3) {
                memset(q, 0, 512);
                bad |= 1 << i;
                ++nbad;
            }
        }
        if (b == TRACK && nbad == 2 * TRACK) {
            strcpy(s, W("Illisible : vierge, us\xE9" "e ou prot\xE9g\xE9" "e.", "Unreadable: blank, worn or protected."));
            pause();
            return;
        }
        for (i = 0; i < n; i += 2)
            if (send_blocks(b + i, buf + (unsigned int)i * 512, n - i > 1 ? 1024 : 512, (bad >> i) & 3)) {
                strcpy(s, W("Le NAS n'a pas tout re\xE7u. Recommencez.", "The NAS did not get it all. Try again."));
                pause();
                return;
            }
        cell(b, bad ? 9 : 7);
    }
    sprintf(next, "/gs/fd/ad?i=%s&e=0", id);
}

#pragma code-name (pop)

void floppy(unsigned char write, char *next)
{
    static char name[41];
    strncpy(id, str(), sizeof id - 1);
    if (write)
        total = num();
    strncpy(name, fp, sizeof name - 1);
    sprintf(next, write ? "/gs/fd/wd?i=%s&e=1" : "/gs/fd/ad?i=%s&e=1", id);    /* stopped, for now */
    if (write)
        floppy_write(name, next);
    else
        floppy_read(name, next);
    cur_set(0);
    key();
    mclick = mrel = 0;
}

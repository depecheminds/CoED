/*
 * COED.SYSTEM - browse CoED from the Apple II itself.
 *
 * A ProDOS 8 program for the ][+, the //e and the IIGS, built with cc65.
 * It is a small "screen terminal": CoED, on the NAS, draws every page
 * (menus, lists, game sheets) as a few lines of plain text, and this
 * program shows them, moves the selection bar, asks for text, and boots
 * the disk you pick. All the features live on the NAS, so a new CoED
 * brings new pages without a new floppy.
 *
 * The pages come through the CoGS card: one HTTP command with RETAIN (the
 * card keeps the body), then STREAM_READ on handle 2 to pull it in pieces
 * (CoGS Technical Reference, chapters 4 and 9). That way works the same
 * from a real floppy and from a disk the card itself serves.
 *
 * Page format, one line each, "kind|fields":
 *   COED1                 first line, always
 *   H|title               the title in the top bar
 *   T|text                a line of text      U|text  a heading (inverse)
 *   I|label|target        an item: Return opens target
 *   P|prompt|target       an item that asks for text, appended to target
 *   Q|prompt|target       the same, typed text hidden (a PIN)
 *   K|c|target            hot key c opens target
 *   F|text                the key help in the bottom bar
 *   M|text                a message above the bottom bar
 *   S|token               keep this session token ("S|" forgets it)
 *   L|fr / L|en           the language of the program's own words
 *   R|target              open target in place of this page
 *   B|url                 boot this disk image now
 *   W|key|blocks|name     write that image to a real floppy (disk.c)
 *   A|id|name             read a real floppy and send it (disk.c)
 * A target is a path on the NAS ("/a2/..."), the same with "=" first (it
 * takes the place of the current page: next page of a list), "!back",
 * "!quit", "!host" (ask the NAS address), "!cols" (40/80 columns) or
 * "!acc" (French character set accents on or off), "!pic/a2/pic?i=..."
 * (a title screen, 8192 Hi-Res bytes; "!pic=FILE" reads it from the
 * floppy, for the demo). Text may hold the
 * Latin-1 bytes of a-grave, c-cedilla, e-acute, e-grave, u-grave.
 *
 * by Emmanuel D. - MIT licence, like the rest of CoED.
 */
#include <apple2.h>
#include <conio.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <device.h>

#include "coed.h"
#include "logo.h"

#define VERSION "1.1"

/* cogs.s */
extern unsigned char cogs_slot;
extern unsigned char cogs_to;
unsigned char cogs_find(void);
unsigned char cogs_view(void);
void __fastcall__ cogs_put(unsigned char b);
unsigned char cogs_get(void);
void cogs_resync(void);
unsigned char cogs_link(void);

/* ------------------------------------------------------------ state */

#define PAGE_MAX 4000
#define LINES_MAX 48
#define HIST_MAX 10
#define URL_MAX 200

/* The page's text sits in free memory below the program ($0800); a floppy
   copy (disk.c) borrows it as its track buffer, then loads a new page. */
#pragma bss-name (push, "LOWBSS")
char page[TRACK_BYTES];
#pragma bss-name (pop)
static char *line[LINES_MAX];
static unsigned char nlines;
unsigned char rbuf[64];          /* small replies */
char host[64];                   /* "192.168.1.50:8271" */
char token[120];
char url[URL_MAX + 80];
static char hist[HIST_MAX][URL_MAX];
static unsigned char nhist;
static char input[60];
unsigned char en;                /* 1: English words */
static unsigned char iie;               /* a //e or later (lowercase) */
unsigned char gs;
static unsigned char enh;               /* 65C02: enhanced //e, IIc, IIGS */
unsigned char cols = 40;         /* 80 with an 80-column card */
static unsigned char mt;                /* MouseText on screen */
void __fastcall__ cputraw(unsigned char c);
static void mode40(void);
static unsigned char can80;             /* an 80-column card is there */
static unsigned char want40;            /* COLS=40 in COED.CFG */
static unsigned char aux128;            /* 128K: room for a picture */
static unsigned char acc;               /* ACC=1: French character set accents */
unsigned char timed_out;
static unsigned char demo;              /* no card: pages from DEMOxx files */
unsigned int http_status;
char msg[41];
static char *footer;
static char *title;

#define CFG "COED.CFG"

/* ------------------------------------------------------------ words */

const char *W(const char *fr, const char *eng)
{
    return en ? eng : fr;
}

/* ------------------------------------------------------------ the card */

/* One byte from the card (cogs.s: count-gated, about 30 s guard at
   1 MHz; the card always answers, this only guards a fault). After a
   timeout the two FIFOs are out of step: the next frame we send starts
   with the Technical Reference's recovery (cogs_resync). */
static unsigned char desync;
static unsigned char getb(void)
{
    unsigned char b = cogs_get();
    if (cogs_to) {
        timed_out = 1;
        desync = 1;
    }
    return b;
}

static void send_head(unsigned char op, unsigned int n)
{
    if (desync) {
        cogs_resync();
        desync = 0;
    }
    cogs_put(op);
    cogs_put((unsigned char)n);
    cogs_put((unsigned char)(n >> 8));
}

void send_frame(unsigned char op, const unsigned char *p, unsigned int n)
{
    send_head(op, n);
    if (n)
        cogs_give(p, n);
}

/* Read one frame: its opcode, its length in *n; the first `cap` payload
   bytes go to dst, the rest is skipped. */
static unsigned char recv_frame(unsigned char *dst, unsigned int cap, unsigned int *n)
{
    unsigned char op, lo;
    unsigned int len, i;
    timed_out = 0;
    cogs_to = 0;
    op = getb();
    lo = getb();
    len = lo | ((unsigned int)getb() << 8);
    for (i = 0; i < len && !timed_out; ++i) {
        lo = getb();
        if (i < cap)
            dst[i] = lo;
    }
    *n = len;
    return op;
}

/* Wait for the reply `op`, skipping at most 16 unrelated events in
   front of it (the SDK's recv_expected). An ERROR fails the command. */
static unsigned char wait_reply(unsigned char op, unsigned char *dst, unsigned int cap, unsigned int *n)
{
    unsigned char got, skips;
    for (skips = 0; skips < 16; ++skips) {
        got = recv_frame(dst, cap, n);
        if (timed_out)
            return 0;
        if (got == op)
            return 1;
        if (got == 0x93) {
            dst[0] = *n >= 2 ? dst[1] : 0xFF; /* the card's error code */
            return 0;
        }
    }
    return 0;
}

/* The demo file for the current language and width: DEMOF8, DEMOF4,
   DEMOF2, DEMOE8... (see "the demo" in coed/a2.py). */
static char *demo_name(void)
{
    static char n[8];
    strcpy(n, "DEMO");
    n[4] = en ? 'E' : 'F';
    n[5] = can80 && !want40 ? '8' : (can80 ? '4' : '2');
    n[6] = 0;
    return n;
}

/* A demo page: look the path up in the file's index, then read the page
   up to its "@" line. A page CoED did not write there gets a short note. */
static unsigned char demo_fetch(const char *u)
{
    static char l[URL_MAX + 10];
    FILE *f;
    unsigned int n, k;
    long off = -1;
    char *e;
    if (!strncmp(u, "http://", 7))
        u = strchr(u + 7, '/');
    if (!u)
        u = "/a2/";
    f = fopen(demo_name(), "r");
    if (f && fgets(l, sizeof l, f) && !strncmp(l, "COEDDEMO ", 9)) {
        n = atoi(l + 9);
        for (k = 0; k < n && fgets(l, sizeof l, f); ++k) {
            e = strchr(l, '\n');
            if (e)
                *e = 0;
            if (!strcmp(l + 6, u)) {
                off = atol(l);
                break;
            }
        }
    }
    if (f && off >= 0 && !fseek(f, off, SEEK_SET)) {
        n = fread(page, 1, PAGE_MAX, f);
        page[n] = 0;
        e = strstr(page, "\n@\n");
        if (e)
            e[1] = 0;
    } else {
        unsigned char b = strstr(u, "/a2/boot") != 0;
        sprintf(page, "COED1\nH|DEMO\nT|\nT|%s\nT|%s\nT|\nI|%s|!back\n",
                b ? W("En demo, aucun disque ne", "In the demo, no disk starts:")
                  : W("En demo, cette page viendrait", "In the demo, this page would come"),
                b ? W("demarre : il faut la carte CoGS.", "that needs the CoGS card.")
                  : W("du NAS, par la carte CoGS.", "from the NAS, through the CoGS card."),
                W("Retour", "Back"));
    }
    if (f)
        fclose(f);
    http_status = 200;
    return 0;
}

/* One HTTP request on socket 0 with CoED's headers, up to HTTP_DONE.
   flags: 0x04 RETAIN (the card keeps the body), 0x10 DISCARD.
   0 when done (http_status, rbuf[3..6] = length), else a reason in msg. */
unsigned char http(const char *method, const char *u, unsigned char flags,
                   const unsigned char *body, unsigned int blen)
{
    static unsigned char req[URL_MAX + 340];
    unsigned int n, k, hl;
    unsigned char idle, op, ul;
    char *h;

    ul = (unsigned char)strlen(u);
    n = 0;
    req[n++] = 0;                           /* socket 0 */
    req[n++] = flags;
    k = strlen(method);
    req[n++] = (unsigned char)k;
    memcpy(req + n, method, k);
    n += k;
    req[n++] = ul;
    memcpy(req + n, u, ul);
    n += ul;
    h = (char *)req + n + 2;
    strcpy(h, "X-CoED-M: ");
    strcat(h, gs ? "gs" : (enh ? "2ee" : (iie ? "2e" : "2p")));
    strcat(h, en ? "\nX-CoED-L: en\n" : "\nX-CoED-L: fr\n");
    strcat(h, acc ? "X-CoED-X: 1\n" : "X-CoED-X: 0\n");
    strcat(h, "X-CoED-F: 1\n");             /* knows W| and A| */
    if (aux128)
        strcat(h, "X-CoED-P: 1\n");         /* can show a Hi-Res picture */
    strcat(h, can80 && !want40 ? "X-CoED-W: 80\n" : (can80 ? "X-CoED-W: 40/80\n" : "X-CoED-W: 40\n"));
    if (token[0]) {
        strcat(h, "X-CoED-A2: ");
        strcat(h, token);
        strcat(h, "\n");
    }
    hl = strlen(h);
    req[n++] = (unsigned char)hl;
    req[n++] = (unsigned char)(hl >> 8);
    n += hl;
    req[n++] = (unsigned char)blen;
    req[n++] = (unsigned char)(blen >> 8);
    send_head(0x20, n + blen);
    cogs_give(req, n);
    if (blen)
        cogs_give(body, blen);

    for (idle = 0;; ) {
        op = recv_frame(rbuf, 64, &k);
        if (timed_out) {
            strcpy(msg, W("La carte ne repond pas.", "The card does not answer."));
            return 1;
        }
        if (op == 0x95 && rbuf[0] == 0)
            break;
        if (op == 0x93 && (rbuf[0] == 0 || rbuf[0] == 0xFF)) {
            switch (rbuf[1]) {
            case 1: strcpy(msg, W("Pas de reseau (Wi-Fi ?)", "No network (Wi-Fi?)")); break;
            case 3: strcpy(msg, W("Le NAS ne repond pas.", "The NAS does not answer.")); break;
            case 4: strcpy(msg, W("Le NAS refuse (CoED arrete ?)", "The NAS refuses (CoED off?)")); break;
            case 9: strcpy(msg, W("Page trop grande.", "Page too big.")); break;
            default: sprintf(msg, W("Erreur de la carte %u", "Card error %u"), rbuf[1]);
            }
            return 1;
        }
        if (++idle > 200) {                 /* only other events: give up */
            strcpy(msg, W("La carte ne repond pas.", "The card does not answer."));
            return 1;
        }
    }
    http_status = rbuf[1] | ((unsigned int)rbuf[2] << 8);
    return 0;
}

/* STREAM_READ on handle 2, the retained body: ask for `want` bytes at
   most, read the reply up to its data. -> how many data bytes follow
   (0 while none, or at the end: rbuf[1] = result, rbuf[2] = flags). */
unsigned int stream_head(unsigned int want)
{
    static unsigned char q[3];
    unsigned char op, i;
    unsigned int k;
    if (want > 4096)
        want = 4096;
    q[0] = 2;
    q[1] = (unsigned char)want;
    q[2] = (unsigned char)(want >> 8);
    send_frame(0x71, q, 3);
    /* the reply: F1, length, then handle, result, flags, level, len(2), data */
    timed_out = 0;
    cogs_to = 0;
    do {
        op = getb();
        k = getb();
        k |= (unsigned int)getb() << 8;
        if (op != 0xF1) {                   /* an event in front: skip it */
            while (k-- && !timed_out)
                getb();
        }
    } while (op != 0xF1 && !timed_out);
    for (i = 0; i < 6 && i < k; ++i)
        rbuf[i] = getb();
    return k > 6 && !timed_out ? k - 6 : 0;
}

/* The data bytes stream_head() announced. */
void take(unsigned char *p, unsigned int n)
{
    cogs_take(p, n);
    if (cogs_to)
        timed_out = desync = 1;
}

/* ------------------------------------------------------------ pictures */

void __fastcall__ pic_chunk(unsigned int offset);
void pic_show(void);

/* ProDOS puts its /RAM disk in the auxiliary 64K that the picture goes
   through: unplug it the way ProDOS 8 Technical Note #10 says (slot 3,
   drive 2 taken out of the device list). COED.SYSTEM starts from a fresh
   boot, so /RAM holds nothing of yours. */
static void ram_off(void)
{
    unsigned char *list = (unsigned char *)0xBF32;
    unsigned char *cnt = (unsigned char *)0xBF31;
    unsigned char i, j;
    if (*(unsigned int *)0xBF26 == *(unsigned int *)0xBF10)
        return;                             /* no /RAM */
    for (i = 0; i <= *cnt; ++i)
        if ((list[i] & 0xF0) == 0xB0) {
            for (j = i; j < *cnt; ++j)
                list[j] = list[j + 1];
            --*cnt;
            break;
        }
    *(unsigned int *)0xBF26 = *(unsigned int *)0xBF10;
}

static unsigned char inbuf[128], inat, inlen;

static int pic_byte(FILE *f)
{
    if (inat == inlen) {
        inlen = (unsigned char)fread(inbuf, 1, sizeof inbuf, f);
        inat = 0;
        if (!inlen)
            return -1;
    }
    return inbuf[inat++];
}

/* Show a title screen: from the NAS (t = "/a2/pic?i=...") or from a file
   of the floppy (t = "=PIC1"). 8 KB in two pieces of page[], each sent
   to the auxiliary memory, then pic_show(). page[] is lost: the caller
   loads its page again. */
static void show_pic(const char *t)
{
    static char u[URL_MAX];
    unsigned int off = 0, got, n, total;
    FILE *f;
    if (!aux128) {
        strcpy(msg, W(" Il faut un Apple de 128 Ko.", " This needs a 128K Apple."));
        return;
    }
    row(22, W(" Un instant...", " One moment..."));
    ram_off();
    if (*t == '=') {
        /* packed on the floppy: c < $80, c + 1 bytes as they are;
           c >= $80, the next byte c - $7E times */
        f = fopen(t + 1, "rb");
        if (f) {
            inat = inlen = 0;
            got = 0;
            while (off < 8192) {
                int c = pic_byte(f), v;
                if (c < 0)
                    break;
                n = c < 0x80 ? c + 1 : c - 0x7E;
                v = c < 0x80 ? -1 : pic_byte(f);
                while (n--) {
                    page[got++] = v < 0 ? pic_byte(f) : v;
                    if (got == 4096) {
                        pic_chunk(off);
                        off += 4096;
                        got = 0;
                    }
                }
            }
            fclose(f);
        }
    } else if (!demo) {
        strcpy(u, "http://");
        strcat(u, host);
        strcat(u, t);
        if (http("GET", u, 0x04, 0, 0))
            return;
        total = rbuf[3] | ((unsigned int)rbuf[4] << 8);
        if (rbuf[5] || rbuf[6] || total > 8192)
            total = 8192;
        while (off < total) {
            got = 0;
            while (got < 4096 && off + got < total) {
                n = stream_head(4096 - got);
                if (n > 4096 - got)
                    n = 4096 - got;
                take((unsigned char *)page + got, n);
                got += n;
                if (timed_out || n == 0 || rbuf[1] != 0)
                    break;
            }
            if (!got || timed_out)
                break;
            pic_chunk(off);
            off += got;
        }
    }
    if (off < 8184) {
        strcpy(msg, W(" Pas d'image pour ce disque.", " No picture for this disk."));
        return;
    }
    pic_show();
}

/* GET url with RETAIN, then pull the body through handle 2 into page[].
   0 on success, else a short reason in msg. */
static unsigned char fetch(const char *u)
{
    unsigned int n, got, total;
    unsigned char idle = 0;

    if (demo)
        return demo_fetch(u);
    if (http("GET", u, 0x04, 0, 0))
        return 1;
    total = rbuf[3] | ((unsigned int)rbuf[4] << 8);
    if (rbuf[5] || rbuf[6] || total > PAGE_MAX)
        total = PAGE_MAX;
    got = 0;
    while (got < total) {
        n = stream_head(total - got);
        if (n > total - got)
            n = total - got;
        take((unsigned char *)page + got, n);
        got += n;
        if (timed_out) {
            strcpy(msg, W("Lecture interrompue.", "Read interrupted."));
            return 1;
        }
        if (rbuf[1] != 0 || (rbuf[2] & 2))
            break;                          /* error or END */
        if (n == 0 && ++idle > 50)
            break;
    }
    page[got] = 0;
    return 0;
}

/* Ask the card for a stored URL (CAT_URL_GET $5A, VOL_URL_GET $54):
   its host:port into out when it is a LAN share, not a2cogs.com. */
static unsigned char host_from(unsigned char op, char *out)
{
    static unsigned char r[200];
    unsigned int n;
    unsigned char len, i, j;
    char *s;
    send_frame(op, 0, 0);
    if (!wait_reply(op | 0x80, r, sizeof r - 1, &n) || n < 1)
        return 0;
    len = r[0];
    if (len > n - 1)
        len = (unsigned char)(n - 1);
    r[1 + len] = 0;
    s = (char *)r + 1;
    if (strncmp(s, "http://", 7) != 0)
        return 0;                           /* https: a2cogs.com, not the NAS */
    s += 7;
    for (i = 0; s[i] && s[i] != '/' && i < 60; ++i)
        ;
    if (!i)
        return 0;
    for (j = 0; j < i; ++j)
        out[j] = s[j];
    out[i] = 0;
    return 1;
}

/* Boot a disk image: unit 1 of the card takes the URL, then the card's
   slot ROM starts it, as PR#n would. */
static void boot(const char *u)
{
    static unsigned char r[260];
    unsigned int n;
    unsigned char ul = (unsigned char)strlen(u);
    r[0] = ul;
    memcpy(r + 1, u, ul);
    send_frame(0x53, r, ul + 1);
    if (!wait_reply(0xD3, r, 4, &n) || r[0] != 0) {
        if (r[0] == 20)
            strcpy(msg, W("Ce disque est deja monte ailleurs.", "That disk is mounted on another unit."));
        else
            sprintf(msg, W("La carte refuse ce disque (%u).", "The card refuses this disk (%u)."), r[0]);
        return;
    }
    mode40();
    clrscr();
    gotoxy(0, 11);
    cputs(W("  Demarrage...", "  Starting..."));
    /* text page 1, 40 columns, primary characters: what a boot expects */
    *(unsigned char *)0xC051 = 0;
    *(unsigned char *)0xC054 = 0;
    *(unsigned char *)0xC00E = 0;
    *(unsigned char *)0xC00C = 0;
    *(unsigned char *)0xC000 = 0;
    /* cc65's startup leaves language card RAM over $D000-$FFFF (bit
       $C080); the slot ROM calls the monitor, so put the ROM back. */
    __asm__("bit $C082");
    ((void (*)(void))(0xC000u | ((unsigned int)cogs_slot << 8)))();
}

/* ------------------------------------------------------------ COED.CFG */

/* HOST=, TOKEN=, LANG= lines. CoED writes HOST when it makes the floppy. */
static void cfg_load(void)
{
    static char b[300];
    char *l, *e;
    unsigned int n;
    FILE *f = fopen(CFG, "rb");
    if (!f)
        return;
    n = fread(b, 1, sizeof b - 1, f);
    fclose(f);
    b[n] = 0;
    /* ProDOS text ends lines with CR; accept LF too */
    for (l = b; *l; l = e) {
        for (e = l; *e && *e != '\r' && *e != '\n'; ++e)
            ;
        if (*e)
            *e++ = 0;
        n = strlen(l);
        if (!strncmp(l, "HOST=", 5) && n - 5 < sizeof host)
            strcpy(host, l + 5);
        else if (!strncmp(l, "TOKEN=", 6) && n - 6 < sizeof token)
            strcpy(token, l + 6);
        else if (!strncmp(l, "LANG=EN", 7))
            en = 1;
        else if (!strncmp(l, "COLS=40", 7))
            want40 = 1;
        else if (!strncmp(l, "ACC=1", 5))
            acc = 1;
    }
}

static void cfg_save(void)
{
    FILE *f;
    _filetype = PRODOS_T_TXT;
    f = fopen(CFG, "w");
    if (!f)
        return;                             /* write-protected floppy: fine */
    fprintf(f, "HOST=%s\rTOKEN=%s\rLANG=%s\rCOLS=%s\rACC=%u\r", host, token, en ? "EN" : "FR", want40 ? "40" : "80", acc);
    fclose(f);
}

/* ------------------------------------------------------------ screen */

static void up(char *s)
{
    for (; *s; ++s)
        if (*s >= 'a' && *s <= 'z')
            *s -= 32;
}

/* Inverse in mixed case. The alternate character set (enhanced //e, IIc,
   IIGS: the one MouseText needs) has inverse lowercase at $60-$7F, inverse
   capitals at $00-$1F and inverse digits and signs at $20-$3F; cc65's
   revers() only reaches capitals, so the codes go out raw. */
/* The NAS sends the five accented letters a French Apple can show as
   Latin-1 bytes (X-CoED-X header). With ACC=1 they take the codes the
   French character set draws them at (@ \\ { } | : a-grave, c-cedilla,
   e-acute, e-grave, u-grave); otherwise the plain letter. */
static void nat(char *s)
{
    unsigned char c;
    for (; *s; ++s) {
        c = (unsigned char)*s;
        if (c < 0x80)
            continue;
        switch (c) {
        case 0xE0: *s = acc ? '@' : 'a'; break;
        case 0xE7: *s = acc ? '\\' : 'c'; break;
        case 0xE9: *s = acc ? '{' : 'e'; break;
        case 0xE8: *s = acc ? '}' : 'e'; break;
        case 0xF9: *s = acc ? '|' : 'u'; break;
        default: *s = '?';
        }
    }
}

static void inv_raw(const char *s)
{
    unsigned char c;
    for (; *s; ++s) {
        c = (unsigned char)*s;
        if (c >= 0x40 && c < 0x60)
            c -= 0x40;
        else if (c >= 0x80)
            c = '?';
        cputraw(c);
    }
}

/* The top and bottom rows. With MouseText (mt) they are plain text in
   mixed case between MouseText lines: on a real green screen, small
   inverse capitals in a full-width bar were hard to read (first test on
   an Apple IIc). Without it, a whole inverse row in capitals as before. */
void bar(unsigned char y, const char *s, const char *right)
{
    static char b[81];
    unsigned char n, r, blk;
    memset(b, ' ', cols);
    b[cols] = 0;
    n = strlen(s);
    if (n > cols)
        n = cols;
    memcpy(b, s, n);
    if (right) {
        r = strlen(right);
        if (r < cols - n)
            memcpy(b + cols - r, right, r);
    }
    nat(b);
    /* \177 marks the cursor block after CoED, as on the title screen */
    for (blk = 0; b[blk] && b[blk] != 0x7F; ++blk)
        ;
    if (b[blk])
        b[blk] = ' ';
    gotoxy(0, y);
    if (mt) {
        cputs(b);
        if (blk < cols) {
            gotoxy(blk, y);
            cputraw(0x20);              /* inverse space */
        }
        /* the ] prompt of ]CoED: a French character set draws ] as a
           section sign, so there it is built from two MouseText cells,
           top and bottom lines then a left bar, like the title logo */
        if (acc && b[1] == ']') {
            gotoxy(0, y);
            cputraw(0x5C);              /* upper and lower lines */
            cputraw(0x5F);              /* left bar */
        }
        return;
    }
    up(b);
    revers(1);
    cputs(b);
    revers(0);
}

/* text from column x, w wide, padded with spaces */
static void put_at(unsigned char x, unsigned char y, const char *s, unsigned char w, unsigned char inv)
{
    static char b[81];
    unsigned char n = strlen(s);
    if (n > w)
        n = w;
    memset(b, ' ', w);
    memcpy(b, s, n);
    b[w] = 0;
    nat(b);
    gotoxy(x, y);
    if (inv && mt) {
        inv_raw(b);
        return;
    }
    if (!iie || inv)
        up(b);
    revers(inv);
    cputs(b);
    revers(0);
}

void row(unsigned char y, const char *s)
{
    put_at(0, y, s, cols, 0);
}

/* MouseText (enhanced //e, IIc, IIGS) or a plain character */
#define MT_LEFT   0x5F      /* left vertical bar */
#define MT_RIGHT  0x5A      /* right vertical bar */
#define MT_OVER   0x4C      /* line at the top of the cell */
#define MT_HLINE  0x53      /* line across the middle */
static void glyph(unsigned char x, unsigned char y, unsigned char mtc, char plain)
{
    gotoxy(x, y);
    if (mt)
        cputraw(mtc);
    else
        cputc(plain);
}

static void hline(unsigned char x, unsigned char y, unsigned char n, unsigned char mtc, char plain)
{
    gotoxy(x, y);
    while (n--) {
        if (mt && mtc)
            cputraw(mtc);
        else
            cputc(plain);
    }
}

/* the title screen: lo-res logo over four lines of text */
static void title_screen(const char *status)
{
    unsigned char r, x;
    unsigned char *p;
    static const unsigned int rowaddr[8] = {
        0x400, 0x480, 0x500, 0x580, 0x600, 0x680, 0x700, 0x780 };
    clrscr();
    for (r = 0; r < 20; ++r) {              /* blank lo-res */
        p = (unsigned char *)(rowaddr[r & 7] + (r >> 3) * 40);
        for (x = 0; x < 40; ++x)
            p[x] = 0;
    }
    for (r = 0; r < LOGO_ROWS; ++r) {
        p = (unsigned char *)(rowaddr[(r + 5) & 7] + ((r + 5) >> 3) * 40);
        memcpy(p, logo[r], 40);
    }
    *(unsigned char *)0xC056 = 0;           /* LORES */
    *(unsigned char *)0xC053 = 0;           /* MIXED */
    *(unsigned char *)0xC050 = 0;           /* GRAPHICS */
    row(20, "");
    row(21, status);
    row(22, "");
    gotoxy(25, 23);
    cputs(iie ? "(c) Emmanuel D." : "(C) EMMANUEL D.");
}


static void text_mode(void)
{
    *(unsigned char *)0xC051 = 0;           /* TEXT */
    cols = 40;
    if (can80 && !want40 && videomode(VIDEOMODE_80COL) != -1)
        cols = 80;
    else if (can80)
        videomode(VIDEOMODE_40COL);
    mt = enh;
    clrscr();
}

static void mode40(void)
{
    if (cols == 80)
        videomode(VIDEOMODE_40COL);
    cols = 40;
}

/* ------------------------------------------------------------ pages */

static void parse(void)
{
    char *s = page;
    nlines = 0;
    while (*s && nlines < LINES_MAX) {
        line[nlines++] = s;
        while (*s && *s != '\n')
            ++s;
        if (*s) {
            if (s > page && s[-1] == '\r')
                s[-1] = 0;
            *s++ = 0;
        }
    }
}

/* field k (0 = the kind letter) of line l, copied into out */
static char *field(char *l, unsigned char k, char *out, unsigned char cap)
{
    unsigned char n = 0;
    while (k && *l) {
        if (*l++ == '|')
            --k;
    }
    while (*l && *l != '|' && n < cap - 1)
        out[n++] = *l++;
    out[n] = 0;
    return out;
}

static char *rest(char *l, unsigned char k)
{
    while (k && *l)
        if (*l++ == '|')
            --k;
    return l;
}

static unsigned char is_item(char *l)
{
    return (l[0] == 'I' || l[0] == 'P' || l[0] == 'Q') && l[1] == '|';
}

/* Layout. 40 columns: the page fills rows 2 to 20. 80 columns: a path
   bar, a ruled line, a framed window (rows 3 to 20, text from column 4),
   numbered items, the message and the key help under it. */
static unsigned char body_top, body_rows, body_x, body_w;

static unsigned char item_row[LINES_MAX];
static unsigned char item_num[LINES_MAX];

static void draw_line(unsigned char i, unsigned char sel)
{
    static char b[81];
    static char lab[78];
    char *l = line[i];
    unsigned char y = item_row[i];
    if (y == 0xFF)
        return;
    if (is_item(l)) {
        field(l, 1, lab, sizeof lab);
        if (cols == 80) {
            if (item_num[i])
                sprintf(b, " %u  %s", item_num[i], lab);
            else
                sprintf(b, "    %s", lab);
        } else {
            strcpy(b, sel ? " " : "  ");
            strcat(b, lab);
        }
        put_at(body_x, y, b, body_w, sel);
    } else {
        strcpy(b, " ");
        strncat(b, l + 2, body_w - 2);
        put_at(body_x, y, b, body_w, l[0] == 'U');
    }
}

/* the path: the titles of the pages that led here */
static char htitle[HIST_MAX][24];

static void draw_page(unsigned char sel)
{
    unsigned char i, n, y;
    static char t[81];
    clrscr();
    if (nhist) {
        strncpy(htitle[nhist - 1], title ? title : "", 23);
        htitle[nhist - 1][23] = 0;
    }
    body_top = 2;
    body_rows = 19;
    body_x = 0;
    body_w = 40;
    if (cols == 80) {
        body_top = 3;
        body_rows = 17;
        body_x = 3;
        body_w = 74;
        strcpy(t, " ]CoED\177");
        for (i = nhist > 4 ? nhist - 4 : 0; i < nhist; ++i) {
            strcat(t, i == 0 ? " : " : " > ");
            strcat(t, htitle[i]);
        }
        bar(0, t, demo ? "Demo  (c) Emmanuel D. " : "(c) Emmanuel D. ");
        hline(0, 1, 80, MT_HLINE, '-');
        /* the window: underscores on top (solid on a real Apple, and they
           meet the side bars), bars down the sides, a line under */
        hline(2, 2, 76, 0, '_');
        for (y = 3; y < 20; ++y) {
            glyph(2, y, MT_LEFT, '|');
            glyph(77, y, MT_RIGHT, '|');
        }
        hline(2, 20, 76, MT_OVER, '-');
    } else {
        strcpy(t, " ]CoED\177 : ");  /* same as in 80 columns */
        strncat(t, title ? title : "", demo ? 24 : 29);
        bar(0, t, demo ? "Demo " : 0);
        if (mt) {
            hline(0, 1, 40, MT_HLINE, '-');
            hline(0, 21, 40, MT_HLINE, '-');
        }
    }
    y = body_top;
    n = 0;
    for (i = 0; i < nlines; ++i) {
        char k = line[i][0];
        item_row[i] = 0xFF;
        item_num[i] = 0;
        if ((k == 'T' || k == 'U' || is_item(line[i])) && y < body_top + body_rows) {
            item_row[i] = y++;
            if (is_item(line[i]) && n < 9)
                item_num[i] = ++n;
        }
    }
    for (i = 0; i < nlines; ++i)
        draw_line(i, i == sel);
    row(22, msg);
    if (cols == 80) {
        strcpy(t, footer ? footer : W(" Return:OK  Esc:Retour", " Return:OK  Esc:Back"));
        strcat(t, W("   1-9:Choix", "   1-9:Pick"));
        bar(23, t, 0);
    } else {
        bar(23, footer ? footer : W(" Return:OK  Esc:Retour", " Return:OK  Esc:Back"), 0);
    }
}

/* a line of text typed at row 22; 0 when Esc */
static unsigned char ask(const char *prompt, unsigned char hide)
{
    unsigned char n = 0, c, x;
    static char p[41];
    strncpy(p, prompt, 30);
    p[30] = 0;
    strcat(p, ": ");
    row(22, p);
    x = strlen(p);
    input[0] = 0;
    for (;;) {
        gotoxy(x + n, 22);
        cursor(1);
        c = cgetc();
        cursor(0);
        if (c == 0x1B)
            return 0;
        if (c == 0x0D)
            break;
        if ((c == 0x08 || c == 0x7F) && n) {
            --n;
            gotoxy(x + n, 22);
            cputc(' ');
        } else if (c >= 0x20 && c < 0x7F && n < sizeof input - 1 && x + n < cols - 1) {
            input[n++] = c;
            gotoxy(x + n - 1, 22);
            cputc(hide ? '*' : c);
        }
        input[n] = 0;
    }
    input[n] = 0;
    return 1;
}

static void append_encoded(char *dst, const char *s)
{
    static const char hex[] = "0123456789ABCDEF";
    char *d = dst + strlen(dst);
    for (; *s; ++s) {
        unsigned char c = *s;
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
            c == '-' || c == '.' || c == '_') {
            *d++ = c;
        } else {
            *d++ = '%';
            *d++ = hex[c >> 4];
            *d++ = hex[c & 15];
        }
    }
    *d = 0;
}

static void go(const char *target, unsigned char push);

static void push_hist(const char *t)
{
    if (nhist == HIST_MAX) {
        memmove(hist[0], hist[1], (HIST_MAX - 1) * URL_MAX);
        memmove(htitle[0], htitle[1], (HIST_MAX - 1) * 24);
        --nhist;
    }
    strncpy(hist[nhist], t, URL_MAX - 1);
    hist[nhist][URL_MAX - 1] = 0;
    ++nhist;
}

static void ask_host(void)
{
    text_mode();
    bar(0, " ]CoED\177", 0);
    gotoxy(0, 3);
    cputs(W(" Adresse de CoED sur le NAS,\r\n avec le port d'ACIM, par exemple\r\n 192.168.1.50:8271",
            " CoED's address on the NAS,\r\n with ACIM's port, for example\r\n 192.168.1.50:8271"));
    if (ask(W("Adresse", "Address"), 0) && input[0]) {
        strcpy(host, input);
        cfg_save();
    }
}

/* Load target into page[], follow R| redirects. */
static unsigned char load(const char *target)
{
    unsigned char i, redirect = 0;
    static char t[URL_MAX];
    strncpy(t, target, URL_MAX - 1);
    t[URL_MAX - 1] = 0;
    for (;;) {
        strcpy(url, "http://");
        strcat(url, host);
        strcat(url, t);
        row(22, W(" Un instant...", " One moment..."));
        msg[0] = 0;
        if (fetch(url))
            return 0;
        parse();
        if (!nlines || strncmp(line[0], "COED1", 5)) {
            sprintf(msg, W("Reponse inattendue (HTTP %u).", "Unexpected answer (HTTP %u)."), http_status);
            return 0;
        }
        title = 0;
        footer = 0;
        redirect = 0;
        for (i = 1; i < nlines && !redirect; ++i) {
            char *l = line[i];
            if (l[1] != '|')
                continue;
            switch (l[0]) {
            case 'H': title = l + 2; break;
            case 'F': footer = l + 2; break;
            case 'M': strncpy(msg, l + 2, 40); msg[40] = 0; break;
            case 'S': if (!demo) { strncpy(token, l + 2, sizeof token - 1); cfg_save(); } break;
            case 'L': en = l[2] == 'e'; break;
            case 'B': if (!demo) boot(l + 2); break;
            case 'W': floppy_write(l + 2, t); redirect = 1; break;
            case 'A': floppy_read(l + 2, t); redirect = 1; break;
            case 'R': strncpy(t, l + 2, URL_MAX - 1); redirect = 1; break;
            }
        }
        if (!redirect)
            break;
        if (nhist)
            strcpy(hist[nhist - 1], t);
    }
    return 1;
}

/* When the NAS cannot be reached: a page of our own. */
static void offline_page(void)
{
    sprintf(page, "COED1\nH|%s\nT|\nT|%s\nT|NAS : %s\nT|\nI|%s|=/a2/\nI|%s|!host\nI|%s|!quit\n",
            W("PAS DE REPONSE", "NO ANSWER"), msg, host,
            W("Reessayer", "Try again"), W("Changer l'adresse du NAS", "Change the NAS address"),
            W("Quitter", "Quit"));
    parse();
    title = line[1] + 2;
    footer = 0;
    nhist = 1;
    strcpy(hist[0], "/a2/");
}

static unsigned char first_item(void)
{
    unsigned char i;
    for (i = 0; i < nlines; ++i)
        if (is_item(line[i]) && item_row[i] != 0xFF)
            return i;
    return 0xFF;
}

static void go(const char *target, unsigned char push)
{
    if (!strcmp(target, "!back")) {
        if (nhist > 1)
            --nhist;
        target = hist[nhist - 1];
        push = 0;
    } else if (push) {
        push_hist(target);
    }
    if (!load(push || nhist == 0 ? target : hist[nhist - 1])) {
        static char keep[41];
        strcpy(keep, msg);
        if (push && nhist > 1) {
            /* keep the error, show the page we came from */
            --nhist;
            if (load(hist[nhist - 1])) {
                strcpy(msg, keep);
                return;
            }
            strcpy(msg, keep);
        }
        offline_page();
        msg[0] = 0;
    }
}

static void run(void)
{
    unsigned char sel, i, c, k;
    static char t[URL_MAX];
    static char f[40];
    char *l;

    push_hist("/a2/");
    if (!load("/a2/")) {                /* while the title screen is up */
        offline_page();
        msg[0] = 0;
    }
    text_mode();
    for (;;) {
        draw_page(0xFF);
        sel = first_item();
        if (sel != 0xFF)
            draw_line(sel, 1);
        for (;;) {
            c = cgetc();
            msg[0] = 0;
            if (c == 0x0B || c == 0x08) {           /* up, or left on a ][+ */
                for (i = sel; i > 0 && sel != 0xFF;) {
                    --i;
                    if (is_item(line[i]) && item_row[i] != 0xFF) {
                        draw_line(sel, 0);
                        sel = i;
                        draw_line(sel, 1);
                        break;
                    }
                }
                continue;
            }
            if (c == 0x0A || c == 0x15) {           /* down, or right */
                for (i = sel + 1; i < nlines && sel != 0xFF; ++i) {
                    if (is_item(line[i]) && item_row[i] != 0xFF) {
                        draw_line(sel, 0);
                        sel = i;
                        draw_line(sel, 1);
                        break;
                    }
                }
                continue;
            }
            t[0] = 0;
            if (c >= '1' && c <= '9') {             /* a numbered item */
                for (i = 0; i < nlines; ++i)
                    if (item_num[i] == c - '0' && item_row[i] != 0xFF && cols == 80) {
                        draw_line(sel, 0);
                        sel = i;
                        draw_line(sel, 1);
                        c = 0x0D;
                        break;
                    }
            }
            if (c == 0x1B) {
                strcpy(t, "!back");
            } else if (c == 0x0D && sel != 0xFF) {
                l = line[sel];
                strncpy(t, rest(l, 2), URL_MAX - 1);
                t[URL_MAX - 1] = 0;
                if (l[0] == 'P' || l[0] == 'Q') {
                    if (!ask(field(l, 1, f, sizeof f), l[0] == 'Q')) {
                        row(22, "");
                        continue;
                    }
                    append_encoded(t, input);
                }
            } else {
                if (c >= 'a' && c <= 'z')
                    c -= 32;
                for (i = 1; i < nlines; ++i) {
                    l = line[i];
                    k = l[2];
                    if (k >= 'a' && k <= 'z')
                        k -= 32;
                    if (l[0] == 'K' && l[1] == '|' && k == c && l[3] == '|') {
                        strncpy(t, l + 4, URL_MAX - 1);
                        t[URL_MAX - 1] = 0;
                        break;
                    }
                }
            }
            if (!t[0])
                continue;
            if (!strcmp(t, "!quit"))
                return;
            if (!strcmp(t, "!cols")) {
                want40 = !want40;
                cfg_save();
                text_mode();
                strcpy(t, hist[nhist - 1]);
                go(t, 0);
                break;
            }
            if (!strncmp(t, "!pic", 4)) {
                show_pic(t + 4);
                strcpy(f, msg);
                strcpy(t, hist[nhist - 1]);
                go(t, 0);
                strcpy(msg, f);
                break;
            }
            if (!strcmp(t, "!acc")) {
                acc = !acc;
                cfg_save();
                strcpy(t, hist[nhist - 1]);
                go(t, 0);
                strcpy(msg, acc ? W(" Accents : oui (jeu francais)", " Accents on")
                                : W(" Accents : non", " Accents off"));
                break;
            }
            if (!strcmp(t, "!host")) {
                ask_host();
                strcpy(t, "/a2/");
                nhist = 0;
            }
            if (t[0] == '=') {
                strcpy(hist[nhist - 1], t + 1);
                go(t + 1, 0);
            } else {
                go(t, strcmp(t, "!back") != 0);
            }
            break;
        }
    }
}

/* The SDK's cogs_start: no background stream (it shares the FIFO), then
   PING, which must show HTTP, and firmware 1.32 or later, the first to
   serve a retained body through handle 2. Never a reset. */
static unsigned char card_ok(void)
{
    unsigned int n;
    if (cogs_view()) {
        strcpy(msg, W(" La carte joue : arretez la musique.", " The card is playing: stop the music."));
        return 0;
    }
    send_frame(0x00, 0, 0);
    if (!wait_reply(0x80, rbuf, sizeof rbuf, &n) || n < 4) {
        strcpy(msg, W(" La carte ne repond pas.", " The card does not answer."));
        return 0;
    }
    if (!(rbuf[3] & 0x04)) {
        strcpy(msg, W(" Cette carte ne fait pas HTTP.", " This card has no HTTP."));
        return 0;
    }
    if (rbuf[0] < 1 || (rbuf[0] == 1 && rbuf[1] < 32)) {
        sprintf(msg, W(" Carte %u.%02u : mettez-la a jour.", " Card %u.%02u: please update it."), rbuf[0], rbuf[1]);
        return 0;
    }
    return 1;
}

/* ProDOS starts us with an empty prefix: a bare name then means "on the
   last drive used". Once floppies change in the drives (disk.c), COED.CFG
   could land on someone's disk, so name our own volume from the start. */
static void home_volume(void)
{
    static char p[65];
    if (getcwd(p, sizeof p) && p[0])
        return;
    if (getdevicedir(getcurrentdevice(), p, sizeof p))
        chdir(p);
}

int main(void)
{
    unsigned char s;
    iie = get_ostype() >= APPLE_IIE;
    gs = get_ostype() >= APPLE_IIGS;
    enh = get_ostype() >= APPLE_IIEENH;
    aux128 = iie && (*(unsigned char *)0xBF98 & 0x30) == 0x30;   /* MACHID: 128K */
    allow_lowercase(iie);
    can80 = iie && videomode(VIDEOMODE_80COL) != -1;
    if (can80)
        videomode(VIDEOMODE_40COL);
    cursor(0);
    home_volume();
    cfg_load();
    title_screen(W(" Recherche de la carte CoGS...", " Looking for the CoGS card..."));
    s = cogs_find();
    if (!s) {
        FILE *f;
        title_screen(gs ? W(" Pas de carte : slot sur Your Card ?", " No card: is the slot on Your Card?")
                        : W(" Pas de carte CoGS dans cet Apple II.", " No CoGS card in this Apple II."));
        f = fopen(demo_name(), "r");
        if (f) {
            fclose(f);
            row(22, W(" D : voir la demo    Esc : quitter", " D: see the demo    Esc: quit"));
        }
        if (!f || (cgetc() | 0x20) != 'd') {
            if (!f)
                cgetc();
            text_mode();
            return 0;
        }
        demo = 1;
        run();
        mode40();
        *(unsigned char *)0xC051 = 0;
        clrscr();
        return 0;
    }
    if (!card_ok()) {
        title_screen(msg);
        cgetc();
        text_mode();
        return 0;
    }
    if (!host[0] && !host_from(0x5A, host) && !host_from(0x54, host)) {
        ask_host();
        if (!host[0]) {
            text_mode();
            return 0;
        }
    } else {
        static char st[41];
        sprintf(st, W(" Carte en slot %u, NAS %s", " Card in slot %u, NAS %s"), s, host);
        title_screen(st);
    }
    if (!cogs_link()) {
        unsigned int w;
        title_screen(W(" Attente du reseau...", " Waiting for the network..."));
        for (w = 0; w < 60000u && !cogs_link(); ++w)
            ;
    }
    run();
    mode40();
    *(unsigned char *)0xC051 = 0;
    clrscr();
    return 0;
}

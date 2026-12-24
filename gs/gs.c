/*
 * COEDGS.SYSTEM - CoED on the Apple IIGS, in Super Hi-Res with the mouse.
 *
 * A ProDOS 8 system program: it starts from its own small disk or from the
 * Finder, with no GS/OS needed. The logic is C (cc65); the drawing is 65816
 * code writing straight to bank $E1 (gfx.s).
 *
 * Like COED.SYSTEM it is a thin client, a small graphics terminal: CoED, on
 * the NAS, lays out every page (coed/gs.py) and this program draws it, moves
 * the pointer and the selection, asks for text, shows the box covers and
 * boots the disk you pick. A new CoED brings new pages without a new disk.
 *
 * The page: one drawing order per line, "kind|field|field...", ISO 8859-1,
 * at most PAGE_MAX bytes. Coordinates are pixels on the 320 x 200 screen,
 * x even for text; colors are 0 to 15 (see base_pal).
 *   COEDG1                       first line, always
 *   B|x|y|w|h|p|q                a filled box, p/q = pixel pairs (even/odd lines)
 *   O|x|y|w|h|c                  the outline of a box
 *   T|x|y|c|text   X|x|y|c|text  text, text twice as big
 *   G|x|y|n                      the ]CoED mark, n times 5x7
 *   I|x|y|w|h|style|label|target|preview     something to click or select
 *   P|x|y|w|h|style|label|target|prompt      the same, asks for text first,
 *   Q|...                                    typed text hidden (a PIN)
 *        style 0 a list row, 1 a button, 2 the default button, 3 a menu;
 *        +16 selected when the page opens
 *   C|x|y|target                 a picture to load there
 *   D|x|y                        where the preview of the selected row goes
 *   K|c|target                   key c opens target (< and > are the arrows)
 *   F|text   M|text              the key help, a message, in the bottom line
 *   S|token  L|fr or en          keep the session token, the language
 *   R|target                     open target in place of this page
 *   Z|url                        boot this disk image now
 *   W|key|blocks|name            write this disk to a real floppy (floppy.c)
 *   A|id|name                    read a real floppy for the NAS (floppy.c)
 * A target is a path on the NAS; "=" first replaces the current page; "*"
 * first is a full-screen picture; "!back", "!quit", "!host" are done here.
 *
 * A picture (page and preview): 'C' 'G' width/2, height, palettes, lines of
 * text, then the lines (length, +128 for a title, text), the palettes (32 bytes each, stored
 * from palette 1 up), the palette number of each row, the pixels.
 * A full-screen picture: 512 bytes of palettes, 200 SCBs, 32000 of pixels.
 *
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#include <apple2.h>
#include <conio.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <device.h>

#include "gs.h"

#define PAGE_MAX 6000
#define LINES_MAX 120
#define ITEMS_MAX 40
#define HIST_MAX 12
#define CHUNK 1024
#define CFG "COED.CFG"
#define LF 0x0A

#define SCB 0x9D00u
#define PAL 0x9E00u

/* ------------------------------------------------------------ state */

/* $0800 to $1FFF is free for a ProDOS 8 system program: the page lives there */
#pragma bss-name(push, "LOWBSS")
unsigned char page[PAGE_MAX + 16];
#pragma bss-name(pop)
static unsigned char *line[LINES_MAX];
static unsigned char nlines;
static unsigned char chunk[CHUNK];
static unsigned int chunk_n, chunk_at;      /* what is in chunk[], what is used */
static unsigned char body_end;
static unsigned char rbuf[64];
static char host[64];
static char token[120];
static char hist[HIST_MAX][URL_MAX];
static unsigned char hsel[HIST_MAX];        /* the selection, for the way back */
static unsigned char nhist;
static char input[60];
static unsigned char en;
static unsigned char timed_out;
unsigned int http_status;
char msg[53];
static char *footer;

struct item items[ITEMS_MAX];
unsigned char nitems;
unsigned char sel;

static unsigned char pics[4];               /* the C lines still to load */
static unsigned char npics, picn;
static unsigned int prev_x;
static unsigned char prev_y, prev_on, prev_due;

static unsigned char mdown;
unsigned char mclick, mrel;   /* the button: pressed, released */
static unsigned char cur_shown;
static unsigned char vbl, ticks;

/* the colors: 0 black, 1 white, 2 and 3 the desktop, 4 grey, 5 pale yellow,
   6 gold, 7 to 11 the other stripes (green orange red purple blue), 12 light
   grey, 13 chip purple. Pictures bring palettes that keep 0 to 6. */
static const unsigned int base_pal[16] = {
    0x000, 0xFFF, 0x56C, 0x45B, 0x777, 0xFFD, 0xFB0, 0x5B4,
    0xF80, 0xE33, 0x939, 0x09D, 0xDDD, 0x94D, 0x2D5, 0x333 };
static const unsigned char stripe[7] = { 7, 6, 8, 9, 9, 10, 11 };

const char *W(const char *fr, const char *eng)
{
    return en ? eng : fr;
}

/* ------------------------------------------------------------ drawing */

void fill(unsigned int x, unsigned int y, unsigned int w, unsigned int h, unsigned char p, unsigned char q)
{
    g_x = x;
    g_y = y;
    g_w = w;
    g_h = h;
    g_p0 = p;
    g_p1 = q;
    g_fill();
}

void solid(unsigned int x, unsigned int y, unsigned int w, unsigned int h, unsigned char c)
{
    c |= c << 4;
    fill(x, y, w, h, c, c);
}

void outline(unsigned int x, unsigned int y, unsigned int w, unsigned int h, unsigned char c)
{
    solid(x, y, w, 1, c);
    solid(x, y + h - 1, w, 1, c);
    solid(x, y, 1, h, c);
    solid(x + w - 1, y, 1, h, c);
}

/* text never runs off the right side: cut to what fits */
void text(unsigned int x, unsigned int y, unsigned char c, const char *s)
{
    static char b[54];
    unsigned char n = (unsigned char)((320 - x) / 6);
    if (n > 53)
        n = 53;
    strncpy(b, s, n);
    b[n] = 0;
    g_x = x & 0xFFFE;
    g_y = y;
    g_p0 = c | (c << 4);
    g_s = b;
    g_text();
}

static void text2(unsigned int x, unsigned int y, unsigned char c, const char *s)
{
    static char b[27];
    unsigned char n = (unsigned char)((320 - x) / 12);
    if (n > 26)
        n = 26;
    strncpy(b, s, n);
    b[n] = 0;
    g_x = x & 0xFFFE;
    g_y = y;
    g_p0 = c | (c << 4);
    g_s = b;
    g_text2();
}

/* the ]CoED mark: ED in the six stripes, then the cursor block */
void mark(unsigned int x, unsigned int y, unsigned char n, unsigned char ink)
{
    static const char name[6] = "]CoED";
    unsigned char i, r, b, k, run;
    const unsigned char *g;
    for (i = 0; i < 5; ++i) {
        g = font + ((unsigned int)name[i] << 3);
        for (r = 0; r < 7; ++r) {
            b = g[r];
            for (k = 0; k < 6; ++k) {
                if (!(b & (0x20 >> k)))
                    continue;
                run = 1;
                while (k + run < 6 && (b & (0x20 >> (k + run))))
                    ++run;
                solid(x + (unsigned int)(i * 6 + k) * n, y + r * n, run * n, n, i >= 3 ? stripe[r] : ink);
                k += run;
            }
        }
    }
    solid(x + 30u * n, y, 5 * n, 7 * n, ink);
}

static void to_e1(unsigned int d, const void *s, unsigned int n)
{
    g_d = d;
    g_s = s;
    g_w = n;
    g_copy();
}

/* every line back to palette 0 */
void plain_lines(void)
{
    static unsigned char z[200];
    to_e1(SCB, z, 200);
    to_e1(PAL, base_pal, 32);
}

/* ------------------------------------------------------------ pointer */

void cur_show(void)
{
    if (!cur_shown) {
        cur_draw();
        cur_shown = 1;
    }
}

void cur_hide(void)
{
    if (cur_shown) {
        cur_erase();
        cur_shown = 0;
    }
}

void cur_set(unsigned char shape)
{
    unsigned char s = cur_shown;
    if (shape != cur_shape) {
        cur_hide();
        cur_shape = shape;
        if (s)
            cur_show();
    }
}

/* the mouse and the clock; called whenever the program waits */
void poll(void)
{
    int v;
    unsigned char b = IO(0xC019) & 0x80;    /* flips twice a frame */
    if (b != vbl) {
        vbl = b;
        ++ticks;
    }
    if (!mouse_read())
        return;
    if (mouse_dx || mouse_dy) {
        if (cur_shown)
            cur_erase();
        v = (int)cur_x + mouse_dx;
        cur_x = v < 0 ? 0 : (v > 319 ? 319 : v);
        v = (int)cur_y + mouse_dy;
        cur_y = v < 0 ? 0 : (v > 199 ? 199 : v);
        if (cur_shown)
            cur_draw();
    }
    if (!mouse_up && !mdown) {
        mdown = 1;
        mclick = 1;
    } else if (mouse_up && mdown) {
        mdown = 0;
        mrel = 1;
    }
}

unsigned char key(void)
{
    unsigned char c = IO(0xC000);
    if (!(c & 0x80))
        return 0;
    IO(0xC010) = 0;
    return c & 0x7F;
}

/* the person did something: leave a picture for later */
static unsigned char impatient(void)
{
    return mclick || (IO(0xC000) & 0x80);
}

/* ------------------------------------------------------------ the card */

static unsigned char getb(void)
{
    unsigned int a;
    if (timed_out)
        return 0;
    if (card_avail())
        return card_rd();
    /* the card always answers; about 40 s guard against a fault */
    vbl = IO(0xC019) & 0x80;
    ticks = 0;
    for (a = 0; a < 4800;) {
        if (card_avail())
            return card_rd();
        poll();
        if (ticks) {
            a += ticks;
            ticks = 0;
        }
    }
    timed_out = 1;
    card_resync();
    return 0;
}

/* a command: its first n bytes, with more to come after them */
static void send_part(unsigned char op, const unsigned char *p, unsigned int n, unsigned int more)
{
    unsigned int all = n + more;
    if (card_put(op) && card_put((unsigned char)all) && card_put((unsigned char)(all >> 8)))
        card_send(p, n);
}

static void send_frame(unsigned char op, const unsigned char *p, unsigned int n)
{
    send_part(op, p, n, 0);
}

/* One frame: its opcode, its length in *n, the first cap bytes in dst. */
static unsigned char recv_frame(unsigned char *dst, unsigned int cap, unsigned int *n)
{
    unsigned char op, lo;
    unsigned int len, i;
    timed_out = 0;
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

/* The reply op, past at most 16 events that do not concern us. */
static unsigned char wait_reply(unsigned char op, unsigned char *dst, unsigned int cap, unsigned int *n)
{
    unsigned char got, k;
    for (k = 0; k < 16; ++k) {
        got = recv_frame(dst, cap, n);
        if (timed_out || got == 0x93)
            return 0;
        if (got == op)
            return 1;
    }
    return 0;
}

/* An HTTP request to http://host/target. flags: 0x04, the card keeps the
   answer (RETAIN); 0x10, it drops it (DISCARD), only http_status matters.
   0, or 1 with msg set. */
unsigned char http(const char *method, const char *target, unsigned char flags,
                   const unsigned char *data, unsigned int len)
{
    static unsigned char req[URL_MAX + 320];
    unsigned int n, k, hl;
    unsigned char op, ul, ev = 0;
    char *h;

    chunk_n = chunk_at = 0;
    body_end = 0;
    req[0] = 0;                             /* socket 0 */
    req[1] = flags;
    n = strlen(method);
    req[2] = (unsigned char)n;
    memcpy(req + 3, method, n);
    n += 4;                                 /* past the length of the address */
    h = (char *)req + n;
    strcpy(h, "http://");
    strcat(h, host);
    strcat(h, target);
    ul = (unsigned char)strlen(h);
    req[n - 1] = ul;
    n += ul;
    h = (char *)req + n + 2;
    strcpy(h, "X-CoED-M: gs\nX-CoED-F: 1");  /* F: knows W| and A| */
    strcat(h, en ? "\nX-CoED-L: en\n" : "\nX-CoED-L: fr\n");
    if (token[0]) {
        strcat(h, "X-CoED-A2: ");
        strcat(h, token);
        strcat(h, "\n");
    }
    hl = strlen(h);
    req[n++] = (unsigned char)hl;
    req[n++] = (unsigned char)(hl >> 8);
    n += hl;
    req[n++] = (unsigned char)len;
    req[n++] = (unsigned char)(len >> 8);
    send_part(0x20, req, n, len);
    if (len)
        card_send(data, len);

    for (;;) {
        op = recv_frame(rbuf, sizeof rbuf, &k);
        if (timed_out || ++ev > 32) {
            strcpy(msg, W("La carte ne r\xE9pond pas.", "The card does not answer."));
            return 1;
        }
        if (op == 0x95 && rbuf[0] == 0)
            break;
        if (op == 0x93 && (rbuf[0] == 0 || rbuf[0] == 0xFF)) {
            switch (rbuf[1]) {
            case 1: strcpy(msg, W("Pas de r\xE9seau (Wi-Fi ?)", "No network (Wi-Fi?)")); break;
            case 3: strcpy(msg, W("Le NAS ne r\xE9pond pas.", "The NAS does not answer.")); break;
            case 4: strcpy(msg, W("Le NAS refuse (CoED arr\xEAt\xE9 ?)", "The NAS refuses (CoED off?)")); break;
            default: sprintf(msg, W("Erreur de la carte : %u", "Card error: %u"), rbuf[1]);
            }
            return 1;
        }
    }
    http_status = rbuf[1] | ((unsigned int)rbuf[2] << 8);
    return 0;
}

static unsigned char fetch(const char *target)
{
    return http("GET", target, 0x04, 0, 0);
}

/* The next piece of the body into chunk[]. 0 at the end or on a fault.
   STREAM_READ on handle 2 is the way that also works when the card serves
   the very disk this program started from. */
static unsigned char more(void)
{
    static unsigned char req[3] = { 2, CHUNK & 0xFF, CHUNK >> 8 };
    unsigned int k, n;
    unsigned char op, got, want, ev, idle;

    chunk_n = chunk_at = 0;
    for (idle = 0; idle < 50 && !body_end; ++idle) {
        send_frame(0x71, req, 3);
        timed_out = 0;
        for (ev = 0;; ++ev) {
            op = getb();
            k = getb();
            k |= (unsigned int)getb() << 8;
            if (timed_out || op == 0x93 || ev > 16) {
                while (k-- && !timed_out)
                    getb();
                body_end = 1;
                return 0;
            }
            if (op == 0xF1)
                break;
            while (k-- && !timed_out)       /* an event in front: skip it */
                getb();
        }
        for (n = 0; n < 6 && n < k; ++n)
            rbuf[n] = getb();
        k = k > 6 ? k - 6 : 0;
        n = 0;
        while (n < k && !timed_out) {
            if (n >= CHUNK) {               /* cannot happen: we asked for less */
                getb();
                ++n;
                continue;
            }
            want = k - n > 200 ? 200 : (unsigned char)(k - n);
            if (want > CHUNK - n)
                want = (unsigned char)(CHUNK - n);
            got = card_burst(chunk + n, want);
            if (got)
                n += got;
            else
                chunk[n++] = getb();
        }
        if (timed_out || rbuf[1] != 0 || (rbuf[2] & 2))
            body_end = 1;
        if (timed_out)
            return 0;
        if (k) {
            chunk_n = k > CHUNK ? CHUNK : k;
            return 1;
        }
    }
    return 0;
}

/* exactly n bytes of the body, or 0 */
unsigned char body(unsigned char *dst, unsigned int n)
{
    unsigned int k;
    while (n) {
        if (chunk_at == chunk_n && !more())
            return 0;
        k = chunk_n - chunk_at;
        if (k > n)
            k = n;
        memcpy(dst, chunk + chunk_at, k);
        chunk_at += k;
        dst += k;
        n -= k;
    }
    return 1;
}

/* A stored URL of the card (CAT_URL_GET $5A, VOL_URL_GET $54): its host and
   port when it is a share on the local network. */
static unsigned char host_from(unsigned char op)
{
    unsigned char *r = chunk;               /* free: nothing is being read */
    unsigned int n;
    unsigned char i;
    char *s = (char *)r + 1;
    send_frame(op, 0, 0);
    if (!wait_reply(op | 0x80, r, 256, &n) || n < 1)
        return 0;
    r[1 + r[0]] = 0;
    if (strncmp(s, "http://", 7) != 0)
        return 0;                           /* https: a2cogs.com, not the NAS */
    s += 7;
    for (i = 0; s[i] && s[i] != '/' && i < sizeof host - 1; ++i)
        host[i] = s[i];
    host[i] = 0;
    return i;
}

/* Unit 1 of the card takes the image, then the slot starts, as PR#n does. */
static void boot(const char *u)
{
    unsigned int n;
    unsigned char k, ul = (unsigned char)strlen(u);
    chunk[0] = ul;
    memcpy(chunk + 1, u, ul);
    send_frame(0x53, chunk, ul + 1);
    if (!wait_reply(0xD3, rbuf, 4, &n) || rbuf[0] != 0) {
        if (rbuf[0] == 20)
            strcpy(msg, W("Ce disque est d\xE9j\xE0 mont\xE9 ailleurs.", "That disk is mounted on another unit."));
        else
            sprintf(msg, W("La carte refuse ce disque (%u).", "The card refuses this disk (%u)."), rbuf[0]);
        return;
    }
    cur_hide();
    /* text page 1 blank, 40 columns, plain characters: what a boot expects */
    for (k = 0; k < 8; ++k)
        memset((void *)(0x400u + ((unsigned int)k << 7)), 0xA0, 120);
    IO(0xC051) = 0;
    IO(0xC054) = 0;
    IO(0xC00E) = 0;
    IO(0xC00C) = 0;
    IO(0xC000) = 0;
    g_off();
    boot_slot();
}

/* ------------------------------------------------------------ COED.CFG */

/* ProDOS's file buffer is at $0800 (apple2-iobuf-0800.o), over page[]: these
   two run only when the page is done with. */

static void cfg_load(void)
{
    char *b = (char *)chunk;
    char *l, *e;
    unsigned int n;
    FILE *f = fopen(CFG, "rb");
    if (!f)
        return;
    n = fread(b, 1, 299, f);
    fclose(f);
    b[n] = 0;
    for (l = b; *l; l = e) {                /* lines end with CR (or LF) */
        for (e = l; *e && *e != 0x0D && *e != LF; ++e)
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
    }
}

static void cfg_save(void)
{
    FILE *f;
    _filetype = PRODOS_T_TXT;
    f = fopen(CFG, "wb");
    if (!f)
        return;                             /* write-protected disk: fine */
    fprintf(f, "HOST=%s\x0DTOKEN=%s\x0DLANG=%s\x0D", host, token, en ? "EN" : "FR");
    fclose(f);
}

/* ------------------------------------------------------------ pages */

/* Lines and fields end with 0 from here on, so a page can be drawn again. */
static void parse(void)
{
    unsigned char *s = page;
    nlines = 0;
    while (*s && nlines < LINES_MAX) {
        line[nlines++] = s;
        while (*s && *s != LF) {
            if (*s == '|')
                *s = 0;
            ++s;
        }
        if (*s)
            *s++ = 0;
    }
    /* so that reading a field that is not there finds an empty one */
    memset(s, 0, 8);
}

char *fp;                            /* the next field of a line */

char *str(void)
{
    char *s = fp;
    fp += strlen(fp) + 1;
    return s;
}

unsigned int num(void)
{
    unsigned int v = 0;
    while (*fp >= '0' && *fp <= '9')
        v = v * 10 + (*fp++ - '0');
    while (*fp)
        ++fp;
    ++fp;
    return v;
}

void draw_item(unsigned char i, unsigned char on)
{
    struct item *t = &items[i];
    unsigned int tx;
    unsigned char style = t->style;
    if (style == 0) {
        solid(t->x, t->y, t->w, t->h, on ? 0 : 1);
        text(t->x + 2, t->y + 1, on ? 1 : 0, t->label);
        return;
    }
    tx = strlen(t->label) * 6;
    tx = t->x + (t->w > tx ? (t->w - tx) / 2 : 0);
    if (style == 3) {
        solid(t->x, t->y, t->w, t->h, on ? 0 : 1);
        text(tx, t->y + 2, on ? 1 : 0, t->label);
        return;
    }
    /* a button: rounded, black while it is the selection */
    solid(t->x + 2, t->y, t->w - 4, t->h, 0);
    solid(t->x, t->y + 2, t->w, t->h - 4, 0);
    solid(t->x + 1, t->y + 1, t->w - 2, t->h - 2, 0);
    if (!on)
        solid(t->x + 2, t->y + 1, t->w - 4, t->h - 2, 1);
    if (!on)
        solid(t->x + 1, t->y + 2, t->w - 2, t->h - 4, 1);
    text(tx, t->y + (t->h - 7) / 2, on ? 1 : 0, t->label);
}

/* the ring around the default button */
void ring(struct item *t)
{
    solid(t->x - 1, t->y - 3, t->w + 2, t->h + 6, 0);
    solid(t->x - 3, t->y - 1, t->w + 6, t->h + 2, 0);
    solid(t->x - 2, t->y - 2, t->w + 4, t->h + 4, 0);
    solid(t->x - 1, t->y - 2, t->w + 2, t->h + 4, 1);
    solid(t->x - 2, t->y - 1, t->w + 4, t->h + 2, 1);
}

static void status_line(void)
{
    const char *f = footer ? footer : W("Return : ouvrir   Esc : retour", "Return: open   Esc: back");
    solid(0, 188, 320, 1, 0);
    solid(0, 189, 320, 11, 1);
    if (msg[0])
        text(4, 191, 9, msg);
    else
        text(4, 191, 4, f);
    /* the discreet signature of the ED family, when there is room */
    if (strlen(msg[0] ? msg : f) < 38)
        text(228, 191, 12, "(c) Emmanuel D.");
}

static void draw_page(void)
{
    unsigned char i, c;
    unsigned int x, y, w, h;
    cur_hide();
    plain_lines();
    nitems = 0;
    npics = picn = 0;
    prev_on = 0;
    footer = 0;
    for (i = 1; i < nlines; ++i) {
        fp = (char *)line[i] + 2;
        if (line[i][1])
            continue;
        switch (c = line[i][0]) {
        case 'B':
            x = num();
            y = num();
            w = num();
            h = num();
            c = (unsigned char)num();
            fill(x, y, w, h, c, (unsigned char)num());
            break;
        case 'O':
            x = num();
            y = num();
            w = num();
            h = num();
            outline(x, y, w, h, (unsigned char)num());
            break;
        case 'T':
        case 'X':
            x = num();
            y = num();
            w = num();
            if (c == 'T')
                text(x, y, (unsigned char)w, fp);
            else
                text2(x, y, (unsigned char)w, fp);
            break;
        case 'G':
            x = num();
            y = num();
            mark(x, y, (unsigned char)num(), 0);
            break;
        case 'I':
        case 'P':
        case 'Q':
            if (nitems < ITEMS_MAX) {
                struct item *t = &items[nitems];
                t->kind = c;
                t->x = num();
                t->y = (unsigned char)num();
                t->w = num();
                t->h = (unsigned char)num();
                t->style = (unsigned char)num();
                t->label = str();
                t->target = str();
                t->extra = str();
                if (t->style & 16) {
                    t->style &= 15;
                    if (sel == NONE)
                        sel = nitems;
                }
                if (t->style == 2)
                    ring(t);
                draw_item(nitems++, 0);
            }
            break;
        case 'C':
            if (npics < 4)
                pics[npics++] = i;
            break;
        case 'D':
            prev_x = num();
            prev_y = (unsigned char)num();
            prev_on = 1;
            break;
        case 'F':
            footer = fp;
            break;
        }
    }
    if (sel >= nitems) {
        for (i = 0; i < nitems && items[i].style == 3; ++i)
            ;
        sel = i < nitems ? i : (nitems ? 0 : NONE);
    }
    if (sel != NONE)
        draw_item(sel, 1);
    prev_due = 1;
    status_line();
    cur_show();
}

/* ------------------------------------------------------------ pictures */

/* is the pointer on one of the h lines from y on? */
unsigned char cur_hits(unsigned char y, unsigned char h)
{
    return cur_shown && y < cur_y + 12 && y + h > cur_y;
}

/* the pointer must not be on the lines a picture is about to replace */
static void put_row(unsigned int d, const unsigned char *s, unsigned int n, unsigned char y)
{
    if (cur_hits(y, 1)) {
        cur_hide();
        to_e1(d, s, n);
        cur_show();
    } else {
        to_e1(d, s, n);
    }
}

/* A picture at x, y with its text lines under it. 0 when it was left for
   later because the person did something. */
static unsigned char load_pic(const char *target, unsigned int x, unsigned char y)
{
    static unsigned char row[160];
    static char t[54];
    unsigned char h[6];
    unsigned char i, n, c;
    unsigned int d;
    cur_set(1);
    i = fetch(target);
    if (i || http_status != 200 || !body(h, 6) || h[0] != 'C' || h[1] != 'G' || h[2] > 160 || y + h[3] > 200) {
        cur_set(0);
        msg[0] = 0;
        return 1;                           /* no picture: the page is fine without */
    }
    cur_hide();
    solid(x, y, (unsigned int)h[2] << 1, h[3], 12);
    if (prev_on && x == prev_x && y == prev_y)
        solid(x, y + h[3] + 2, (unsigned int)h[2] << 1, 179 - y - h[3], 1);
    n = y + h[3] + 4;
    for (i = 0; i < h[5]; ++i) {
        if (!body(row, 1))
            goto out;
        c = row[0] & 0x80 ? 0 : 4;          /* bit 7: a title, in black */
        d = row[0] & 0x7F;
        if (d > 53)
            d = 53;
        if (!body((unsigned char *)t, d))
            goto out;
        t[d] = 0;
        text(x, n, c, t);
        n += 9;
    }
    cur_show();
    for (i = 1; i <= h[4]; ++i) {
        if (!body(row, 32))
            goto out;
        to_e1(PAL + ((unsigned int)i << 5), row, 32);
    }
    {
        static unsigned char scb[200];
        if (!body(scb, h[3]))
            goto out;
        to_e1(SCB + y, scb, h[3]);
    }
    d = 0x2000u + (unsigned int)y * 160 + (x >> 1);
    for (i = 0; i < h[3]; ++i) {
        if (chunk_at == chunk_n && impatient()) {
            cur_set(0);
            return 0;
        }
        if (!body(row, h[2]))
            break;
        put_row(d, row, h[2], y + i);
        d += 160;
        poll();
    }
out:
    cur_show();
    cur_set(0);
    return 1;
}

/* A whole-screen picture (a box cover) until a key or a click. */
static void full_pic(const char *target)
{
    unsigned int d, k;
    cur_set(1);
    if (fetch(target) || http_status != 200 || !more()) {
        cur_set(0);
        if (!msg[0])
            strcpy(msg, W("Pas d'image pour ce disque.", "No picture for this disk."));
        cur_hide();
        status_line();
        cur_show();
        return;
    }
    cur_hide();
    solid(0, 0, 320, 200, 0);
    to_e1(PAL, chunk, 512);                 /* the first piece holds it all */
    to_e1(SCB, chunk + 512, 200);
    chunk_at = 712;
    d = 0x2000;
    do {
        k = chunk_n - chunk_at;
        if (k > 0x9D00u - d)
            k = 0x9D00u - d;
        if (k)
            to_e1(d, chunk + chunk_at, k);
        d += k;
        poll();
        if (impatient())
            break;
    } while (d < 0x9D00u && more());
    mclick = 0;
    while (!impatient())
        poll();
    key();
    mclick = mrel = 0;
    cur_set(0);
    draw_page();
}

/* ------------------------------------------------------------ typed text */

/* A dialog that asks for a line of text. 0 when cancelled. */
static unsigned char ask(const char *prompt, unsigned char hide)
{
    unsigned char n = 0, c, r = 2;
    char one[2];
    static char shown[41];
    cur_hide();
    fill(44, 66, 240, 66, 0x33, 0x33);
    solid(40, 62, 240, 66, 1);
    outline(40, 62, 240, 66, 0);
    outline(42, 64, 236, 62, 0);
    text(50, 70, 0, prompt);
    outline(50, 82, 220, 14, 0);
    text(50, 104, 4, W("Return : valider", "Return: OK"));
    text(50, 114, 4, W("Esc ou clic dehors : annuler", "Esc or click outside: cancel"));
    one[1] = 0;
    input[0] = 0;
    cur_show();
    while (r == 2) {
        cur_hide();
        solid(52, 84, 216, 10, 1);
        c = n > 34 ? n - 34 : 0;            /* the end of a long line */
        strcpy(shown, input + c);
        if (hide)
            for (c = 0; shown[c]; ++c)
                shown[c] = 4;
        text(54, 86, 0, shown);
        solid(54 + 6 * strlen(shown), 85, 5, 8, 0);
        cur_show();
        for (;;) {
            poll();
            if (mclick) {
                mclick = 0;
                if (cur_x < 40 || cur_x >= 280 || cur_y < 62 || cur_y >= 128)
                    c = 0x1B;
                else
                    continue;
            } else {
                c = key();
            }
            if (c)
                break;
        }
        if (c == 0x1B)
            r = 0;
        else if (c == 0x0D)
            r = 1;
        else if ((c == 0x08 || c == 0x7F) && n)
            input[--n] = 0;
        else if (c >= 0x20 && c < 0x7F && n < sizeof input - 1) {
            input[n++] = c;
            input[n] = 0;
        }
    }
    mrel = 0;
    return r;
}

static void append_encoded(char *dst, const char *s)
{
    static const char hex[] = "0123456789ABCDEF";
    char *d = dst + strlen(dst);
    unsigned char c;
    for (; (c = *s) != 0 && d < dst + URL_MAX - 4; ++s) {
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

/* ------------------------------------------------------------ navigation */

static void push_hist(const char *t)
{
    if (nhist == HIST_MAX) {
        memmove(hist[0], hist[1], (HIST_MAX - 1) * URL_MAX);
        memmove(hsel, hsel + 1, HIST_MAX - 1);
        --nhist;
    }
    strncpy(hist[nhist], t, URL_MAX - 1);
    hist[nhist][URL_MAX - 1] = 0;
    hsel[nhist] = NONE;
    ++nhist;
}

/* Bring target into page[], follow R lines. 0 on failure, msg says why. */
static unsigned char load(const char *target)
{
    static char t[URL_MAX];
    unsigned char i, again, save;
    unsigned int n;
    strncpy(t, target, URL_MAX - 1);
    t[URL_MAX - 1] = 0;
    msg[0] = 0;
    for (;;) {
        cur_set(1);
        if (fetch(t)) {
            cur_set(0);
            return 0;
        }
        n = 0;
        while (n < PAGE_MAX && more()) {
            if (chunk_n > PAGE_MAX - n)
                chunk_n = PAGE_MAX - n;
            memcpy(page + n, chunk, chunk_n);
            n += chunk_n;
        }
        page[n] = 0;
        cur_set(0);
        if (timed_out) {
            strcpy(msg, W("Lecture interrompue.", "Read interrupted."));
            return 0;
        }
        parse();
        if (!nlines || strcmp((char *)line[0], "COEDG1")) {
            if (http_status == 404)
                strcpy(msg, W("CoED 1.22 ou plus r\xE9" "cent requis sur le NAS.", "CoED 1.22 or later needed on the NAS."));
            else
                sprintf(msg, W("R\xE9ponse inattendue (HTTP %u).", "Unexpected answer (HTTP %u)."), http_status);
            return 0;
        }
        again = save = 0;
        for (i = 1; i < nlines; ++i) {
            char *l = (char *)line[i];
            if (l[1])
                continue;
            switch (l[0]) {
            case 'M': strncpy(msg, l + 2, sizeof msg - 1); break;
            case 'S': strncpy(token, l + 2, sizeof token - 1); save = 1; break;
            case 'L': en = l[2] == 'e'; save = 1; break;
            case 'Z': boot(l + 2); break;
            case 'R': strncpy(t, l + 2, URL_MAX - 1); again = 1; break;
            case 'W':
            case 'A':                       /* they use page[]: nothing left to read here */
                fp = l + 2;
                floppy(l[0] == 'W', t);
                again = 1;
                i = nlines - 1;
                break;
            }
        }
        if (save)
            cfg_save();                     /* page[] is lost: R always follows */
        if (!again)
            return 1;
        if (nhist)
            strcpy(hist[nhist - 1], t);
    }
}

/* No answer from the NAS: a page of our own. */
static void offline_page(void)
{
    sprintf((char *)page,
            "COEDG1\nB|0|0|320|200|34|50\nB|44|34|240|126|51|51\nB|40|30|240|126|17|17\nO|40|30|240|126|0\n"
            "G|52|40|2\nT|52|66|0|%s\nT|52|78|4|NAS : %s\n"
            "I|60|94|200|13|18|%s|/gs/\nI|60|112|200|13|1|%s|!host\nI|60|130|200|13|1|%s|!quit\n",
            msg, host, W("R\xE9" "essayer", "Try again"), W("Changer l'adresse du NAS", "Change the NAS address"),
            W("Quitter", "Quit"));
    parse();
    msg[0] = 0;
    nhist = 0;
    push_hist("/gs/");
}

static void go(const char *target, unsigned char push)
{
    static char keep[sizeof msg];
    if (nhist && !(target[0] == '='))
        hsel[nhist - 1] = sel;
    if (!strcmp(target, "!back")) {
        if (nhist > 1)
            --nhist;
    } else if (target[0] == '=') {
        strcpy(hist[nhist - 1], target + 1);
        hsel[nhist - 1] = NONE;
    } else if (push) {
        push_hist(target);
    }
    if (!load(hist[nhist - 1])) {
        strcpy(keep, msg);
        if (nhist > 1) {
            --nhist;                        /* the page we came from, and why */
            if (!load(hist[nhist - 1]))
                offline_page();
            else
                strcpy(msg, keep);
        } else {
            offline_page();
        }
    }
    sel = hsel[nhist - 1];
    draw_page();
}

static void ask_host(void)
{
    if (ask(W("Adresse du NAS, ex. 192.168.1.50:8271", "NAS address, e.g. 192.168.1.50:8271"), 0) && input[0]) {
        strcpy(host, input);
        cfg_save();
    }
}

void select(unsigned char i)
{
    if (i == sel)
        return;
    cur_hide();
    if (sel != NONE)
        draw_item(sel, 0);
    sel = i;
    draw_item(sel, 1);
    if (msg[0]) {
        msg[0] = 0;
        status_line();
    }
    cur_show();
    prev_due = 1;
    ticks = 0;
}

/* the closest thing in one direction: 0 up, 1 down, 2 left, 3 right */
unsigned char toward(unsigned char dir)
{
    unsigned char i, best = NONE;
    int dx, dy, a, b;
    unsigned int score, top = 0xFFFF;
    struct item *t, *s;
    if (sel == NONE)
        return NONE;
    s = &items[sel];
    for (i = 0; i < nitems; ++i) {
        if (i == sel)
            continue;
        t = &items[i];
        dx = (int)(t->x + (t->w >> 1)) - (int)(s->x + (s->w >> 1));
        dy = (int)(t->y + (t->h >> 1)) - (int)(s->y + (s->h >> 1));
        /* sideways distance counts from edge to edge */
        a = dir < 2 ? dy : dx;
        if (!(dir & 1))
            a = -a;
        if (a <= 2)
            continue;
        if (dir < 2) {
            b = t->x >= s->x + s->w ? t->x - (s->x + s->w) + 1 : (s->x >= t->x + t->w ? s->x - (t->x + t->w) + 1 : 0);
        } else {
            b = dy < 0 ? -dy : dy;
            if (b > 12)
                continue;
        }
        score = a + ((unsigned int)b << 1);
        if (score < top) {
            top = score;
            best = i;
        }
    }
    return best;
}

unsigned char under_pointer(void)
{
    unsigned char i;
    struct item *t = items;
    for (i = 0; i < nitems; ++i, ++t)
        if (cur_x >= t->x && cur_x < t->x + t->w && cur_y >= t->y && cur_y < t->y + t->h)
            return i;
    return NONE;
}

/* open item i. 0: nothing changed; 1: a new page; 2: quit */
static unsigned char follow(const char *target)
{
    static char t[URL_MAX];
    strncpy(t, target, URL_MAX - 1);
    if (!strcmp(t, "!quit"))
        return 2;
    if (!strcmp(t, "!host")) {
        ask_host();
        nhist = 0;
        strcpy(t, "/gs/");
    }
    if (t[0] == '*') {
        full_pic(t + 1);
        return 0;
    }
    go(t, 1);
    return 1;
}

static unsigned char activate(unsigned char i)
{
    static char t[URL_MAX];
    struct item *it = &items[i];
    if (it->kind != 'I') {
        if (!ask(it->extra[0] ? it->extra : it->label, it->kind == 'Q') || !input[0]) {
            draw_page();
            return 0;
        }
        strncpy(t, it->target, URL_MAX - 1);
        append_encoded(t, input);
        return follow(t);
    }
    return follow(it->target);
}

/* the target of hot key c, or 0 */
static char *hot(unsigned char c)
{
    unsigned char i, k;
    if (c >= 'a' && c <= 'z')
        c -= 32;
    for (i = 1; i < nlines; ++i)
        if (line[i][0] == 'K' && !line[i][1]) {
            k = line[i][2];
            if (k == c && !line[i][3])
                return (char *)line[i] + 4;
        }
    return 0;
}

static void run(void)
{
    unsigned char c, i, r, armed = NONE;
    char *t;
    push_hist("/gs/");
    if (!load("/gs/"))
        offline_page();
    sel = NONE;
    draw_page();
    for (;;) {
        poll();
        r = 0;
        if (mclick) {
            mclick = 0;
            i = under_pointer();
            armed = NONE;
            if (i != NONE) {
                if (i == sel || !items[i].extra[0] || items[i].kind != 'I')
                    armed = i;              /* opens when the button comes up */
                select(i);
            }
            continue;
        }
        if (mrel) {
            mrel = 0;
            if (armed != NONE && armed == under_pointer())
                r = activate(armed);
            armed = NONE;
        } else if ((c = key()) != 0) {
            if (c == 0x0B || c == 0x0A || c == 0x08 || c == 0x15) {
                t = c == 0x08 ? hot('<') : (c == 0x15 ? hot('>') : 0);
                if (t) {
                    r = follow(t);
                } else {
                    i = toward(c == 0x0B ? 0 : (c == 0x0A ? 1 : (c == 0x08 ? 2 : 3)));
                    if (i != NONE)
                        select(i);
                }
            } else if (c == 0x1B) {
                r = follow("!back");
            } else if (c == 0x0D) {
                if (sel != NONE)
                    r = activate(sel);
            } else if ((t = hot(c)) != 0) {
                r = follow(t);
            }
        } else if (picn < npics) {
            fp = (char *)line[pics[picn]] + 2;
            g_w = num();
            {
                unsigned int px = g_w;
                unsigned char py = (unsigned char)num();
                if (load_pic(fp, px, py))
                    ++picn;
            }
            ticks = 0;
        } else if (prev_on && prev_due && ticks > 30 && sel != NONE && items[sel].extra[0] && items[sel].kind == 'I') {
            /* the selection rested for a quarter of a second */
            prev_due = 0;
            if (!load_pic(items[sel].extra, prev_x, prev_y))
                prev_due = 1;
            ticks = 0;
        }
        if (r == 2)
            return;
        if (r)
            armed = NONE;
    }
}

/* ------------------------------------------------------------ start */

static void splash_line(const char *s)
{
    unsigned char n = (unsigned char)strlen(s);
    fill(0, 140, 320, 10, 0x22, 0x32);
    text(160 - n * 3, 141, 1, s);
}

static void wait_key(void)
{
    mclick = 0;
    while (!key() && !mclick)
        poll();
    mclick = mrel = 0;
}

/* ProDOS starts us with no prefix, and cc65 then opens files on the last
   drive used: once a floppy was read, that could be the floppy. Name our
   own volume, while it is still the last one. */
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
    unsigned int n;
    if (get_ostype() < APPLE_IIGS) {
        puts("\rCOED FOR THE IIGS: THIS IS NOT A IIGS.\rUSE COED.PO ON THIS APPLE II.");
        cgetc();
        return 0;
    }
    home_volume();
    cfg_load();
    cur_x = 160;
    cur_y = 170;
    mouse_up = 0x80;
    g_on();
    plain_lines();
    fill(0, 0, 320, 200, 0x22, 0x32);
    solid(42, 48, 244, 72, 3);
    solid(38, 44, 244, 72, 1);
    outline(38, 44, 244, 72, 0);
    mark(54, 58, 6, 0);
    text(184, 104, 4, "(c) Emmanuel D.");
    splash_line(W("Recherche de la carte CoGS...", "Looking for the CoGS card..."));
    if (!card_find()) {
        splash_line(W("Pas de carte CoGS dans cet Apple IIGS.", "No CoGS card in this Apple IIGS."));
        wait_key();
        g_off();
        return 0;
    }
    while (card_busy()) {
        splash_line(W("Arr\xEAtez la musique, puis une touche.", "Stop the music, then press a key."));
        wait_key();
    }
    /* PING: firmware, protocol, abilities (bit 2: HTTP) */
    send_frame(0x00, 0, 0);
    if (!wait_reply(0x80, rbuf, 4, &n) || !(rbuf[3] & 0x04)) {
        splash_line(W("La carte ne r\xE9pond pas.", "The card does not answer."));
        wait_key();
        g_off();
        return 0;
    }
    if (rbuf[0] < 2 && (rbuf[0] < 1 || rbuf[1] < 32)) {
        splash_line(W("Carte : firmware 1.32 ou plus r\xE9" "cent requis.", "Card: firmware 1.32 or later needed."));
        wait_key();
        g_off();
        return 0;
    }
    if (!host[0] && !host_from(0x5A) && !host_from(0x54)) {
        ask_host();
        if (!host[0]) {
            g_off();
            return 0;
        }
    }
    if (!card_link()) {
        splash_line(W("Attente du r\xE9seau...", "Waiting for the network..."));
        for (n = 0; n < 3600 && !card_link();) {
            ticks = 0;
            while (!ticks)
                poll();
            ++n;
        }
    }
    sprintf(msg, W("Carte en slot %u, NAS %s", "Card in slot %u, NAS %s"), card_slot, host);
    splash_line(msg);
    msg[0] = 0;
    cur_show();
    run();
    cur_hide();
    g_off();
    return 0;
}

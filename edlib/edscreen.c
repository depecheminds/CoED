/*
 * edscreen.c - the screen of the ED programs: see edscreen.h.
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#include <apple2.h>
#include <conio.h>
#include <ctype.h>

#include "edcogs.h"
#include "edscreen.h"

void __fastcall__ ed_raw(unsigned char c);      /* edglyph.s */

unsigned char ed_lower, ed_mouse, ed_accents;

void ed_screen(void)
{
    char v[4];
    unsigned char t = get_ostype();
    ed_lower = t >= APPLE_IIE;
    ed_mouse = t >= APPLE_IIEENH;
    ed_accents = ed_lower && ed_cfg("ACC", v, sizeof v) && v[0] == '1';
    if (ed_mouse)
        *(unsigned char *)0xC00F = 0;   /* the character set with MouseText */
}

void ed_screen_end(void)
{
    if (ed_mouse)
        *(unsigned char *)0xC00E = 0;
    clrscr();
}

/* the letter behind the second UTF-8 byte of U+00C0 to U+00FF */
static char letter(unsigned char c)
{
    if (ed_accents)
        switch (c) {
        case 0xA0: return '@';          /* a grave */
        case 0xA7: return '\\';         /* c cedilla */
        case 0xA8: return '}';          /* e grave */
        case 0xA9: return '{';          /* e acute */
        case 0xB9: return '|';          /* u grave */
        }
    return "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYTsaaaaaaaceeeeiiiidnooooo/ouuuuyty"[c & 0x3F];
}

void ed_say(unsigned char x, unsigned char y, const char *s)
{
    unsigned char c;
    gotoxy(x, y);
    for (; (c = *s) != 0 && x < 40; ++s) {
        if (c == 0xC3 && s[1])
            c = letter(*++s);
        else if (c >= 0x80) {           /* any other sign: one ? */
            while (((unsigned char)s[1] & 0xC0) == 0x80)
                ++s;
            c = '?';
        }
        cputc(ed_lower ? c : toupper(c));
        ++x;
    }
}

void ed_block(unsigned char x, unsigned char y)
{
    gotoxy(x, y);
    revers(1);
    cputc(' ');
    revers(0);
}

void ed_line(unsigned char y)
{
    unsigned char n;
    gotoxy(0, y);
    for (n = 0; n < 40; ++n)
        if (ed_mouse)
            ed_raw(0x53);               /* a line across the cell */
        else
            cputc('-');
}

void ed_head(const char *title)
{
    /* The French character set has no ]: there, two MouseText cells draw
       it, lines above and below then a bar, as COED.SYSTEM does. */
    if (ed_accents && ed_mouse) {
        gotoxy(0, 0);
        ed_raw(0x5C);
        ed_raw(0x5F);
    } else {
        ed_say(1, 0, "]");
    }
    ed_say(2, 0, "CoED");
    ed_block(6, 0);
    ed_say(8, 0, ":");
    ed_say(10, 0, title);
    ed_line(1);
}

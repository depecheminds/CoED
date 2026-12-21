/*
 * COGSTEST.SYSTEM - the CoGS card test, on its own (ProDOS 8, 40 columns).
 * The test is cardtest.c, the card is edcogs.c and edcogs.s; this file is
 * only the screen and the keys. Runs on the ][+, the //e and the IIGS; on a
 * IIc it says that there is no slot.
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#include <apple2.h>
#include <conio.h>
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

#include "edcogs.h"
#include "cardtest.h"

static unsigned char en;
static unsigned char lower;             /* the machine shows small letters */

static const char *W(const char *fr, const char *eng)
{
    return en ? eng : fr;
}

static void say(unsigned char x, unsigned char y, const char *s)
{
    gotoxy(x, y);
    for (; *s; ++s)
        cputc(lower ? *s : toupper(*s));
}

static void blank(unsigned char y)
{
    cclearxy(0, y, 40);
}

/* state (5) name (10) detail (24): one line a step */
static void line(unsigned char i)
{
    unsigned char y = i + 4;
    blank(y);
    revers(ct[i].state == CT_FAIL);
    switch (ct[i].state) {
    case CT_WAIT: say(1, y, "..."); break;
    case CT_OK:   say(1, y, "OK"); break;
    case CT_FAIL: say(1, y, W("NON", "NO")); break;
    case CT_INFO: say(1, y, "-"); break;
    }
    revers(0);
    say(5, y, ct_name(i, en));
    say(15, y, ct[i].text);
}

static void frame(void)
{
    unsigned char i;
    clrscr();
    say(1, 0, W("CoED - Test de la carte CoGS", "CoED - CoGS card test"));
    chlinexy(0, 1, 40);
    say(1, 2, "NAS :");
    say(7, 2, ct_host[0] ? ct_host : "?");
    for (i = 0; i < CT_STEPS; ++i)
        line(i);
    chlinexy(0, 21, 40);
    say(1, 22, W("R Refaire  N NAS  L English  Q Quitter",
                 "R Redo  N NAS  L Francais  Q Quit"));
    say(24, 23, "(c) Emmanuel D.");
}

static void verdict(void)
{
    const char *l[3];
    unsigned char ok = ct_verdict(en, &l[0], &l[1], &l[2]);
    say(7, 2, ct_host[0] ? ct_host : "?");
    revers(1);
    say(1, 15, ok ? W(" TOUT VA BIEN ", " ALL IS WELL ") : W(" A VOIR ", " TO CHECK "));
    revers(0);
    say(1, 17, l[0]);
    say(1, 18, l[1]);
    say(1, 19, l[2]);
}

/* type the NAS address; Return alone keeps the old one */
static void ask_host(void)
{
    static char b[34];
    unsigned char n = 0;
    char c;
    for (c = 15; c < 20; ++c)
        blank(c);
    say(1, 15, W("Adresse du NAS (ex. 192.168.1.50:8271)", "NAS address (e.g. 192.168.1.50:8271)"));
    cursor(1);
    for (;;) {
        gotoxy(1 + n, 17);
        c = cgetc();
        if (c == CH_ENTER)
            break;
        if (c == CH_ESC) {
            n = 0;
            break;
        }
        if ((c == CH_CURS_LEFT || c == 0x7F) && n) {
            --n;
            cputcxy(1 + n, 17, ' ');
        } else if (n < 32 && (isalnum(c) || c == '.' || c == ':' || c == '-')) {
            b[n] = tolower(c);
            cputcxy(1 + n, 17, lower ? b[n] : toupper(c));
            ++n;
        }
    }
    cursor(0);
    if (n) {
        b[n] = 0;
        strcpy(ct_host, b);
    }
}

int main(void)
{
    char l[8];
    char c;
    unsigned char again = 1;
    lower = get_ostype() >= APPLE_IIE;
    en = ed_cfg("LANG", l, sizeof l) && !strcmp(l, "en");
    ed_cfg("HOST", ct_host, sizeof ct_host);
    for (;;) {
        if (again) {
            memset(ct, 0, sizeof ct);
            for (c = 0; c < CT_STEPS; ++c)
                ct[c].state = CT_SKIP;
            frame();
            ct_run(en, line);
        }
        verdict();
        again = 1;
        c = toupper(cgetc());
        if (c == 'Q' || c == CH_ESC)
            break;
        if (c == 'L')
            en = !en;
        else if (c == 'N')
            ask_host();
        else if (c != 'R')
            again = 0;
    }
    clrscr();
    return 0;
}

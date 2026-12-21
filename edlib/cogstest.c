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
#include "edscreen.h"

static unsigned char en;

static const char *W(const char *fr, const char *eng)
{
    return en ? eng : fr;
}

static void blank(unsigned char y)
{
    cclearxy(0, y, 40);
}

/* state, name, detail: one line a step. A failed step gets a solid block
   in front: inverse letters are hard to read on a real green screen. */
static void line(unsigned char i)
{
    unsigned char y = i + 4;
    blank(y);
    switch (ct[i].state) {
    case CT_WAIT: ed_say(2, y, "..."); break;
    case CT_OK:   ed_say(2, y, "OK"); break;
    case CT_FAIL: ed_block(0, y); ed_say(2, y, W("NON", "NO")); break;
    case CT_INFO: ed_say(2, y, "-"); break;
    }
    ed_say(6, y, ct_name(i, en));
    ed_say(16, y, ct[i].text);
}

static void frame(void)
{
    unsigned char i;
    clrscr();
    ed_head(W("Test de la carte CoGS", "CoGS card test"));
    ed_say(1, 2, "NAS :");
    ed_say(7, 2, ct_host[0] ? ct_host : "?");
    for (i = 0; i < CT_STEPS; ++i)
        line(i);
    ed_line(21);
    ed_say(1, 22, W("R Refaire  N NAS  L English  Q Quitter",
                    "R Redo  N NAS  L Français  Q Quit"));
    if (!en && ed_lower)
        ed_say(1, 23, ed_accents ? "A Accents : oui" : "A Accents : non");
    ed_say(25, 23, "(c) Emmanuel D.");
}

static void verdict(void)
{
    const char *l[3];
    unsigned char ok = ct_verdict(en, &l[0], &l[1], &l[2]);
    ed_say(7, 2, ct_host[0] ? ct_host : "?");
    if (!ok)
        ed_block(0, 15);
    ed_say(2, 15, ok ? W("TOUT VA BIEN", "ALL IS WELL") : W("À VOIR", "TO CHECK"));
    ed_say(2, 17, l[0]);
    ed_say(2, 18, l[1]);
    ed_say(2, 19, l[2]);
}

/* type the NAS address; Return alone keeps the old one */
static void ask_host(void)
{
    static char b[34];
    unsigned char n = 0;
    char c;
    for (c = 15; c < 20; ++c)
        blank(c);
    ed_say(1, 15, W("Adresse du NAS (ex. 192.168.1.50:8271)", "NAS address (e.g. 192.168.1.50:8271)"));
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
            cputcxy(1 + n, 17, ed_lower ? b[n] : toupper(c));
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
    ed_screen();
    en = ed_cfg("LANG", l, sizeof l) && !strcmp(l, "en");
    ed_cfg("HOST", ct_host, sizeof ct_host);
    for (;;) {
        if (again) {
            if (again == 1) {
                memset(ct, 0, sizeof ct);
                for (c = 0; c < CT_STEPS; ++c)
                    ct[c].state = CT_SKIP;
            }
            frame();                    /* 2, accents: same results */
            if (again == 1)
                ct_run(en, line);
        }
        verdict();
        again = 1;
        c = toupper(cgetc());
        if (c == 'Q' || c == CH_ESC)
            break;
        if (c == 'L')
            en = !en;
        else if (c == 'A' && ed_lower && !en) {
            ed_accents = !ed_accents;
            again = 2;
        } else if (c == 'N')
            ask_host();
        else if (c != 'R')
            again = 0;
    }
    ed_screen_end();
    return 0;
}

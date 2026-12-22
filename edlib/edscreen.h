/*
 * edscreen.h - the look the "ED" Apple II programs share, in 40 columns:
 * the ]CoED header with its cursor block, solid lines, French accents.
 * The same as COED.SYSTEM's (a2/coed.c). Link edscreen.c and edglyph.s.
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#ifndef EDSCREEN_H
#define EDSCREEN_H

extern unsigned char ed_lower;          /* small letters: a //e or later */
extern unsigned char ed_mouse;          /* MouseText: enhanced //e, IIc, IIGS */
extern unsigned char ed_accents;        /* 1: the machine has the French
                                           character set and shows accents */

void ed_screen(void);                   /* first: looks at the machine, and
                                           at ACC=1 in COED.CFG */
void ed_screen_end(void);               /* last: the screen as we found it */

/* Text at x, y, as UTF-8. The accents of the French character set are shown
   when ed_accents is on, the others and all of them otherwise lose theirs.
   Do not use @ [ \ ] { | } in text: a French Apple draws other signs. */
void ed_say(unsigned char x, unsigned char y, const char *s);

void ed_head(const char *title);        /* rows 0 and 1: ]CoED[block] : title */
void ed_line(unsigned char y);          /* a solid line across */
void ed_block(unsigned char x, unsigned char y);  /* one solid cell */

#endif

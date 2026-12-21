/*
 * cardtest.h - the CoGS card test, without a screen of its own: any ED
 * program (COGSTEST, DiagED-II...) runs it and shows the results its way.
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#ifndef CARDTEST_H
#define CARDTEST_H

enum { CT_CARD, CT_TALK, CT_CHIP, CT_POWER, CT_NET, CT_SIGNAL, CT_WEB, CT_TLS,
       CT_NAS, CT_COED, CT_STEPS };

enum { CT_WAIT, CT_SKIP, CT_INFO, CT_OK, CT_FAIL };

typedef struct {
    unsigned char state;                /* CT_WAIT ... CT_FAIL */
    unsigned char code;                 /* the edcogs.h error behind a CT_FAIL */
    char text[40];                      /* what was found: 24 letters at
                                           most, in UTF-8 (see ed_say) */
} ct_result;

extern ct_result ct[CT_STEPS];
extern char ct_host[64];                /* the NAS, "192.168.1.50:8271", or "" */

/* The name of a step, 9 characters at most. */
const char *ct_name(unsigned char step, unsigned char english);

/* Run every step. show(step) is called when a step starts (CT_WAIT) and
   when it ends. Nothing on the card is changed. When ct_host is empty, it
   is filled from COED.CFG or from the card. */
void ct_run(unsigned char english, void (*show)(unsigned char step));

/* The verdict: 1 when all is well. *a, *b and *c are three lines of 38
   characters at most, some may be "", in UTF-8 as well. */
unsigned char ct_verdict(unsigned char english, const char **a, const char **b,
                         const char **c);

#endif

/*
 * edcogs.h - the CoGS card and CoED, for the "ED" Apple II programs (cc65).
 *
 * Link edcogs.s, edcogs_c.s and edcogs.c. Every call returns 0 when all went
 * well, else an error code: 1 to 20 are the card's own (CoGS Technical
 * Reference, appendix A), ED_xxx below are ours. ed_error() puts it in words.
 *
 *   if (ed_open() == 0 && ed_get("http://192.168.1.50:8271/a2/", 0) == 0) {
 *       while (ed_body(buf, sizeof buf, &n) == 0 && n)
 *           ...n bytes of the page in buf...
 *   }
 *
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#ifndef EDCOGS_H
#define EDCOGS_H

#define ED_NOCARD  0xF0         /* no CoGS card in slots 1 to 7 */
#define ED_BUSY    0xF1         /* a stream (the radio) is playing on it */
#define ED_TIMEOUT 0xF2         /* the card stopped answering */
#define ED_FRAME   0xF3         /* an answer that makes no sense */
#define ED_NOSLOT  0xF4         /* an Apple IIc: no slot for a card */
#define ED_OLD     0xF5         /* the card's firmware is too old for this */

/* what the card can do: ed_info[3] */
#define ED_CAP_NET      0x01
#define ED_CAP_TLS      0x02
#define ED_CAP_HTTP     0x04
#define ED_CAP_HASH     0x08
#define ED_CAP_RANDOM   0x10
#define ED_CAP_JSON     0x20
#define ED_CAP_NETTOOLS 0x80

extern unsigned char ed_slot;           /* 1 to 7, 0 = no card */
extern unsigned char ed_map;            /* the card's register map */
extern unsigned char ed_info[4];        /* firmware major, minor, protocol, caps */
extern unsigned char ed_patience;       /* longest wait, about 0.8 s a unit */
extern unsigned int ed_status;          /* HTTP status of the last request */
extern unsigned long ed_total;          /* length of its body */

/* Find the card and say hello. Call it first, once. */
unsigned char ed_open(void);

/* One command, one reply (any command of the Technical Reference that
   answers with a single frame). At most `cap` bytes of the reply go to rx;
   *got (may be 0) says how many. */
unsigned char ed_call(unsigned char op, const void *tx, unsigned int txlen,
                      void *rx, unsigned int cap, unsigned int *got);

/* One web request, http:// or https://. hdrs: more header lines, each ended
   by \n, or 0. The body (32 KB at most) stays on the card: pull it with
   ed_body, as big or as small a piece at a time as you like, up to 4096;
   *n = 0 at the end. Safe on a disk the card itself serves. */
unsigned char ed_request(const char *method, const char *url, const char *hdrs,
                         const void *body, unsigned int len);
#define ed_get(url, hdrs) ed_request("GET", url, hdrs, 0, 0)
unsigned char ed_body(void *buf, unsigned int cap, unsigned int *n);

/* Time a connection to "name" or "name:port"; *ms may be 0. */
unsigned char ed_reach(const char *host, unsigned int port, unsigned int *ms);

/* CoED's address, "192.168.1.50:8271": the HOST= line of COED.CFG on the
   current disk, else the share the card itself browses. out: 64 bytes.
   Returns 1 when found. */
unsigned char ed_nas(char *out);

/* One value of COED.CFG ("HOST", "TOKEN", "LANG"). Returns 1 when found. */
unsigned char ed_cfg(const char *key, char *out, unsigned char cap);

/* An error code in words, 24 letters at most, in UTF-8: ed_say (edscreen.h)
   shows the accents, or takes them off. */
const char *ed_error(unsigned char code, unsigned char english);

#endif

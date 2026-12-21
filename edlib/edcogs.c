/*
 * edcogs.c - the comfortable half of the ED card library: see edcogs.h.
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#include <apple2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "edcogs.h"

/* edcogs.s, through edcogs_c.s */
extern unsigned char ed_op, ed_flags;
extern const void *ed_tx;
extern void *ed_rx;
extern unsigned int ed_txlen, ed_rxcap, ed_rxlen;
extern const char *ed_method, *ed_url, *ed_hdrs;
unsigned char ed_start(void);
unsigned char ed_cmd(void);
unsigned char ed_http(void);
unsigned char ed_read(void);

#define NET_PATIENCE 60                 /* some 45 s at 1 MHz */

static unsigned char body_end;

unsigned char ed_open(void)
{
    unsigned char e, t = get_ostype();
    if (t >= APPLE_IIC && t < APPLE_IIGS)
        return ED_NOSLOT;               /* its $C0nx are its own ports */
    ed_patience = 3;
    e = ed_start();
    if (e && e != ED_NOCARD && e != ED_BUSY)
        e = ed_start();             /* it recovers first, then asks again */
    ed_patience = NET_PATIENCE;
    return e;
}

unsigned char ed_call(unsigned char op, const void *tx, unsigned int txlen,
                      void *rx, unsigned int cap, unsigned int *got)
{
    unsigned char e;
    ed_op = op;
    ed_tx = tx;
    ed_txlen = txlen;
    ed_rx = rx;
    ed_rxcap = cap;
    ed_rxlen = 0;
    e = ed_cmd();
    if (got)
        *got = ed_rxlen;
    return e;
}

unsigned char ed_request(const char *method, const char *url, const char *hdrs,
                         const void *body, unsigned int len)
{
    body_end = 1;
    if (!(ed_info[3] & ED_CAP_HTTP))
        return ED_OLD;
    ed_method = method;
    ed_url = url;
    ed_hdrs = hdrs;
    ed_tx = body;
    ed_txlen = len;
    len = ed_http();
    body_end = len != 0;
    return (unsigned char)len;
}

unsigned char ed_body(void *buf, unsigned int cap, unsigned int *n)
{
    unsigned char e, idle = 0;
    *n = 0;
    if (ed_info[0] == 1 && ed_info[1] < 32)
        return ED_OLD;                  /* no handle 2 before 1.32 */
    while (!body_end) {
        ed_rx = buf;
        ed_rxcap = cap;
        e = ed_read();
        if (e) {
            body_end = 1;
            return e;
        }
        if (ed_flags & 2)
            body_end = 1;
        *n = ed_rxlen;
        if (*n)
            break;
        if (++idle > 50)
            return ED_TIMEOUT;
    }
    return 0;
}

unsigned char ed_reach(const char *host, unsigned int port, unsigned int *ms)
{
    static unsigned char b[68];
    unsigned int n;
    unsigned char i, e;
    for (i = 0; host[i] && host[i] != ':' && i < 64; ++i)
        b[i + 2] = host[i];
    if (host[i] == ':')
        port = atoi(host + i + 1);
    b[0] = (unsigned char)port;
    b[1] = (unsigned char)(port >> 8);
    if (!(ed_info[3] & ED_CAP_NETTOOLS))
        return ED_OLD;
    e = ed_call(0x0C, b, i + 2, b, 7, &n);
    if (e)
        return e;
    if (n < 3)
        return ED_FRAME;
    if (ms)
        *ms = b[1] | ((unsigned int)b[2] << 8);
    return b[0];
}

unsigned char ed_cfg(const char *key, char *out, unsigned char cap)
{
    static char b[300];
    unsigned int n;
    unsigned char k = (unsigned char)strlen(key);
    char *l, *e;
    FILE *f = fopen("COED.CFG", "rb");
    if (!f)
        return 0;
    n = fread(b, 1, sizeof b - 1, f);
    fclose(f);
    b[n] = 0;
    for (l = b; *l; l = e) {            /* lines end with CR, or LF */
        for (e = l; *e && *e != '\r' && *e != '\n'; ++e)
            ;
        if (*e)
            *e++ = 0;
        if (!strncmp(l, key, k) && l[k] == '=') {
            l += k + 1;
            if (!*l || strlen(l) >= cap)
                return 0;
            strcpy(out, l);
            return 1;
        }
    }
    return 0;
}

/* host:port of a URL the card keeps, when it is a share of the house
   (a2cogs.com is https://, a share http://). */
static unsigned char host_from(unsigned char op, char *out)
{
    static unsigned char r[257];
    unsigned int n;
    unsigned char i;
    char *s;
    if (ed_call(op, 0, 0, r, 256, &n) || !n)
        return 0;
    if (r[0] < n - 1)
        n = r[0] + 1;
    r[n] = 0;
    if (strncmp((char *)r + 1, "http://", 7))
        return 0;
    s = (char *)r + 8;
    for (i = 0; s[i] && s[i] != '/'; ++i) {
        if (i == 63)
            return 0;
        out[i] = s[i];
    }
    out[i] = 0;
    return i != 0;
}

unsigned char ed_nas(char *out)
{
    if (ed_cfg("HOST", out, 64))
        return 1;
    return ed_slot && (host_from(0x5A, out) || host_from(0x54, out));
}

const char *ed_error(unsigned char code, unsigned char english)
{
    static char s[24];
    switch (code) {
    case 0:  return "OK";
    case 1:  return english ? "no network" : "pas de réseau";
    case 2:  return english ? "name not found (DNS)" : "nom introuvable (DNS)";
    case 3:  return english ? "no answer" : "pas de réponse";
    case 4:  return english ? "connection refused" : "connexion refusée";
    case 5:  return english ? "TLS failed" : "échec TLS";
    case 6:  return english ? "certificate refused" : "certificat refusé";
    case 9:  return english ? "too big" : "trop gros";
    case 11: return english ? "not supported" : "non pris en charge";
    case 15: return english ? "card busy" : "carte occupée";
    case ED_NOCARD:  return english ? "no card" : "aucune carte";
    case ED_BUSY:    return english ? "radio playing" : "radio en cours";
    case ED_TIMEOUT: return english ? "card silent" : "carte muette";
    case ED_FRAME:   return english ? "garbled answer" : "réponse incohérente";
    case ED_NOSLOT:  return english ? "no slot" : "pas de slot";
    case ED_OLD:     return english ? "firmware too old" : "firmware trop ancien";
    }
    sprintf(s, english ? "card error %u" : "erreur carte %u", code);
    return s;
}

/*
 * cardtest.c - the CoGS card test: see cardtest.h.
 *
 * From the slot outwards: is the card there, does it answer, are its chips
 * right (a SHA-256 whose answer is known, two random draws), its supply, its
 * network, the internet, an encrypted page, the NAS, and CoED on it. A step
 * that depends on a failed one is skipped, so the first CT_FAIL is the cause.
 * Only commands that read are used.
 * (c) Emmanuel D. - MIT licence, like the rest of CoED.
 */
#include <stdio.h>
#include <string.h>

#include "edcogs.h"
#include "cardtest.h"

#define WEB_HOST "a2cogs.com"           /* the card's own catalog lives there */
#define WEB_PAGE "https://a2cogs.com/llms.txt"

ct_result ct[CT_STEPS];
char ct_host[64];

static unsigned char en;
static void (*shown)(unsigned char);
static unsigned char r[80];
static unsigned int got;

static const char *const names[2][CT_STEPS] = {
    { "Carte", "Dialogue", "Puces", "Courant", "Réseau", "Signal",
      "Internet", "HTTPS", "NAS", "CoED" },
    { "Card", "Dialog", "Chips", "Power", "Network", "Signal",
      "Internet", "HTTPS", "NAS", "CoED" }
};

const char *ct_name(unsigned char step, unsigned char english)
{
    return names[english != 0][step];
}

static void put(unsigned char step, const char *s)
{
    strncpy(ct[step].text, s, sizeof ct[step].text - 1);
}

static void end(unsigned char step, unsigned char state)
{
    ct[step].state = state;
    shown(step);
}

/* a step that ends with an error code: 0 = CT_OK */
static unsigned char judge(unsigned char step, unsigned char code)
{
    ct[step].code = code;
    if (code)
        put(step, ed_error(code, en));
    end(step, code ? CT_FAIL : CT_OK);
    return code == 0;
}

static const unsigned char abc[6] = { 0, 3, 0, 'a', 'b', 'c' };
static const unsigned char abc_sha[32] = {
    0xBA, 0x78, 0x16, 0xBF, 0x8F, 0x01, 0xCF, 0xEA,
    0x41, 0x41, 0x40, 0xDE, 0x5D, 0xAE, 0x22, 0x23,
    0xB0, 0x03, 0x61, 0xA3, 0x96, 0x17, 0x7A, 0x9C,
    0xB4, 0x10, 0xFF, 0x61, 0xF2, 0x00, 0x15, 0xAD };

static unsigned char chips(void)
{
    unsigned char e;
    r[0] = 16;
    if (ed_info[3] & ED_CAP_HASH) {
        e = ed_call(0x30, abc, 6, r, 32, &got);
        if (e)
            return e;
        if (got != 32 || memcmp(r, abc_sha, 32))
            return ED_FRAME;
    }
    if (ed_info[3] & ED_CAP_RANDOM) {
        r[64] = 16;
        e = ed_call(0x31, r + 64, 1, r, 16, &got);
        if (!e && got == 16)
            e = ed_call(0x31, r + 64, 1, r + 16, 16, &got);
        if (e)
            return e;
        if (got != 16 || !memcmp(r, r + 16, 16))
            return ED_FRAME;
    }
    return 0;
}

static void power(void)
{
    unsigned int mv;
    int c;
    if (ed_call(0x01, 0, 0, r, 17, &got) || got < 17) {
        put(CT_POWER, en ? "not reported" : "non mesuré");
        end(CT_POWER, CT_SKIP);
        return;
    }
    mv = r[11] | ((unsigned int)r[12] << 8);
    c = r[9] | ((unsigned int)r[10] << 8);
    if (mv)
        sprintf(ct[CT_POWER].text, "%u%c%02u V, %d C", mv / 1000,
                en ? '.' : ',', mv % 1000 / 10, c / 10);
    else
        sprintf(ct[CT_POWER].text, "%d C", c / 10);
    end(CT_POWER, CT_INFO);
}

/* 1 when the card has a network and an address */
static unsigned char network(void)
{
    unsigned char e, n;
    signed char db;
    e = ed_call(0x08, 0, 0, r, 62, &got);
    if (!e && got < 29)
        e = ED_FRAME;
    if (!e && r[0] != 2)
        e = 1;
    if (e) {
        judge(CT_NET, e);
        if (e == 1 && r[0] == 1 && got >= 29) {
            put(CT_NET, en ? "still joining" : "connexion en cours");
            shown(CT_NET);
        }
        return 0;
    }
    sprintf(ct[CT_NET].text, "%u.%u.%u.%u", r[1], r[2], r[3], r[4]);
    end(CT_NET, CT_OK);
    n = r[28];
    if (!n) {
        put(CT_SIGNAL, en ? "network cable" : "câble réseau");
    } else {
        if (n > 32)
            n = 32;
        db = (signed char)r[27];
        r[29 + n] = 0;
        r[29 + 11] = 0;                 /* the name, cut to fit the line */
        sprintf(ct[CT_SIGNAL].text, "%s %d dBm %s", r + 29, db,
                db >= -60 ? (en ? "good" : "bon") :
                db >= -75 ? (en ? "fair" : "moyen") : (en ? "weak" : "faible"));
    }
    end(CT_SIGNAL, CT_INFO);
    return 1;
}

/* A host answers on its port. A card without the network tools goes on. */
static unsigned char reach(unsigned char step, const char *host, unsigned int port)
{
    static unsigned int ms;
    unsigned char e = ed_reach(host, port, &ms);
    if (e == ED_OLD || e == 11) {
        put(step, en ? "not measured" : "non mesuré");
        end(step, CT_SKIP);
        return 1;
    }
    if (!e)
        sprintf(ct[step].text, en ? "answers in %u ms" : "répond en %u ms", ms);
    return judge(step, e);
}

static void https(void)
{
    unsigned char e;
    if (!(ed_info[3] & ED_CAP_TLS)) {
        put(CT_TLS, ed_error(ED_OLD, en));
        end(CT_TLS, CT_SKIP);
        return;
    }
    e = ed_get(WEB_PAGE, 0);
    if (e == 9)
        e = 0;                          /* a page over 32 KB came: TLS works */
    if (!e) {
        put(CT_TLS, en ? "secure page received" : "page chiffrée reçue");
    }
    judge(CT_TLS, e);
}

static void coed(void)
{
    static char url[80];
    unsigned char e;
    strcpy(url, "http://");
    strcat(url, ct_host);
    strcat(url, "/a2/");
    e = ed_get(url, 0);
    if (!e && ed_status == 200) {
        e = ed_body(r, 8, &got);
        if (!e && got >= 5 && !memcmp(r, "COED1", 5)) {
            put(CT_COED, en ? "ready" : "prêt");
            judge(CT_COED, 0);
            return;
        }
    }
    if (e) {
        judge(CT_COED, e);
        return;
    }
    ct[CT_COED].code = ED_FRAME;        /* a server, but not CoED's pages */
    sprintf(ct[CT_COED].text, en ? "no CoED page (%u)" : "pas de page CoED (%u)", ed_status);
    end(CT_COED, CT_FAIL);
}

static void start(unsigned char step)
{
    end(step, CT_WAIT);
}

void ct_run(unsigned char english, void (*show)(unsigned char step))
{
    unsigned char e;
    en = english;
    shown = show;
    memset(ct, 0, sizeof ct);
    for (e = 0; e < CT_STEPS; ++e)
        ct[e].state = CT_SKIP;

    start(CT_CARD);
    e = ed_open();
    if (e == ED_NOCARD || e == ED_NOSLOT) {
        judge(CT_CARD, e);
        return;
    }
    sprintf(ct[CT_CARD].text, "slot %u", ed_slot);
    judge(CT_CARD, 0);
    if (!e)
        sprintf(ct[CT_TALK].text, "firmware %u.%02u", ed_info[0], ed_info[1]);
    if (!judge(CT_TALK, e))
        return;

    start(CT_CHIP);
    if (ed_info[3] & (ED_CAP_HASH | ED_CAP_RANDOM)) {
        put(CT_CHIP, en ? "SHA-256 and random" : "SHA-256 et hasard");
        judge(CT_CHIP, chips());
    } else {
        end(CT_CHIP, CT_SKIP);
    }
    power();

    start(CT_NET);
    if (!network())
        return;

    start(CT_WEB);
    if (reach(CT_WEB, WEB_HOST, 443)) {
        start(CT_TLS);
        https();
    }

    start(CT_NAS);
    if (!ct_host[0] && !ed_nas(ct_host)) {
        put(CT_NAS, en ? "address unknown" : "adresse inconnue");
        end(CT_NAS, CT_SKIP);
        return;
    }
    if (reach(CT_NAS, ct_host, 8271)) {
        start(CT_COED);
        coed();
    }
}

unsigned char ct_verdict(unsigned char english, const char **a, const char **b,
                         const char **c)
{
    static const char *const v[][2][3] = {
#define V_NOSLOT 0
        { { "Cet Apple IIc n'a pas de slot :", "la carte CoGS se teste dans un II+,",
            "un //e ou un IIGS." },
          { "This Apple IIc has no slot:", "the CoGS card needs a II+, a //e",
            "or a IIGS." } },
#define V_NOCARD 1
        { { "Aucune carte CoGS trouvée.", "Eteignez, enfoncez bien la carte.",
            "IIGS : slot sur Your Card." },
          { "No CoGS card found.", "Power off and seat the card firmly.",
            "IIGS: set the slot to Your Card." } },
#define V_BUSY 2
        { { "La carte joue la radio.", "Arrêtez la musique, puis R.", "" },
          { "The card is playing the radio.", "Stop the music, then R.", "" } },
#define V_TALK 3
        { { "La carte est là, mais répond mal.", "Eteignez, attendez 10 secondes,",
            "rallumez et recommencez." },
          { "The card is there but answers badly.", "Power off, wait 10 seconds,",
            "power on and try again." } },
#define V_CHIP 4
        { { "La carte se trompe dans ses calculs.", "Recommencez avec R. Si cela dure,",
            "écrivez à Rob (a2cogs.com)." },
          { "The card gets its sums wrong.", "Try again with R. If it goes on,",
            "write to Rob (a2cogs.com)." } },
#define V_NET 5
        { { "La carte marche, sans réseau.", "Choisissez le Wi-Fi dans le menu",
            "de la carte, puis R." },
          { "The card works, with no network.", "Pick the Wi-Fi in the card's menu,",
            "then R." } },
#define V_WEBNAS 6
        { { "La carte a une adresse, mais ni", "internet ni le NAS ne répondent.",
            "Vérifiez la box et le Wi-Fi." },
          { "The card has an address, but neither", "the internet nor the NAS answers.",
            "Check the router and the Wi-Fi." } },
#define V_WEB 7
        { { "La carte marche, internet non.", "Vérifiez la box.", "" },
          { "The card works, the internet does not.", "Check the router.", "" } },
#define V_TLS 8
        { { "Internet répond, pas les pages", "chiffrées. Recommencez dans une",
            "minute avec R." },
          { "The internet answers, but not the", "secure pages. Try again in a minute",
            "with R." } },
#define V_NAS 9
        { { "La carte marche, le NAS ne répond pas.", "Est-il allumé ? Bonne adresse ?",
            "N pour la changer." },
          { "The card works, the NAS is silent.", "Is it on? Is the address right?",
            "N to change it." } },
#define V_COED 10
        { { "Le NAS répond, mais pas CoED.", "Vérifiez que CoED est démarré",
            "et à jour, puis R." },
          { "The NAS answers, but CoED does not.", "Check that CoED is started",
            "and up to date, then R." } },
#define V_NOHOST 11
        { { "La carte marche. NAS non testé :", "N pour donner son adresse.", "" },
          { "The card works. NAS not tested:", "N to give its address.", "" } },
#define V_GOOD 12
        { { "Tout marche : carte, internet, CoED.", "", "" },
          { "All is well: card, internet, CoED.", "", "" } }
    };
    unsigned char k;
#define BAD(s) (ct[s].state == CT_FAIL)
    if (BAD(CT_CARD))
        k = ct[CT_CARD].code == ED_NOSLOT ? V_NOSLOT : V_NOCARD;
    else if (BAD(CT_TALK))
        k = ct[CT_TALK].code == ED_BUSY ? V_BUSY : V_TALK;
    else if (BAD(CT_CHIP))
        k = V_CHIP;
    else if (BAD(CT_NET))
        k = ct[CT_NET].code >= ED_NOCARD ? V_TALK : V_NET;
    else if (BAD(CT_WEB))
        k = BAD(CT_NAS) ? V_WEBNAS : V_WEB;
    else if (BAD(CT_NAS))
        k = V_NAS;
    else if (BAD(CT_COED))
        k = V_COED;
    else if (BAD(CT_TLS))
        k = V_TLS;
    else if (!ct_host[0])
        k = V_NOHOST;
    else
        k = V_GOOD;
    *a = v[k][english != 0][0];
    *b = v[k][english != 0][1];
    *c = v[k][english != 0][2];
    return k == V_GOOD;
}

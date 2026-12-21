/* Exercises edcogs under tests/run.py: prints one line a check. */
#include <conio.h>
#include <stdio.h>
#include <string.h>
#include "../edcogs.h"

static unsigned char b[2100];
static char big[300];
static unsigned char bad;

static void check(const char *what, unsigned char ok)
{
    cprintf("%s %s\r\n", ok ? "ok " : "BAD", what);
    if (!ok)
        ++bad;
}

int main(void)
{
    unsigned int n, i, sum, k;
    unsigned char e;
    clrscr();
    check("open", ed_open() == 0 && ed_slot == 5 && ed_info[1] == 51);
    e = ed_get("http://nas:8271/big", "X-A: 1\nX-B: 2\n");
    check("get", e == 0 && ed_status == 200 && ed_total == 5000);
    for (sum = 0, i = 0; !(e = ed_body(b, 700, &n)) && n; i += n)
        for (k = 0; k < n; ++k)
            sum += b[k];
    check("body", e == 0 && i == 5000 && sum == 4420u);
    for (i = 0; i < sizeof b; ++i)
        b[i] = (unsigned char)i;
    /* 8 + "PUT" + 19 of URL + 0 + body = 2048 exactly */
    e = ed_request("PUT", "http://nas:8271/put", 0, b, 2018);
    check("put 2048", e == 0 && ed_status == 201);
    e = ed_request("PUT", "http://nas:8271/put", 0, b, 2019);
    check("put 2049", e == 9);
    memset(big, 'a', 255);
    check("url 255", ed_get(big, 0) == 0 && ed_status == 404);
    big[255] = 'a';
    check("url 256", ed_get(big, 0) == 9);
    check("refused", ed_get("http://nas:8271/refused", 0) == 4);
    check("after", ed_get("http://nas:8271/put", 0) == 0);
    n = 7;
    e = ed_call(0x7F, 0, 0, b, 10, &n);
    check("unknown", e == 11 && n == 0);
    e = ed_call(0x5A, 0, 0, b, 5, &n);
    check("cut reply", e == 0 && n == 5);
    check("events", ed_reach("events:80", 1, &n) == 0 && n == 34);
    ed_patience = 1;
    e = ed_call(0x0D, "silent", 6, b, 7, &n);
    check("silent", e == ED_TIMEOUT);
    e = ed_call(0x00, 0, 0, b, 4, &n);
    check("recovers", e == 0 && n == 4 && b[1] == 51);
    cprintf("%s\r\n", bad ? "FAILED" : "PASSED");
    cgetc();
    return 0;
}

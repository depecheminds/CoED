/* coed.h - what coed.c and disk.c share (COED.SYSTEM). */
#ifndef COED_H
#define COED_H

#define TRACK_BYTES 4096                 /* eight blocks: a 5.25" track */

/* coed.c */
extern char page[TRACK_BYTES];          /* a page, or a track */
extern char host[], token[], msg[], url[];
extern unsigned char en, gs, cols, timed_out, rbuf[];
extern unsigned int http_status;
const char *W(const char *fr, const char *eng);
void send_frame(unsigned char op, const unsigned char *p, unsigned int n);
void bar(unsigned char y, const char *s, const char *right);
void row(unsigned char y, const char *s);
unsigned char http(const char *method, const char *u, unsigned char flags,
                   const unsigned char *body, unsigned int blen);
unsigned int stream_head(unsigned int want);
void take(unsigned char *p, unsigned int n);

/* disk.c: a "W|key|blocks|name" or "A|id|name" line of a page. Both write
   the page to open next into next[]. */
void floppy_write(char *args, char *next);
void floppy_read(char *args, char *next);

/* drive.s */
extern unsigned char blk_unit;
extern unsigned char *blk_buf;
extern unsigned int blk_num;
extern unsigned char dev_result;
extern unsigned char sum_a, sum_b;
extern unsigned char fmt_track;
unsigned char __fastcall__ blk_io(unsigned char call);
unsigned int dev_blocks(void);
unsigned int __fastcall__ dev_command(unsigned char cmd);
void __fastcall__ sum_add(const unsigned char *p, unsigned int n);
void __fastcall__ cogs_take(unsigned char *p, unsigned int n);
void __fastcall__ cogs_give(const unsigned char *p, unsigned int n);
unsigned char __fastcall__ mem_diff(const unsigned char *a, const unsigned char *b);
void fmt_open(void);
unsigned char disk_format(void);
void fmt_close(void);

#endif

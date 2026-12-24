/*
 * gs.h - what gs.c, floppy.c and the assembly files share (COEDGS.SYSTEM).
 */
#define URL_MAX 200
#define NONE 0xFF
#define IO(a) (*(volatile unsigned char *)(a))

/* card.s */
extern unsigned char card_slot;
unsigned char card_find(void);
unsigned char card_busy(void);
unsigned char __fastcall__ card_put(unsigned char b);
void __fastcall__ card_send(const unsigned char *p, unsigned int n);
unsigned char card_avail(void);
unsigned char card_rd(void);
unsigned char __fastcall__ card_burst(unsigned char *dst, unsigned char n);
unsigned char card_link(void);
void card_resync(void);
void boot_slot(void);

/* gfx.s */
extern unsigned int g_x, g_y, g_w, g_h, g_d;
extern unsigned char g_p0, g_p1;
extern const void *g_s;
extern unsigned int cur_x, cur_y;
extern unsigned char cur_shape;
extern signed char mouse_dx, mouse_dy;
extern unsigned char mouse_up;
void g_on(void);
void g_off(void);
void g_fill(void);
void g_text(void);
void g_text2(void);
void g_copy(void);
void cur_draw(void);
void cur_erase(void);
unsigned char mouse_read(void);

/* data.s */
extern const unsigned char font[];

/* ../a2/drive.s: ProDOS blocks, drives, the Disk II formatter */
extern unsigned char blk_unit;
extern unsigned char *blk_buf;
extern unsigned int blk_num;
extern unsigned char dev_result;
extern unsigned char sum_a, sum_b;
extern unsigned char fmt_track;
unsigned char __fastcall__ blk_io(unsigned char call);
unsigned int __fastcall__ dev_command(unsigned char cmd);
unsigned int dev_blocks(void);
void __fastcall__ sum_add(const unsigned char *p, unsigned int n);
unsigned char __fastcall__ mem_diff(const unsigned char *a, const unsigned char *b);
void fmt_open(void);
unsigned char disk_format(void);
void fmt_close(void);

/* gs.c */
struct item {
    unsigned int x, w;
    unsigned char y, h, style, kind;
    char *label, *target, *extra;
};
extern struct item items[];
extern unsigned char nitems, sel;
extern unsigned char page[];
extern unsigned char mclick, mrel;
extern unsigned int http_status;
extern char msg[];
extern char *fp;
const char *W(const char *fr, const char *eng);
void fill(unsigned int x, unsigned int y, unsigned int w, unsigned int h, unsigned char p, unsigned char q);
void solid(unsigned int x, unsigned int y, unsigned int w, unsigned int h, unsigned char c);
void outline(unsigned int x, unsigned int y, unsigned int w, unsigned int h, unsigned char c);
void text(unsigned int x, unsigned int y, unsigned char c, const char *s);
void mark(unsigned int x, unsigned int y, unsigned char n, unsigned char ink);
void plain_lines(void);
void cur_show(void);
void cur_hide(void);
void cur_set(unsigned char shape);
unsigned char cur_hits(unsigned char y, unsigned char h);
void poll(void);
unsigned char key(void);
unsigned char http(const char *method, const char *target, unsigned char flags,
                   const unsigned char *data, unsigned int len);
unsigned char body(unsigned char *dst, unsigned int n);
char *str(void);
unsigned int num(void);
void draw_item(unsigned char i, unsigned char on);
void ring(struct item *t);
void select(unsigned char i);
unsigned char toward(unsigned char dir);
unsigned char under_pointer(void);

/* floppy.c: do a W| (write) or A| line, whose fields fp points to; the page
   that tells how it went goes to next. page[] is lost. */
void floppy(unsigned char write, char *next);

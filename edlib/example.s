; example.s - edcogs.s from a program written in assembly, with no cc65
; library: a ProDOS system program that asks CoED for a page and prints it.
;   ca65 example.s && ca65 edcogs.s
;   ld65 -t none -S 0x2000 -o EXAMPLE.SYSTEM example.o edcogs.o
; "ld65 -t none" puts everything in one block from $2000: no other setup.

        .include "edcogs.inc"
        .import ed_start, ed_http, ed_read, ed_rx, ed_rxcap, ed_rxlen
        .import ed_method, ed_url, ed_hdrs, ed_txlen, ed_flags

COUT    = $FDED
PRBYTE  = $FDDA
HOME    = $FC58
MLI     = $BF00

        .code
        jsr     HOME
        jsr     ed_start                ; find the card, say hello
        bcs     fail
        lda     #<get
        sta     ed_method
        lda     #>get
        sta     ed_method+1
        lda     #<page
        sta     ed_url
        lda     #>page
        sta     ed_url+1
        lda     #0                      ; no header line, no body
        sta     ed_hdrs+1
        sta     ed_txlen
        sta     ed_txlen+1
        jsr     ed_http
        bcs     fail
next:   lda     #<buf
        sta     ed_rx
        lda     #>buf
        sta     ed_rx+1
        lda     #128
        sta     ed_rxcap
        lda     #0
        sta     ed_rxcap+1
        jsr     ed_read
        bcs     fail
        ldy     #0
show:   cpy     ed_rxlen
        beq     shown
        lda     buf,y
        cmp     #$0A
        bne     :+
        lda     #$0D
:       ora     #$80
        jsr     COUT
        iny
        bne     show
shown:  lda     ed_flags
        and     #2                      ; the last piece?
        beq     next
        bne     wait
fail:   jsr     PRBYTE                  ; the error code
wait:   lda     $C000
        bpl     wait
        sta     $C010
        jsr     MLI
        .byte   $65
        .word   quit

        .data
get:    .asciiz "GET"
page:   .asciiz "http://192.168.1.50:8271/a2/"
quit:   .byte   4, 0
        .word   0
        .byte   0
        .word   0
        .bss
buf:    .res    128

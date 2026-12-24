; A game's title screen on the Apple II, from its sheet (CoED 1.28).
;
; The Hi-Res page 1 ($2000-$3FFF) is where COED.SYSTEM itself runs, so the
; picture goes through the auxiliary 64K of a 128K Apple (enhanced //e or
; //e with an extended 80-column card, IIc, IIGS):
;   pic_chunk  copies page[] (4 KB of the picture) into aux $2000 + offset,
;   pic_show   runs from $0300: it parks main $2000-$3FFF in aux $4000-$5FFF,
;              brings the picture into main $2000, shows it until a key,
;              then puts the program back and returns.
; Both use the firmware's AUXMOVE ($C311), which is there on every 128K
; Apple II. AUXMOVE uses A1, A2 and A4 in page zero: they are saved.
;
; by Emmanuel D. - MIT licence, like the rest of CoED.

        .export _pic_chunk, _pic_show
        .import _page

AUXMOVE = $C311
A1      = $3C
A2      = $3E
A4      = $42
RUN     = $0300                 ; free from $0300 to $03CF under ProDOS
KBD     = $C000
KBDSTRB = $C010

        .code

; void __fastcall__ pic_chunk(unsigned int offset): page[0..4095] to aux $2000 + offset
_pic_chunk:
        clc
        adc     #<$2000
        sta     dst
        txa
        adc     #>$2000
        sta     dst+1
        jsr     zsave
        lda     #<_page
        sta     A1
        lda     #>_page
        sta     A1+1
        lda     #<(_page + 4095)
        sta     A2
        lda     #>(_page + 4095)
        sta     A2+1
        lda     dst
        sta     A4
        lda     dst+1
        sta     A4+1
        sec                     ; main to aux
        jsr     AUXMOVE
        jmp     zload

zsave:  ldx     #7
@s:     lda     A1,x
        sta     zp,x
        dex
        bpl     @s
        rts

zload:  ldx     #7
@l:     lda     zp,x
        sta     A1,x
        dex
        bpl     @l
        rts

dst:    .word   0
zp:     .res    8

; void pic_show(void): copy the runner to $0300 and call it
_pic_show:
        ldx     #run_end - run_start - 1
@c:     lda     run_load,x
        sta     RUN,x
        dex
        cpx     #$FF
        bne     @c
        jsr     zsave
        jsr     RUN
        jmp     zload

; The runner. Nothing here may touch $2000-$3FFF while the picture is up.
run_load:
        .org    RUN
run_start:
        ldx     #$20            ; main $2000-$3FFF -> aux $4000-$5FFF
        ldy     #$40
        sec
        jsr     move
        ldx     #$20            ; aux $2000-$3FFF -> main $2000-$3FFF
        ldy     #$20
        clc
        jsr     move
        bit     KBDSTRB
        sta     $C052           ; full screen
        sta     $C054           ; page 1
        sta     $C057           ; Hi-Res
        sta     $C050           ; graphics
@key:   lda     KBD
        bpl     @key
        sta     KBDSTRB
        sta     $C051           ; text
        ldx     #$40            ; aux $4000-$5FFF -> main $2000-$3FFF
        ldy     #$20
        clc
        jsr     move
        rts

; 8 KB from page X to page Y; carry set: main to aux, clear: aux to main
move:   php                     ; the direction, through the arithmetic
        lda     #0
        sta     A1
        sta     A4
        lda     #$FF
        sta     A2
        stx     A1+1
        sty     A4+1
        txa
        clc
        adc     #$1F
        sta     A2+1
        plp
        jmp     AUXMOVE
run_end:
        .assert * <= $03D0, error, "the picture runner does not fit under $03D0"
        .reloc

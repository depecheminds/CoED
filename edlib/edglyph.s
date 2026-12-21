; edglyph.s - one raw screen code at the cursor, for MouseText (a2/screen.s).
;
; cc65's cputc() maps characters through the inverse mask, so it cannot
; reach the MouseText codes ($40-$5F with the alternate character set of an
; enhanced //e, a IIc or a IIGS). putchardirect stores the byte as given,
; in main or auxiliary memory by column; we then move the cursor on.

        .export _ed_raw
        .import putchardirect

        .include "apple2.inc"

_ed_raw:
        jsr     putchardirect
        bit     RD80VID
        bpl     @c40
        inc     OURCH
        rts
@c40:   inc     CH
        rts

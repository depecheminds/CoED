; gfx.s - Super Hi-Res and mouse for CoED on the IIGS (cc65, 65816 parts).
;
; The C code runs in emulation mode, like any ProDOS 8 program. The routines
; below switch the 65816 to native mode, write bank $E1 directly with long
; addresses and 16-bit registers, then come back. Interrupts are held off
; while a routine is in native mode, a few milliseconds at most.
;
; Arguments travel in the g_* variables, set by the C code.

        .p816
        .smart  off

        .export _g_on, _g_off, _g_fill, _g_text, _g_text2, _g_copy
        .export _g_x, _g_y, _g_w, _g_h, _g_p0, _g_p1, _g_s, _g_d
        .export _cur_draw, _cur_erase, _cur_x, _cur_y, _cur_shape
        .export _mouse_read, _mouse_dx, _mouse_dy, _mouse_up
        .import font, mask0, mask1, mask2, shapes

KBDMOUSE = $C024                ; mouse data: X then Y, 7-bit signed
KMSTATUS = $C027                ; bit 7: mouse data waits, bit 1: Y is next
NEWVIDEO = $C029
VERTCNT  = $C02E                ; scan line / 2 + $80
BORDER   = $C034
SHR     = $2000                 ; in bank $E1

; Zero page the program owns: Applesoft is not running, and neither the
; monitor nor the ProDOS MLI uses this part.
ptr     = $E0                   ; 3 bytes: a place on the screen
src     = $E3                   ; 2
cnt     = $E5                   ; 2
rows    = $E7                   ; 2
pa      = $E9                   ; 2
pb      = $EB                   ; 2
flags   = $ED                   ; 2: bit 0 odd left edge, bit 1 odd right edge
tmp     = $EF                   ; 2
fg      = $F1                   ; 2
str     = $F3                   ; 2
col     = $F5                   ; 3: the character's place on the screen
shp     = $F8                   ; 2

        .bss
_g_x:   .res 2
_g_y:   .res 2
_g_w:   .res 2
_g_h:   .res 2
_g_p0:  .res 1                  ; two pixels, even lines (or the text color)
_g_p1:  .res 1                  ; two pixels, odd lines
_g_s:   .res 2                  ; text, or bytes to copy
_g_d:   .res 2                  ; where in bank $E1
_cur_x: .res 2
_cur_y: .res 2
_cur_shape: .res 1              ; 0 arrow, 1 watch
_mouse_dx: .res 1
_mouse_dy: .res 1
_mouse_up: .res 1               ; nonzero when the button is up
oldborder: .res 1
cur_on: .res 2
cur_at: .res 2                  ; where the saved pixels came from
cur_n:  .res 2                  ; bytes a row
cur_r:  .res 2                  ; rows
saved:  .res 56

        .rodata
rowtab: .repeat 200, i
        .word   SHR + i * 160
        .endrepeat

        .code

.macro  NATIVE
        php
        sei
        clc
        xce
        rep     #$30
        .a16
        .i16
.endmacro

.macro  EMULATION
        sec
        xce
        .a8
        .i8
        plp
        rts
.endmacro

; ptr = the byte at (g_x, g_y)
.macro  POINT
        lda     _g_y
        asl
        tax
        lda     _g_x
        lsr
        clc
        adc     rowtab,x
        sta     ptr
.endmacro

        .a8
        .i8

; ------------------------------------------------ screen on, screen off
_g_on:  lda     BORDER
        sta     oldborder
        and     #$F0
        ora     #$06            ; medium blue border, close to the desktop
        sta     BORDER
        lda     NEWVIDEO
        ora     #$C1            ; Super Hi-Res, linear memory
        sta     NEWVIDEO
        lda     #$E1
        sta     ptr+2
        sta     col+2
        rts

_g_off: lda     NEWVIDEO
        and     #$1F
        ora     #$01
        sta     NEWVIDEO
        lda     BORDER
        and     #$F0
        sta     tmp
        lda     oldborder
        and     #$0F
        ora     tmp
        sta     BORDER
        rts

; ------------------------------------------------ a filled box
; g_x g_y g_w g_h in pixels, g_p0 / g_p1 on even / odd lines
_g_fill:
        NATIVE
        lda     _g_h
        beq     @empty
        sta     rows
        lda     _g_w
        bne     @some
@empty: brl     @done
@some:
        POINT
        lda     _g_p0           ; g_p0 low, g_p1 high
        sta     pa
        xba
        sta     pb
        lda     _g_y
        lsr
        bcc     @even
        lda     pb
        ldx     pa
        sta     pa
        stx     pb
@even:  stz     flags
        lda     _g_w
        sta     cnt
        lda     _g_x
        lsr
        bcc     @aligned
        inc     flags
        dec     cnt
@aligned:
        lsr     cnt
        bcc     @row
        lda     flags
        ora     #2
        sta     flags
@row:   ldy     #0
        lda     flags
        lsr
        bcc     @mid
        sep     #$20
        .a8
        lda     pa
        and     #$0F
        sta     tmp
        lda     [ptr]
        and     #$F0
        ora     tmp
        sta     [ptr]
        rep     #$20
        .a16
        iny
@mid:   lda     cnt
        beq     @right
        lsr
        tax                     ; X = words
        sep     #$20
        .a8
        lda     pa
        bcc     @words
        sta     [ptr],y         ; one odd byte first
        iny
@words: xba
        lda     pa
        rep     #$20
        .a16
        cpx     #0
        beq     @right
@loop:  sta     [ptr],y
        iny
        iny
        dex
        bne     @loop
@right: lda     flags
        and     #2
        beq     @next
        sep     #$20
        .a8
        lda     pa
        and     #$F0
        sta     tmp
        lda     [ptr],y
        and     #$0F
        ora     tmp
        sta     [ptr],y
        rep     #$20
        .a16
@next:  lda     pa
        ldx     pb
        sta     pb
        stx     pa
        lda     ptr
        clc
        adc     #160
        sta     ptr
        dec     rows
        bne     @row
@done:  EMULATION

; ------------------------------------------------ text, 6 pixels a letter
; g_s: the string (ends with 0), g_x (even), g_y, g_p0 the color twice
_g_text:
        NATIVE
        POINT
        lda     ptr
        sta     col
        lda     _g_p0
        sta     fg
        lda     _g_s
        sta     str
@char:  lda     (str)
        and     #$00FF
        beq     @done
        inc     str
        asl
        asl
        asl
        clc
        adc     #font
        sta     src
        lda     col
        sta     ptr
        ldy     #0
@line:  sep     #$20
        .a8
        lda     (src),y
        beq     @skip
        phy
        rep     #$20
        .a16
        and     #$00FF
        tax
        sep     #$20
        .a8
        ldy     #0
        lda     mask0,x
        jsr     @plot
        lda     mask1,x
        jsr     @plot
        lda     mask2,x
        jsr     @plot
        ply
@skip:  rep     #$20
        .a16
        lda     ptr
        clc
        adc     #160
        sta     ptr
        iny
        cpy     #8
        bne     @line
        lda     col
        clc
        adc     #3
        sta     col
        bra     @char
@done:  EMULATION

        .a8
        .i16
@plot:  beq     @none           ; A = mask, Y = byte
        pha
        eor     #$FF
        and     [ptr],y
        sta     tmp
        pla
        and     fg
        ora     tmp
        sta     [ptr],y
@none:  iny
        rts

; ------------------------------------------------ text twice as big
_g_text2:
        NATIVE
        POINT
        lda     ptr
        sta     col
        lda     _g_p0
        sta     fg
        lda     _g_s
        sta     str
@char:  lda     (str)
        and     #$00FF
        beq     @done
        inc     str
        asl
        asl
        asl
        clc
        adc     #font
        sta     src
        lda     col
        sta     ptr
        ldx     #0
@line:  sep     #$20
        .a8
        txy
        lda     (src),y
        asl
        asl                     ; the leftmost pixel in bit 7
        sta     tmp
        ldy     #0
@bit:   asl     tmp
        bcc     @off
        lda     fg
        sta     [ptr],y         ; two pixels
        phy
        rep     #$20
        .a16
        tya
        clc
        adc     #160
        tay
        sep     #$20
        .a8
        lda     fg
        sta     [ptr],y         ; and the two under them
        ply
@off:   iny
        cpy     #6
        bne     @bit
        rep     #$20
        .a16
        lda     ptr
        clc
        adc     #320
        sta     ptr
        inx
        cpx     #8
        bne     @line
        lda     col
        clc
        adc     #6
        sta     col
        bra     @char
@done:  EMULATION

; ------------------------------------------------ g_w bytes from g_s to $E1:g_d
_g_copy:
        NATIVE
        lda     _g_w
        beq     @done
        dec     a
        phb
        ldx     _g_s
        ldy     _g_d
        mvn     #$00, #$E1
        plb
@done:  EMULATION

; ------------------------------------------------ the pointer
; cur_draw: save what is under (cur_x, cur_y), draw the shape there
_cur_draw:
        NATIVE
        lda     cur_on
        beq     @hidden
        brl     @done
@hidden:
        lda     _cur_y
        asl
        tax
        lda     #200
        sec
        sbc     _cur_y
        cmp     #11
        bcc     @r
        lda     #11
@r:     sta     cur_r
        sta     rows
        lda     _cur_x
        lsr
        sta     tmp
        lda     #0
        bcc     @s
        lda     #110            ; the shape shifted by one pixel
@s:     sta     shp
        lda     #160
        sec
        sbc     tmp
        cmp     #5
        bcc     @n
        lda     #5
@n:     sta     cur_n
        lda     tmp
        clc
        adc     rowtab,x
        sta     ptr
        sta     cur_at
        lda     _cur_shape
        and     #$00FF
        beq     @arrow
        lda     shp
        clc
        adc     #220
        sta     shp
@arrow: ldx     shp
        stz     src             ; index in saved
        lda     #0
        sep     #$20
        .a8
@row:   ldy     #0
@byte:  cpy     cur_n
        bcs     @clip
        lda     [ptr],y
        phx
        ldx     src
        sta     saved,x
        plx
        and     shapes,x
        ora     shapes+55,x
        sta     [ptr],y
@clip:  inc     src
        inx
        iny
        cpy     #5
        bne     @byte
        rep     #$20
        .a16
        lda     ptr
        clc
        adc     #160
        sta     ptr
        sep     #$20
        .a8
        dec     rows
        bne     @row
        lda     #1
        sta     cur_on
@done:  EMULATION

; cur_erase: put back what was under it
_cur_erase:
        NATIVE
        lda     cur_on
        beq     @done
        stz     cur_on
        lda     cur_at
        sta     ptr
        lda     cur_r
        sta     rows
        ldx     #0
        sep     #$20
        .a8
@row:   ldy     #0
@byte:  cpy     cur_n
        bcs     @clip
        lda     saved,x
        sta     [ptr],y
@clip:  inx
        iny
        cpy     #5
        bne     @byte
        rep     #$20
        .a16
        lda     ptr
        clc
        adc     #160
        sta     ptr
        sep     #$20
        .a8
        dec     rows
        bne     @row
@done:  EMULATION

        .a8
        .i8

; ------------------------------------------------ the mouse
; unsigned char mouse_read(void): 1 when the mouse sent something. The ADB
; chip puts the X byte then the Y byte in $C024; bit 7 of the Y byte is the
; button (0 = down). Read straight from the chip: no slot 4 firmware, so the
; CoGS card can live in slot 4.
_mouse_read:
        ldx     #0
        lda     KMSTATUS
        bpl     @none
        and     #$02
        beq     @x
        lda     KBDMOUSE        ; out of step: drop this Y byte
@none:  txa
        rts
@x:     lda     KBDMOUSE
        jsr     @sign
        sta     _mouse_dx
        lda     KBDMOUSE
        pha
        and     #$80
        sta     _mouse_up
        pla
        jsr     @sign
        sta     _mouse_dy
        lda     #1
        rts
@sign:  and     #$7F
        cmp     #$40
        bcc     @ok
        ora     #$80
@ok:    rts

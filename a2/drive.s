; drive.s - real drives, for COED.SYSTEM: ProDOS block calls, the drive
; list, a checksum, and a low-level formatter for the Disk II.
;
; ProDOS has no call to format a floppy: its Disk II driver only reads and
; writes sectors that exist. disk_format() lays them down itself, 35 tracks
; of 16 sectors as the ProDOS FILER and DOS 3.3 INIT do. The controller
; writes one bit every 4 cycles, so each byte must be stored exactly 32
; cycles after the one before it (40 for a self-sync $FF, which gives it
; its two extra zero bits). Every path in write_track is counted; the
; timing was checked cycle by cycle in an emulator.
;
; The IIGS program (../gs) builds this file too, with COEDGS defined.

        .export _blk_unit, _blk_buf, _blk_num, _blk_io
        .export _dev_blocks, _dev_command, _dev_result
        .export _disk_format, _fmt_track, _fmt_drive, _fmt_open, _fmt_close
        .export _sum_a, _sum_b, _sum_add, _mem_diff
        .import _gs, popax
.ifndef COEDGS
        .export _cogs_take, _cogs_give
        .import _cogs_get, _cogs_put, _cogs_to
.endif
        .importzp ptr1, ptr2, tmp1, tmp2, tmp3, tmp4, sreg

MLI     = $BF00
DEVADR  = $BF10

PHASE   = $C080                 ; + 2*phase: off, + 1: on
MOTOROFF = $C088
MOTORON = $C089
DRIVE1  = $C08A
SHIFT   = $C08C                 ; Q6L
LOAD    = $C08D                 ; Q6H
READ    = $C08E                 ; Q7L
WRITE   = $C08F                 ; Q7H

SYNC_LAPS = 23                  ; x 256 sync bytes: more than one turn
GAP3    = 12                    ; sync bytes between two sectors, plus two

TIMED   = $1E80                 ; the timed code runs here, in free memory
                                ; below the program: at a fixed place, no
                                ; loop of it can move across a page (a
                                ; branch that crosses one takes a cycle
                                ; more; the SAMEPAGE lines check)
sec1    = TIMED - 64            ; the 4-and-4 bytes of each sector number
sec2    = TIMED - 48
chk1    = TIMED - 32            ; and of its header checksum
chk2    = TIMED - 16
.ifdef COEDGS
        .import _page           ; eight blocks to copy, one to compare
        .assert _page + 4608 <= sec1, lderror, "the track runs into the timed code"
.else
        .import __LOW_LAST__
        .assert __LOW_LAST__ <= sec1, lderror, "LOWBSS runs into the timed code"
.endif

        .bss
parm:           .res 1          ; the MLI parameter list: count, unit, buffer, block
_blk_unit:      .res 1
_blk_buf:       .res 2
_blk_num:       .res 2
_dev_result:    .res 1          ; the driver's error code, 0 when fine
_sum_a:         .res 1
_sum_b:         .res 1
_fmt_track:     .res 1
_fmt_drive:     .res 1          ; 0 or 1
half:           .res 1          ; where the head is, in half tracks
goal:           .res 1
slot:           .res 1          ; slot * 16
speed:          .res 1
        .code

; unsigned char __fastcall__ blk_io(unsigned char call): READ_BLOCK $80 or
; WRITE_BLOCK $81 with blk_unit, blk_buf, blk_num. -> the MLI error, 0 = ok.
_blk_io:
        sta     @call
        lda     #3
        sta     parm
        jsr     MLI
@call:  .byte   $80
        .addr   parm
        bcs     @err
        lda     #0
@err:   ldx     #0
        rts

; unsigned int __fastcall__ dev_command(unsigned char cmd): call the block
; driver of blk_unit directly, for a card whose driver is in its ROM
; ($Cn00): STATUS (0) or FORMAT (3). -> the block count STATUS gives;
; dev_result = the driver's error.
_dev_command:
        pha
        lda     _blk_unit
        lsr
        lsr
        lsr
        and     #$1E
        tay
        lda     DEVADR,y
        sta     @go+1
        lda     DEVADR+1,y
        sta     @go+2
        pla
        sta     $42
        lda     _blk_unit
        sta     $43
        lda     _blk_buf
        sta     $44
        lda     _blk_buf+1
        sta     $45
        lda     #0
        sta     $46
        sta     $47
        php
        sei
@go:    jsr     $C000
.ifdef COEDGS
        bit     $C080           ; part of the program is in the language card
.endif
        bcs     @bad
        lda     #0
        beq     @end
@bad:   cmp     #0
        bne     @end
        lda     #$27
@end:   sta     _dev_result
        plp
        txa                     ; X = low byte, Y = high byte
        pha
        tya
        tax
        pla
        rts

; unsigned int dev_blocks(void): STATUS of blk_unit's driver.
_dev_blocks:
        lda     #0
        jmp     _dev_command

; the running checksum both ends of the wire keep: a += byte, b += a + carry
.macro  SUM
        clc
        adc     _sum_a
        sta     _sum_a
        adc     _sum_b
        sta     _sum_b
.endmacro

; void __fastcall__ sum_add(const unsigned char *p, unsigned int n)
_sum_add:
        jsr     args
        beq     @done
@loop:  lda     (ptr1),y
        SUM
        jsr     next
        bne     @loop
@done:  rts

.ifndef COEDGS
; void __fastcall__ cogs_take(unsigned char *p, unsigned int n): n bytes
; from the card into p, added to the checksum. Stops on a timeout.
_cogs_take:
        jsr     args
        beq     @done
@loop:  jsr     _cogs_get       ; keeps Y
        ldx     _cogs_to
        bne     @done
        sta     (ptr1),y
        SUM
        jsr     next
        bne     @loop
@done:  rts

; void __fastcall__ cogs_give(const unsigned char *p, unsigned int n)
_cogs_give:
        jsr     args
        beq     @done
@loop:  lda     (ptr1),y
        jsr     _cogs_put       ; keeps Y
        jsr     next
        bne     @loop
@done:  rts

.endif

args:   sta     ptr2            ; n in ptr2, p in ptr1, Z when n = 0
        stx     ptr2+1
        jsr     popax
        sta     ptr1
        stx     ptr1+1
        ldy     #0
        lda     ptr2
        ora     ptr2+1
        rts

next:   iny                     ; one byte on; Z when all are done
        bne     @n
        inc     ptr1+1
@n:     lda     ptr2
        bne     @l
        dec     ptr2+1
@l:     dec     ptr2
        lda     ptr2
        ora     ptr2+1
        rts

; unsigned char __fastcall__ mem_diff(const unsigned char *a, const
; unsigned char *b): 1 when the 512 bytes differ.
_mem_diff:
        sta     ptr2
        stx     ptr2+1
        jsr     popax
        sta     ptr1
        stx     ptr1+1
        ldx     #2
        ldy     #0
@loop:  lda     (ptr1),y
        cmp     (ptr2),y
        bne     @diff
        iny
        bne     @loop
        inc     ptr1+1
        inc     ptr2+1
        dex
        bne     @loop
        txa                     ; X = 0
        rts
@diff:  lda     #1
        ldx     #0
        rts

; ---------------------------------------------------------- the formatter
; fmt_open(): motor on for blk_unit's drive, the head to track 0.
; disk_format(): write track fmt_track; 0, or $2B when write protected.
; fmt_close(): motor off.

_fmt_open:
        lda     _blk_unit
        and     #$70
        sta     slot
        tax
        lda     _blk_unit
        asl
        lda     #0
        rol
        sta     _fmt_drive
        lda     READ,x
        lda     SHIFT,x
        lda     MOTORON,x
        txa
        clc
        adc     _fmt_drive
        tay
        lda     DRIVE1,y
        lda     #10             ; a second for the drive to reach its speed
        sta     tmp3
@spin:  lda     #200
        jsr     wait
        dec     tmp3
        bne     @spin
        lda     #80             ; from anywhere, 40 tracks out: track 0
        sta     half
        lda     #0
        sta     goal
        jmp     seek

_fmt_close:
        ldx     slot
        lda     READ,x
        lda     SHIFT,x
        lda     MOTOROFF,x
        rts

; Move the head from `half` to `goal`, one half track at a time.
seek:   lda     half
        cmp     goal
        beq     @there
        bcc     @in
        dec     half
        bcs     @step
@in:    inc     half
@step:  lda     half
        and     #3
        asl
        ora     slot
        tay
        lda     PHASE+1,y       ; this phase on
        lda     #90             ; about 20 ms
        jsr     wait
        lda     PHASE,y         ; and off
        jmp     seek
@there: lda     half            ; hold the last phase while it settles
        and     #3
        asl
        ora     slot
        tay
        lda     PHASE+1,y
        lda     #100
        jsr     wait
        lda     PHASE,y
        lda     #60
        ; fall into wait

; About 2.5 * A * A microseconds, the Monitor's WAIT.
wait:   sec
@w2:    pha
@w3:    sbc     #1
        bne     @w3
        pla
        sbc     #1
        bne     @w2
        rts

_disk_format:
        lda     _fmt_track
        asl
        sta     goal
        jsr     seek
        ldy     #0              ; the timed code to its page
@copy:  lda     timed_load,y
        sta     TIMED,y
        lda     timed_load+64,y ; (it is a little over 256 bytes long)
        sta     TIMED+64,y
        iny
        bne     @copy
        ldy     #15             ; the sector numbers, ready to send
@prep:  tya
        jsr     odd
        sta     sec1,y
        tya
        ora     #$AA
        sta     sec2,y
        tya
        eor     #$FE            ; volume 254, as DOS and the FILER use
        eor     _fmt_track
        sta     tmp1
        jsr     odd
        sta     chk1,y
        lda     tmp1
        ora     #$AA
        sta     chk2,y
        dey
        bpl     @prep
        lda     _fmt_track
        jsr     odd
        sta     ptr1            ; the track, 4-and-4
        lda     _fmt_track
        ora     #$AA
        sta     ptr1+1
        lda     #0
        sta     tmp1            ; the sector
        lda     #SYNC_LAPS
        sta     tmp2
        lda     #GAP3
        sta     tmp3
        lda     #$96
        sta     tmp4            ; a zero, in 6-and-2
        lda     #$DE
        sta     sreg
        php
        sei
        lda     _gs             ; a IIGS: 1 MHz while we write
        beq     @go
        lda     $C036
        sta     speed
        and     #$7F
        sta     $C036
@go:    jsr     write_track
        ldy     _gs
        beq     @slow
        ldy     speed
        sty     $C036
@slow:  plp
        ldx     #0
        rts

odd:    lsr                     ; the first byte of a 4-and-4 pair
        ora     #$AA
        rts

; The timed part, copied to TIMED. Between two stores run CMP (4), RTS (6),
; "c" cycles of our own, JSR (6), n cycles of padding in w<n>, and STA (5):
; 21 + c + n. So c + n = 11 makes 32 cycles, a disk byte, and c + n = 19
; makes 40, a self-sync byte.
.macro  SAMEPAGE loop
        .assert >(loop) = >(*), error, "a timed loop crosses a page"
.endmacro

timed_load:
        .org    TIMED
write_track:
        ldx     slot
        lda     LOAD,x
        lda     READ,x
        bpl     @free
        lda     SHIFT,x
        lda     #$2B            ; write protected
        rts
@free:  lda     #$FF
        ldy     #0
        sta     WRITE,x         ; write mode, a first $FF in the latch
        cmp     SHIFT,x
        bit     tmp1
        nop
        jmp     @lap

@again: jsr     w6              ; c = 17: 44 cycles, still a sync
        nop
        nop
        nop
        nop
        nop

; more than one turn of sync, to wipe the old track
@lap:   jsr     w9              ; c = 10
        nop
        bit     tmp1
        dey
        bne     @lap            ; falls through with c = 9
        SAMEPAGE @lap
        dec     tmp2            ; 14
        bne     @again          ; 17, or 16:
        SAMEPAGE @again
        ldy     tmp3            ; 19
        jsr     w4              ; 44 cycles, still a sync
        nop
        nop
        nop
        nop
        nop

; the sector: gap, header
@gap:   jsr     w9              ; c = 10
        nop
        bit     tmp1
        dey
        bne     @gap            ; c = 9
        SAMEPAGE @gap
        lda     byteD5          ; 13
        jsr     w6              ; (40 for the last sync) D5
        lda     #$AA
        jsr     w9
        lda     #$96
        jsr     w9
        lda     #$FF            ; volume 254, 4-and-4: FF FE
        jsr     w9
        lda     #$FE
        jsr     w9
        lda     ptr1            ; the track
        nop
        jsr     w6
        lda     ptr1+1
        nop
        jsr     w6
        ldy     tmp1            ; the sector
        lda     sec1,y
        jsr     w4
        lda     sec2,y
        bit     tmp1
        jsr     w4
        lda     chk1,y          ; the checksum
        bit     tmp1
        jsr     w4
        lda     chk2,y
        bit     tmp1
        jsr     w4
        lda     #$DE
        jsr     w9
        lda     #$AA
        jsr     w9
        lda     #$EB
        jsr     w9
        lda     #$FF
        jsr     w9
        ldy     #6
        nop
        nop
        nop
        nop
@gap2:  jsr     w9              ; c = 10
        nop
        bit     tmp1
        dey
        bne     @gap2
        SAMEPAGE @gap2
        lda     byteD5

; 256 zero bytes: 342 data nibbles and their checksum, all $96
        jsr     w6              ; D5
        lda     #$AA
        jsr     w9
        lda     #$AD
        jsr     w9
        lda     #$96
        bit     tmp1
@d1:    jsr     w6              ; c = 5
        dey
        bne     @d1             ; 256 times, then c = 4
        SAMEPAGE @d1
        lda     tmp4            ; 7
        jsr     w4
        ldy     #86
        bit     tmp1
@d2:    jsr     w6
        dey
        bne     @d2
        SAMEPAGE @d2
        lda     sreg            ; 7
        jsr     w4              ; DE
        lda     #$AA
        jsr     w9
        lda     #$EB
        jsr     w9
        lda     #$FF
        jsr     w9
        inc     tmp1            ; the next sector
        ldy     tmp1
        nop
        jsr     w9              ; c = 10
        cpy     #16
        beq     @done
        ldy     tmp3
        jmp     @gap            ; c = 10

@done:  jsr     w6              ; one more, whole
        pha                     ; let its bits out
        pla
        pha
        pla
        pha
        pla
        pha
        pla
        lda     READ,x
        lda     SHIFT,x
        lda     #0
        rts

w9:     bit     tmp1
w6:     nop
w4:     nop
        nop
        sta     LOAD,x
        cmp     SHIFT,x
        rts

byteD5: .byte   $D5
        .assert * <= TIMED + 320, error, "the timed code is too long to copy"
        .reloc

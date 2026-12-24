; card.s - the CoGS card's registers, for CoED on the IIGS (cc65, ProDOS 8).
;
; Sixteen registers at $C080 + slot*16 (CoGS Technical Reference, chapter 2).
; Everything here runs in emulation mode with an 8-bit index: the reference
; forbids 16-bit indexed reads of DATA, which pop two bytes on a real 65816.
; Detection, the background player check and the recovery after a lost byte
; follow the official CoGS SDK 1.0 RC1 (MIT, Rob Perissi).

        .export _card_find, _card_put, _card_avail, _card_rd, _card_link
        .export _card_busy, _card_resync, _card_burst, _card_slot
        .export _boot_slot, _card_send, _gs
        .import popax
        .importzp ptr1, ptr2, ptr3, tmp1

DATA    = $C080
STATUS  = $C081
CONTROL = $C084
ID      = $C085
VERSION = $C086
USEL    = $C08D
UFLG    = $C08F

        .rodata
_gs:            .byte 1         ; for ../a2/drive.s: always a IIGS here

        .bss
_card_slot:     .res 1          ; 1 to 7, 0 when no card
slot16:         .res 1

        .code

; unsigned char card_find(void): the slot of the first card, 0 if none
_card_find:
        ldy     #1
@slot:  tya
        ora     #$C0
        sta     @rom+2
@rom:   lda     $C007           ; patched to $Cn07: $3C there is a Disk II,
        cmp     #$3C            ; whose registers move its motor
        beq     @next
        tya
        asl
        asl
        asl
        asl
        tax
        lda     ID,x
        cmp     #$A2
        bne     @next
        lda     VERSION,x
        beq     @next
        lda     STATUS,x
        cmp     #$FF
        beq     @next
        stx     slot16
        sty     _card_slot
        tya
        ldx     #0
        rts
@next:  iny
        cpy     #8
        bne     @slot
        lda     #0
        sta     _card_slot
        tax
        rts

; unsigned char card_busy(void): nonzero when a background stream (music)
; owns the card (protocol 5 and later can tell)
_card_busy:
        ldx     slot16
        lda     VERSION,x
        cmp     #5
        bcc     @no
        lda     #8
        sta     USEL,x
        lda     UFLG,x
        and     #$80
        ldx     #0
        rts
@no:    lda     #0
        tax
        rts

; unsigned char __fastcall__ card_put(unsigned char b): one byte to the card
; once TX_READY (STATUS bit 6) is set. 0 when the card never got ready.
_card_put:
        sta     tmp1
        ldx     slot16
        ldy     #0
        sty     ptr1
        sty     ptr1+1
@wait:  lda     STATUS,x
        and     #$40
        bne     @go
        dec     ptr1
        bne     @wait
        dec     ptr1+1
        bne     @wait
        lda     #0
        tax
        rts
@go:    lda     tmp1
        sta     DATA,x
        lda     #1
        ldx     #0
        rts

; void __fastcall__ card_send(const unsigned char *p, unsigned int n): n bytes,
; stopping early when the card takes no more
_card_send:
        sta     ptr2
        stx     ptr2+1
        jsr     popax
        sta     ptr3
        stx     ptr3+1
@loop:  lda     ptr2
        ora     ptr2+1
        beq     @done
        ldy     #0
        lda     (ptr3),y
        jsr     _card_put
        tax
        beq     @done
        inc     ptr3
        bne     @n
        inc     ptr3+1
@n:     lda     ptr2
        bne     @l
        dec     ptr2+1
@l:     dec     ptr2
        jmp     @loop
@done:  rts

; unsigned char card_avail(void): nonzero when a byte waits
_card_avail:
        ldx     slot16
        lda     STATUS,x
        and     #$80
        ldx     #0
        rts

; unsigned char card_rd(void): pop one byte (card_avail first)
_card_rd:
        ldx     slot16
        lda     DATA,x
        ldx     #0
        rts

; unsigned __fastcall__ card_burst(unsigned char *dst, unsigned char n):
; up to n bytes that are already there, each one checked in STATUS.
; -> how many came
_card_burst:
        sta     tmp1
        jsr     popax
        sta     ptr2
        stx     ptr2+1
        ldx     slot16
        ldy     #0
@next:  cpy     tmp1
        beq     @done
        lda     STATUS,x
        bpl     @done
        lda     DATA,x
        sta     (ptr2),y
        iny
        bne     @next
@done:  tya
        ldx     #0
        rts

; unsigned char card_link(void): STATUS bit 4, the card has a network
_card_link:
        ldx     slot16
        lda     STATUS,x
        and     #$10
        ldx     #0
        rts

; void card_resync(void): after a lost byte, flush what we were sending,
; then what the card was sending
_card_resync:
        ldx     slot16
        lda     #$08
        sta     CONTROL,x
        lda     #$04
        sta     CONTROL,x
        rts

; void boot_slot(void): start the card's slot, as PR#n does. The cc65
; runtime keeps language card RAM over the monitor ROM: the slot ROM needs
; the monitor, so the ROM comes back first.
_boot_slot:
        sei
        bit     $C082
        lda     _card_slot
        ora     #$C0
        sta     @go+2
        ldx     #$FF
        txs
        cli
@go:    jmp     $C000

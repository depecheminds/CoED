; cogs.s - the CoGS card's registers, for COED.SYSTEM (cc65, ProDOS 8).
;
; The card answers in sixteen registers at $C080 + slot*16 (CoGS Technical
; Reference, chapter 2). Every access goes through "lda/sta $C08x,x" with X
; holding slot*16, the form the card's own slot ROM uses: an indexed store
; does one dummy read of DATA first, which the card puts back (the "indexed
; stores are compensated" rule), and an 8-bit index never adds a cycle.

        .export _cogs_find, _cogs_put, _cogs_avail, _cogs_rd, _cogs_link
        .export _cogs_slot

DATA    = $C080
STATUS  = $C081
ID      = $C085
VERSION = $C086

        .bss
_cogs_slot:     .res 1          ; 1 to 7, 0 when no card
slot16:         .res 1

        .code

; unsigned char cogs_find(void): the slot of the card, 0 if none.
; Only a slot whose ROM looks like a SmartPort block device ($Cn01 $20,
; $Cn03 $00, $Cn05 $03, $Cn07 $00) is probed, so a Disk II's stepper
; switches are never touched by the register reads that follow.
_cogs_find:
        ldy     #7
@slot:  tya
        ora     #$C0
        sta     @rom+2
        ldx     #1
        jsr     @peek
        cmp     #$20
        bne     @next
        ldx     #3
        jsr     @peek
        cmp     #$00
        bne     @next
        ldx     #5
        jsr     @peek
        cmp     #$03
        bne     @next
        ldx     #7
        jsr     @peek
        cmp     #$00
        bne     @next
        tya
        asl
        asl
        asl
        asl
        tax
        lda     ID,x
        cmp     #$A2            ; always $A2 on a CoGS card
        bne     @next
        lda     VERSION,x
        beq     @next
        lda     STATUS,x
        cmp     #$FF            ; floating bus
        beq     @next
        stx     slot16
        sty     _cogs_slot
        tya
        ldx     #0
        rts
@next:  dey
        bne     @slot
        lda     #0
        sta     _cogs_slot
        tax
        rts
@peek:
@rom:   lda     $C000,x         ; high byte patched to $Cn
        rts

; void __fastcall__ cogs_put(unsigned char b): one byte to the card,
; after TX_READY (STATUS bit 6).
_cogs_put:
        ldx     slot16
        pha
@wait:  lda     STATUS,x
        and     #$40
        beq     @wait
        pla
        sta     DATA,x
        rts

; unsigned char cogs_avail(void): nonzero when a byte waits at DATA.
_cogs_avail:
        ldx     slot16
        lda     STATUS,x
        and     #$80
        ldx     #0
        rts

; unsigned char cogs_rd(void): pop one byte (call cogs_avail first).
_cogs_rd:
        ldx     slot16
        lda     DATA,x
        ldx     #0
        rts

; unsigned char cogs_link(void): STATUS bit 4, the card has a network.
_cogs_link:
        ldx     slot16
        lda     STATUS,x
        and     #$10
        ldx     #0
        rts

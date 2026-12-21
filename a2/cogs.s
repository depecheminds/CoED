; cogs.s - the CoGS card's registers, for COED.SYSTEM (cc65, ProDOS 8).
;
; The card answers in sixteen registers at $C080 + slot*16 (CoGS Technical
; Reference, chapter 2). Every access goes through "lda/sta $C08x,x" with X
; holding slot*16, the form the card's own slot ROM uses: an indexed store
; does one dummy read of DATA first, which the card puts back (the "indexed
; stores are compensated" rule), and an 8-bit index never adds a cycle.
;
; Detection, the startup check and the count-gated drain follow the
; official CoGS SDK 1.0 (github.com/rperissi/cogs-sdk, MIT): lib/cogs6502.s
; and lib/cogs.c.

        .export _cogs_find, _cogs_put, _cogs_link, _cogs_view
        .export _cogs_get, _cogs_resync
        .export _cogs_slot, _cogs_to

DATA    = $C080
STATUS  = $C081
RXLO    = $C082
RXHI    = $C083
CONTROL = $C084
ID      = $C085
VERSION = $C086
USEL    = $C08D
UFLG    = $C08F

        .bss
_cogs_slot:     .res 1          ; 1 to 7, 0 when no card
_cogs_to:       .res 1          ; 1 after a byte did not come in time
slot16:         .res 1
queued:         .res 2          ; bytes the card said it holds, not popped yet
ticks:          .res 3

        .code

; unsigned char cogs_find(void): the slot of the card, 0 if none.
; The SDK's presence probe, slots 1 to 7, first match: ID reads $A2,
; VERSION is not 0, STATUS is not $FF (a floating bus). A slot whose ROM
; is a Disk II controller's ($Cn01 $20, $Cn03 $00, $Cn05 $03, $Cn07 $3C)
; is skipped, so the probe never touches its stepper switches.
_cogs_find:
        ldy     #1
@slot:  tya
        ora     #$C0
        sta     @rom+2
        ldx     #1
        jsr     @peek
        cmp     #$20
        bne     @probe
        ldx     #3
        jsr     @peek
        bne     @probe
        ldx     #5
        jsr     @peek
        cmp     #$03
        bne     @probe
        ldx     #7
        jsr     @peek
        cmp     #$3C
        beq     @next           ; a Disk II: leave it alone
@probe: tya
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
        sty     _cogs_slot
        lda     #0
        sta     queued
        sta     queued+1
        tya
        ldx     #0
        rts
@next:  iny
        cpy     #8
        bne     @slot
        lda     #0
        sta     _cogs_slot
        tax
        rts
@peek:
@rom:   lda     $C000,x         ; high byte patched to $Cn
        rts

; unsigned char cogs_view(void): the SDK's cogs_start check. From
; register map 5 on, select the card view (USEL = 8) and read UFLG:
; 1 when a stream plays in the background (the radio), else 0.
_cogs_view:
        ldx     slot16
        lda     VERSION,x
        cmp     #5
        bcc     @free
        lda     #8
        sta     USEL,x
        lda     UFLG,x
        bpl     @free
        lda     #1
        ldx     #0
        rts
@free:  lda     #0
        tax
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

; unsigned char cogs_get(void): the next byte from the card. When the
; card has said how many bytes it holds (RXLO, then RXHI, which RXLO
; latches), those are popped with no status poll; otherwise wait for
; RX_AVAIL, at most about 2.6 million polls (some 30 s at 1 MHz; the card
; always answers, with ERROR when the network fails), then read the
; count. On a timeout, cogs_to = 1 and the result is 0.
_cogs_get:
        ldx     slot16
        lda     queued
        ora     queued+1
        bne     @pop
        lda     #0
        sta     ticks
        sta     ticks+1
        lda     #40
        sta     ticks+2
@poll:  lda     STATUS,x
        bmi     @count
        dec     ticks
        bne     @poll
        dec     ticks+1
        bne     @poll
        dec     ticks+2
        bne     @poll
        lda     #1
        sta     _cogs_to
        lda     #0
        tax
        rts
@count: lda     RXLO,x
        sta     queued
        lda     RXHI,x
        sta     queued+1
        ora     queued
        bne     @pop
        lda     DATA,x          ; RX_AVAIL with a count of 0: one byte
        ldx     #0
        rts
@pop:   lda     queued
        bne     @low
        dec     queued+1
@low:   dec     queued
        lda     DATA,x          ; pop exactly once
        ldx     #0
        rts

; void cogs_resync(void): after a timeout, the Technical Reference's
; clean recovery (chapter 3), never the soft reset: flush the host-to-card
; FIFO and reset the frame parser (CONTROL bit 3), then flush the
; card-to-host FIFO (CONTROL bit 2).
_cogs_resync:
        ldx     slot16
        lda     #$08
        sta     CONTROL,x
        lda     #$04
        sta     CONTROL,x
        lda     #0
        sta     queued
        sta     queued+1
        sta     _cogs_to
        rts

; unsigned char cogs_link(void): STATUS bit 4, the card has a network.
_cogs_link:
        ldx     slot16
        lda     STATUS,x
        and     #$10
        ldx     #0
        rts

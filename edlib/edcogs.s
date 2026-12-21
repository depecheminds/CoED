; edcogs.s - the CoGS card for the "ED" Apple II programs.
;
; Plain 6502 (ca65). No zero page, no ROM call, no DOS or ProDOS call, no
; fixed slot: it can be linked into any program, assembly or cc65 C (see
; edcogs.h). It patches its own code, so it must run from RAM.
;
; Every entry returns C clear and A = 0 when all went well, or C set and an
; error code in A: 1 to 20 are the card's own (CoGS Technical Reference,
; appendix A), $F0 and up are ours (edcogs.inc). A, X and Y are clobbered.
;
;   ed_find     look for the card            -> ed_slot (0 = none)
;   ed_start    ed_find, then PING           -> ed_info (4 bytes)
;   ed_cmd      one command, one reply       ed_op, ed_tx/ed_txlen
;                                            -> ed_rx/ed_rxcap, ed_rxlen
;   ed_http     one HTTP request, the body stays on the card (RETAIN)
;                 ed_method, ed_url, ed_hdrs (0 = none), ed_tx/ed_txlen (body)
;                                            -> ed_status, ed_total
;   ed_read     next piece of that body      ed_rx/ed_rxcap
;                                            -> ed_rxlen, ed_flags (bit 1 = end)
;
; Rules: one foreground user of the card at a time. On a IIGS, call it in
; emulation mode, or at least with 8-bit registers (sep #$30).
;
; The card's rules (indexed access with an 8-bit X, count-gated drain,
; startup check, 16 skipped events) follow the official CoGS SDK 1.0
; (github.com/rperissi/cogs-sdk, MIT, (c) 2026 Rob Perissi).
; (c) Emmanuel D. - MIT licence, like the rest of CoED.

        .setcpu "6502"
        .include "edcogs.inc"

        .export ed_find, ed_start, ed_cmd, ed_http, ed_read
        .export ed_slot, ed_map, ed_info, ed_op, ed_tx, ed_txlen, ed_rx, ed_rxcap
        .export ed_rxlen, ed_method, ed_url, ed_hdrs, ed_status, ed_total
        .export ed_flags, ed_patience

DATA    = $C080
STATUS  = $C081
RXLO    = $C082
RXHI    = $C083
CONTROL = $C084
ID      = $C085
VERSION = $C086
SYNC    = $C08A
USEL    = $C08D
UFLG    = $C08F

SKIPS   = 16                    ; unrelated events allowed before a reply

        .data
desync:         .byte 0         ; a frame was cut: recover before the next
ed_patience:    .byte 60        ; longest wait for a byte, in units of about
                                ; 0.8 s at 1 MHz (less on a faster machine)
        .bss
ed_slot:        .res 1
ed_map:         .res 1          ; VERSION, the register map (4, 5...)
ed_info:        .res 4          ; firmware major, minor, protocol, caps
ed_op:          .res 1
ed_tx:          .res 2
ed_txlen:       .res 2
ed_rx:          .res 2
ed_rxcap:       .res 2
ed_rxlen:       .res 2          ; bytes really stored at ed_rx
ed_method:      .res 2          ; "GET", "PUT"..., ends with 0, like
ed_url:         .res 2          ; the address (255 characters at most)
ed_hdrs:        .res 2          ; and the header lines, each ended by LF
ed_status:      .res 2          ; HTTP status, 200, 404...
ed_total:       .res 4          ; length of the body
ed_flags:       .res 1          ; STREAM_READ flags

slot16:         .res 1
queued:         .res 2          ; bytes the card holds for us, not popped yet
left:           .res 2          ; bytes of the current frame still to pop
fop:            .res 1          ; opcode of the current frame
ticks:          .res 3
skips:          .res 1
want:           .res 1
stored:         .res 2
mlen:           .res 1
ulen:           .res 1
hlen:           .res 2
n:              .res 2
hdr:            .res 7
mask:           .res 1
saved_sp:       .res 1

        .code

; ------------------------------------------------------------ presence

; Slots 1 to 7, first match: ID reads $A2, VERSION is not 0, STATUS is not
; $FF (a floating bus). A slot whose ROM is a Disk II controller's is
; skipped, so that the probe never moves its head.
; An Apple IIc has no slots and its $C0nx are its own ports: do not call
; ed_find there (the C layer checks this).
ed_find:
        lda     #0
        sta     ed_slot
        sta     queued                  ; (desync stays: a retry recovers)
        sta     queued+1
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
        beq     @next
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
        sta     ed_map
        lda     STATUS,x
        cmp     #$FF
        beq     @next
        stx     slot16
        sty     ed_slot
        lda     #0
        clc
        rts
@next:  iny
        cpy     #8
        bne     @slot
        lda     #ED_NOCARD
        sec
        rts
@rom:
@peek:  lda     $C000,x                 ; high byte patched to $Cn
        rts

; Find the card, make sure no background stream (the radio) uses it, PING.
ed_start:
        jsr     ed_find
        bcs     @out
        lda     ed_map
        cmp     #5
        bcc     @ping
        lda     #8                      ; the card's own status view
        sta     USEL,x
        lda     UFLG,x
        bpl     @ping
        lda     #ED_BUSY
        sec
@out:   rts
@ping:  lda     #0
        sta     ed_op
        sta     ed_txlen
        sta     ed_txlen+1
        sta     ed_rxcap+1
        lda     #4
        sta     ed_rxcap
        lda     #<ed_info
        sta     ed_rx
        lda     #>ed_info
        sta     ed_rx+1
        jsr     ed_cmd
        bcs     @out
        lda     ed_rxlen
        cmp     #4
        bcs     ok
        lda     #ED_FRAME
        sec
        rts
ok:     lda     #0
        clc
        rts

; ------------------------------------------------------------ one command

ed_cmd: tsx
        stx     saved_sp
        lda     ed_txlen
        sta     n
        lda     ed_txlen+1
        sta     n+1
        lda     ed_op
        ora     #$80
        sta     want
        lda     ed_op
        jsr     open
        jsr     body
        jsr     reply
        jmp     store

; Wait for the frame `want`: events in front of it are skipped, an ERROR
; that belongs to no socket is this command's answer.
reply:  lda     #SKIPS
        sta     skips
@next:  jsr     frame
        lda     fop
        cmp     want
        beq     @rts
        cmp     #$93
        bne     @skip
        jsr     pop                     ; socket, $FF = none
        cmp     #$FF
        beq     fail93
@skip:  jsr     drain
        dec     skips
        bne     @next
        lda     #ED_FRAME
        jmp     abort
@rts:   rts

fail93: jsr     pop                     ; the card's error code
        pha
        jsr     drain
        pla
        bne     quit
        lda     #ED_FRAME
; leave the library from any depth, error in A, frames still in step
quit:   ldx     saved_sp
        txs
        sec
        rts
; the same when a frame was cut: the next command starts by a recovery
abort:  ldx     #1
        stx     desync
        bne     quit                    ; always

; The rest of the frame: ed_rxcap bytes at most to ed_rx, skip the others.
store:  lda     ed_rx
        sta     @to+1
        lda     ed_rx+1
        sta     @to+2
        lda     #0
        sta     ed_rxlen
        sta     ed_rxlen+1
@loop:  lda     left
        ora     left+1
        beq     @done
        lda     ed_rxlen
        cmp     ed_rxcap
        lda     ed_rxlen+1
        sbc     ed_rxcap+1
        bcs     @rest
        jsr     pop
@to:    sta     $FFFF                   ; patched
        inc     @to+1
        bne     :+
        inc     @to+2
:       inc     ed_rxlen
        bne     @loop
        inc     ed_rxlen+1
        jmp     @loop
@rest:  jsr     drain
@done:  jmp     ok

; ------------------------------------------------------------ HTTP

ed_http:
        tsx
        stx     saved_sp
        lda     #0
        sta     ed_status
        sta     ed_status+1
        lda     ed_method
        ldx     ed_method+1
        jsr     strlen
        bne     @toolong
        sty     mlen
        lda     ed_url
        ldx     ed_url+1
        jsr     strlen
        bne     @toolong
        sty     ulen
        beq     @hdrs                   ; always: strlen's Z
@toolong:
        lda     #9                      ; the card's own BUF_OVERRUN
        jmp     quit
@hdrs:  ldy     #0
        lda     #0
        ldx     ed_hdrs+1
        beq     :+                      ; no header lines
        lda     ed_hdrs
        jsr     strlen
:       sty     hlen
        sta     hlen+1
        ; payload = 8 fixed bytes + method + URL + headers + body
        clc
        lda     #8
        adc     mlen
        sta     n
        lda     #0
        adc     #0
        sta     n+1
        clc
        lda     n
        adc     ulen
        sta     n
        bcc     :+
        inc     n+1
:       clc
        lda     n
        adc     hlen
        sta     n
        lda     n+1
        adc     hlen+1
        sta     n+1
        bcs     @toolong
        lda     n
        adc     ed_txlen
        sta     n
        lda     n+1
        adc     ed_txlen+1
        sta     n+1
        bcs     @toolong
        cmp     #>2048
        bcc     @send
        bne     @toolong
        lda     n
        bne     @toolong                ; 2048 exactly is allowed
@send:  lda     #$20
        jsr     open
        lda     #0                      ; socket 0
        jsr     push
        lda     #$04                    ; RETAIN
        jsr     push
        lda     mlen
        jsr     push
        lda     ed_method
        ldx     ed_method+1
        ldy     mlen
        jsr     short
        lda     ulen
        jsr     push
        lda     ed_url
        ldx     ed_url+1
        ldy     ulen
        jsr     short
        lda     hlen
        sta     n
        jsr     push
        lda     hlen+1
        sta     n+1
        jsr     push
        lda     ed_hdrs
        ldx     ed_hdrs+1
        jsr     bytes
        lda     ed_txlen
        jsr     push
        lda     ed_txlen+1
        jsr     push
        jsr     body
        ; then HTTP_DONE or ERROR for socket 0, whatever comes before
        lda     #0
        sta     skips                   ; 256 other events at most
@wait:  jsr     frame
        lda     fop
        cmp     #$95
        beq     @done
        cmp     #$93
        bne     @other
        jsr     pop
        cmp     #0
        beq     @err
        cmp     #$FF
        bne     @other
@err:   jmp     fail93
@done:  jsr     pop
        cmp     #0
        bne     @other
        jsr     pop
        sta     ed_status
        jsr     pop
        sta     ed_status+1
        ldy     #0
:       jsr     pop
        sta     ed_total,y
        iny
        cpy     #4
        bne     :-
        jsr     drain
        jmp     ok
@other: jsr     drain
        dec     skips
        bne     @wait
        lda     #ED_FRAME
        jmp     abort

; The next piece of the kept body: STREAM_READ on handle 2 (firmware 1.32).
; The whole piece fits ed_rxcap, so nothing is lost between two calls.
ed_read:
        tsx
        stx     saved_sp
        lda     #$F1
        sta     want
        lda     #3
        sta     n
        lda     #0
        sta     n+1
        sta     ed_rxlen
        sta     ed_rxlen+1
        sta     ed_flags
        lda     #$71
        jsr     open
        lda     #2
        jsr     push
        lda     ed_rxcap
        jsr     push
        lda     ed_rxcap+1
        jsr     push
        jsr     reply
        ldy     #0
:       jsr     pop                     ; handle, result, flags, level, length
        sta     hdr,y
        iny
        cpy     #6
        bne     :-
        lda     hdr+2
        sta     ed_flags
        lda     hdr+1
        beq     @data
        pha
        jsr     drain
        pla
        jmp     quit
@data:  jmp     store

; ------------------------------------------------------------ to the card

; Start a frame: opcode in A, payload length in n.
open:   pha
        ldx     slot16
        lda     desync
        beq     @go
        ; Technical Reference, chapter 3: flush the host-to-card FIFO and the
        ; parser, wait for SYNC to move (briefly: old cards have none), then
        ; flush the card-to-host FIFO. Never the soft reset.
        lda     SYNC,x
        sta     mask
        lda     #$08
        sta     CONTROL,x
        ldy     #0
@sync:  lda     SYNC,x
        cmp     mask
        bne     @moved
        iny
        bne     @sync
@moved: lda     #$04
        sta     CONTROL,x
        lda     #0
        sta     desync
        sta     queued
        sta     queued+1
@go:    pla
        jsr     push
        lda     n
        jsr     push
        lda     n+1
; one byte, A, once the card has room (TX_READY)
push:   pha
        lda     #$40
        jsr     await
        pla
        sta     DATA,x
        rts

; the caller's ed_txlen bytes at ed_tx
body:   lda     ed_txlen
        sta     n
        lda     ed_txlen+1
        sta     n+1
        lda     ed_tx
        ldx     ed_tx+1
        jmp     bytes
; Y bytes at A/X
short:  sty     n
        ldy     #0
        sty     n+1
; n bytes at A/X
bytes:  sta     @from+1
        stx     @from+2
@loop:  lda     n
        ora     n+1
        beq     @rts
@from:  lda     $FFFF                   ; patched
        jsr     push
        inc     @from+1
        bne     :+
        inc     @from+2
:       lda     n
        bne     :+
        dec     n+1
:       dec     n
        jmp     @loop
@rts:   rts

; length of the string at A/X -> Y low, A high (Z set when under 256)
strlen: sta     @at+1
        stx     @at+2
        ldy     #0
        sty     hdr
@at:    lda     $FFFF,y                 ; patched
        beq     @end
        iny
        bne     @at
        inc     @at+2
        inc     hdr
        lda     hdr
        cmp     #8                      ; no string of ours is 2 KB long
        bcc     @at
@end:   lda     hdr
        rts

; ------------------------------------------------------------ from the card

; Read a frame's header: opcode in fop, payload length in left.
frame:  lda     #3
        sta     left
        lda     #0
        sta     left+1
        jsr     pop
        sta     fop
        jsr     pop
        pha
        jsr     pop
        sta     left+1
        pla
        sta     left
        rts

drain:  lda     left
        ora     left+1
        beq     @rts
        jsr     pop
        jmp     drain
@rts:   rts

; The next byte of the frame, in A. Y is kept. When the card has said how
; many bytes it holds (RXLO, which latches RXHI), they are popped with no
; other poll. Popping past the end of a frame is a malformed reply.
pop:    lda     left
        bne     :+
        lda     left+1
        beq     @bad
        dec     left+1
:       dec     left
        ldx     slot16
        lda     queued
        ora     queued+1
        bne     @take
        lda     #$80
        jsr     await
        lda     RXLO,x
        sta     queued
        lda     RXHI,x
        sta     queued+1
        ora     queued
        beq     @one                    ; RX_AVAIL with a count of 0: one byte
@take:  lda     queued
        bne     :+
        dec     queued+1
:       dec     queued
@one:   lda     DATA,x                  ; pop exactly once
        rts
@bad:   lda     #ED_FRAME
        jmp     abort

; Wait for the STATUS bit in A, ed_patience at most. X = slot * 16 on return.
await:  sta     mask
        ldx     slot16
        lda     STATUS,x
        and     mask
        bne     @rts
        sta     ticks
        sta     ticks+1
        lda     ed_patience
        sta     ticks+2
@poll:  lda     STATUS,x
        and     mask
        bne     @rts
        dec     ticks
        bne     @poll
        dec     ticks+1
        bne     @poll
        dec     ticks+2
        bne     @poll
        lda     #ED_TIMEOUT
        jmp     abort
@rts:   rts

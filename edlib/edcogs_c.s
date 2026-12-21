; edcogs_c.s - what cc65 needs to call edcogs.s: C names, and X = 0 behind
; every result. Assembly programs do not need this file.

        .import ed_find, ed_start, ed_cmd, ed_http, ed_read
        .import ed_slot, ed_map, ed_info, ed_op, ed_tx, ed_txlen, ed_rx, ed_rxcap
        .import ed_rxlen, ed_method, ed_url, ed_hdrs, ed_status, ed_total
        .import ed_flags, ed_patience

        .export _ed_find, _ed_start, _ed_cmd, _ed_http, _ed_read
        .export _ed_slot = ed_slot, _ed_map = ed_map, _ed_info = ed_info
        .export _ed_op = ed_op, _ed_tx = ed_tx, _ed_txlen = ed_txlen
        .export _ed_rx = ed_rx, _ed_rxcap = ed_rxcap, _ed_rxlen = ed_rxlen
        .export _ed_method = ed_method, _ed_url = ed_url, _ed_hdrs = ed_hdrs
        .export _ed_status = ed_status, _ed_total = ed_total
        .export _ed_flags = ed_flags, _ed_patience = ed_patience

        .code
_ed_find:
        jsr     ed_find
        ldx     #0
        rts
_ed_start:
        jsr     ed_start
        ldx     #0
        rts
_ed_cmd:
        jsr     ed_cmd
        ldx     #0
        rts
_ed_http:
        jsr     ed_http
        ldx     #0
        rts
_ed_read:
        jsr     ed_read
        ldx     #0
        rts

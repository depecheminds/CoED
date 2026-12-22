; edcogs.inc - error codes of edcogs.s (1 to 20 are the card's own)
ED_NOCARD  = $F0                ; no CoGS card in slots 1 to 7
ED_BUSY    = $F1                ; a stream (the radio) is playing on the card
ED_TIMEOUT = $F2                ; the card stopped answering
ED_FRAME   = $F3                ; an answer that makes no sense

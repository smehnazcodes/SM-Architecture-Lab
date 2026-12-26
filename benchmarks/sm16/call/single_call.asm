; CALL computes the byte return address instead of embedding a literal.
    CALL subroutine
    LDI A, 0xBEEF
    HALT
subroutine:
    RET

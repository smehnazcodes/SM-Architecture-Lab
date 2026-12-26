; Control: with B=0, SUB does not change A.
    LDI A, 0x1234
    LDI B, 0
    SUB
    HALT

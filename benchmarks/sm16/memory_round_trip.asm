; A 16-bit round-trip through the highest installed word.
    LDI A, 0xBEEF
    STA 0x3FFE
    LDI A, 0
    LDA 0x3FFE
    HALT

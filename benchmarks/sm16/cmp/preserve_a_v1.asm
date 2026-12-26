; Both programs must retain A and store a copy at 0x0100.
    LDI A, 0x8123
    LDI B, 0x9000
    STA 0x0100
    SUB
    JZ bad
    LDA 0x0100
    HALT
bad: LDI B, 0xBAD
    HALT

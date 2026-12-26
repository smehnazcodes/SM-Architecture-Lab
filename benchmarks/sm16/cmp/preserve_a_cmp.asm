; Same comparison, branch, final registers and data write as frozen v1.
    LDI A, 0x8123
    LDI B, 0x9000
    STA 0x0100
    CMP
    JZ bad
    HALT
bad: LDI B, 0xBAD
    HALT

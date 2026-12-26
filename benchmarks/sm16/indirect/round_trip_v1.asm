; Known address; initialize B to the same pointer as the indirect variant.
LDI B, 0x3FFE
LDI A, 0xBEEF
STA 0x3FFE
LDI A, 0
LDA 0x3FFE
HALT

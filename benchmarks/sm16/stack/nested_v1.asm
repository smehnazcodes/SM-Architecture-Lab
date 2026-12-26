; Manually assign nested saves to the same two stack slots.
LDI A, 0x1234
STA 0x3FFE
LDI A, 0xCAFE
STA 0x3FFC
LDI A, 0
LDA 0x3FFC
XOR
LDA 0x3FFE
HALT

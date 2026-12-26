; Emulate the fixed first stack slot with absolute accesses.
LDI A, 0xBEEF
STA 0x3FFE
LDI A, 0
LDA 0x3FFE
HALT

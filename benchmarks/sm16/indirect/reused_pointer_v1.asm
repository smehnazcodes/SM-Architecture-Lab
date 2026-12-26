; Read the same initialized location three times, with arithmetic between reads.
LDI B, 0x0100
LDI A, 0xBEEF
STA 0x0100
LDA 0x0100
XOR
LDA 0x0100
ADD
LDA 0x0100
HALT

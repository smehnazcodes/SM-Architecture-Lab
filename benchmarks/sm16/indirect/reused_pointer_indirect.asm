; Same transfers and ALU work, with the pointer reused across accesses.
LDI B, 0x0100
LDI A, 0xBEEF
STA [B]
LDA [B]
XOR
LDA [B]
ADD
LDA [B]
HALT

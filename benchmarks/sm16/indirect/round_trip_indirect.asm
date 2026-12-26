; B supplies both data addresses.
LDI B, 0x3FFE
LDI A, 0xBEEF
STA [B]
LDI A, 0
LDA [B]
HALT

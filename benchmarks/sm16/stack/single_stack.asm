; The same save/restore through the implicit SP.
LDI A, 0xBEEF
PUSH A
LDI A, 0
POP A
HALT

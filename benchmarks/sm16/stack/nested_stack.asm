; SP determines the slot and restores words in reverse push order.
LDI A, 0x1234
PUSH A
LDI A, 0xCAFE
PUSH A
LDI A, 0
POP A
XOR
POP A
HALT

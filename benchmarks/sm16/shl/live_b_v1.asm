; Known-input v1 sequence: use B as a temporary, then set the required final B.
LDI A, 0x8001
LDI B, 0x8001
ADD
LDI B, 0x1234
HALT

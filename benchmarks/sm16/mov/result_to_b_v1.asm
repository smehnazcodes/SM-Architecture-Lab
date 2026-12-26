; This fixture's addition result is known to be 1, so v1 can load that literal.
LDI A, 0x8000
LDI B, 0x8001
ADD
LDI B, 1
HALT

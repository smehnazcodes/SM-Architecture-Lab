; Control: when B already equals A, ADD can double A in one instruction.
LDI A, 0x8000
LDI B, 0x8000
ADD
HALT

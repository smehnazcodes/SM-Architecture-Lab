; Copy the actual ALU result, not an immediate constant.
LDI A, 0x8000
LDI B, 0x8001
ADD
MOV B, A
HALT

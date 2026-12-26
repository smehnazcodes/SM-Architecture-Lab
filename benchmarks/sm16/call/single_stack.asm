; Manual static return using the stack-only ISA. The return instruction is at 0x000A.
    LDI A, 0x000A
    PUSH A
    JMP subroutine
returned:
    LDI A, 0xBEEF
    HALT
subroutine:
    POP A
    JMP returned

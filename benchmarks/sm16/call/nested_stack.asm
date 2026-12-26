; Manual nested static returns. Outer return is at 0x000A, inner at 0x001A.
    LDI A, 0x000A
    PUSH A
    JMP outer
after_outer:
    LDI A, 0xBEEF
    HALT
outer:
    LDI A, 0x001A
    PUSH A
    JMP inner
after_inner:
    POP A
    JMP after_outer
inner:
    POP A
    JMP after_inner

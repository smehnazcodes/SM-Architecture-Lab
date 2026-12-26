; The nested calls save two different return addresses and unwind in LIFO order.
    CALL outer
    LDI A, 0xBEEF
    HALT
outer:
    CALL inner
    RET
inner:
    RET

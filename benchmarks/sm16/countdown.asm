; Starts above the SM-8 data range, then exercises taken and untaken branches.
    LDI A, 0x0101
    LDI B, 1
again: SUB
    JZ done
    JNZ again
done: HALT

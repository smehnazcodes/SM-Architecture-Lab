    .option norvc
    .section .text.start,"ax"
    .globl _start
_start:
    addi a0, zero, 7
    addi a1, zero, 5
    add a0, a0, a1
    ebreak

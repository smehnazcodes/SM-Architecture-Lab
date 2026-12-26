#if __riscv_xlen == 64
    .option arch, rv64i
#else
    .option arch, rv32i
#endif
    .option norvc
    .option norelax
    .section .text.start,"ax"
    .globl _start
_start:
    li s0, 0x280
#if __riscv_xlen == 64
    li t0, 0x81234567fedcba98
    sd t0, 0(s0)
    ld a1, 0(s0)
    lw a2, 0(s0)
    lwu a3, 0(s0)
    sw a3, 4(s0)
    lbu a4, 7(s0)
    srli a5, a1, 44
    srai a6, a1, 44
    slli a7, a1, 45
    addiw a1, a1, -1
    addw a2, a2, a3
    subw a3, a3, a2
    sllw a4, a3, a7
    srlw a5, a3, a7
    sraw a6, a3, a7
#else
    li t0, 0x81234567
    sw t0, 0(s0)
    lw a1, 0(s0)
    lh a2, 2(s0)
    lhu a3, 2(s0)
    sb a3, 0(s0)
    lbu a4, 3(s0)
    srli a5, a1, 12
    srai a6, a1, 12
    slli a7, a1, 13
#endif
    li t1, 12
    li a0, 0
loop:
    jal ra, mix
    addi a0, a0, 1
    addi t1, t1, -1
    bne t1, zero, loop
    fence rw,rw
    ebreak
mix:
    xor t0, t0, a1
    add t0, t0, a0
    sltu t2, t0, a1
    sll t0, t0, t2
    sh t0, 2(s0)
    lhu a1, 2(s0)
    jalr zero, 0(ra)

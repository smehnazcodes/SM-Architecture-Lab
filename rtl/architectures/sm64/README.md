# SM-64 RV64I laboratory core

[sm64_system](sm64_system.sv) connects the [shared multicycle core](../riscv/rv_integer_core.sv) to 64-bit byte-lane RAM. Instructions remain 32 bits with four-byte alignment; two instructions can occupy a 64-bit RAM word. The PC, effective addresses and registers are 64 bits. Bounds checks use the whole address before forming an index.

RV64I adds LD, SD, LWU, full-width shifts and the sign-extending 32-bit arithmetic/shift instructions. The software ABI uses the normal register file for link and stack pointers. As in [SM-32](../sm32/README.md), EBREAK and ECALL report terminal lab environment traps, not privileged firmware dispatch.

Use `python verification/run_sm64.py` for directed tests, or run a freestanding ELF with `python verification/run_riscv_program.py your-program.elf --xlen 64`. A valid ELF is static little-endian RV64I/LP64, linked into the lab map with entry at zero. See [the closeout](../../../analysis/riscv-implementation-results.md) for compiler/emulator and FPGA probe results, and the limits of these checks.

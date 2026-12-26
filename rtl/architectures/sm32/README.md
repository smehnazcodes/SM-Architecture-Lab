# SM-32 RV32I prototype

[sm32_system](sm32_system.sv) integrates the [multicycle core](rv32i_core.sv) with [little-endian RAM](rv32i_ram.sv). The core fetches a 32-bit header, reads two operands from the registered register file, executes, optionally interacts with memory, and retires or reports a trap. [Decode and execution](rv32i_execute.sv) implement the integer computational, control, load/store, FENCE and system-trap instruction families. This is lab RTL, not a compliance or FPGA timing result.

## Interfaces and execution environment

- Assert synchronous reset, then pulse start. Reset sets PC to zero; RAM and x1–x31 are not cleared. Initialize registers before using them. x0 reads zero and cannot be written.
- The optional RAM init file is a hex word image, one 32-bit word per line. The default map is 16 KiB at address zero. Parameterized RAM capacity must be at least one word and a multiple of four bytes. The CPU master presents aligned 32-bit bus requests. It holds address, data and mask stable until valid/ready acceptance, then waits for one response. An external responder must discard outstanding responses on reset. An accepted valid store is not rolled back.
- A zero write mask means read. For stores, bit n enables byte n of the aligned word. Full-width addresses are checked before indexing RAM. The retirement record reports the unaligned *effective* byte address for permitted subword accesses and aligns store bytes within the bus word.
- Traps are terminal until reset. The trace exposes cause 0 (misaligned instruction target), 1 (instruction access fault), 2 (illegal instruction), 3 (breakpoint), 4/5 (load alignment/access), 6/7 (store alignment/access), or 8 (lab ECALL). The trap value is the bad address for address faults, the instruction for an illegal encoding, and zero for the environment events. In this lab, ECALL and EBREAK notify the host rather than dispatching privileged firmware. The ordered, RAM-only FENCE needs no extra transaction.

Run `python verification/run_sm32.py` from the lab root with Icarus on PATH. Logs include instruction retirement, accepted store lanes, and traps. See the [bring-up results](../../../analysis/m8-sm32-bringup.md) for coverage, ELF commands and limits.

The [RISC-V implementation closeout](../../../analysis/riscv-implementation-results.md) adds compiler-linked independent execution and FPGA probe results. To run your own ELF, use the linked program runner with --xlen 32.

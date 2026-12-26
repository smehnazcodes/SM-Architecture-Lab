# M6 decision: SM-32 should target RV32I

**Proceed with a small multicycle RV32I design in the implementation phase.** Widening the two-register SM core preserves the custom software ecosystem and isolates width, but does not provide RISC-V compatibility. Keep that direction as the measurement control, not as the architecture-specific SM-32. Reuse the lab's parameterized arithmetic, transaction discipline, and differential-testing approach; replace the ISA decoder, register/flag model, operand selection, branch logic and byte-lane handling.

## Selected first design

- Target the [ratified RV32I base v2.1](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv32.html). Use fixed 32-bit instructions without C, the R/I/S/B/U/J encodings, a byte PC, 32 integer registers with hardwired x0, and register comparisons rather than Z/C. Use a separate registered two-port operand-read stage, followed by execute, optional memory completion, and retirement. Schedule write-back away from operand reads; same-address read/write collision behavior need not be architectural.
- Implement jumps with link register write-back, masking bit zero for JALR before checking four-byte target alignment. Check taken and untaken misaligned branches separately. Do not import the SM-16 hardware stack: the [software ABI](https://riscv-non-isa.github.io/riscv-elf-psabi-doc/) uses x2 for SP and typically x1 for the return address.
- Use little-endian unified RAM. Start with 16 KiB in simulation at byte address zero and reset PC to zero; evaluate an 8 KiB FPGA map on HX8K. Support byte, halfword and word accesses with lane enables, and sign/zero extension. Reject misaligned or unmapped accesses before any partial store or alias. Keep linkage and memory configuration explicit.
- Define a lab execution-environment boundary that receives precise trap events (PC, cause, bad address where relevant). Treat ECALL and EBREAK as environment traps, not a custom HALT. Preserve FENCE ordering in the in-order, single-outstanding RAM-only system; revisit when adding I/O or buffering. No C, multiply/divide, atomic, CSR, privileged, cache or Linux claim in the first contract.
- Select a pinned standard ELF assembler/compiler and linker with RV32I/ILP32 settings and a lab linker script. The custom SM assembler remains for its own ISA.

## Implementation gates

1. Demonstrate a reproducible assemble/link/load/run path for a hand-written ELF with a known completion outcome.
2. Cover all base encoding families, reserved forms, immediate sign boundaries, x0, branch targets, load extension, each byte lane, and no-side-effect faulting stores.
3. Compare instruction retirement and traps against [Sail](https://github.com/riscv/sail-riscv) or an independent equivalent. Pin and configure applicable [RISC-V ACTs](https://github.com/riscv/riscv-arch-test) in addition to directed and randomized verification. No certification claim follows from the component probe.
4. Map and time the integrated core and RAM before claiming FPGA fit or performance.

The [closeout](../../analysis/m6-m7-results.md) reports component evidence. The subsequent [M8 bring-up](../../analysis/m8-sm32-bringup.md) implements a prototype; the subsequent [implementation closeout](../../analysis/riscv-implementation-results.md) documents the independent ELF comparison and FPGA probe.

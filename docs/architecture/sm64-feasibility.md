# M7 decision: RV64I after RV32I

**Select RV64I as the follow-on, but defer core implementation until RV32I passes its verification gates.** A 64-bit custom accumulator can be a width experiment; it cannot replace the RV64I design. Use the [ratified RV64I base v2.1](https://docs.riscv.org/reference/isa/v20260120/unpriv/rv64.html).

| Area | Carry forward | RV64I-specific work |
| --- | --- | --- |
| Front end | In-order control and 32-bit instruction words without C | Extra encodings and legality checks; instructions do not grow with XLEN |
| Execution | x0, transaction and retirement conventions | 64-bit integer operations and six-bit full-width shift counts. Add 32-bit word operations, five-bit word shifts, and sign extension of the word result. |
| Memory | Little-endian addressing, byte enables, precise faults | LD/SD/LWU; distinguish signed LW from zero-extending LWU. Evaluate eight byte lanes and one native 64-bit transfer. A narrower physical bus would need separate atomicity rules for multi-beat stores. |
| Address map | Small configurable installed RAM, explicit bounds | Keep architectural PC and effective addresses at 64 bits; check the full address before narrowing to a physical RAM index. Test high-bit anti-alias cases. |
| Software | ELF and differential-test workflows | RV64I/LP64 objects, word-result and extension edge cases, and fresh mapping and timing. |

Reuse the verified RV32I format, trap interface and tooling. Measure a carry-chain-friendly arithmetic implementation at fixed XLEN before committing to a 64-bit clock target. The earlier ripple datapath missed 25 MHz in isolation, not on a complete RISC-V core. Keep pipeline, hazards, caches, MMU and privileged behavior separate experiments after the simple core passes validation.

The [closeout](../../analysis/m6-m7-results.md) gives measured storage costs and the toolchain gaps. This was the feasibility outcome. The subsequent [implementation closeout](../../analysis/riscv-implementation-results.md) records a working RV64I lab core and tested scope; no compliance certification is claimed.

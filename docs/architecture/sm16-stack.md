# SM-16 experimental data stack

This is an opt-in extension to the [unchanged v1 contract](sm16-v1.md). Set `ENABLE_STACK=1` on the [system](../../rtl/architectures/sm16/sm16_system.sv) or [CPU](../../rtl/architectures/sm16/sm16_cpu.sv), and use `--enable-stack` on the assembler and reference model.

## Programmer's model

The 16-bit SP holds a byte address. It resets to **0x4000**, the empty sentinel (one word past RAM). The stack grows downward and has **128 word slots**, from 0x3FFE down to 0x3F00. Software must leave that region available for the stack; the unified memory map still permits ordinary accesses to it. SP has no direct software write instruction in this experiment.

| Assembly | Header word | Extension | Effect on success |
| --- | --- | --- | --- |
| `PUSH A` | `0x0050` | None | Store A at SP−2, then commit SP−2 on the successful response. |
| `POP A` | `0x0051` | None | Load A from SP, then commit SP+2 on the successful response. |

Both preserve B and Z/C. Push also preserves A. Both advance the PC by two bytes. The high header bits must be zero, and both headers stay illegal with stack support disabled. No B operands, stack-relative addressing or CALL/RET are included.

## Faults, reset and trace

A push at SP=0x3F00 faults as stack overflow with attempted address 0x3EFE. A pop at SP=0x4000 faults as stack underflow with attempted address 0x4000. Both fault before requesting data RAM and do not update SP, registers, flags or RAM.

Reset reinitializes SP without clearing RAM. An accepted push is already in RAM even if reset intervenes before retirement. An accepted pop read has no architectural effect if reset cancels its response.

The RTL reports qualifiers `stack_fault=1` for overflow and `stack_fault=2` for underflow, with `fault_valid`, the instruction-start PC and the attempted byte address. Normal two-bit fault codes are unchanged and `stack_fault` is zero for those faults. A retired push/pop reports the new SP through `retire_sp_we` and `retire_sp`; the model exposes the corresponding `sp_write`. With the feature disabled, SP reads zero and there are no stack-qualified faults or retirements.

See the [fixed-width experiment](../../analysis/m5-stack-results.md).

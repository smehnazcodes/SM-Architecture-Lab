# SM-16 experimental CALL and RET

These instructions extend the [bounded data stack](sm16-stack.md) without changing the [v1 default](sm16-v1.md). Set **both** `ENABLE_STACK=1` and `ENABLE_CALL_RET=1` on the [system](../../rtl/architectures/sm16/sm16_system.sv) or [CPU](../../rtl/architectures/sm16/sm16_cpu.sv). Pass both `--enable-stack` and `--enable-call-ret` to the assembler and reference model.

| Assembly | Header word | Extension | Effect on success |
| --- | --- | --- | --- |
| `CALL addr16` | `0x0052` | Absolute byte address or label | Store the byte PC after the extension at SP−2. On the successful store response, commit SP−2 and jump to the target. |
| `RET` | `0x0053` | None | Read the return address at SP; if valid, commit SP+2 and redirect PC to that address. |

Both preserve A, B, Z and C. The same stack can hold data and return addresses; software must balance its data pushes and pops before returning. Reserved upper header bits must be zero. Both headers are illegal unless both flags are enabled. There is no link register, ABI, interrupt support, or indirect CALL in this experiment.

## Fault and reset ordering

- CALL first fetches its extension, then checks target alignment/mapping, then checks for stack overflow. If any check fails, no stack request is issued, SP is unchanged, and the instruction does not retire.
- RET checks underflow before reading RAM. It validates the word read from the stack before updating SP. An odd or unmapped return address faults with that bad byte address and leaves the stacked word and SP unchanged.
- The trace records a successful CALL's actual return address and stack slot, and both instructions report SP changes at retirement. PC redirect and SP update commit together. As for PUSH, reset after RAM accepts a CALL store does not undo the saved word; it cancels the pending architectural retirement and resets CPU state including SP. A canceled RET read has no architectural write-back.

See the [fixed-width experiment](../../analysis/m5-call-results.md) for verification and measurement.

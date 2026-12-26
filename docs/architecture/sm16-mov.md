# SM-16 experimental MOV

These optional register transfers do not change the [SM-16 v1 contract](sm16-v1.md). Enable them with `ENABLE_MOV=1` on the [system](../../rtl/architectures/sm16/sm16_system.sv) or the [CPU](../../rtl/architectures/sm16/sm16_cpu.sv), and pass `--enable-mov` to the assembler and independent reference model.

| Assembly | Header word | Extension | Effect |
| --- | --- | --- | --- |
| `MOV A, B` | `0x0014` | None | Copy B into A |
| `MOV B, A` | `0x0015` | None | Copy A into B |

The destination is first. Each form advances the PC by two bytes, preserves its source and Z/C, and does not access data memory. Self-moves and immediate operands are not accepted. The reserved high header bits must be zero. With MOV disabled, both headers fault as illegal. MOV is independent of [SHL](sm16-shl.md) and [CMP](sm16-cmp.md); the [experiment](../../analysis/m5-mov-results.md) enables only MOV.

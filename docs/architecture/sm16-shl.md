# SM-16 experimental SHL

This is the first opt-in feature above SM-16 v1, not a change to the [v1 specification](sm16-v1.md).

| Assembly | Header word | Extension | Result | Z | C |
| --- | --- | --- | --- | --- | --- |
| `SHL A` | `0x0025` | None | A becomes `(old A << 1) & 0xFFFF` | Set if the entire result is zero | Old A bit 15, the bit shifted out |

B and memory do not change. SHL retires as an ordinary single-word instruction and advances by two byte addresses. Bits [15:8] of the header must still be zero; `0x0125` is illegal even when SHL is enabled. There is no shift count operand, SHL B, or alternate shift direction.

The default SM-16 RTL configuration retains the original 14 operations and faults on raw header `0x0025`. Enable the experiment with `ENABLE_SHL=1` on the [system](../../rtl/architectures/sm16/sm16_system.sv) or [bus-facing CPU](../../rtl/architectures/sm16/sm16_cpu.sv), and use `--enable-shl` on both the [assembler](../../tools/assembler/sm16asm.py) and [independent model](../../verification/reference/sm16_model.py). The shared width-study ALU is unchanged. See the [fixed-width results](../../analysis/m5-shl-results.md).

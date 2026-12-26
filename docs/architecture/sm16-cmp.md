# SM-16 experimental CMP

This optional feature does not change the [SM-16 v1 contract](sm16-v1.md). Enable it with `ENABLE_CMP=1` on the [system](../../rtl/architectures/sm16/sm16_system.sv) or the [CPU](../../rtl/architectures/sm16/sm16_cpu.sv), and use `--enable-cmp` with the assembler and independent model.

| Assembly | Header word | Extension | Z | C |
| --- | --- | --- | --- | --- |
| `CMP` | `0x0026` | None | 1 exactly when A equals B | 1 exactly when unsigned A is at least B (no borrow) |

The implicit operands are A and B. CMP reuses the subtraction calculation for flags but suppresses register write-back. Neither A, B nor RAM changes. It retires as one two-byte instruction and makes the stored Z flag available to the following JZ or JNZ. It does not define signed comparisons or new branches. The reserved header bits must be zero, and v1 compatibility mode still treats 0x0026 as illegal.

CMP and [SHL](sm16-shl.md) can be enabled independently. The [measurement](../../analysis/m5-cmp-results.md) enables only CMP.

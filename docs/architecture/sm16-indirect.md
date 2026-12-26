# SM-16 experimental B-pointer addressing

The opt-in instructions below use B as an unsigned 16-bit **byte address**. They do not change the [SM-16 v1 contract](sm16-v1.md). Enable them with `ENABLE_INDIRECT=1` on the [system](../../rtl/architectures/sm16/sm16_system.sv) or [CPU](../../rtl/architectures/sm16/sm16_cpu.sv), and pass `--enable-indirect` to the assembler and independent reference model.

| Assembly | Header word | Extension | Effect |
| --- | --- | --- | --- |
| `LDA [B]` | `0x0042` | None | Read a word from the byte address in B into A |
| `STA [B]` | `0x0043` | None | Write the word in A to the byte address in B |

Both instructions advance the PC by one word and leave B and Z/C alone. The existing absolute `LDA addr16` and `STA addr16` retain their extension words. B is not incremented or decremented. No `[A]`, displacement, or indirect jump forms are defined.

An odd B raises the same misalignment fault as an odd absolute operand; an aligned B outside installed RAM raises an unmapped-access fault. In either case the fault reports the offending B address and the instruction-start PC, and the failed instruction does not retire or change registers, flags or RAM. A completed store is reported with its effective byte address. Reset cancels incomplete CPU state, not a store already accepted by RAM. The feature is independent of [MOV](sm16-mov.md), which can optionally put a calculated address into B.

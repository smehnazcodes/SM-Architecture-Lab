# SM-16 assembler

From the lab root:

```powershell
New-Item -ItemType Directory -Force build
python tools/assembler/sm16asm.py benchmarks/sm16/memory_round_trip.asm -o build/sm16.bin
```

The CLI writes the [v1 raw image](../../docs/architecture/sm16-v1.md): contiguous 16-bit words, low byte first. Mnemonics, registers and labels are case-insensitive. Use decimal, `0x` hex or `0b` binary literals. Labels resolve to absolute byte addresses; semicolons introduce comments. Address operands must be even and mapped. Use raw binary fixtures, not normal assembly, when deliberately testing hardware faults. The assembler has no data directives or SM-8 binary mode.

To assemble the experimental [SHL instruction](../../docs/architecture/sm16-shl.md), pass --enable-shl. It stays rejected by default.

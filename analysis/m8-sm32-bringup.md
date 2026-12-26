# M8: SM-32 RV32I bring-up

A usable [multicycle SM-32 system](../rtl/architectures/sm32/README.md) now runs RV32I integer programs in the lab. It connects a synchronous 2-read/1-write register file, an integer decoder/datapath, precise retirement and trap interfaces, and a unified 16 KiB RAM. SM-16 and the original SM-8 are separate and unchanged.

## Verification performed

- **50 directed scenarios passed:** 25 fixtures using integrated RAM and the same 25 with delayed bus acceptance and responses. Explicit expected traces cover arithmetic, comparisons, shifts, LUI/AUIPC, link/branch behavior including taken and untaken misalignment, aligned subword lanes, signed and unsigned loads, x0 behavior, FENCE, illegal instructions, and ECALL/EBREAK. Tests compare retirement records, trap cause/PC/value, and accepted store lanes. They include the last mapped word, negative offsets, and high addresses that must not alias low RAM.
- The [ELF loader](../tools/assembler/rv32_elf.py) flattened a synthetic ELF32 fixture, checked bounds and malformed inputs, zero-filled a BSS tail, and fed the resulting image through RTL to an EBREAK with a0=12. This verifies the loader-to-RTL path independently of a compiler installation. A **compiler-linked** ELF was not produced in this environment.
- Yosys hierarchy, process lowering, memory collection, and structural checking passed on the integrated top. There is no placed/routed performance result or independent ISA compliance result.

## Reproduce the directed tests

```powershell
python verification/run_sm32.py
```

Run from the lab root with Python and Icarus tools on PATH. See the [Windows tool notes](../verification/m1-results.md) for Icarus helper paths.

## Compiler smoke path

With an RV32-capable bare-metal GNU toolchain, use the [assembly fixture](../benchmarks/sm32/smoke.S) and [lab linker script](../benchmarks/sm32/lab.ld):

```powershell
New-Item -ItemType Directory -Force build
riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -nostdlib -nostartfiles -Wl,--no-relax -T benchmarks/sm32/lab.ld benchmarks/sm32/smoke.S -o build/sm32-smoke.elf
python verification/run_sm32.py --smoke-elf build/sm32-smoke.elf
```

The ELF reader accepts static ELF32 RISC-V, soft-float flags zero, entry at address zero, and nonoverlapping PT_LOAD segments in the lab map. The software test expects the linked smoke program to reach EBREAK after adding 7 and 5.

Independent retirement comparison with Sail or an equivalent, applicable architectural tests, and target-specific mapping and timing remain open. These gates are required before treating SM-32 as verified hardware or advancing the RV64I core.

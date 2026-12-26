# SM-32 and SM-64 implementation closeout

The lab now has [SM-32 (RV32I)](../rtl/architectures/sm32/README.md) and [SM-64 (RV64I)](../rtl/architectures/sm64/README.md) multicycle systems. They share execution and transaction control without changing the SM-16 custom ISA or the pinned SM-8 reference.

## Functional evidence

| Check | SM-32 | SM-64 |
| --- | ---: | ---: |
| Directed RTL trace scenarios | 50 | 40 |
| Zig-linked workload retirements, per bus profile | 147 | 157 |
| Accepted data stores, per linked run | 14 | 14 |

The directed runs include direct and deliberately delayed memory. They check expected PC/register/memory effects and faults, including high unmapped addresses, zero-register writes, misalignment and invalid encodings. RV64I-specific cases cover both instruction halves of a memory beat, six-bit full-width shifts, five-bit word shifts, sign extension of word results, LW versus LWU, LD/SD and all eight byte lanes.

Zig 0.15.2 assembled and linked both [bare-metal ELF workloads](../benchmarks/riscv/differential.S). Unicorn 2.1.4 independently executed them. The [differential runner](../verification/run_riscv_differential.py) compared retiring PC/header/next PC, register values and write destinations, memory addresses and store bytes, and the terminal lab breakpoint. Each linked run passed with and without bus stalls. The test checks legal program behavior; it does not delegate lab-specific exception cases to Unicorn. [Machine-readable evidence](riscv-differential.json) includes image digests.

## Integrated FPGA probes

Both CPU/RAM systems were synthesized and routed on iCE40 HX8K CT256 at 25 MHz with seeds 7, 19 and 43. The [low-pin-count wrapper](../synthesis/probes/rv_system_probe.sv) gives observable trace activity and uses 8 KiB of preinitialized RAM; the normal simulation tops default to 16 KiB. No development-board pins were constrained.

| Probe | Mapped LUT4s | FFs | 4-Kibit BRAM blocks | Median internal Fmax (seed range) | Met 25 MHz |
| --- | ---: | ---: | ---: | --- | --- |
| RV32I | 2,329 | 385 | 20 | 33.59 MHz (32.30–34.82) | 3/3 |
| RV64I | 4,796 | 677 | 24 | 25.28 MHz (25.05–25.84) | 3/3 |

The slowest RV64I seed had only about 0.05 MHz of nominal margin. These are internal routed estimates for the specific wrapper and target, not board measurements or an I/O timing sign-off. The two implementations differ in data bus organization and RV64I instruction behavior; this is not a width-only claim. The [width-only study](m4-results.md) remains the controlled result for that question. See the [per-seed FPGA report](../synthesis/reports/riscv-system-fpga.json) for source hashes and raw figures.

## Reproduce

From the lab root, with Icarus, Yosys and nextpnr-ice40 on PATH:

```powershell
python verification/run_sm32.py
python verification/run_sm64.py
python synthesis/scripts/run_riscv_fpga.py
```

Install the [pinned optional validation tools](../verification/riscv-tool-requirements.txt) into the environment of your choice. Supply the Zig executable and make the Unicorn Python package importable for the compiler-to-RTL comparison:

```powershell
python verification/run_riscv_differential.py --zig path/to/zig.exe
```

To run a separately linked bare-metal executable, use the [program runner](../verification/run_riscv_program.py), for example `python verification/run_riscv_program.py program.elf --xlen 64`. Link using the [lab memory layout](../benchmarks/sm32/lab.ld), the matching base ISA, and ILP32 or LP64 soft-float ABI; end at EBREAK for successful completion. This runner uses a bounded simulation, not an operating system.

**Scope:** functional base-integer lab cores and measured integrated probes. The official architectural certification suite, privileged modes, interrupts, compressed instructions, Linux boot, and physical board validation are not claimed.

# SM-Architecture-Lab

Four processor designs, one SystemVerilog lab. The project starts with a pinned 8-bit teaching computer, builds a 16-bit accumulator CPU, then explores 32- and 64-bit RISC-V cores. Each design is paired with reproducible verification, and the experiments distinguish **datapath-width scaling** from **architectural feature changes**.

**[Open the live processor comparison](https://smehnazcodes.github.io/SM-Architecture-Demo/)** — compare SM-16, SM-32, and SM-64 in your browser without cloning the project.

| Design | Architecture | Evidence |
| --- | --- | --- |
| **SM-8** | Original 8-bit accumulator computer, preserved in its own repository | [Pinned source and reproduction](docs/architecture/sm8-baseline.md) |
| **SM-16** | Multicycle accumulator CPU with 16 KiB RAM and an independent instruction-set model | [ISA specification](docs/architecture/sm16-v1.md) · [29 RTL/model scenarios](verification/m3-results.md) |
| **SM-32** | Multicycle RV32I lab core with registered operand reads | [Core documentation](rtl/architectures/sm32/README.md) · 50 directed scenarios |
| **SM-64** | Multicycle RV64I lab core with a native 64-bit data bus and 32-bit instructions | [Core documentation](rtl/architectures/sm64/README.md) · 40 directed scenarios |

SM-16's opt-in experiments add [shift](docs/architecture/sm16-shl.md), [compare](docs/architecture/sm16-cmp.md), [register moves](docs/architecture/sm16-mov.md), [indirect addressing](docs/architecture/sm16-indirect.md), a [bounded stack](docs/architecture/sm16-stack.md), and [CALL/RET](docs/architecture/sm16-call.md). The default v1 instruction set is unchanged.

## Interactive demo

Open the [processor comparison](demo/compare.html) after cloning to compare SM-16, SM-32, and SM-64. Switch between the controlled ALU width study and the integrated RISC-V FPGA probes to explore clock estimates and resource counts without mixing the two experiments. The [demo guide](demo/README.md#compare-the-processors) includes the numbers for GitHub readers.

Clone the repository and open [the trace explorer](demo/index.html) in your browser. No install or web server is needed. Step through SM-16 subroutine calls, SM-32 arithmetic, or SM-64 loads and byte stores using traces captured from the RTL simulations. See the [demo guide](demo/README.md) for what to look for and how to regenerate the traces.

**SM-32 walkthrough: 7 + 5**

| PC (hex) | Instruction | Observed effect |
| --- | --- | --- |
| `0x00` | `ADDI a0, x0, 7` | `a0 = 7` |
| `0x04` | `ADDI a1, x0, 5` | `a1 = 5` |
| `0x08` | `ADD a0, a0, a1` | `a0 = 12 (0x0000000C)` |
| `0x0C` | `EBREAK` | Breakpoint ends the trace |

## Quick start

Use Python 3.10+ and Icarus Verilog (`iverilog` and `vvp`) on your PATH. Run these commands from the repository root. On Windows, see the [OSS CAD Suite helper-path notes](verification/m1-results.md) if Icarus cannot locate its helper binaries.

```sh
python verification/run_sm16_cpu.py
python verification/run_sm32.py
python verification/run_sm64.py
```

The tests compare retirement, memory effects, and fault records. They exercise both direct and stalled memory configurations. For standalone work, use the [SM-16 assembler](tools/assembler/README.md), the [SM-16 reference model](verification/reference/README.md), or the [bare-metal RISC-V ELF runner](verification/run_riscv_program.py):

```sh
python verification/run_riscv_program.py program.elf --xlen 64
```

Use `--xlen 32` for SM-32. The program must use the matching base ISA and soft-float ABI, have an entry point at byte zero, fit the lab RAM map, and end at `EBREAK` for successful completion. The [RISC-V closeout](analysis/riscv-implementation-results.md) explains linking and the pinned Zig/Unicorn comparison.

## Results and reproduction

- **Width only:** the [controlled datapath study](analysis/m4-results.md) changes the datapath width from 8 to 64 bits while holding the architecture and tool flow fixed.
- **Architecture only:** the [SM-16 experiment methodology](analysis/methodology.md) compares each optional feature at a fixed width. The [CALL/RET report](analysis/m5-call-results.md), for example, compares against the stack-only core rather than attributing the stack's cost to the new instructions.
- **Integrated RISC-V:** [compiler-linked differential tests](analysis/riscv-implementation-results.md) matched Unicorn for 147 RV32I and 157 RV64I retirements per bus profile. The 8 KiB FPGA probes routed on iCE40 HX8K at three seeds; median internal Fmax was **33.59 MHz** for RV32I and **25.28 MHz** for RV64I. These are routed estimates, not measurements on a physical board or a RISC-V certification claim.

For the synthesis experiments, install Yosys and `nextpnr-ice40` on your PATH. Generated simulation and routing outputs stay under the ignored build directory; reproducible reports are committed. Fetch the frozen experiment snapshots with `git fetch --tags` if they are absent from your checkout.

## Repository map

| Area | Contents |
| --- | --- |
| [RTL](rtl/architectures/README.md) | Architecture-specific systems and [shared width-parameterized blocks](rtl/common/README.md) |
| [Verification](verification/README.md) | RTL benches, instruction-set models, and differential runners |
| [Benchmarks](benchmarks/README.md) | Assembly workloads and comparison inputs |
| [Synthesis](synthesis/README.md) | FPGA probes, mapping scripts, and [machine-readable reports](synthesis/reports/README.md) |
| [Tools](tools/README.md) | Assembler, ELF loader, and trace tooling |
| [Design roadmap](docs/roadmap.md) | Implementation milestones, architectural decisions, and verification scope |

The RISC-V cores are bare-metal teaching systems. Privileged modes, interrupts, compressed instructions, Linux boot, and physical board validation are outside the demonstrated scope.

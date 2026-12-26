# Milestone 1 verification

## Results

| Design and scope | Evidence |
| --- | --- |
| Pinned SM-8 countdown | RTL and generic Yosys netlist both halted at cycle 61 with A=00, B=01, Z=1, C=1, PC=0D. All 62 cycle samples, including the initial sample, matched. |
| Pinned SM-8 ALU | Upstream exhaustive ALU bench passed all 524,288 operand/selector combinations. |
| Lab primitives, 4 and 8 bits | Exhaustive operand/selector coverage plus directed boundaries: 2,053 and 524,293 vectors. |
| Lab primitives, 16, 32, and 64 bits | 2,054 vectors per width: six directed boundary cases and 2,048 pseudorandom vectors seeded with 37849. |
| Lab register | Synchronous reset, load, hold, and reset priority passed at all five widths. |

These results verify only the listed workloads and primitives. They do not establish formal equivalence, gate delay, resource usage, or SM-16 CPU behavior.

## Reproduction

- Baseline source: exact Git pin and tree in the [SM-8 baseline record](../docs/architecture/sm8-baseline.md). This run exported that Git commit to a disposable folder. The original checkout was not used as a simulator working directory.
- Tools: Python 3.13.15; Icarus Verilog and vvp 14.0 devel, `s20260301-1650-gea1f4fe28-dirty`; Yosys 0.72+30, `dd2fec0f2`.
- Countdown: follow the baseline record's runner command with `--check-netlist`. For the legacy ALU, in the disposable SM-8 folder compile `alu_8_tb` with the upstream RTL and `hdl/tb/alu_8_tb.sv`, then run it with vvp.
- Lab: from the lab root run `python verification/run_primitives.py` with Icarus tools on PATH. The runner uses `-g2012` and sets the testbench WIDTH to 4, 8, 16, 32, and 64.
- This Windows OSS CAD Suite build needed temporary launchers on PATH: pass `-B <suite>/lib/ivl` to `iverilog` and `-M- -M <suite>/lib/ivl` to `vvp` to override their default helper/module paths. The launchers forwarded the rest of the arguments unchanged; the installed tools and original SM-8 source were not changed.


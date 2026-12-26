# Milestone 4: width scaling and the SM-16 v1 baseline

Two experiments are reported separately. The FPGA width study changes only the registered datapath width. The SM-16 v1 profile measures cycle and memory traffic for a single unchanged core; it is the baseline for future feature comparisons, not a second width test.

## A. Width-only datapath

The [same ALU harness](../synthesis/scripts/width_datapath.sv) was synthesized and routed at all widths. It registers A, B, and the operation selector before the ALU and registers the result, zero, and carry afterward. It includes neither the CPU FSM nor the PC, memory, loader, or trace logic. The operation set, structural ripple adder, mapping flow, FPGA and constraints were fixed: iCE40 HX8K CT256, 25 MHz, seeds 7/19/43. Device I/O locations were unconstrained; the figures below are the tool's internal single-clock register-to-register timing estimates, not an I/O or board test.

| Width | Mapped LUT4s | Mapped FFs | Packed logic cells | Routed Fmax, median (range) | Median period | 25 MHz |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 8 | 63 | 29 | 92 | 122.73 MHz (122.73–122.73) | 8.15 ns | 3/3 seeds |
| 16 | 123 | 53 | 176 | 78.97 MHz (78.97–78.97) | 12.66 ns | 3/3 seeds |
| 32 | 265 | 101 | 366 | 43.33 MHz (43.22–44.55) | 23.08 ns | 3/3 seeds |
| 64 | 533 | 197 | 730 | 23.17 MHz (23.00–23.83) | 43.16 ns | 0/3 seeds |

This specific gate-structured implementation mapped **zero dedicated carry cells** at every width. The routed critical paths launch from an arithmetic operand register and end at a result or zero-flag capture cell. The 64-bit case uses about 8.5 times as many LUTs and has a median critical period about 5.3 times as long as the 8-bit case. The extra width increases the range of representable values; it does not improve the worst-case cycle rate of this datapath. A faster carry implementation would be a separate, fixed-width implementation experiment, not another result in this width-only series.

The [per-seed timing and utilization report](../synthesis/reports/width-study.json) records the mapped resources, critical endpoints, tool versions and exact source hashes. Routing was allowed to finish even when the constraint was missed so those cases have measured estimates rather than being omitted.

## B. SM-16 v1 core profile, before feature changes

The [input lock](sm16-v1-lock.json) freezes the exact CPU/primitive RTL, ISA spec, assembler, reference model, bench, profiling scripts and benchmark sources by content. The runner rejects a mismatch. This manifest is a source-content pin. Since Milestone 5a, its exact inputs can be restored from the local Git tree tag using the [archive procedure](m5-shl-results.md#reproduce).

The direct synchronous RAM connection is used, without injected stalls. Cycles start **after** the accepted start edge and include the terminal retirement edge. HALT counts as a retired instruction. Bus counts are CPU transactions accepted in that window; reads include instruction words, extensions and data reads. Loader and reset activity are excluded. Each run's complete retirement trace and terminal state matched the Python oracle.

| Workload | Code bytes | Cycles | Retired | CPI | CPU reads / writes | Final A |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Addition with carry](../benchmarks/sm16/addition.asm) | 12 | 20 | 4 | 5.00 | 6 / 0 | 0000 |
| [Countdown from 257](../benchmarks/sm16/countdown.asm) | 20 | 4,122 | 773 | 5.33 | 1,288 / 0 | 0000 |
| [Memory round-trip](../benchmarks/sm16/memory_round_trip.asm) | 18 | 32 | 5 | 6.40 | 10 / 1 | BEEF |

The [profile data](sm16-v1-profile.json) contains the exact image hashes, full terminal registers and flags, and unrounded cycle ratios. Do **not** multiply these CPU cycles by the ALU harness timing: the SM-16 core's full-chip clock was not measured. Likewise, the distinct SM-8 reference is not a controlled SM-16 width comparison.

## Reproduce

From the lab root, with Python, Yosys, nextpnr-ice40, Icarus Verilog and vvp available:

```powershell
python synthesis/scripts/run_width_study.py
python build/sm16-v1-sources/verification/run_sm16_profile.py
python verification/run_sm16_cpu.py
```

Export the local v1 source tree as shown in the [archive procedure](m5-shl-results.md#reproduce) before running its profile. Raw netlists, placement/routing data and simulation logs are written below ignored build output. The runs used Python 3.13.15, Icarus/vvp 14.0 devel, Yosys 0.72+30 and nextpnr-ice40 0.11.1-207. See the [simulator launch notes](../verification/m1-results.md) for the Windows OSS CAD Suite path options used. No architectural feature was introduced for these measurements.

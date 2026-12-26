# Experiment protocol

## A. Datapath-width scaling

The independent variable is datapath width (8, 16, 32, 64). Use one controlled harness, not four independently evolving microarchitectures. Keep the accumulator topology, ALU operations/flags, adder implementation, controller schedule, target and constraints fixed. First isolate the ALU and register/write-back datapath with identical registered boundaries. Report core logic separately from RAM, PC, loader and trace logic. For a later common core run, hold the address width, memory configuration, instruction encoding, fetch policy, and bus width fixed; if a memory operation takes extra transfers at wider widths, report that as a separate end-to-end result, not as ALU delay.

Use identical arithmetic/logic sequences and values within the shared representable range for equivalence and common-work comparisons. Test high-bit carries and full-width values as separate capability workloads. Classify a result that cannot fit at a narrower width as a capability difference, not a speedup. The original SM-8 versus SM-16 v1 comparison is descriptive only: more than one factor changes.

## B. Architectural feature changes

Keep datapath width fixed, initially 16 bits. Compare a frozen reference against a single named change under the same target and measurement settings. Compare programs that compute the same result when possible (for example a shift instruction versus repeated adds) and separately describe programs made possible by a feature. Count dynamic retired instructions, execution cycles, code bytes, memory transactions, and timing/area impact. Record feature interactions explicitly rather than attributing a combined effect to one feature. A RISC-V candidate belongs in this track, not the width-only series.

## Reproducible measurement

- Record DUT and baseline commits, benchmark/input identity, width and feature flags, reset and measurement window, seeds, tool versions, source list, synthesis settings, device/library, and timing constraints. For placed/routed runs, record the implementation seed and repeat or report seed variability.
- Report simulation cycles, retired instructions, cycles per instruction over the stated window, and final checksums or architectural outputs. Keep image loading outside the main execution window. Report code size and transfer counts alongside cycles; instruction count alone is not performance.
- Report resources appropriate to the target: generic mapped cell counts, or FPGA LUTs/FFs/BRAMs, or ASIC mapped area. Identify the critical path and report delay or Fmax only from a specified timing flow. Zero-delay RTL simulation and generic Yosys structural checks are not propagation-delay measurements. Compare extracted delays only under matched conditions.
- Keep raw logs/netlists/waves in ignored output and check in a small manifest and curated result table once measured. Every row must identify the reproducible inputs and state whether it is a simulation measurement, synthesis estimate, or placed-and-routed result.

See the [Milestone 4 results](m4-results.md) for the first controlled width measurements and frozen SM-16 reference profile. No architecture-feature comparison has been performed yet.

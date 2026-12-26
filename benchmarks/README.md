# Benchmarks

The SM-16 [addition](sm16/addition.asm), [countdown](sm16/countdown.asm), and [memory round-trip](sm16/memory_round_trip.asm) are profiled in the [v1 baseline](../analysis/m4-results.md). The remaining workloads below are the catalog for future comparisons.

| Workload | Checks |
| --- | --- |
| ALU dependency chain | Same inputs and operation sequence at each width; compare final accumulator and flags. |
| Branch countdown | Taken/untaken behavior and dynamic branch count for a common trip count. |
| Memory round-trip | Verify checksums from explicitly initialized aligned addresses, including addresses above 0x00FF in SM-16. |
| Full-width carry and high-bit logic | Separate capability tests; use width-appropriate expected results. |
| Feature A/B | Pair a baseline sequence and a new-feature sequence with the same output; report code size and execution work. |

Check results before using timing samples. Record the input, warm-up/loading exclusion, fixed iteration count, output signature, and architecture variant with each program.

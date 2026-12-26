# Milestone 5b: fixed-width CMP experiment

This experiment adds only [opt-in CMP](../docs/architecture/sm16-cmp.md) at 16 bits. SHL is disabled, and both runs use the same direct synchronous RAM path. The baseline is the exact local `sm16-v1-sources` tree. The [machine-readable report](sm16-cmp-study.json) records hashes, final state, accepted writes and mapped cells.

## Paired workloads

The measurements begin after start acceptance and include HALT retirement. Each pair agrees on final A, B, Z, C and accepted data writes. Reads are accepted CPU word reads, including headers, extensions and loads.

| Workload | Cycles, v1 → CMP | Retired | Code bytes | Reads / writes |
| --- | ---: | ---: | ---: | ---: |
| [Preserve A across comparison and branch](../benchmarks/sm16/cmp/preserve_a_v1.asm) | 42 → 34 | 7 → 6 | 30 → 26 | 13/1 → 10/1 |
| [Control: B is zero](../benchmarks/sm16/cmp/zero_b_v1.asm) | 20 → 20 | 4 → 4 | 12 → 12 | 6/0 → 6/0 |

In the first workload both programs make the required copy of A at 0x0100. The v1 program performs SUB, uses the resulting branch flags, and reloads the copy of A. CMP sets the same flags without changing A, removing that reload; the result is eight fewer cycles (about 19%) and three fewer reads. In the control workload SUB already preserves A, so CMP changes neither execution cycles nor image size.

## Resource mapping and validation

Yosys 0.72+30 mapped the same 16-bit CPU-only boundary with external RAM excluded:

| Configuration | LUT4s | FFs | Carry cells |
| --- | ---: | ---: | ---: |
| Frozen v1 | 461 | 255 | 13 |
| CMP only | 450 | 256 | 13 |

This is the net result of synthesis and optimization for this configuration, not an intrinsic negative cost for adding CMP. Placement, routing, and physical timing were not measured.

Checked six directed and 64 seeded operand pairs on both direct and stalled buses. Tests cover unsigned no-borrow, equality, preserved operands, JZ and JNZ consuming the new flags, illegal header handling, and coexistence when both experimental features are explicitly enabled. Legacy fixtures also passed with CMP enabled, and the default 29 RTL/model scenarios and 17 software tests passed.

## Reproduce

Export the frozen baseline as described in the [v1 archive procedure](m5-shl-results.md#reproduce), then run the following from the lab root with the OSS CAD tools on PATH:

```powershell
git archive --format=zip --output=build/sm16-cmp-sources.zip sm16-cmp-sources
Expand-Archive -LiteralPath build/sm16-cmp-sources.zip -DestinationPath build/sm16-cmp-sources
python build/sm16-cmp-sources/verification/run_sm16_cmp.py --baseline build/sm16-v1-sources
```

The candidate snapshot is local Git tree 6f41a94f3f91117d8592890f248cdbfba9986e8c. The runner validates the archived inputs using the v1 source manifest before simulation. Logs and a fresh JSON result go to ignored build output. The previous SHL experiment is separately preserved as the local `sm16-shl-sources` tree.

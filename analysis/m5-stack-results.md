# Milestone 5e: fixed-width data-stack experiment

The [data-stack extension](../docs/architecture/sm16-stack.md) is measured against the exact frozen `sm16-v1-sources` tree. Both use a 16-bit datapath and the direct synchronous RAM connection. SHL, CMP, MOV and indirect addressing are disabled in this comparison. The [machine-readable data](sm16-stack-study.json) records hashes, terminal state and resource counts.

| Workload | Cycles, v1 → stack | Retired | Code bytes | Reads / writes |
| --- | ---: | ---: | ---: | ---: |
| [Single save/restore](../benchmarks/sm16/stack/single_stack.asm) | 32 → 28 | 5 → 5 | 18 → 14 | 10/1 → 8/1 |
| [Nested saves and restores](../benchmarks/sm16/stack/nested_stack.asm) | 58 → 50 | 9 → 9 | 32 → 24 | 18/2 → 14/2 |

The v1 programs name the same RAM slots explicitly. Each pair agrees on final A/B/Z/C and the exact sequence of data writes, and the stack variants finish with SP restored to its empty sentinel. The savings come from eliminating one extension-word fetch per save or restore; no data-memory transfer is removed. Counts exclude image loading and include HALT retirement.

Yosys `synth_ice40` mapped **461 → 561 LUT4s**, **255 → 291 FFs**, and **13 → 39 carry cells** on the CPU-only boundary with external RAM excluded. These are net mapped resources for the bounded-SP design, not routed timing. The pointer arithmetic, boundary checks and new retirement fields are included.

The RTL matched the independent model for all 128 slots and LIFO values on direct and stalled buses. Checks cover rejection of both overflow and underflow before data RAM requests, absence of register/flag effects on a fault, and reset before push/pop responses. A committed push retains its RAM write across reset, and a pending pop does not advance SP. The default CPU's 29 RTL/model scenarios and 17 software tests also passed.

## Reproduce

Export the frozen v1 input tree using the [archive procedure](m5-shl-results.md#reproduce), then run from the lab root with the OSS CAD tools on PATH:

```powershell
git archive --format=zip --output=build/sm16-stack-sources.zip sm16-stack-sources
Expand-Archive -LiteralPath build/sm16-stack-sources.zip -DestinationPath build/sm16-stack-sources
python build/sm16-stack-sources/verification/run_sm16_stack.py --baseline build/sm16-v1-sources
```

The candidate snapshot is local Git tree c3eaa660fe68a1a5520f94c0bc969123610bac23. The runner checks the frozen input lock, compares retirement and memory effects, and writes logs and a summary under ignored build output. The earlier B-pointer experiment is independently reproducible from the local `sm16-indirect-sources` tag.

# Milestone 5d: fixed-width B-pointer experiment

The [indirect addressing feature](../docs/architecture/sm16-indirect.md) was compared with the exact frozen `sm16-v1-sources` tree. Both CPUs are 16-bit and use the same direct synchronous RAM configuration. SHL, CMP, and MOV are disabled in the measurements. The [machine-readable results](sm16-indirect-study.json) record hashes, final state, accepted writes, and mapped resources.

## Paired workloads

Both programs in each pair initialize B with the same address and perform the same data-memory operations. Counts begin after start acceptance and include HALT retirement. Reads include instruction headers, extensions, and data loads.

| Workload | Cycles, v1 → indirect | Retired | Code bytes | Reads / writes |
| --- | ---: | ---: | ---: | ---: |
| [Round-trip at 0x3FFE](../benchmarks/sm16/indirect/round_trip_indirect.asm) | 38 → 34 | 6 → 6 | 22 → 18 | 12/1 → 10/1 |
| [Repeated access through one pointer](../benchmarks/sm16/indirect/reused_pointer_indirect.asm) | 56 → 48 | 9 → 9 | 30 → 22 | 18/1 → 14/1 |

Each use of B saves one instruction word and two cycles without reducing the number of data loads or stores. These pairs use known addresses so v1 has a fair absolute-address implementation. A separate functional test computes an address with ADD, copies it into B with MOV, and demonstrates that the same indirect instruction can use an address determined during execution.

## Mapping and validation

Yosys `synth_ice40` mapped **461 → 480 LUT4s**, **255 → 272 FFs**, and **13 → 13 carry cells** on the CPU-only boundary, with external RAM excluded. These are net mapping results for the two configurations, not routed timing or the isolated area of the address mux.

Tests compared 34 valid pointers on both direct and stalled buses, checked both invalid-address classes for loads and stores, exercised the highest RAM word with a computed pointer, and verified reset during an accepted indirect store. Trace checks require a correct effective store address, no extension fetch, and matching terminal architectural state. The default CPU's 29 scenarios and the assembler/model suite's 17 tests also passed.

## Reproduce

Export the frozen baseline with the [v1 archive procedure](m5-shl-results.md#reproduce), then run from the lab root with the OSS CAD tools on PATH:

```powershell
git archive --format=zip --output=build/sm16-indirect-sources.zip sm16-indirect-sources
Expand-Archive -LiteralPath build/sm16-indirect-sources.zip -DestinationPath build/sm16-indirect-sources
python build/sm16-indirect-sources/verification/run_sm16_indirect.py --baseline build/sm16-v1-sources
```

The candidate snapshot is local Git tree d02c6ac3ae5f77a46ba0819180f099d996b393c9. The runner verifies the frozen input lock and writes logs and a fresh summary to ignored build output. The preceding MOV experiment remains separately reproducible from the `sm16-mov-sources` tree.

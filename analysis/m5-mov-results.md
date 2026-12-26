# Milestone 5c: fixed-width register MOV experiment

The two [MOV forms](../docs/architecture/sm16-mov.md) were compared with the exact frozen `sm16-v1-sources` tree. Both CPUs are 16-bit and use the same direct synchronous RAM configuration; SHL and CMP are disabled. The [raw summary](sm16-mov-study.json) records image and source hashes, final architectural state, and mapped cell counts.

## Paired workloads

Counts begin after start acceptance and include HALT retirement. Reads include opcode and extension transfers. Both pairs match on final A/B/Z/C and neither issues a data write.

| Workload | Cycles, v1 → MOV | Retired | Code bytes | Reads |
| --- | ---: | ---: | ---: | ---: |
| [Copy the ALU result to B](../benchmarks/sm16/mov/result_to_b_v1.asm) | 26 → 24 | 5 → 5 | 16 → 14 | 8 → 7 |
| [Copy the B operand to A](../benchmarks/sm16/mov/operand_to_a_v1.asm) | 16 → 14 | 3 → 3 | 10 → 8 | 5 → 4 |

Each v1 workload uses an immediate literal because the value is known in the fixture. MOV copies the actual register value at runtime. The benchmark gains come from fetching one fewer instruction word, not from retiring fewer instructions, and do not represent a general v1 runtime register transfer.

## Mapping and verification

| Yosys iCE40 mapped CPU-only configuration | LUT4s | FFs | Carry cells |
| --- | ---: | ---: | ---: |
| Frozen v1 | 461 | 255 | 13 |
| MOV only | 510 | 257 | 13 |

These are mapped-cell counts for this synthesis outcome, excluding external RAM; they do not isolate the cost of the write-back mux or predict routed timing.

The RTL/model comparison checked both directions for 69 operand pairs on direct and stalled buses, with Z and C set beforehand to catch accidental flag writes. It also checked illegal headers with MOV disabled, reserved high bits, independence from the other feature flags, and an explicit SHL/MOV/CMP combination. Legacy fixtures passed with MOV enabled, and 29 default CPU scenarios and 17 software tests still passed.

## Reproduce

Export the [frozen v1 source tree](m5-shl-results.md#reproduce), then run from the lab root with the OSS CAD tools available:

```powershell
git archive --format=zip --output=build/sm16-mov-sources.zip sm16-mov-sources
Expand-Archive -LiteralPath build/sm16-mov-sources.zip -DestinationPath build/sm16-mov-sources
python build/sm16-mov-sources/verification/run_sm16_mov.py --baseline build/sm16-v1-sources
```

The candidate snapshot is local Git tree e490c4e1f19a714c4a2b19e92a7d5af6e231b56e. The runner checks the frozen source lock, compares RTL retirement and accepted stores against the reference model, maps both CPU tops, and writes logs and a JSON summary under ignored build output. The earlier CMP experiment has its own local source tag, `sm16-cmp-sources`, so it can still be reproduced independently.
